# -*- coding: utf-8 -*-
"""压力测试：并发只读、批量写入、混合读写，统计成功率 / 延迟 / QPS 并写入日志。"""
import statistics
import time
import unittest
from concurrent.futures import ThreadPoolExecutor

from base import ApiClient, ApiTestCase, logger, new_dept, note, TAG
from config import (STRESS_WORKERS, STRESS_LOOPS, STRESS_MIN_SUCCESS, STRESS_P95_LIMIT,
                    STRESS_BATCH, MONTH_KANBAN)


def p95(values):
    if not values:
        return 0.0
    s = sorted(values)
    return s[min(len(s) - 1, int(len(s) * 0.95))]


def run_concurrent(client, jobs):
    """jobs: [(tag, method, path, query, body)] -> [(tag, Resp)]"""
    def one(job):
        tag, m, path, q, b = job
        return tag, client.call(m, path, query=q, body=b)
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=STRESS_WORKERS) as ex:
        out = list(ex.map(one, jobs))
    return out, time.time() - t0


def summarize(label, out, wall, api):
    ok = sum(1 for _, r in out if r.status == 200 and (r.code in (2000, None) or isinstance(r.payload, list)))
    total = len(out)
    lat = [r.elapsed for _, r in out]
    err5xx = sum(1 for _, r in out if r.status >= 500)
    rate = ok / total if total else 0
    qps = total / wall if wall else 0
    metrics = (f'{label} | 请求={total} 成功={ok} 成功率={rate:.1%} '
               f'平均={statistics.mean(lat) if lat else 0:.3f}s P95={p95(lat):.3f}s '
               f'最大={max(lat) if lat else 0:.3f}s QPS={qps:.1f} 5xx={err5xx}')
    logger.info('[STRESS] %s', metrics)
    return {'total': total, 'ok': ok, 'rate': rate, 'p95': p95(lat), 'qps': qps, 'err5xx': err5xx, 'text': metrics}


class TestStress(ApiTestCase):
    MODULE = '压力测试'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.client = ApiClient()  # 每线程共享 Session（requests.Session 线程安全读多写少场景可用）

    def test_01_并发只读压测(self):
        self.API = 'STRESS /并发只读'
        endpoints = [
            ('GET /depts/', 'GET', '/depts/', {'page': 1, 'page_size': 20}, None),
            ('GET /roles/', 'GET', '/roles/', {'page': 1, 'page_size': 5}, None),
            ('GET /emps/', 'GET', '/emps/', {'page': 1, 'page_size': 20}, None),
            ('GET /salarys/', 'GET', '/salarys/', {'page': 1, 'page_size': 20}, None),
            ('GET /attendances/', 'GET', '/attendances/', {'page': 1, 'page_size': 20}, None),
            ('GET /kanbans/sel_kanban_overview', 'GET', '/kanbans/sel_kanban_overview', {'month': MONTH_KANBAN}, None),
        ]
        jobs = []
        for tag, m, path, q, b in endpoints:
            for _ in range(STRESS_LOOPS):
                jobs.append((tag, m, path, q, b))
        out, wall = run_concurrent(self.client, jobs)
        s = summarize('并发只读（%d 线程 / %d 接口）' % (STRESS_WORKERS, len(endpoints)), out, wall, self.API)
        self.check('只读并发成功率 >= %.0f%%' % (STRESS_MIN_SUCCESS * 100), s['rate'] >= STRESS_MIN_SUCCESS, s['text'])
        self.check('只读并发无 5xx', s['err5xx'] == 0, s['text'])
        self.check('只读并发 P95 < %.1fs' % STRESS_P95_LIMIT, s['p95'] < STRESS_P95_LIMIT, s['text'])
        # 逐接口反馈
        for tag, _, _, _, _ in endpoints:
            sub = [r for t, r in out if t == tag]
            sok = sum(1 for r in sub if r.status == 200)
            self.check('接口 %s 并发 %d 次成功 %d 次' % (tag, len(sub), sok), sok == len(sub),
                       'QPS=%.1f' % (len(sub) / wall if wall else 0), api=tag)

    def test_02_批量写入压测(self):
        self.API = 'STRESS /批量写入'
        jobs = []
        for i in range(STRESS_BATCH):
            jobs.append(('POST /depts/add', 'POST', '/depts/add', None,
                         {'name': '%sS%03d' % (TAG, i + 1)}))
        out, wall = run_concurrent(self.client, jobs)
        s = summarize('批量写入部门（%d 条）' % STRESS_BATCH, out, wall, self.API)
        self.check('批量写入成功率 >= %.0f%%' % (STRESS_MIN_SUCCESS * 100), s['rate'] >= STRESS_MIN_SUCCESS, s['text'])
        self.check('批量写入无 5xx', s['err5xx'] == 0, s['text'])
        self.check('批量写入 P95 < %.1fs' % STRESS_P95_LIMIT, s['p95'] < STRESS_P95_LIMIT, s['text'])
        note('POST /depts/add', '压力测试批量写入 %d 条部门，均带 %s 前缀，运行结束统一清理' % (STRESS_BATCH, TAG))

    def test_03_混合读写压测(self):
        self.API = 'STRESS /混合读写'
        jobs = []
        for i in range(STRESS_WORKERS * STRESS_LOOPS):
            if i % 5 == 0:
                jobs.append(('POST /depts/add', 'POST', '/depts/add', None,
                             {'name': '%sM%03d' % (TAG, i)}))
            else:
                jobs.append(('GET /depts/', 'GET', '/depts/', {'page': 1, 'page_size': 20}, None))
        out, wall = run_concurrent(self.client, jobs)
        s = summarize('混合读写（读80%/写20%）', out, wall, self.API)
        self.check('混合读写成功率 >= %.0f%%' % (STRESS_MIN_SUCCESS * 100), s['rate'] >= STRESS_MIN_SUCCESS, s['text'])
        self.check('混合读写无 5xx', s['err5xx'] == 0, s['text'])
        self.check('混合读写 P95 < %.1fs' % STRESS_P95_LIMIT, s['p95'] < STRESS_P95_LIMIT, s['text'])


if __name__ == '__main__':
    unittest.main()
