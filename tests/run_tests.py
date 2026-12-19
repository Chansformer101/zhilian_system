# -*- coding: utf-8 -*-
"""自动化测试总入口。

用法（先执行项目 main.py 启动服务）：
    python tests/run_tests.py
    python tests/run_tests.py --quick        # 跳过压力测试
    python tests/run_tests.py --no-cleanup   # 保留测试数据（默认自动清理）

输出：控制台实时日志 + tests/logs/测试报告_<时间>.log + tests/logs/最新测试报告.txt
"""
import argparse
import io
import os
import sys
import time
import unittest
from collections import OrderedDict, defaultdict

_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_TESTS_DIR)
for _p in (_TESTS_DIR, _PROJECT_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from tools.log import configure_test_report  # noqa: E402
from config import BASE_URL, LOG_DIR, TAG, MONTH_KANBAN  # noqa: E402
import base
from base import RESULTS, NOTES, logger, cleanup, ApiClient

MODULES = [
    ('部门表', 'test_dept'),
    ('角色表', 'test_role'),
    ('员工表', 'test_emp'),
    ('薪资表', 'test_salary'),
    ('考勤表', 'test_attendance'),
    ('报表与看板', 'test_kanban'),
    ('压力测试', 'test_stress'),
]


class HrTestResult(unittest.TextTestResult):
    """把 unittest 用例级结果同步写进日志。"""
    def addSuccess(self, test):
        super().addSuccess(test)
        logger.info('[CASE OK] %s', test.id().split('.')[-1])

    def addFailure(self, test, err):
        super().addFailure(test, err)
        logger.bug('[CASE FAIL] %s | 断言失败：%s', test.id().split('.')[-1], str(err[1])[:300])

    def addError(self, test, err):
        super().addError(test, err)
        logger.bug('[CASE ERROR] %s | 用例异常：%s', test.id().split('.')[-1], str(err[1])[:300])


def setup_logging(ts):
    """测试日志接入 tools/log.py：复用其格式与 BUG 等级，不自建日志方案。"""
    os.makedirs(LOG_DIR, exist_ok=True)
    path = os.path.join(LOG_DIR, '测试报告_%s.log' % ts)
    configure_test_report(path)  # 唯一入口，等级/格式/调用规范由 tools/log.py 定义
    return path


def check_service():
    c = ApiClient()
    r = c.call('GET', '/')
    if r.status != 200:
        logger.error('后端服务不可用：%s（%s）。请先在项目根执行 main.py', BASE_URL, r.err or r.status)
        return False
    o = c.call('GET', '/openapi.json')
    ops = sorted((m.upper(), p) for p, ms in (o.payload or {}).get('paths', {}).items()
                 for m in ms if m in ('get', 'post', 'put', 'patch', 'delete'))
    logger.info('服务已连接：%s | 页面 HTTP %s | OpenAPI 操作 %d 个', BASE_URL, r.status, len(ops))
    return ops


def build_report(ops, result, started, log_path, cleaned):
    """生成按接口 / 按表的汇总文本。"""
    by_api = OrderedDict()
    for x in RESULTS:
        d = by_api.setdefault(x['api'], {'pass': 0, 'fail': 0, 'ms': []})
        d['pass' if x['ok'] else 'fail'] += 1
        d['ms'].append(x['elapsed'])
    by_module = defaultdict(lambda: {'pass': 0, 'fail': 0})
    for x in RESULTS:
        by_module[x['module']]['pass' if x['ok'] else 'fail'] += 1

    lines = []
    add = lines.append
    add('=' * 78)
    add('智联人事系统 · 接口自动化测试报告')
    add('=' * 78)
    add('时间：%s' % time.strftime('%Y-%m-%d %H:%M:%S'))
    add('服务：%s    数据前缀：%s    耗时：%.2fs' % (BASE_URL, TAG, time.time() - started))
    add('日志文件：%s' % log_path)
    add('')
    add('【总体结果】')
    total_checks = len(RESULTS)
    passed = sum(1 for x in RESULTS if x['ok'])
    add('  断言/检查点：%d   通过：%d   失败：%d   通过率：%.1f%%' %
        (total_checks, passed, total_checks - passed, 100.0 * passed / total_checks if total_checks else 0))
    add('  测试用例：%d   失败：%d   错误：%d   跳过：%d' %
        (result.testsRun, len(result.failures), len(result.errors), len(result.skipped)))
    add('')
    add('【各表测试结果】')
    for name, _ in MODULES:
        d = by_module.get(name, {'pass': 0, 'fail': 0})
        status = 'PASS' if d['fail'] == 0 else 'FAIL'
        add('  %-12s %-4s  检查点 %3d  通过 %3d  失败 %d' % (name, status, d['pass'] + d['fail'], d['pass'], d['fail']))
    add('')
    add('【各接口功能测试结果】')
    add('  %-52s %-6s %-6s %-8s %s' % ('接口', '通过', '失败', '平均耗时', '结论'))
    for api in sorted(by_api):
        if api.startswith('STRESS'):
            continue
        d = by_api[api]
        avg = sum(d['ms']) / len(d['ms']) if d['ms'] else 0
        add('  %-52s %-6d %-6d %-8.3fs %s' % (api, d['pass'], d['fail'], avg, 'PASS' if not d['fail'] else 'FAIL'))
    add('')
    # 30 个操作覆盖核对
    covered = {a for a in by_api if not a.startswith('STRESS') and ' ' in a}
    missing = [m + ' ' + p for m, p in ops if (m + ' ' + p) not in covered]
    add('【接口覆盖核对（OpenAPI 实际注册的操作）】')
    add('  实际操作 %d 个，已覆盖 %d 个，未覆盖 %d 个' % (len(ops), len(ops) - len(missing), len(missing)))
    if missing:
        add('  未覆盖：%s' % ', '.join(missing))
    add('')
    if any(k.startswith('STRESS') for k in by_api):
        add('【压力测试】')
        for api, d in by_api.items():
            if api.startswith('STRESS'):
                add('  %-24s 检查点 %d 通过 %d 失败 %d' % (api, d['pass'] + d['fail'], d['pass'], d['fail']))
        seen = set()
        for x in RESULTS:
            if x['module'] == '压力测试' and 'QPS=' in x['detail'] and x['detail'] not in seen:
                seen.add(x['detail'])
                add('  · ' + x['detail'][:200])
        add('')
    if NOTES:
        add('【需求文档口径符合性提示】')
        for api, text in NOTES:
            add('  %s :: %s' % (api, text))
        add('')
    bad_http = [x for x in RESULTS if not x['ok'] and ('HTTP=500' in x['detail'] or 'HTTP=5' in x['detail'])]
    if bad_http:
        add('【发现的后端问题（测试如实反馈，未修改后端代码）】')
        for x in bad_http:
            add('  · %s :: %s' % (x['api'], x['case']))
            add('    %s' % x['detail'][:220])
        add('')
    if result.failures or result.errors:
        add('【失败明细】')
        for t, e in result.failures + result.errors:
            add('  - %s :: %s' % (t.id().split('.')[-1], str(e).splitlines()[-1][:200]))
        add('')
    add('【数据清理】%s' % ('已清理 %d 行测试数据' % cleaned if cleaned is not None else '按 --no-cleanup 保留'))
    add('=' * 78)
    add('结论：%s' % ('全部通过' if not (result.failures or result.errors) and not missing else '存在失败或未覆盖项，详见上方明细'))
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--quick', action='store_true', help='跳过压力测试')
    ap.add_argument('--no-cleanup', action='store_true', help='保留测试数据')
    args = ap.parse_args()

    ts = time.strftime('%Y%m%d_%H%M%S')
    log_path = setup_logging(ts)
    started = time.time()
    logger.info('=' * 70)
    logger.info('开始自动化测试 | 数据前缀 %s | 日志 %s', TAG, log_path)
    ops = check_service()
    if ops is False:
        return 2

    mods = [m for m in MODULES if not (args.quick and m[0] == '压力测试')]
    suite = unittest.TestSuite()
    loader = unittest.TestLoader()
    for name, mod in mods:
        m = __import__(mod)
        suite.addTests(loader.loadTestsFromModule(m))
        logger.info('加载测试模块：%s（%s）', mod, name)

    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, resultclass=HrTestResult, verbosity=1).run(suite)
    cleaned = None if args.no_cleanup else cleanup()

    report = build_report(ops, result, started, log_path, cleaned)
    print('\n' + report)
    latest = os.path.join(LOG_DIR, '最新测试报告.txt')
    with open(latest, 'w', encoding='utf-8') as f:
        f.write(report + '\n')
    logger.info('汇总报告已写入 %s', latest)
    return 0 if not (result.failures or result.errors) else 1


if __name__ == '__main__':
    sys.exit(main())
