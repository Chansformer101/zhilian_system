# 部门表的增删改查
from sqlalchemy import func
from sqlalchemy.orm import Session

from model.zhilian_model import Attendance, Dept, Emp, Salary
from tools.response import fail
from tools.validators import (ANOMALY_STATUS, current_month, is_month,
                              month_range, page_params)


def _headcount_map(db: Session, dept_ids=None) -> dict:
    """
    批量统计部门人数。
    一次查询返回「部门编号 -> 人数」映射，避免逐行查询。
    口径与后端既有逻辑一致：按 emp 档案统计（含归档前员工），只查 emp 表，
    不引入 dept 表过滤条件，避免生成 FROM emp, dept 的笛卡尔积把人数放大。
    :param db: 数据库会话
    :param dept_ids: 部门编号列表（可选，为空统计全部）
    :return: 部门编号到人数的字典
    :author: 徐瑞根
    """
    query = db.query(Emp.dept_id, func.count(Emp.emp_id))
    if dept_ids is not None:
        query = query.filter(Emp.dept_id.in_(dept_ids))
    return {dept_id: count for dept_id, count in query.group_by(Emp.dept_id).all()}


def sel_depts(dept: dict, db: Session) -> dict:
    """
    查询部门列表。
    按名称模糊筛选并分页，附带各部门在职人数。
    :param dept: 查询参数字典（name/page/page_size）
    :param db: 数据库会话
    :return: 含 items/total/page/page_size 的字典
    :author: 徐瑞根
    """
    page, size = page_params(dept)

    query = db.query(Dept).filter(Dept.is_del == False)
    name = (dept.get('name') or '').strip()
    if name:
        query = query.filter(Dept.dept_name.like(f'%{name}%'))

    total = query.count()
    rows = query.order_by(Dept.dept_id).offset((page - 1) * size).limit(size).all()

    headcount = _headcount_map(db, [row.dept_id for row in rows])
    items = [{'dept_id': row.dept_id, 'dept_name': row.dept_name, 'headcount': headcount.get(row.dept_id, 0)}
             for row in rows]
    return {'items': items, 'total': total, 'page': page, 'page_size': size}


def sel_dept(dept_id: int, dept: dict, db: Session) -> dict:
    """
    查询部门详情。
    附在职人数、当月薪资总额与考勤异常人数。
    :param dept_id: 部门编号
    :param dept: 查询参数字典（含 month）
    :param db: 数据库会话
    :return: 部门详情字典；不存在或月份非法返回失败码
    :author: 徐瑞根
    """
    row = db.get(Dept, dept_id)
    if not row:
        return fail(4004, f'部门不存在：{dept_id}')

    month = dept.get('month') or current_month()
    if not is_month(month):
        return fail(4222, '月份格式应为 yyyy-MM')

    headcount = (db.query(func.count(Emp.emp_id))
                 .filter(Emp.dept_id == dept_id).scalar() or 0)

    # 薪资按「记录所属部门」统计，因此调岗后历史月份结果不变。
    # salary_month 为 YYYYMM 整数，先把 yyyy-MM 入参转成同格式再比较。
    month_int = int(month.replace('-', ''))
    salary_total = (db.query(func.coalesce(func.sum(Salary.amount), 0))
                    .filter(Salary.dept_id == dept_id, Salary.salary_month == month_int,
                            Salary.is_del == False).scalar() or 0)

    start, end = month_range(month)
    anomaly = (db.query(func.count(func.distinct(Attendance.empno)))
               .filter(Attendance.dept_id == dept_id,
                       Attendance.time >= start, Attendance.time < end,
                       Attendance.attendance_status.in_(ANOMALY_STATUS),
                       Attendance.is_del == False).scalar() or 0)

    return {'dept_id': row.dept_id, 'dept_name': row.dept_name, 'headcount': int(headcount), 'month': month,
            'salary_total': int(salary_total), 'anomaly_employees': int(anomaly)}


def add_dept(dept: dict, db: Session) -> dict:
    """
    新建部门。
    名称唯一且不超过 20 字。
    :param dept: 部门参数字典（name）
    :param db: 数据库会话
    :return: 新部门字典；失败时返回对应业务码
    :author: 徐瑞根
    """
    name = (dept.get('name') or '').strip()
    if not name or len(name) > 20:
        return fail(4222, '部门名称不能为空且不超过 20 字')
    if db.query(Dept).filter(Dept.dept_name == name, Dept.is_del == False).first():
        return fail(4009, f'部门名称已存在：{name}')

    obj = Dept(dept_name=name)
    try:
        db.add(obj)
        db.commit()
        db.refresh(obj)
    except Exception:
        db.rollback()
        return fail(5000, '新增部门失败')
    return {'dept_id': obj.dept_id, 'dept_name': obj.dept_name}


def update_dept_by_id(dept_id: int, dept: dict, db: Session) -> dict:
    """
    修改部门名称。
    改名不影响成员归属与历史记录。
    :param dept_id: 部门编号
    :param dept: 部门参数字典（name）
    :param db: 数据库会话
    :return: 更新后的部门字典；失败时返回对应业务码
    :author: 徐瑞根
    """
    obj = db.get(Dept, dept_id)
    if not obj:
        return fail(4004, f'部门不存在：{dept_id}')

    name = (dept.get('name') or '').strip()
    if not name or len(name) > 20:
        return fail(4222, '部门名称不能为空且不超过 20 字')
    if db.query(Dept).filter(Dept.dept_name == name
            , Dept.dept_id != dept_id
            , Dept.is_del == False).first():
        return fail(4009, f'部门名称已存在：{name}')

    try:
        obj.dept_name = name
        db.commit()
    except Exception:
        db.rollback()
        return fail(5000, '修改部门失败')
    return {'dept_id': obj.dept_id, 'dept_name': obj.dept_name}


def remove_dept_by_id(dept_id: int, dept: dict, db: Session) -> dict:
    """
    删除部门。
    存在在职成员或历史薪资/考勤引用时拒绝删除。
    :param dept_id: 部门编号
    :param dept: 预留参数字典（当前未使用）
    :param db: 数据库会话
    :return: 删除结果字典；失败时返回对应业务码
    :author: 徐瑞根
    """
    obj = db.get(Dept, dept_id)
    if not obj:
        return fail(4004, f'部门不存在：{dept_id}')

    headcount = (db.query(func.count(Emp.emp_id))
                 .filter(Emp.dept_id == dept_id).scalar() or 0)
    if headcount:
        return fail(4009, f'该部门仍有 {headcount} 名在职成员，请先调岗后再删除')

    referenced = (db.query(Salary).filter(Salary.dept_id == dept_id).first()
                  or db.query(Attendance).filter(Attendance.dept_id == dept_id).first())
    if referenced:
        return fail(4009, '该部门仍被历史薪资或考勤记录引用，请先清理记录后再删除')

    try:
        db.query(Dept).filter(Dept.dept_id == dept_id, Dept.is_del == False).update({Dept.is_del: True})
        db.commit()
    except Exception:
        db.rollback()
        return fail(5000, '删除部门失败')
    return {'deleted': True}
