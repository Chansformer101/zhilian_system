# -*- coding: utf-8 -*-
"""自动化测试配置：服务地址、压力参数、数据前缀、日志目录。"""
import os
import time

# 后端服务地址（执行 main.py 后默认监听 8000）
BASE_URL = os.getenv('HR_TEST_BASE', 'http://127.0.0.1:8000')
TIMEOUT = 8

# 测试数据统一前缀，便于运行结束后精确清理，不污染业务数据
TAG = 'AT' + time.strftime('%H%M%S')

# 需求文档口径：日期 yyyy-MM-dd、月份 yyyy-MM；看板月份 YYYYMM
MONTH = '2026-04'          # 验收样本月份（薪资/部门/考勤）
MONTH_KANBAN = '202604'    # 看板月份格式 YYYYMM
DATE_A = '2026-04-02'
DATE_B = '2026-04-03'
DATE_C = '2026-04-04'

# 压力测试参数
STRESS_WORKERS = 20        # 并发线程数
STRESS_LOOPS = 10          # 每线程请求数（单接口 = workers * loops）
STRESS_MIN_SUCCESS = 0.95  # 成功率下限
STRESS_P95_LIMIT = 3.0     # P95 响应时间上限（秒）
STRESS_BATCH = 30          # 批量写入条数

LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs')
