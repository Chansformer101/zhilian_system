"""
业务码说明：
2000（操作成功）：办妥了
4004（资源不存在）：你要找的东西没找到。
4009（数据冲突）：撞车了（比如用户名重复、重复录入）。
4222（参数校验失败）：你传的参数不合格（格式错、缺必填项）。
5000（服务异常）：后台代码崩了/服务器炸了。
"""
from datetime import date
from fastapi import APIRouter, Depends

from Dao import attendance_dao
from database import get_db
from schema.req.attendance_req import AttendanceReq, AttendanceStatus

# 创建子路由
attendance_router = APIRouter()


# 添加考勤记录
@attendance_router.post("/add")
def post_attendance(attendance: AttendanceReq, db=Depends(get_db)):
    """
    录入考勤记录。
    同一员工同一日期重复录入时返回冲突。
    :param attendance: 考勤请求体（AttendanceReq）
    :param db: 数据库会话
    :return: 录入结果字典（code/message）
    :author: 赖建宏
    """
    if attendance_dao.add_attendance(attendance.model_dump(), db):

        return {'code': 2000,
                'message': '添加成功'
                }

    else:
        db.rollback()
        return {'code': 4009,
                'message': '添加失败'
                }


# 删除考勤记录
@attendance_router.delete("/del/{attendance_id}")
def del_attendance_by_id(attendance_id: int, db=Depends(get_db)):
    """
    删除考勤记录（软删除）。
    :param attendance_id: 考勤记录编号
    :param db: 数据库会话
    :return: 删除结果字典（code/message）
    :author: 赖建宏
    """
    if attendance_dao.remove_attendance_by_id(attendance_id, db):
        return {'code': 2000,
                'message': '删除成功'
                }
    else:
        db.rollback()
        return {'code': 4004,
                'message': '删除失败'
                }


# 修改考勤记录
@attendance_router.put("/put/{attendance_id}")
def put_attendance_by_id(attendance_id: int, attendance: AttendanceStatus, db=Depends(get_db)):
    """
    更正考勤状态。
    :param attendance_id: 考勤记录编号
    :param attendance: 新的考勤状态（AttendanceStatus）
    :param db: 数据库会话
    :return: 修改结果字典（code/message）
    :author: 赖建宏
    """
    if attendance_dao.update_attendance_by_id(attendance_id, attendance, db):
        return {'code': 2000,
                'message': '修改成功'
                }
    else:
        db.rollback()
        return {'code': 4004,
                'message': '未找到修改数据'
                }


# 考勤明细查询
@attendance_router.get("/")
def get_attendance(empno: int = None,
                   dept_id: int = None,
                   attendance_status: AttendanceStatus = None,
                   start_date: date = None,
                   end_date: date = None,
                   page: int = 1,
                   page_size: int = 20, db=Depends(get_db)):
    """
    考勤明细查询。
    按员工、部门、状态与日期区间组合筛选并分页。
    :param empno: 员工工号
    :param dept_id: 部门编号
    :param attendance_status: 考勤状态
    :param start_date: 起始日期
    :param end_date: 结束日期
    :param page: 页码
    :param page_size: 每页条数
    :param db: 数据库会话
    :return: 考勤列表字典（code/message）
    :author: 赖建宏
    """
    try:
        sel_result = attendance_dao.sel_attendance(empno, dept_id, attendance_status, start_date, end_date, page,
                                                   page_size, db)
        return {'code': 2000,
                'message': sel_result
                }
    except:
        db.rollback()
        return {'code': 4004,
                'message': '未查询到数据'
                }


# 查询考勤记录
@attendance_router.get("/{attendance_id}")
def get_attendance_by_id(attendance_id: int, db=Depends(get_db)):
    """
    查询单条考勤记录详情。
    :param attendance_id: 考勤记录编号
    :param db: 数据库会话
    :return: 考勤记录字典（code/message/data）
    :author: 赖建宏
    """
    sel_by_id_result = attendance_dao.sel_attendance_by_id(attendance_id, db)
    if not sel_by_id_result:
        return {'code': 4004, 'message': '未查询到数据'}
    return {'code': 2000, 'message': sel_by_id_result, 'data': sel_by_id_result}
