# 考勤表的业务逻辑
from sqlalchemy import or_, and_
from model.zhilian_model import Attendance, Emp
from sqlalchemy.orm import Session


# 录入考勤信息
def add_attendance(attendance: dict, db: Session):
    """
    录入考勤记录。
    同一员工同一日期已存在时拒绝，返回 False。
    :param attendance: 考勤字段字典
    :param db: 数据库会话
    :return: 录入成功返回 True，重复返回 False
    :author: 赖建宏
    """
    all_attendance = db.query(Attendance).filter(Attendance.empno == attendance['empno'],
                                                 Attendance.time == attendance['time'],
                                                 Attendance.is_del == False).first()
    new_attendance = Attendance(empno=attendance['empno'],
                                dept_id=attendance['dept_id'],
                                time=attendance['time'],
                                attendance_status=getattr(attendance['attendance_status'], 'value',
                                                          attendance['attendance_status']))
    if all_attendance:
        return False
    else:
        db.add(new_attendance)
        db.commit()
        db.refresh(new_attendance)
        return True


# 删除考勤信息
def remove_attendance_by_id(attendance_id: int, db: Session):
    """
    删除考勤记录（软删除）。
    :param attendance_id: 考勤记录编号
    :param db: 数据库会话
    :return: 删除成功返回 True，未找到返回 False
    :author: 赖建宏
    """
    attendance_to_del = db.query(Attendance).filter(Attendance.attendance_id == attendance_id,
                                                    Attendance.is_del == False).first()
    if attendance_to_del:
        attendance_to_del.is_del = True
        db.commit()
        db.refresh(attendance_to_del)
        return True
    else:
        return False


# 修改考勤信息
def update_attendance_by_id(attendance_id: int, attendance, db: Session, ):
    """
    更正考勤状态。
    :param attendance_id: 考勤记录编号
    :param attendance: 新的考勤状态
    :param db: 数据库会话
    :return: 修改成功返回 True，未找到返回 False
    :author: 赖建宏
    """
    attendance_to_update = db.query(Attendance).filter(Attendance.attendance_id == attendance_id,
                                                       Attendance.is_del == False).first()
    if attendance_to_update:
        attendance_to_update.attendance_status = attendance
        db.commit()
        db.refresh(attendance_to_update)
        return True

    else:
        return False


# 考勤明细查询
def sel_attendance(
        empno: int,
        dept_id: int,
        attendance_status: str,
        start_date: str,
        end_date: str,
        page: int,
        page_size: int,
        db: Session
):
    # 只查未删除的
    """
    考勤明细查询。
    按非空条件叠加筛选，按日期倒序分页。
    :param empno: 员工工号
    :param dept_id: 部门编号
    :param attendance_status: 考勤状态
    :param start_date: 起始日期
    :param end_date: 结束日期
    :param page: 页码
    :param page_size: 每页条数
    :param db: 数据库会话
    :return: 含 total/page/page_size/items 的字典
    :author: 赖建宏
    """
    query = db.query(Attendance).filter(Attendance.is_del == False)
    # 动态叠加筛选条件
    if empno:
        query = query.filter(Attendance.empno == empno)
    if dept_id:
        query = query.filter(Attendance.dept_id == dept_id)
    if attendance_status:
        query = query.filter(Attendance.attendance_status == attendance_status)
    if start_date and end_date:
        query = query.filter(Attendance.time.between(start_date, end_date))
    if start_date:
        query = query.filter(Attendance.time >= start_date)
    if end_date:
        query = query.filter(Attendance.time <= end_date)
    total = query.count()  # 分页前，先算出数据库里符合条件的一共多少条
    # 排序与分页
    info = query.order_by(Attendance.time.desc(), Attendance.attendance_id.desc()).offset((page - 1) * page_size).limit(
        page_size).all()
    return {
        'total': total,
        'page': page,
        'page_size': page_size,
        'items': info
    }


# 考勤详细记录(根据id)
def sel_attendance_by_id(attendance_id: int, db: Session):
    """
    按编号查询考勤记录。
    :param attendance_id: 考勤记录编号
    :param db: 数据库会话
    :return: 考勤对象；不存在返回 None
    :author: 赖建宏
    """
    attendance_to_sel_by_id = db.query(Attendance).filter(Attendance.attendance_id == attendance_id,
                                                          Attendance.is_del == False).first()
    return attendance_to_sel_by_id
