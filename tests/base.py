# -*- coding: utf-8 -*-
"""自动化测试公共底座。

提供：HTTP 客户端、响应外壳归一化、用例结果记录（按接口聚合输出日志）、
测试数据工厂与统一清理。零第三方测试框架依赖（基于 unittest + requests）。
"""
import os
import random
import sys
import threading
import time
import unittest

import requests

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# 唯一日志来源：tools/log.py（禁止在本目录自建 logger / Formatter / Handler）
from tools.log import logger  # noqa: E402
from config import (BASE_URL, TIMEOUT, TAG, MONTH, MONTH_KANBAN, DATE_A, DATE_B, DATE_C, LOG_DIR)  # noqa: E402

# 全局结果记录：每条 check 一行；日志按接口聚合后输出
RESULTS = []
NOTES = []
_LOCK = threading.Lock()


def note(api, text):
    """记录需求符合性提示（不计入 PASS/FAIL 统计），以 BUG 等级输出便于定位口径差异。"""
    with _LOCK:
        NOTES.append((api, text))
    logger.bug('[NOTE] %s | %s', api, text)


def record(module, api, case, ok, detail='', elapsed=0.0):
    """记录一条断言结果：PASS 用 INFO，FAIL 用 BUG 等级并附带失败定位信息。"""
    item = {'module': module, 'api': api or '-', 'case': case,
            'ok': bool(ok), 'detail': str(detail)[:300], 'elapsed': round(elapsed, 3)}
    with _LOCK:
        RESULTS.append(item)
    suffix = (' | ' + str(detail)[:220]) if detail else ''
    if ok:
        logger.info('[PASS] %s | %s%s', api, case, suffix)
    else:
        logger.bug('[FAIL] 模块=%s 接口=%s 用例=%s | 期望未满足%s', module, api, case, suffix)
    return ok


class Resp:
    """一次 HTTP 调用的归一化结果。"""

    def __init__(self, method, path, status, payload, elapsed, err=None):
        self.method, self.path, self.status = method, path, status
        self.payload, self.elapsed, self.err = payload, elapsed, err

    @property
    def code(self):
        """提取业务码：兼容 {code}、{detail:{code}} 与看板中文键（视为 2000）。"""
        j = self.payload
        if isinstance(j, dict):
            if 'code' in j:
                return j['code']
            d = j.get('detail')
            if isinstance(d, dict) and 'code' in d:
                return d['code']
            if self.status < 400:
                return 2000  # 看板直接返回中文键字典，无包裹
        if isinstance(j, list) and self.status < 400:
            return 2000      # 看板直接返回中文键数组
        if self.status in (400, 422):
            return 4222      # Pydantic / 参数校验失败统一折算为 4222 口径
        return None

    @property
    def data(self):
        """业务数据：优先 data，其次 message（考勤列表把数据放 message），再看板原样。"""
        j = self.payload
        if isinstance(j, dict):
            if 'data' in j and j['data'] is not None:
                return j['data']
            m = j.get('message')
            if isinstance(m, (dict, list)):
                return m
        return j

    def __repr__(self):
        return '<%s %s HTTP %s code=%s %.3fs>' % (self.method, self.path, self.status, self.code, self.elapsed)


class ApiClient:
    def __init__(self, base=BASE_URL):
        self.base = base.rstrip('/')
        self.session = requests.Session()

    def call(self, method, path, query=None, body=None, timeout=TIMEOUT):
        url = self.base + path
        t0 = time.time()
        try:
            r = self.session.request(method, url, params=query, json=body, timeout=timeout)
        except Exception as e:
            return Resp(method, path, -1, {}, time.time() - t0, str(e))
        try:
            j = r.json()
        except Exception:
            j = {}
        return Resp(method, path, r.status_code, j, time.time() - t0)


class ApiTestCase(unittest.TestCase):
    """所有表测试类的基类。"""
    MODULE = '公共'
    API = '-'

    @classmethod
    def setUpClass(cls):
        cls.client = ApiClient()

    def check(self, case, cond, detail='', api=None):
        """记录一条断言结果并让 unittest 统计失败。"""
        logger.debug('断言开始 | 模块=%s 接口=%s 用例=%s', self.MODULE, api or self.API, case)
        ok = record(self.MODULE, api or self.API, case, cond, detail,
                    getattr(self, '_last_elapsed', 0.0))
        self.assertTrue(ok, '%s :: %s :: %s' % (self.API, case, detail))
        return ok

    def call(self, method, path, query=None, body=None):
        logger.debug('HTTP 请求 | %s %s | query=%s body=%s', method, path, query, body)
        r = self.client.call(method, path, query=query, body=body)
        self._last_elapsed = r.elapsed
        logger.debug('HTTP 响应 | %s %s -> %r', method, path, r)
        if r.err:
            logger.bug('HTTP 异常 | %s %s | %s', method, path, r.err)
        elif r.status >= 500:
            logger.bug('服务端 5xx | %s %s | HTTP=%s 响应=%s', method, path, r.status, str(r.payload)[:300])
        return r

    def expect_code(self, r, expected, case, detail=''):
        """断言业务码（可传单个值或集合）。"""
        ex = expected if isinstance(expected, (set, tuple, list)) else {expected}
        self.check(case, r.code in ex,
                   '%s | HTTP=%s code=%s expect=%s %s' % (detail, r.status, r.code, sorted(ex), str(r.payload)[:160]))

    def expect_http(self, r, expected, case, detail=''):
        ex = expected if isinstance(expected, (set, tuple, list)) else {expected}
        self.check(case, r.status in ex,
                   '%s | HTTP=%s expect=%s' % (detail, r.status, sorted(ex)))


# ---------------- 测试数据工厂（全部带 TAG 前缀，运行后统一清理） ----------------
_seq = [0]
_seq_lock = threading.Lock()


def _name(prefix):
    with _seq_lock:
        _seq[0] += 1
        return '%s%s%03d' % (TAG, prefix, _seq[0])


def new_dept(client=None, prefix='D'):
    c = client or ApiClient()
    name = _name(prefix)
    r = c.call('POST', '/depts/add', body={'name': name})
    d = r.data if isinstance(r.data, dict) else {}
    return r, d.get('dept_id'), name


def new_role(client=None, prefix='R'):
    c = client or ApiClient()
    name = _name(prefix)
    r = c.call('POST', '/roles/add', body={'role_name': name})
    d = r.data if isinstance(r.data, dict) else {}
    rid = r.payload.get('role_id') if isinstance(r.payload, dict) else None
    if rid is None and isinstance(d, dict):
        rid = d.get('role_id')
    return r, rid, name


def new_emp(client=None, dept_id=None, role_id=None, prefix='E'):
    c = client or ApiClient()
    name = _name(prefix)
    empno = 7000000 + random.randint(1, 999999)
    r = c.call('POST', '/emps/', body={'empno': empno, 'name': name,
                                       'dept_id': dept_id, 'role_id': role_id,
                                       'job': '自动化测试', 'start_date': '2026-01-01',
                                       'end_date': '2099-12-31', 'archived': False})
    d = r.data if isinstance(r.data, dict) else {}
    return r, d.get('emp_id'), empno, name


def new_salary(client=None, employee_id=None, month=MONTH, amount=6000):
    c = client or ApiClient()
    return c.call('POST', '/salarys/', body={'employee_id': employee_id, 'month': month, 'amount': amount})


def new_attendance(client=None, empno=None, dept_id=None, date=DATE_A, status='正常'):
    c = client or ApiClient()
    return c.call('POST', '/attendances/add',
                  body={'empno': empno, 'dept_id': dept_id, 'time': date, 'attendance_status': status})


def cleanup():
    """按 TAG 前缀物理清除本次测试产生的所有数据（顺序遵守外键约束）。"""
    try:
        from sqlalchemy import text
        from database import engine
    except Exception as e:
        logger.bug('清理失败（无法连接数据库）：%s', e)
        return 0
    like = TAG + '%'
    total = 0
    with engine.begin() as c:
        dept_ids = [r[0] for r in c.execute(text('SELECT dept_id FROM dept WHERE dept_name LIKE :p'), {'p': like})]
        role_ids = [r[0] for r in c.execute(text('SELECT role_id FROM role WHERE role_name LIKE :p'), {'p': like})]
        rows = list(c.execute(text('SELECT emp_id, empno FROM emp WHERE name LIKE :p'), {'p': like}))
        emp_ids = [r[0] for r in rows]
        empnos = [r[1] for r in rows]

        def delete(sql, ids, extra=None):
            nonlocal total
            if not ids:
                return
            ph = ','.join(str(int(x)) for x in ids)
            params = dict(extra or {})
            cur = c.execute(text(sql % ph), params)
            total += cur.rowcount

        # 考勤按工号(empno)与测试部门双条件清理；薪资按员工主键(emp_id)
        if empnos:
            delete('DELETE FROM attendance WHERE empno IN (%s)', empnos)
        delete('DELETE FROM attendance WHERE dept_id IN (%s)', dept_ids)
        delete('DELETE FROM salary WHERE emp_id IN (%s)', emp_ids)
        delete('DELETE FROM salary WHERE dept_id IN (%s)', dept_ids)
        delete('DELETE FROM emp WHERE emp_id IN (%s)', emp_ids)
        delete('DELETE FROM role WHERE role_id IN (%s)', role_ids)
        delete('DELETE FROM dept WHERE dept_id IN (%s)', dept_ids)
    logger.info('测试数据清理完成，删除 %s 行（前缀 %s）', total, TAG)
    return total
