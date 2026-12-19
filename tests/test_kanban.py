# -*- coding: utf-8 -*-
"""报表与看板 5 个接口的自动化测试（中文键契约 / 月份格式 / 必填参数 / 除零保护）。"""
import unittest

from base import ApiTestCase, new_dept, new_role, new_emp, new_salary, new_attendance, note, TAG
from config import MONTH, MONTH_KANBAN, DATE_A, DATE_B


class TestKanban(ApiTestCase):
    MODULE = '报表与看板'
    API = 'GET /kanbans/sel_kanban_overview'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        c = cls.client
        _, cls.dept_id, _ = new_dept(c, 'D')
        _, cls.role_id, _ = new_role(c, 'R')
        _, cls.emp1, cls.empno1, _ = new_emp(c, cls.dept_id, cls.role_id, 'E')
        new_salary(c, cls.emp1, MONTH, 6000)
        new_attendance(c, cls.empno1, cls.dept_id, DATE_A, '迟到')
        new_attendance(c, cls.empno1, cls.dept_id, DATE_B, '缺勤')

    def test_01_人事概览(self):
        self.API = 'GET /kanbans/sel_kanban_overview'
        r = self.call('GET', '/kanbans/sel_kanban_overview', query={'month': MONTH_KANBAN})
        self.expect_code(r, 2000, '人事概览成功')
        d = r.data
        self.check('返回中文键指标（在职人数/部门数/当月薪资总额/异常人数）', isinstance(d, dict)
                   and all(k in d for k in ('在职人数', '部门数', '当月薪资总额', '异常人数')), str(d)[:200])
        r2 = self.call('GET', '/kanbans/sel_kanban_overview', query={'month': 'BAD'})
        self.check('月份格式错误返回 4222', r2.code == 4222 and r2.status == 400,
                   'HTTP=%s code=%s' % (r2.status, r2.code))
        note('GET /kanbans/sel_kanban_overview', '看板月份格式 YYYYMM，与业务模块 yyyy-MM 不同；错误时返回 HTTP 400 + {detail:{code:4222}}')

    def test_02_部门人数分布(self):
        self.API = 'GET /kanbans/sel_kanban_dept_headcount'
        r = self.call('GET', '/kanbans/sel_kanban_dept_headcount', query={'month': MONTH_KANBAN})
        self.expect_code(r, 2000, '部门人数分布成功')
        rows = r.data if isinstance(r.data, list) else []
        self.check('返回中文键数组', isinstance(rows, list)
                   and all('部门编号' in x and '部门名称' in x and '部门人数' in x for x in rows), str(rows)[:200])
        cnts = [x.get('部门人数', 0) or 0 for x in rows]
        self.check('按人数倒序', cnts == sorted(cnts, reverse=True), str(cnts)[:160])
        self.check('测试部门在职人数计入', any(x.get('部门编号') == self.dept_id and (x.get('部门人数') or 0) >= 1
                                          for x in rows), str(rows)[:200])

    def test_03_部门人力成本对比(self):
        self.API = 'GET /kanbans/sel_kanban_dept_cost'
        r = self.call('GET', '/kanbans/sel_kanban_dept_cost', query={'month': MONTH_KANBAN})
        self.expect_code(r, 2000, '部门人力成本对比成功')
        rows = r.data if isinstance(r.data, list) else []
        self.check('返回合计/人均/人数字段', isinstance(rows, list)
                   and all('当月薪资合计' in x and '当月薪资人均' in x and '当月薪资人数' in x for x in rows),
                   str(rows)[:200])

    def test_04_考勤异常报表与必填参数(self):
        self.API = 'GET /kanbans/sel_kanban_attendance_exception'
        r = self.call('GET', '/kanbans/sel_kanban_attendance_exception',
                      query={'dept_id': self.dept_id, 'month': MONTH_KANBAN})
        self.expect_code(r, 2000, '考勤异常报表成功')
        rows = r.data if isinstance(r.data, list) else []
        row = rows[0] if rows else {}
        self.check('异常报表含异常记录数与异常人数双口径', isinstance(row, dict)
                   and '异常记录数' in row and '异常人数' in row, str(row)[:200])
        self.check('异常记录数=2、去重异常人数=1', row.get('异常记录数') == 2 and row.get('异常人数') == 1,
                   str(row)[:200])
        r2 = self.call('GET', '/kanbans/sel_kanban_attendance_exception', query={'month': MONTH_KANBAN})
        self.check('缺少 dept_id 返回 422', r2.status == 422, 'HTTP=%s' % r2.status)
        r3 = self.call('GET', '/kanbans/sel_kanban_attendance_exception',
                       query={'dept_id': self.dept_id, 'month': 'BAD'})
        self.check('月份格式错误被拒绝', r3.status in (400, 422) or r3.code == 4222, 'HTTP=%s' % r3.status)
        note('GET /kanbans/sel_kanban_attendance_exception', '需求文档口径为 {items,record_count,employee_count,total}；项目返回中文键数组（异常记录数/异常人数），双口径一致')

    def test_05_考勤月度汇总与除零保护(self):
        self.API = 'GET /kanbans/sel_kanban_attendance_monthly'
        r = self.call('GET', '/kanbans/sel_kanban_attendance_monthly',
                      query={'dept_id': self.dept_id, 'month': MONTH_KANBAN})
        self.expect_code(r, 2000, '考勤月度汇总成功')
        rows = r.data if isinstance(r.data, list) else []
        row = rows[0] if rows else {}
        self.check('返回各状态计数/异常记录数/异常率', isinstance(row, dict)
                   and all(k in row for k in ('迟到记录数', '缺勤记录数', '正常记录数', '异常记录数', '异常率')),
                   str(row)[:240])
        self.check('迟到1条、缺勤1条、异常2条', row.get('迟到记录数') == 1
                   and row.get('缺勤记录数') == 1 and row.get('异常记录数') == 2, str(row)[:240])
        # 无数据的部门/月份：func.nullif 除零保护，不应 500
        r2 = self.call('GET', '/kanbans/sel_kanban_attendance_monthly',
                       query={'dept_id': 99999999, 'month': MONTH_KANBAN})
        self.check('无数据不触发除零异常', r2.status == 200 and r2.err is None, 'HTTP=%s' % r2.status)
        r3 = self.call('GET', '/kanbans/sel_kanban_attendance_monthly', query={'month': MONTH_KANBAN})
        self.check('缺少 dept_id 返回 422', r3.status == 422, 'HTTP=%s' % r3.status)
        self.check('静态路径未被 /{id} 截获', r.status == 200 and r.code == 2000,
                   '需求文档：静态路径须注册在同类 /{id} 之前')


if __name__ == '__main__':
    unittest.main()
