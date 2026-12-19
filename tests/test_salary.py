# -*- coding: utf-8 -*-
"""薪资表 5 个接口的自动化测试（组合筛选、合计口径、更正口径、验收样本）。"""
import unittest

from base import ApiTestCase, new_dept, new_role, new_emp, new_salary, note, TAG
from config import MONTH


class TestSalary(ApiTestCase):
    MODULE = '薪资表'
    API = 'GET /salarys/'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        c = cls.client
        _, cls.dept_id, _ = new_dept(c, 'D')
        _, cls.role_id, _ = new_role(c, 'R')
        _, cls.emp1, _, _ = new_emp(c, cls.dept_id, cls.role_id, 'E')
        _, cls.emp2, _, _ = new_emp(c, cls.dept_id, cls.role_id, 'G')
        # 验收样本口径：6000 / 8000 元，同月同部门
        r1 = new_salary(c, cls.emp1, MONTH, 6000)
        r2 = new_salary(c, cls.emp2, MONTH, 8000)
        cls.sid1 = (r1.data or {}).get('salary_id')
        cls.sid2 = (r2.data or {}).get('salary_id')

    def test_01_录入与部门快照与唯一约束(self):
        self.API = 'POST /salarys/'
        r = new_salary(self.client, self.emp1, '2026-05', 3000)
        self.expect_code(r, 2000, '录入月薪成功')
        d = r.data
        self.check('所属部门由服务端按员工当前部门复制', isinstance(d, dict)
                   and d.get('department_id') == self.dept_id, str(d)[:180])
        r2 = self.call('POST', '/salarys/', body={'employee_id': self.emp1, 'month': '2026-05',
                                                   'amount': 3000, 'department_id': 99999999})
        self.expect_code(r2, 4009, '同一员工同月重复记账返回 4009')
        self.check('前端传入 department_id 不覆盖服务端快照', r2.code == 4009, str(r2.payload)[:160])
        r3 = self.call('POST', '/salarys/', body={'employee_id': self.emp1, 'month': 'BAD', 'amount': 100})
        self.expect_code(r3, 4222, '月份格式错误返回 4222')
        r4 = self.call('POST', '/salarys/', body={'employee_id': self.emp1, 'month': '2026-06', 'amount': -1})
        self.expect_code(r4, 4222, '金额负数返回 4222')
        r5 = self.call('POST', '/salarys/', body={'employee_id': 99999999, 'month': '2026-06', 'amount': 100})
        self.expect_code(r5, 4004, '员工不存在返回 4004')
        note('POST /salarys/', '需求文档金额单位元、建议整数分存储；项目 DAO 以分存储并在响应换算为元')

    def test_02_组合筛选与合计口径(self):
        self.API = 'GET /salarys/'
        r = self.call('GET', '/salarys/', query={'department_id': self.dept_id, 'month': MONTH,
                                                 'min_amount': 6000, 'max_amount': 8000})
        self.expect_code(r, 2000, '组合筛选（部门+月份+金额区间）成功')
        d = r.data
        self.check('返回 items/total_amount/total/page', isinstance(d, dict)
                   and all(k in d for k in ('items', 'total_amount', 'total', 'page')), str(d)[:200])
        self.check('金额上下限含边界且命中 2 行', isinstance(d, dict)
                   and d.get('total') == 2, str(d)[:200])
        self.check('合计只统计命中记录（6000+8000=14000）', isinstance(d, dict)
                   and abs(float(d.get('total_amount', 0)) - 14000) < 0.01, str(d)[:200])
        r2 = self.call('GET', '/salarys/', query={'department_id': self.dept_id, 'month': MONTH,
                                                  'min_amount': 6001, 'max_amount': 8000})
        d2 = r2.data
        self.check('下限调到 6001 只剩 1 行、合计 8000', isinstance(d2, dict)
                   and d2.get('total') == 1 and abs(float(d2.get('total_amount', 0)) - 8000) < 0.01,
                   str(d2)[:200])
        r3 = self.call('GET', '/salarys/', query={'employee_id': self.emp1})
        self.check('按员工筛选命中', r3.code == 2000
                   and all(x['employee_id'] == self.emp1 for x in (r3.data or {}).get('items', [])), str(r3.data)[:160])
        r4 = self.call('GET', '/salarys/', query={'department_id': 99999999})
        self.check('无匹配时 total_amount 为 0', r4.code == 2000
                   and float((r4.data or {}).get('total_amount', -1)) == 0, str(r4.data)[:160])
        r5 = self.call('GET', '/salarys/', query={'min_amount': 9000, 'max_amount': 100})
        self.expect_code(r5, 4222, '金额区间非法返回 4222')

    def test_03_更正金额与不可变字段(self):
        self.API = 'PUT /salarys/{salary_id}'
        r = self.call('PUT', '/salarys/%s' % self.sid1, body={'amount': 6500})
        self.expect_code(r, 2000, '仅更正金额成功')
        self.check('更正后金额为 6500', abs(float((r.data or {}).get('amount', 0)) - 6500) < 0.01, str(r.data)[:160])
        r2 = self.call('PUT', '/salarys/%s' % self.sid1, body={'amount': 6500, 'employee_id': self.emp2})
        self.expect_code(r2, 4222, '试图修改员工返回 4222')
        r3 = self.call('PUT', '/salarys/%s' % self.sid1, body={'amount': 6500, 'month': '2026-09'})
        self.expect_code(r3, 4222, '试图修改月份返回 4222')
        r4 = self.call('PUT', '/salarys/%s' % self.sid1, body={})
        self.check('空更正请求被拒绝', r4.status == 422 or r4.code == 4222, 'HTTP=%s code=%s' % (r4.status, r4.code))
        r5 = self.call('PUT', '/salarys/99999999', body={'amount': 1})
        self.expect_code(r5, 4004, '不存在的记录返回 4004')

    def test_04_删除误录与合计更新(self):
        self.API = 'DELETE /salarys/{salary_id}'
        r = new_salary(self.client, self.emp2, '2026-07', 9999)
        sid = (r.data or {}).get('salary_id')
        before = (self.call('GET', '/salarys/', query={'department_id': self.dept_id, 'month': '2026-07'}).data or {})
        self.check('删除前合计为 9999', abs(float(before.get('total_amount', 0)) - 9999) < 0.01, str(before)[:160])
        r2 = self.call('DELETE', '/salarys/%s' % sid)
        self.expect_code(r2, 2000, '删除误录成功')
        after = (self.call('GET', '/salarys/', query={'department_id': self.dept_id, 'month': '2026-07'}).data or {})
        self.check('删除后合计随之更新为 0', abs(float(after.get('total_amount', 0))) < 0.01, str(after)[:160])
        r3 = self.call('DELETE', '/salarys/99999999')
        self.expect_code(r3, 4004, '不存在的记录返回 4004')

    def test_05_按部门汇总与静态路由顺序(self):
        self.API = 'GET /salarys/summary'
        r = self.call('GET', '/salarys/summary', query={'month': MONTH})
        self.expect_code(r, 2000, '薪资汇总成功')
        d = r.data
        self.check('汇总含 items 与 total_amount', isinstance(d, dict)
                   and 'items' in d and 'total_amount' in d, str(d)[:200])
        r2 = self.call('GET', '/salarys/summary', query={'month': 'BAD'})
        self.check('月份格式错误被拒绝', r2.status == 422 or r2.code == 4222,
                   'HTTP=%s code=%s' % (r2.status, r2.code))
        self.check('静态路径 summary 未被 /{id} 截获', r.status == 200 and r.code == 2000,
                   '需求文档：静态路径须注册在 /{id} 之前')


if __name__ == '__main__':
    unittest.main()
