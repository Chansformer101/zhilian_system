# -*- coding: utf-8 -*-
"""部门表 6 个接口的自动化测试（功能 / 边界 / 业务规则 / 错误码）。"""
import unittest

from base import ApiTestCase, ApiClient, new_dept, new_role, new_emp, note, TAG
from config import MONTH


class TestDept(ApiTestCase):
    MODULE = '部门表'
    API = 'GET /depts/'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        c = cls.client
        _, cls.role_id, _ = new_role(c, 'R')
        _, cls.dept_id, cls.dept_name = new_dept(c, 'D')
        _, cls.free_dept_id, _ = new_dept(c, 'F')       # 无成员，用于删除成功用例
        _, cls.emp_id, _, _ = new_emp(c, cls.dept_id, cls.role_id, 'E')  # 给 dept_id 挂在职成员

    def test_01_列表分页与响应结构(self):
        self.API = 'GET /depts/'
        r = self.call('GET', '/depts/', query={'page': 1, 'page_size': 5})
        self.expect_code(r, 2000, '列表返回 code=2000')
        d = r.data
        self.check('统一响应含 items/total/page/page_size',
                   isinstance(d, dict) and all(k in d for k in ('items', 'total', 'page', 'page_size')), str(d)[:180])
        self.check('分页生效且附带在职人数', isinstance(d, dict) and len(d['items']) <= 5
                   and all('headcount' in x for x in d['items']), str(d.get('items', [])[:2]))
        r2 = self.call('GET', '/depts/', query={'page': 1, 'page_size': 101})
        self.check('page_size 越界被拒绝', r2.status == 422 or r2.code == 4222, 'HTTP=%s' % r2.status)

    def test_02_列表名称模糊筛选(self):
        self.API = 'GET /depts/'
        r = self.call('GET', '/depts/', query={'name': TAG, 'page': 1, 'page_size': 50})
        self.expect_code(r, 2000, '按名称模糊查询成功')
        names = [x.get('dept_name') for x in (r.data or {}).get('items', [])]
        self.check('模糊命中测试部门', self.dept_name in names, str(names)[:180])

    def test_03_新建与唯一约束(self):
        self.API = 'POST /depts/add'
        r, did, name = new_dept(self.client, 'N')
        self.expect_code(r, 2000, '新建部门成功', name)
        self.check('返回新建部门编号', bool(did), str(r.payload)[:160])
        r2 = self.call('POST', '/depts/add', body={'name': name})
        self.expect_code(r2, 4009, '重名返回 4009（数据冲突）')
        r3 = self.call('POST', '/depts/add', body={'name': TAG + 'X' * 21})
        self.check('名称超长被拒绝', r3.status == 422 or r3.code in (4222, 4009),
                   'HTTP=%s code=%s' % (r3.status, r3.code))

    def test_04_详情与月份格式校验(self):
        self.API = 'GET /depts/{dept_id}'
        r = self.call('GET', '/depts/%s' % self.dept_id, query={'month': MONTH})
        self.expect_code(r, 2000, '部门详情成功')
        d = r.data
        self.check('详情含在职人数/当月薪资总额/异常人数', isinstance(d, dict)
                   and all(k in d for k in ('dept_id', 'dept_name', 'headcount', 'salary_total', 'anomaly_employees')),
                   str(d)[:200])
        self.check('在职人数计入归档前员工', isinstance(d, dict) and d.get('headcount', 0) >= 1, str(d)[:160])
        r2 = self.call('GET', '/depts/%s' % self.dept_id, query={'month': 'BAD'})
        self.expect_code(r2, 4222, '月份格式错误返回 4222')
        r3 = self.call('GET', '/depts/99999999')
        self.expect_code(r3, 4004, '不存在的部门返回 4004')

    def test_05_改名与归属校验(self):
        self.API = 'PUT /depts/put/{dept_id}'
        r = self.call('PUT', '/depts/put/%s' % self.dept_id, body={'name': self.dept_name + 'A'})
        self.expect_code(r, 2000, 'PUT 改名成功')
        e = self.call('GET', '/emps/%s' % self.emp_id)
        self.check('改名不影响成员归属（历史 id 不变）',
                   (e.data or {}).get('dept_id') == self.dept_id, str(e.data)[:160])
        r3 = self.call('PUT', '/depts/put/99999999', body={'name': TAG + 'Z'})
        self.expect_code(r3, 4004, '改名不存在的部门返回 4004')

    def test_06_删除校验与软约束(self):
        self.API = 'DELETE /depts/{dept_id}'
        r = self.call('DELETE', '/depts/%s' % self.dept_id)
        self.expect_code(r, 4009, '存在在职成员时拒绝删除（4009）')
        r2 = self.call('DELETE', '/depts/99999999')
        self.expect_code(r2, 4004, '不存在的部门返回 4004')
        r3 = self.call('DELETE', '/depts/%s' % self.free_dept_id)
        self.expect_code(r3, 2000, '无成员无引用的部门可删除')
        note('DELETE /depts/{dept_id}', '需求文档口径为 {"deleted":true}；项目统一响应包装为 code/message/data，功能一致')


if __name__ == '__main__':
    unittest.main()
