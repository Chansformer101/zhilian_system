"""
业务码说明：
2000（操作成功）：办妥了
4004（资源不存在）：你要找的东西没找到。
4009（数据冲突）：撞车了（比如用户名重复、重复录入）。
4222（参数校验失败）：你传的参数不合格（格式错、缺必填项）。
5000（服务异常）：后台代码崩了/服务器炸了。
"""
"""部门管理接口"""
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from Dao import dept_dao
from database import get_db
from schema.req.dept_req import DeptReq
from tools.response import fail, wrap

dept_router = APIRouter()


# 业务逻辑
@dept_router.get("/", summary='部门列表')
async def get_depts(dept: Annotated[DeptReq, Query()], db: Session = Depends(get_db)):
    """
    查询部门列表。
    按名称模糊筛选并分页，附带各部门在职人数。
    :param dept: 部门查询参数（DeptReq）
    :param db: 数据库会话
    :return: 统一响应字典
    :author: 徐瑞根
    """
    try:
        return wrap(dept_dao.sel_depts(dept.model_dump(exclude_unset=True), db))
    except Exception as e:
        db.rollback()
        return fail(5000, f'部门列表查询失败：{e}')


@dept_router.get("/{dept_id}", summary='部门详情')
async def get_dept(dept_id: int, dept: Annotated[DeptReq, Query()], db: Session = Depends(get_db)):
    """
    查询部门详情。
    附在职人数、当月薪资总额与考勤异常人数。
    :param dept_id: 部门编号
    :param dept: 部门查询参数（含统计月份）
    :param db: 数据库会话
    :return: 统一响应字典
    :author: 徐瑞根
    """
    try:
        return wrap(dept_dao.sel_dept(dept_id, dept.model_dump(exclude_unset=True), db))
    except Exception as e:
        db.rollback()
        return fail(5000, f'部门详情查询失败：{e}')


@dept_router.post("/add", summary='新建部门')
async def post_dept(dept: DeptReq, db: Session = Depends(get_db)):
    """
    新建部门。
    名称唯一且不超过 20 字。
    :param dept: 部门请求体（DeptReq）
    :param db: 数据库会话
    :return: 统一响应字典
    :author: 徐瑞根
    """
    try:
        return wrap(dept_dao.add_dept(dept.model_dump(exclude_unset=True), db))
    except Exception as e:
        db.rollback()
        return fail(5000, f'新建部门失败：{e}')


@dept_router.put("/put/{dept_id}", summary='修改部门名称')
async def put_dept_by_id(dept_id: int, dept: DeptReq, db: Session = Depends(get_db)):
    """
    修改部门名称。
    仅改名，不影响成员归属与历史记录。
    :param dept_id: 部门编号
    :param dept: 部门请求体（DeptReq）
    :param db: 数据库会话
    :return: 统一响应字典
    :author: 徐瑞根
    """
    try:
        return wrap(dept_dao.update_dept_by_id(dept_id, dept.model_dump(exclude_unset=True), db))
    except Exception as e:
        db.rollback()
        return fail(5000, f'修改部门失败：{e}')


@dept_router.delete("/{dept_id}", summary='删除部门')
async def del_dept_by_id(dept_id: int, db: Session = Depends(get_db)):
    """
    删除部门。
    存在在职成员或历史记录引用时拒绝删除。
    :param dept_id: 部门编号
    :param db: 数据库会话
    :return: 统一响应字典
    :author: 徐瑞根
    """
    try:
        return wrap(dept_dao.remove_dept_by_id(dept_id, {}, db))
    except Exception as e:
        db.rollback()
        return fail(5000, f'删除部门失败：{e}')
