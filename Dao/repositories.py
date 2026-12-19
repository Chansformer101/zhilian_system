# -*- coding: utf-8 -*-
"""Dao 层接口类与实现类（本层自包含，不依赖其他抽象层）。

接口类（XxxDaoInterface）用 abc 声明每个 DAO 必须提供的全部方法；
实现类（SqlAlchemyXxxDao）完整实现对应接口，内部委托现有 xxx_dao 函数，
行为与原函数完全一致，仅把 Session 收归实例持有。
"""
from abc import ABC, abstractmethod

from sqlalchemy.orm import Session

from Dao import attendance_dao, dept_dao, emp_dao, kanban_dao, role_dao, salary_dao


class BaseDaoInterface(ABC):
    """所有 Dao 实现类的公共接口：持有会话与事务回滚能力。"""

    def __init__(self, db: Session):
        self.db = db

    @abstractmethod
    def rollback(self):
        """回滚当前会话事务。"""
        ...


class DeptDaoInterface(BaseDaoInterface):
    """
    部门数据访问对象（DAO）接口规范
    【架构设计】方碧波
    【具体实现】徐瑞根
    """

    @abstractmethod
    def sel_depts(self, dept):
        """
        查询部门列表。
        按名称模糊筛选并分页，附带各部门在职人数。
        """
        ...

    @abstractmethod
    def sel_dept(self, dept_id, dept):
        """
        查询部门详情。
        附在职人数、当月薪资总额与考勤异常人数。
        """
        ...

    @abstractmethod
    def add_dept(self, dept):
        """
        新建部门。
        名称唯一且不超过 20 字。
        """
        ...

    @abstractmethod
    def update_dept_by_id(self, dept_id, dept):
        """
        修改部门名称。
        改名不影响成员归属与历史记录。
        """
        ...

    @abstractmethod
    def remove_dept_by_id(self, dept_id):
        """
        删除部门。
        存在在职成员或历史薪资/考勤引用时拒绝删除。
        """
        ...


class RoleDaoInterface(BaseDaoInterface):
    """
    角色数据访问对象（DAO）接口规范
    【架构设计】方碧波
    【具体实现】赵一帆
    """

    @abstractmethod
    def sel_role(self, page, page_size):
        """
        分页查询角色列表。
        返回角色编号、名称与在职人数，仅统计未删除角色。
        """
        ...

    @abstractmethod
    def add_role(self, role):
        """
        新建角色。
        名称全局唯一且不超过 20 字。
        """
        ...

    @abstractmethod
    def update_role_by_id(self, role_id, role_name):
        """
        修改角色名称。
        改名不影响已绑定员工的关联关系。
        """
        ...

    @abstractmethod
    def del_role_by_id(self, role_id):
        """
        删除角色（软删除）。
        仍有在职员工绑定时拒绝删除。
        """
        ...


class EmpDaoInterface(BaseDaoInterface):
    """
    员工数据访问对象（DAO）接口规范
    【架构设计】方碧波
    【具体实现】陈家烽
    """

    @abstractmethod
    def list_employees(self, empno=None, name=None, dept_id=None, archived=False, page=1, page_size=20):
        """
        分页查询员工列表（API 层兼容命名）。
        直接转发到 sel_emp。
        """
        ...

    @abstractmethod
    def sel_by_empno(self, empno):
        """
        按工号查询员工。
        """
        ...

    @abstractmethod
    def sel_emp_by_id(self, emp_id):
        """
        按编号查询员工。
        """
        ...

    @abstractmethod
    def add_emp(self, emp_dic):
        """
        新建员工档案。
        """
        ...

    @abstractmethod
    def update_emp(self, emp, fields):
        """
        更新员工资料。
        局部更新姓名、岗位、部门（调岗）与角色（分配），只处理请求体中出现的字段；
        提交{'更新状态':True}即完成归档。
        """
        ...

    @abstractmethod
    def archive_emp(self, emp):
        """
        归档员工。
        将员工标记为已归档。
        """
        ...

    @abstractmethod
    def dept_exists(self, dept_id):
        """
        判断部门是否存在。
        """
        ...

    @abstractmethod
    def role_exists(self, role_id):
        """
        判断角色是否存在。
        """
        ...

    @abstractmethod
    def get_detail_extras(self, emp_id, dept_id, role_id):
        """
        查询员工详情附加信息。
        返回部门名、角色名与最近一次薪资月份。
        """
        ...


class SalaryDaoInterface(BaseDaoInterface):
    """
    薪资数据访问对象（DAO）接口规范
    【架构设计】方碧波
    【具体实现】董朝阳
    """

    @abstractmethod
    def sel_salary(self, employee_id, department_id, month, amount, min_amount, max_amount, page, page_size):
        """
        组合查询薪资记录。
        按非空条件筛选并分页，返回列表与金额合计。
        """
        ...

    @abstractmethod
    def add_salary(self, employee_id, month, amount):
        """
        录入月薪。
        校验必填、金额与员工，部门按员工当前部门快照写入。
        """
        ...

    @abstractmethod
    def update_salary_by_id(self, salary_id, amount, employee_id, month):
        """
        更正薪资金额。
        仅允许修改金额，员工与月份与库中不符时拒绝。
        """
        ...

    @abstractmethod
    def del_salary_by_id(self, salary_id):
        """
        删除薪资记录（物理删除）。
        """
        ...

    @abstractmethod
    def sum_salary_by_dept(self, month, department_id):
        """
        按部门汇总薪资。
        返回各部门人数与金额合计，不传月份统计当月。
        """
        ...


class AttendanceDaoInterface(BaseDaoInterface):
    """
    考勤数据访问对象（DAO）接口规范
    【架构设计】方碧波
    【具体实现】赖建宏
    """

    @abstractmethod
    def add_attendance(self, attendance):
        """
        录入考勤记录。
        同一员工同一日期已存在时拒绝，返回 False。
        """
        ...

    @abstractmethod
    def remove_attendance_by_id(self, attendance_id):
        """
        删除考勤记录（软删除）。
        """
        ...

    @abstractmethod
    def update_attendance_by_id(self, attendance_id, attendance):
        """
        更正考勤状态。
        """
        ...

    @abstractmethod
    def sel_attendance(self, empno, dept_id, status, start_date, end_date, page, page_size):
        """
        考勤明细查询。
        按非空条件叠加筛选，按日期倒序分页。
        """
        ...

    @abstractmethod
    def sel_attendance_by_id(self, attendance_id):
        """
        按编号查询考勤记录。
        """
        ...


class KanbanDaoInterface(BaseDaoInterface):
    """
    看板数据访问对象（DAO）接口规范
    【架构设计】方碧波
    【具体实现】李双
    """

    @abstractmethod
    def sel_kanban_overview(self, month):
        """
        人事概览。
        汇总在职人数、部门数、当月薪资总额与异常人数。
        """
        ...

    @abstractmethod
    def sel_kanban_dept_headcount(self):
        """
        部门人数分布。
        返回各部门在职人数，按人数倒序。
        """
        ...

    @abstractmethod
    def sel_kanban_dept_cost(self, month):
        """
        部门人力成本对比。
        返回各部门当月薪资合计、人均与人数。
        """
        ...

    @abstractmethod
    def sel_kanban_attendance_exception(self, dept_id, month):
        """
        考勤异常报表。
        按部门与月份返回异常记录数与去重异常人数。
        """
        ...

    @abstractmethod
    def sel_kanban_attendance_monthly(self, dept_id, month):
        """
        考勤月度汇总。
        返回各状态计数、异常记录数与异常率（含除零保护）。
        """
        ...


class SqlAlchemyBaseDao(BaseDaoInterface):
    """
    公共实现：仅提供事务回滚。
    【负责人】方碧波
    """

    def rollback(self):
        self.db.rollback()


class SqlAlchemyDeptDao(SqlAlchemyBaseDao, DeptDaoInterface):

    def sel_depts(self, dept):
        return dept_dao.sel_depts(dept, self.db)

    def sel_dept(self, dept_id, dept):
        return dept_dao.sel_dept(dept_id, dept, self.db)

    def add_dept(self, dept):
        return dept_dao.add_dept(dept, self.db)

    def update_dept_by_id(self, dept_id, dept):
        return dept_dao.update_dept_by_id(dept_id, dept, self.db)

    def remove_dept_by_id(self, dept_id):
        return dept_dao.remove_dept_by_id(dept_id, {}, self.db)


class SqlAlchemyRoleDao(SqlAlchemyBaseDao, RoleDaoInterface):

    def sel_role(self, page, page_size):
        return role_dao.sel_role(page, page_size, self.db)

    def add_role(self, role):
        return role_dao.add_role(role, self.db)

    def update_role_by_id(self, role_id, role_name):
        return role_dao.update_role_by_id(role_id, role_name, self.db)

    def del_role_by_id(self, role_id):
        return role_dao.del_role_by_id(role_id, self.db)


class SqlAlchemyEmpDao(SqlAlchemyBaseDao, EmpDaoInterface):

    def list_employees(self, empno=None, name=None, dept_id=None, archived=False, page=1, page_size=20):
        return emp_dao.list_employees(self.db, empno=empno, name=name, dept_id=dept_id,
                                      archived=archived, page=page, page_size=page_size)

    def sel_by_empno(self, empno):
        return emp_dao.sel_by_empno(self.db, empno)

    def sel_emp_by_id(self, emp_id):
        return emp_dao.sel_emp_by_id(emp_id, self.db)

    def add_emp(self, emp_dic):
        return emp_dao.add_emp(self.db, emp_dic)

    def update_emp(self, emp, fields):
        return emp_dao.update_emp(self.db, emp, fields)

    def archive_emp(self, emp):
        return emp_dao.archive_emp(self.db, emp)

    def dept_exists(self, dept_id):
        return emp_dao.dept_exists(self.db, dept_id)

    def role_exists(self, role_id):
        return emp_dao.role_exists(self.db, role_id)

    def get_detail_extras(self, emp_id, dept_id, role_id):
        return emp_dao.get_detail_extras(self.db, emp_id, dept_id, role_id)


class SqlAlchemySalaryDao(SqlAlchemyBaseDao, SalaryDaoInterface):

    def sel_salary(self, employee_id, department_id, month, amount, min_amount, max_amount, page, page_size):
        return salary_dao.sel_salary(employee_id, department_id, month, amount, min_amount,
                                     max_amount, page, page_size, self.db)

    def add_salary(self, employee_id, month, amount):
        return salary_dao.add_salary(employee_id, month, amount, self.db)

    def update_salary_by_id(self, salary_id, amount, employee_id, month):
        return salary_dao.update_salary_by_id(salary_id, amount, employee_id, month, self.db)

    def del_salary_by_id(self, salary_id):
        return salary_dao.del_salary_by_id(salary_id, self.db)

    def sum_salary_by_dept(self, month, department_id):
        return salary_dao.sum_salary_by_dept(month, department_id,
                                             self.db)


class SqlAlchemyAttendanceDao(SqlAlchemyBaseDao, AttendanceDaoInterface):

    def add_attendance(self, attendance):
        return attendance_dao.add_attendance(attendance, self.db)

    def remove_attendance_by_id(self, attendance_id):
        return attendance_dao.remove_attendance_by_id(attendance_id,
                                                      self.db)

    def update_attendance_by_id(self, attendance_id, attendance):
        return attendance_dao.update_attendance_by_id(attendance_id, attendance, self.db)

    def sel_attendance(self, empno, dept_id, status, start_date, end_date, page, page_size):
        return attendance_dao.sel_attendance(empno, dept_id, status, start_date, end_date, page, page_size, self.db)

    def sel_attendance_by_id(self, attendance_id):
        return attendance_dao.sel_attendance_by_id(attendance_id, self.db)


class SqlAlchemyKanbanDao(SqlAlchemyBaseDao, KanbanDaoInterface):

    def sel_kanban_overview(self, month):
        return kanban_dao.sel_kanban_overview(month, self.db)

    def sel_kanban_dept_headcount(self):
        return kanban_dao.sel_kanban_dept_headcount(self.db)

    def sel_kanban_dept_cost(self, month):
        return kanban_dao.sel_kanban_dept_cost(month, self.db)

    def sel_kanban_attendance_exception(self, dept_id, month):
        return kanban_dao.sel_kanban_attendance_exception(dept_id, month, self.db)

    def sel_kanban_attendance_monthly(self, dept_id, month):
        return kanban_dao.sel_kanban_attendance_monthly(dept_id, month, self.db)
