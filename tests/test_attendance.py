# -*- coding: utf-8 -*-
"""考勤表 5 个接口的自动化测试（工号为准 / 一人一天一条 / 更正口径 / 异常双口径）。"""
import unittest

from base import (ApiTestCase, new_dept, new_role, new_emp, new_attendance, note, TAG)
from config import DATE_A, DATE_B, DATE_C, MONTH_KANBAN


class TestAttendance(ApiTestCase):
    MODULE = '考勤表'
    API = 'GET /attendances/'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        c = cls.client
        _, cls.dept_id, _ = new_dept(c, 'D')
        _, cls.role_id, _ = new_role(c, 'R')
        _, cls.emp1, cls.empno1, _ = new_emp(c, cls.dept_id, cls.role_id, 'E')
        _, cls.emp2, cls.empno2, _ = new_emp(c, cls.dept_id, cls.role_id, 'G')
        # 验收样本口径：员工A 04-02迟到、04-03缺勤；员工B 04-02正常
        new_attendance(c, cls.empno1, cls.dept_id, DATE_A, '迟到')
        new_attendance(c, cls.empno1, cls.dept_id, DATE_B, '缺勤')
        new_attendance(c, cls.empno2, cls.dept_id, DATE_A, '正常')
        r = cls.client.call('GET', '/attendances/', query={'empno': cls.empno1, 'page': 1, 'page_size': 20})
        cls.aid = None
        for x in (r.data or {}).get('items', []):
            if str(x.get('time', '')).startswith(DATE_A) and x.get('empno') == cls.empno1:
                cls.aid = x.get('attendance_id')
                break

    def test_01_录入与一人一天一条(self):
        self.API = 'POST /attendances/add'
        r = new_attendance(self.client, self.empno2, self.dept_id, DATE_C, '正常')
        self.expect_code(r, 2000, '用工号录入考勤成功')
        r2 = new_attendance(self.client, self.empno2, self.dept_id, DATE_C, '迟到')
        self.expect_code(r2, 4009, '同一员工同一天重复录入返回 4009')
        r3 = self.call('POST', '/attendances/add',
                       body={'empno': self.empno2, 'dept_id': self.dept_id,
                             'time': '2026-04-06', 'attendance_status': '早退'})
        self.check('非法状态枚举被拒绝', r3.status == 422 or r3.code == 4222,
                   'HTTP=%s code=%s' % (r3.status, r3.code))
        r4 = self.call('POST', '/attendances/add',
                       body={'emp_id': self.emp1, 'dept_id': self.dept_id,
                             'time': '2026-04-06', 'attendance_status': '正常'})
        self.check('旧字段 emp_id 被拒绝（须用 empno）', r4.status == 422 or r4.code == 4222,
                   'HTTP=%s' % r4.status)
        note('POST /attendances/add', '考勤表员工标识已由 emp_id 改为 empno（工号），查询与录入均以工号为准')

    def test_02_明细查询与组合筛选(self):
        self.API = 'GET /attendances/'
        r = self.call('GET', '/attendances/', query={'empno': self.empno1, 'page': 1, 'page_size': 20})
        self.expect_code(r, 2000, '按工号查询考勤成功')
        d = r.data
        self.check('列表数据位于 message 且含 total/page/page_size/items', isinstance(d, dict)
                   and all(k in d for k in ('items', 'total', 'page', 'page_size')), str(d)[:200])
        self.check('用工号能查到该员工的考勤', isinstance(d, dict)
                   and all(x.get('empno') == self.empno1 for x in d['items']), str(d)[:200])
        self.check('列表项字段为 empno 而非 emp_id', isinstance(d, dict)
                   and all('empno' in x and 'emp_id' not in x for x in d['items']), str(d.get('items', [])[:1]))
        r2 = self.call('GET', '/attendances/', query={'dept_id': self.dept_id})
        self.check('部门筛选命中测试部门记录', r2.code == 2000
                   and all(x['dept_id'] == self.dept_id for x in (r2.data or {}).get('items', [])), str(r2.data)[:160])
        r3 = self.call('GET', '/attendances/', query={'attendance_status': '迟到'})
        self.check('状态筛选命中', r3.code == 2000
                   and all(x['attendance_status'] == '迟到' for x in (r3.data or {}).get('items', [])), str(r3.data)[:160])
        r4 = self.call('GET', '/attendances/', query={'start_date': '2026-04-01', 'end_date': '2026-04-30'})
        self.check('日期区间筛选生效', r4.code == 2000
                   and (r4.data or {}).get('total', 0) >= 3, str(r4.data)[:160])
        r5 = self.call('GET', '/attendances/', query={'attendance_status': '早退'})
        self.check('状态枚举错误被拒绝', r5.status == 422 or r5.code == 4222, 'HTTP=%s' % r5.status)
        r6 = self.call('GET', '/attendances/', query={'page': 1, 'page_size': 1})
        self.check('分页生效', r6.code == 2000 and len((r6.data or {}).get('items', [])) <= 1, str(r6.data)[:160])

    def test_03_单条详情回查(self):
        self.API = 'GET /attendances/{attendance_id}'
        r = self.call('GET', '/attendances/%s' % self.aid)
        self.expect_code(r, 2000, '考勤详情成功')
        d = r.data
        self.check('详情含工号/部门/日期/状态', isinstance(d, dict)
                   and all(k in d for k in ('empno', 'dept_id', 'time', 'attendance_status', 'attendance_id')),
                   str(d)[:200])
        self.check('详情回查工号正确', isinstance(d, dict) and d.get('empno') == self.empno1, str(d)[:160])
        r2 = self.call('GET', '/attendances/99999999')
        self.expect_code(r2, 4004, '不存在的记录返回 4004')

    def test_04_更正状态与仅状态可变(self):
        self.API = 'PUT /attendances/put/{attendance_id}'
        r = self.call('PUT', '/attendances/put/%s' % self.aid, query={'attendance': '正常'})
        self.expect_code(r, 2000, '更正考勤状态成功')
        d = (self.call('GET', '/attendances/%s' % self.aid).data or {})
        self.check('更正后状态生效', d.get('attendance_status') == '正常', str(d)[:160])
        r2 = self.call('PUT', '/attendances/put/99999999', query={'attendance': '迟到'})
        self.expect_code(r2, 4004, '不存在的记录返回 4004')
        r3 = self.call('PUT', '/attendances/put/%s' % self.aid, query={'attendance': '早退'})
        self.check('非法状态被拒绝', r3.status == 422 or r3.code == 4222, 'HTTP=%s' % r3.status)
        # 恢复样本口径，供双口径统计使用
        self.call('PUT', '/attendances/put/%s' % self.aid, query={'attendance': '迟到'})
        note('PUT /attendances/put/{attendance_id}', '更正口径：仅允许改状态，员工/日期/部门一经写入不可修改')

    def test_05_删除误录与异常双口径(self):
        self.API = 'DELETE /attendances/del/{attendance_id}'
        # 双口径：同一员工当月迟到1条+缺勤1条 = 异常2条、去重1人（需求文档 09/11）
        r = self.call('GET', '/kanbans/sel_kanban_attendance_exception',
                      query={'dept_id': self.dept_id, 'month': MONTH_KANBAN})
        rows = r.data if isinstance(r.data, list) else []
        row = rows[0] if rows else {}
        self.check('异常报表返回中文键双口径', isinstance(row, dict)
                   and '异常记录数' in row and '异常人数' in row, str(row)[:200])
        self.check('异常记录数=2（记录数口径）', row.get('异常记录数') == 2, str(row)[:200])
        self.check('异常人数=1（按工号去重口径）', row.get('异常人数') == 1, str(row)[:200])
        # 删除后报表随之更新
        r2 = self.call('DELETE', '/attendances/del/%s' % self.aid)
        self.expect_code(r2, 2000, '删除误录成功')
        r3 = self.call('GET', '/kanbans/sel_kanban_attendance_exception',
                       query={'dept_id': self.dept_id, 'month': MONTH_KANBAN})
        rows3 = r3.data if isinstance(r3.data, list) else []
        cnt = rows3[0].get('异常记录数', 0) if rows3 else 0
        self.check('删除后异常记录数随之更新', cnt == 1, str(rows3)[:200])
        r4 = self.call('DELETE', '/attendances/del/%s' % self.aid)
        self.expect_code(r4, 4004, '重复删除返回 4004')
        note('DELETE /attendances/del/{attendance_id}', '软删除（is_del=true）；需求文档要求删除后报表随之更新，已验证')


if __name__ == '__main__':
    unittest.main()
