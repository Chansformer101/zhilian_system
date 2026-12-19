# -*- coding: utf-8 -*-
"""员工表 5 个接口的自动化测试（工号唯一 / 组合筛选 / 局部更新 / 软归档）。"""
import unittest

from base import ApiTestCase, new_dept, new_role, new_emp, note, TAG


class TestEmp(ApiTestCase):
    MODULE = '员工表'
    API = 'GET /emps/'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        c = cls.client
        _, cls.dept_id, _ = new_dept(c, 'D')
        _, cls.dept2_id, _ = new_dept(c, 'F')
        _, cls.role_id, _ = new_role(c, 'R')
        _, cls.role2_id, _ = new_role(c, 'S')
        _, cls.emp_id, cls.empno, cls.emp_name = new_emp(c, cls.dept_id, cls.role_id, 'E')
        _, cls.emp2_id, cls.empno2, _ = new_emp(c, cls.dept_id, cls.role_id, 'G')

    def test_01_列表与组合筛选分页(self):
        self.API = 'GET /emps/'
        r = self.call('GET', '/emps/', query={'page': 1, 'page_size': 20})
        self.expect_code(r, 2000, '员工列表 code=2000')
        d = r.data
        self.check('统一响应含 items/total/page/page_size', isinstance(d, dict)
                   and all(k in d for k in ('items', 'total', 'page', 'page_size')), str(d)[:180])
        self.check('默认只查在职（archived=false）', isinstance(d, dict)
                   and all(x.get('archived') is False for x in d['items']), 'items=%s' % len(d.get('items', [])))
        r2 = self.call('GET', '/emps/', query={'empno': self.empno})
        self.check('工号精确只命中本人', r2.code == 2000
                   and [x['empno'] for x in (r2.data or {}).get('items', [])] == [self.empno], str(r2.data)[:160])
        r3 = self.call('GET', '/emps/', query={'name': TAG})
        self.check('姓名模糊命中测试员工', r3.code == 2000
                   and len((r3.data or {}).get('items', [])) >= 2, str(r3.data)[:160])
        r4 = self.call('GET', '/emps/', query={'dept_id': self.dept_id})
        self.check('部门筛选命中', r4.code == 2000
                   and all(x['dept_id'] == self.dept_id for x in (r4.data or {}).get('items', [])), str(r4.data)[:160])
        r5 = self.call('GET', '/emps/', query={'page': 1, 'page_size': 200})
        self.check('page_size 越界(≤100)被拒绝', r5.status == 422 or r5.code == 4222, 'HTTP=%s' % r5.status)

    def test_02_建档与工号唯一与引用校验(self):
        self.API = 'POST /emps/'
        r, eid, empno, name = new_emp(self.client, self.dept_id, self.role_id, 'N')
        self.expect_code(r, 2000, '新建员工成功', name)
        self.check('返回新员工档案编号', bool(eid), str(r.payload)[:160])
        r2 = self.call('POST', '/emps/', body={'empno': empno, 'name': name,
                                               'dept_id': self.dept_id, 'role_id': self.role_id,
                                               'job': 'X', 'start_date': '2026-01-01',
                                               'end_date': '2099-12-31'})
        self.expect_code(r2, 4009, '工号重复返回 4009')
        note('POST /emps/', '部门/角色不存在返回 4222；引用校验由 emp_api._check_refs 调用 emp_dao.dept_exists / role_exists 完成')
        r3 = self.call('POST', '/emps/', body={'empno': 7000000 + 1234567, 'name': TAG + 'Bad',
                                               'dept_id': 99999999, 'role_id': self.role_id,
                                               'job': 'X', 'start_date': '2026-01-01',
                                               'end_date': '2099-12-31'})
        self.expect_code(r3, 4222, '部门不存在返回 4222')
        r4 = self.call('POST', '/emps/', body={'empno': 7000000 + 7654321, 'name': TAG + 'Bad2'})
        self.check('缺必填字段被拒绝', r4.status == 422 or r4.code == 4222, 'HTTP=%s' % r4.status)

    def test_03_详情(self):
        self.API = 'GET /emps/{emp_id}'
        r = self.call('GET', '/emps/%s' % self.emp_id)
        self.expect_code(r, 2000, '员工详情成功')
        d = r.data
        self.check('详情含档案基本字段', isinstance(d, dict)
                   and all(k in d for k in ('emp_id', 'empno', 'name', 'dept_id', 'role_id', 'job', 'archived')),
                   str(d)[:200])
        self.check('详情工号与建档一致', isinstance(d, dict) and d.get('empno') == self.empno, str(d)[:160])
        r2 = self.call('GET', '/emps/99999999')
        self.expect_code(r2, 4004, '不存在的员工返回 4004')
        note('GET /emps/{emp_id}', '需求文档要求详情附部门名/角色名/最近薪资月份；当前接口返回档案基本字段，附加信息未出现在响应中')

    def test_04_局部更新调岗与角色分配(self):
        self.API = 'PUT /emps/{emp_id}'
        note('PUT /emps/{emp_id}', '调岗拆新版本（身份与版本分离）：旧记录保留原 empno 并归档，新记录沿用同一 empno、end_date=2099-12-31；唯一性由 (empno, start_date) 保证')
        r = self.call('PUT', '/emps/%s' % self.emp2_id,
                      body={'dept_id': self.dept2_id, 'role_id': self.role2_id, 'job': '调岗后'})
        self.expect_code(r, 2000, '局部更新（调岗+角色分配+岗位）成功')
        d = r.data
        self.check('更新后部门/角色/岗位生效', isinstance(d, dict)
                   and d.get('dept_id') == self.dept2_id and d.get('role_id') == self.role2_id
                   and d.get('job') == '调岗后', str(d)[:200])
        # 方案四：版本分离行为——新版本沿用原工号、生成新 emp_id、开放-ended 结束日期
        self.check('新版本沿用原工号 empno 不变', isinstance(d, dict) and d.get('empno') == self.empno2,
                   'expect=%s got=%s' % (self.empno2, (d or {}).get('empno')))
        self.check('新版本生成独立 emp_id', isinstance(d, dict) and d.get('emp_id') != self.emp2_id,
                   'old_id=%s new_id=%s' % (self.emp2_id, (d or {}).get('emp_id')))
        self.check('新版本在职且 end_date=2099-12-31', isinstance(d, dict)
                   and d.get('archived') is False and d.get('end_date') == '2099-12-31',
                   str(d)[:200])
        # 旧版本归档后仍可按工号在「已归档」视图查到，工号保持一致、emp_id 为原编号
        rh = self.call('GET', '/emps/', query={'empno': self.empno2, 'archived': 'true'})
        items = (rh.data or {}).get('items', []) if isinstance(rh.data, dict) else []
        old = next((x for x in items if x.get('emp_id') == self.emp2_id), None)
        self.check('旧版本归档保留原 emp_id 与工号', rh.code == 2000 and old is not None
                   and old.get('empno') == self.empno2 and old.get('archived') is True,
                   str(items)[:200])
        r2 = self.call('PUT', '/emps/%s' % self.emp_id, body={'unknown': 1})
        self.expect_code(r2, 4222, '白名单外字段返回 4222')
        r3 = self.call('PUT', '/emps/%s' % self.emp_id, body={})
        self.expect_code(r3, 4222, '空请求体返回 4222')
        r4 = self.call('PUT', '/emps/%s' % self.emp_id, body={'dept_id': 99999999})
        self.expect_code(r4, 4222, '关联部门无效返回 4222')
        r5 = self.call('PUT', '/emps/99999999', body={'job': 'X'})
        self.expect_code(r5, 4004, '不存在的员工返回 4004')
        note('PUT /emps/{emp_id}', '需求文档用 PATCH 语义做局部更新；项目用 PUT + Body 字典实现，支持字段白名单校验')

    def test_05_归档软删除与幂等(self):
        self.API = 'DELETE /emps/{emp_id}'
        r = self.call('DELETE', '/emps/%s' % self.emp_id)
        self.expect_code(r, 2000, '归档成功')
        self.check('返回 {"archived":true,"id":...}', isinstance(r.data, dict)
                   and r.data.get('archived') is True and r.data.get('id') == self.emp_id, str(r.data)[:160])
        r2 = self.call('DELETE', '/emps/%s' % self.emp_id)
        self.expect_code(r2, 2000, '重复归档幂等仍返回 2000')
        r3 = self.call('GET', '/emps/', query={'empno': self.empno})
        self.check('归档后从默认在职列表移除', r3.code == 2000
                   and (r3.data or {}).get('total', 0) == 0, str(r3.data)[:160])
        r4 = self.call('GET', '/emps/', query={'empno': self.empno, 'archived': 'true'})
        self.check('按归档状态可找回', r4.code == 2000
                   and any(x['empno'] == self.empno for x in (r4.data or {}).get('items', [])), str(r4.data)[:160])
        r5 = self.call('DELETE', '/emps/99999999')
        self.expect_code(r5, 4004, '不存在的员工返回 4004')


if __name__ == '__main__':
    unittest.main()
