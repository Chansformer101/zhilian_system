#### 双输出（控制台+文件同时打印）
import logging
from pathlib import Path

# 0. 自定义 BUG 等级：低于 DEBUG，作为最低显示阈值；供自动化测试标记缺陷/失败定位
BUG = 5
logging.addLevelName(BUG, 'BUG')


def _log_bug(self, message, *args, **kwargs):
    if self.isEnabledFor(BUG):
        self._log(BUG, message, args, **kwargs)


if not hasattr(logging.Logger, 'bug'):
    logging.Logger.bug = _log_bug

# 1. 创建全局日志器对象（root 日志器）
logger = logging.getLogger()
logger.setLevel(BUG)  # 显示阈值以 BUG 为最低等级

# 2. 日志输出格式（沿用本文件既有格式，不另建方案）
log_format = logging.Formatter(
    "%(asctime)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

# 3. 控制台处理器：输出 BUG 及以上
console_handler = logging.StreamHandler()
console_handler.setFormatter(log_format)
console_handler.setLevel(BUG)

# 4. 文件处理器：写到项目上级目录，避免被热重载监视；UTF-8 避免中文乱码，输出 BUG 及以上
log_file = Path(__file__).resolve().parent.parent.parent / 'project_full_log.log'
file_handler = logging.FileHandler(log_file, encoding="utf-8")
file_handler.setFormatter(log_format)
file_handler.setLevel(BUG)

# 5. 添加处理器
logger.addHandler(console_handler)
logger.addHandler(file_handler)

# 第三方库日志降噪：模型 SDK 与 HTTP 层的 DEBUG 会刷屏，这里只保留 WARNING 及以上，
# 避免把请求细节写进日志，也符合“日志不记录结果明细与密钥”的要求。
for _noisy in ("openai", "httpx", "httpx2", "httpcore", "httpcore2", "urllib3"):
    logging.getLogger(_noisy).setLevel(logging.WARNING)

# 6. 自动化测试报告文件处理器：复用本文件的格式与等级，不新增独立日志方案
_test_report_handler = None


def configure_test_report(path):
    """为自动化测试安装报告文件 handler（复用 log_format / BUG 阈值）。

    tests/ 下只允许通过本函数接入测试日志，禁止自建 Formatter/Handler。
    :param path: 测试报告日志路径
    :return: root logger
    """
    global _test_report_handler
    if _test_report_handler is not None:
        logger.removeHandler(_test_report_handler)
        _test_report_handler.close()
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    _test_report_handler = logging.FileHandler(str(p), encoding='utf-8')
    _test_report_handler.setFormatter(log_format)
    _test_report_handler.setLevel(BUG)
    logger.addHandler(_test_report_handler)
    return logger

# 中文 logging 测试（明确标注为测试，避免被误认为真实故障）
logger.debug("日志测试：调试级")
logger.info("日志测试：信息级")
logger.warning("日志测试：警告级")
logger.error("日志测试：错误级")
