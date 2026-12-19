# 看板的查询语句
from sqlalchemy import func, distinct, and_, desc, case
from sqlalchemy.orm import Session

from model.zhilian_model import Dept, Salary, Attendance, Emp


# 人事概览。汇总在职人数、部门数、当月薪资总额与异常人数，供首页看板展示。
def sel_kanban_overview(month: int, db: Session):
    '''
    人事概览。
    汇总在职人数、部门数、当月薪资总额与异常人数。
    :param month: 月份（YYYYMM 整数）
    :param db: 数据库会话
    :return: 中文键指标字典
    '''
    # 概览与部门维度报表统一以「启用部门」为口径：挂在已删除或不存在部门上的
    # 历史薪资/考勤记录不计入概览，避免 KPI 与部门报表对不上。
    active_depts = db.query(Dept.dept_id).filter(Dept.is_del == 0)
    emp_count = db.query(func.count(distinct(Emp.emp_id))).filter(
        Emp.archived == False, Emp.dept_id.in_(active_depts)).scalar()
    dept_count = db.query(func.count(Dept.dept_id)).filter(Dept.is_del == 0).scalar()
    sum_sal = db.query(func.sum(Salary.amount)).filter(
        Salary.salary_month == month,
        Salary.is_del == 0,
        Salary.dept_id.in_(active_depts)).scalar()
    except_count = db.query(func.count(distinct(Attendance.empno))).filter(
        Attendance.attendance_status != '正常',
        Attendance.is_del == 0,
        func.date_format(Attendance.time, "%Y%m") == str(month),
        Attendance.dept_id.in_(active_depts)
    ).scalar()
    return {
        "在职人数": emp_count,
        "部门数": dept_count,
        "当月薪资总额": sum_sal,
        "异常人数": except_count
    }


# 部门人数分布。返回各部门在职人数，用于组织规模对比。
def sel_kanban_dept_headcount(db: Session):
    '''
    部门人数分布。
    返回各部门在职人数，按人数倒序。
    :param db: 数据库会话
    :return: 部门人数列表（中文键）
    '''
    dept_cntp = db.query(
        Dept.dept_id, Dept.dept_name, func.count(distinct(Emp.emp_id)).label('dept_cnt')
    ).outerjoin(Emp, and_(
        Emp.dept_id == Dept.dept_id,
        Emp.archived == False,
    )).filter(Dept.is_del == 0).group_by(Dept.dept_id, Dept.dept_name).order_by(
        desc(func.count(distinct(Emp.emp_id)))
    ).all()
    return [{
        "部门编号": row.dept_id,
        "部门名称": row.dept_name,
        "部门人数": row.dept_cnt
    } for row in dept_cntp]


# 部门人力成本对比。返回各部门当月薪资合计、人均与人数。
def sel_kanban_dept_cost(month: int, db: Session):
    '''
    部门人力成本对比。
    返回各部门当月薪资合计、人均与人数。
    :param month: 月份（YYYYMM 整数）
    :param db: 数据库会话
    :return: 部门成本列表（中文键）
    '''
    cost_info = db.query(
        Dept.dept_id, Dept.dept_name,
        func.sum(Salary.amount).label("sum_sal"),
        func.avg(Salary.amount).label("avg_sal"),
        func.count(Salary.emp_id).label("cnt_emp")
    ).outerjoin(Salary, and_(
        Dept.dept_id == Salary.dept_id,
        Salary.salary_month == month,
        Salary.is_del == 0
    )).filter(Dept.is_del == 0).group_by(Dept.dept_id, Dept.dept_name).order_by(
        func.count(Salary.emp_id).desc()
    ).all()
    return [{
        "部门编号": row.dept_id,
        "部门名称": row.dept_name,
        "当月薪资合计": row.sum_sal,
        "当月薪资人均": row.avg_sal,
        "当月薪资人数": row.cnt_emp
    } for row in cost_info]


# 考勤异常报表。按部门与月份返回异常记录数与去重异常人数。
def sel_kanban_attendance_exception(dept_id: int, month: int, db: Session):
    '''
    考勤异常报表。
    按部门与月份返回异常记录数与去重异常人数。
    :param dept_id: 部门编号
    :param month: 月份（YYYYMM 整数）
    :param db: 数据库会话
    :return: 异常报表列表（中文键）
    '''
    kqyc_info = db.query(
        Dept.dept_id,
        Dept.dept_name,
        func.count(Attendance.attendance_id).label("cnt_attendance_id"),
        func.count(distinct(Attendance.empno)).label("cnt_emp")
    ).join(Attendance, and_(
        Dept.dept_id == Attendance.dept_id,
        Attendance.attendance_status != "正常",
        Attendance.is_del == 0,
        Dept.dept_id == dept_id,
        func.date_format(Attendance.time, "%Y%m") == str(month)
    )).filter(Dept.is_del == 0).group_by(Dept.dept_id, Dept.dept_name).all()
    return [{
        "部门编号": row.dept_id,
        "部门名称": row.dept_name,
        "异常记录数": row.cnt_attendance_id,
        "异常人数": row.cnt_emp
    } for row in kqyc_info]


# 考勤月度汇总。返回各状态计数、异常记录数与异常率，用于部门月度汇报。
def sel_kanban_attendance_monthly(dept_id: int, month: int, db: Session):
    '''
    考勤月度汇总。
    返回各状态计数、异常记录数与异常率（含除零保护）。
    :param dept_id: 部门编号
    :param month: 月份（YYYYMM 整数）
    :param db: 数据库会话
    :return: 月度汇总列表（中文键）
    '''
    hz_info = db.query(
        Dept.dept_id,
        Dept.dept_name,
        func.sum(case((Attendance.attendance_status == "迟到", 1), else_=0)).label('sum_cd'),  # 迟到记录数
        func.sum(case((Attendance.attendance_status == "早退", 1), else_=0)).label('sum_zt'),  # 早退记录数
        func.sum(case((Attendance.attendance_status == "缺勤", 1), else_=0)).label('sum_qq'),  # 缺勤记录数
        func.sum(case((Attendance.attendance_status == "正常", 1), else_=0)).label('sum_zc'),  # 正常记录数
        func.sum(case((Attendance.attendance_status != "正常", 1), else_=0)).label('sum_fzc'),  # 异常记录数
        (func.sum(case((Attendance.attendance_status != "正常", 1), else_=0)) / func.nullif(
            func.count(Attendance.attendance_id), 0)).label('ycl')  # 异常率
    ).join(Attendance, and_(
        Dept.dept_id == Attendance.dept_id,
        Dept.dept_id == dept_id,
        Attendance.is_del == 0,
        func.date_format(Attendance.time, "%Y%m") == str(month)
    )).filter(Dept.is_del == 0).group_by(Dept.dept_id, Dept.dept_name).all()

    return [{
        "部门编号": row.dept_id,
        "部门名称": row.dept_name,
        "迟到记录数": row.sum_cd,
        "早退记录数": row.sum_zt,
        "缺勤记录数": row.sum_qq,
        "正常记录数": row.sum_zc,
        "异常记录数": row.sum_fzc,
        "异常率": row.ycl
    } for row in hz_info]
