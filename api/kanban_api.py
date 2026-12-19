'''
业务码说明：
2000（操作成功）：办妥了
4004（资源不存在）：你要找的东西没找到。
4009（数据冲突）：撞车了（比如用户名重复、重复录入）。
4222（参数校验失败）：你传的参数不合格（格式错、缺必填项）。
5000（服务异常）：后台代码崩了/服务器炸了。

看板接口：路径与月份格式配合 static/zhilian_hr_dashboard.html。
页面传入 YYYYMM（如 202612），返回中文字段，不使用 response_model 过滤。
'''
import re
from datetime import date

from fastapi import APIRouter, Depends, Query, HTTPException

from Dao import kanban_dao
from database import get_db
from tools.log import logger
from tools.validators import validate_month, _default_month

# 创建子路由
kanban_router = APIRouter()


# 人事概览
@kanban_router.get("/sel_kanban_overview")
async def get_kanban_overview(month: str = Query(None), db=Depends(get_db)):
    '''
    人事概览。
    返回在职人数、部门数、当月薪资总额与异常人数。
    :param month: 月份（YYYYMM），不传默认当月
    :param db: 数据库会话
    :return: 中文键指标字典
    '''
    month = month or _default_month()
    validate_month(month)
    logger.info("看板-人事概览：开始查询月份 %s", month)
    try:
        result = kanban_dao.sel_kanban_overview(int(month), db)
        logger.info("看板-人事概览：查询完成")
        return result
    except Exception:
        db.rollback()
        return {"code": 4222, "info": "月份格式错误"}


# 部门人数分布
@kanban_router.get("/sel_kanban_dept_headcount")
async def get_kanban_dept_headcount(month: str = Query(None), db=Depends(get_db)):
    '''
    部门人数分布。
    返回各部门在职人数，用于组织规模对比。
    :param month: 月份（YYYYMM），不传默认当月
    :param db: 数据库会话
    :return: 部门人数列表
    '''
    month = month or _default_month()
    validate_month(month)
    try:
        return kanban_dao.sel_kanban_dept_headcount(db)
    except Exception:
        db.rollback()
        return {"code": 4222, "info": "查询失败"}


# 部门人力成本对比
@kanban_router.get("/sel_kanban_dept_cost")
async def get_kanban_dept_cost(month: str = Query(None), db=Depends(get_db)):
    '''
    部门人力成本对比。
    返回各部门当月薪资合计、人均与人数。
    :param month: 月份（YYYYMM），不传默认当月
    :param db: 数据库会话
    :return: 部门成本列表
    '''
    month = month or _default_month()
    validate_month(month)
    logger.info("看板-部门成本：开始查询月份 %s", month)
    try:
        result = kanban_dao.sel_kanban_dept_cost(int(month), db)
        logger.info("看板-部门成本：查询完成")
        return result
    except Exception:
        db.rollback()
        return {"code": 4222, "info": "月份格式错误"}


# 考勤异常报表
@kanban_router.get("/sel_kanban_attendance_exception")
async def get_kanban_attendance_exception(dept_id: int = Query(...), month: str = Query(...), db=Depends(get_db)):
    '''
    考勤异常报表。
    按部门与月份返回异常记录数与去重异常人数。
    :param dept_id: 部门编号（必填）
    :param month: 月份（YYYYMM，必填）
    :param db: 数据库会话
    :return: 异常报表列表
    '''
    validate_month(month)
    logger.info("看板-考勤异常：开始查询部门 %s 月份 %s", dept_id, month)
    try:
        result = kanban_dao.sel_kanban_attendance_exception(dept_id, int(month), db)
        logger.info("看板-考勤异常：查询完成")
        return result
    except Exception:
        db.rollback()
        return {"code": 4222, "info": "缺少部门或月份、月份格式错误"}


# 考勤月度汇总
@kanban_router.get("/sel_kanban_attendance_monthly")
async def get_kanban_attendance_monthly(dept_id: int = Query(...), month: str = Query(...), db=Depends(get_db)):
    '''
    考勤月度汇总。
    返回各状态计数、异常记录数与异常率。
    :param dept_id: 部门编号（必填）
    :param month: 月份（YYYYMM，必填）
    :param db: 数据库会话
    :return: 月度汇总列表
    '''
    validate_month(month)
    try:
        return kanban_dao.sel_kanban_attendance_monthly(dept_id, int(month), db)
    except Exception:
        db.rollback()
        return {"code": 4222, "info": "参数缺失或非法"}
