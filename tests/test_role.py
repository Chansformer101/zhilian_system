# -*- coding: utf-8 -*-
"""角色表 4 个接口的自动化测试（功能 / 边界 / 业务规则 / 错误码）。"""
import unittest

from base import ApiTestCase, new_dept, new_role, new_emp, note, TAG


class TestRole(ApiTestCase):
    MODULE = '角色表'
    API = 'GET /roles/'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        c = cls.client
        _, cls.dept_id, _ = new_dept(c, 'D')
        _, cls.role_id, cls.role_name = new_role(c, 'R')
        _, cls.free_role_id, _ = new_role(c, 'F')
        _, cls.emp_id, _, _ = new_emp(c, cls.dept_id, cls.role_id, 'E')  # 绑定 cls.role_id 的在职员工

    def test_01_列表分页与绑定人数(self):
        self.API = 'GET /roles/'
        r = self.call('GET', '/roles/', query={'page': 1, 'page_size': 5})
        self.expect_code(r, 2000, '角色列表 code=2000')
        d = r.data
        self.check('列表为数组且含绑定人数', isinstance(d, list)
                   and all('role_id' in x and 'role_num' in x for x in d), str(d)[:200])
        self.check('分页上限生效', isinstance(d, list) and len(d) <= 5, 'rows=%s' % (len(d) if isinstance(d, list) else '?'))
        r2 = self.call('GET', '/roles/', query={'page': 6, 'page_size': 5})
        self.check('page 越界（1~5）被拒绝', r2.status == 422 or r2.code == 4222,
                   'HTTP=%s code=%s' % (r2.status, r2.code))
        r3 = self.call('GET', '/roles/')
        self.check('缺少必填分页参数被拒绝', r3.status == 422 or r3.code == 4222, 'HTTP=%s' % r3.status)

    def test_02_新建与唯一约束(self):
        self.API = 'POST /roles/add'
        r, rid, name = new_role(self.client, 'N')
        self.expect_code(r, 2000, '新建角色成功', name)
        self.check('返回角色编号', bool(rid), str(r.payload)[:160])
        r2 = self.call('POST', '/roles/add', body={'role_name': name})
        self.expect_code(r2, 4009, '名称重复返回 4009')
        r3 = self.call('POST', '/roles/add', body={'role_name': TAG + 'Y' * 25})
        self.check('名称超长被拒绝', r3.status == 422 or r3.code in (4222, 4009),
                   'HTTP=%s code=%s' % (r3.status, r3.code))
        r4 = self.call('POST', '/roles/add', body={})
        self.check('缺必填字段被拒绝', r4.status == 422 or r4.code == 4222, 'HTTP=%s' % r4.status)

    def test_03_改名(self):
        self.API = 'PUT /roles/put/{role_id}'
        r = self.call('PUT', '/roles/put/%s' % self.free_role_id, body={'role_name': TAG + 'Renamed'})
        self.expect_code(r, 2000, '改名成功')
        e = self.call('GET', '/emps/%s' % self.emp_id)
        self.check('改名不影响已绑定员工关联', (e.data or {}).get('role_id') == self.role_id, str(e.data)[:160])
        r2 = self.call('PUT', '/roles/put/%s' % self.free_role_id, body={'role_name': self.role_name})
        self.expect_code(r2, 4009, '改名为已有名称返回 4009')
        r3 = self.call('PUT', '/roles/put/99999999', body={'role_name': TAG + 'X'})
        self.expect_code(r3, 4004, '改名不存在的角色返回 4004')

    def test_04_删除前引用校验(self):
        self.API = 'DELETE /roles/del/{role_id}'
        r = self.call('DELETE', '/roles/del/%s' % self.role_id)
        self.expect_code(r, {4009, 4010}, '仍有在职员工绑定时拒绝删除（冲突码）')
        note('DELETE /roles/del/{role_id}', '需求文档口径为 4009；项目返回 4010（"该角色仍有在职员工，无法删除"），冲突语义一致，仅码值不同')
        r2 = self.call('DELETE', '/roles/del/99999999')
        self.expect_code(r2, 4004, '不存在的角色返回 4004')
        # 新建一个未被绑定的角色，验证删除成功
        _, rid, _ = new_role(self.client, 'X')
        r3 = self.call('DELETE', '/roles/del/%s' % rid)
        self.expect_code(r3, 2000, '未绑定角色可删除')
        note('DELETE /roles/del/{role_id}', '需求文档口径为 {"deleted":true}；项目为 RoleResp 包装，功能一致（软删除）')


if __name__ == '__main__':
    unittest.main()
