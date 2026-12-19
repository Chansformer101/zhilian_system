"""
业务码说明：
2000（操作成功）：办妥了
4004（资源不存在）：你要找的东西没找到。
4009（数据冲突）：撞车了（比如用户名重复、重复录入）。
4222（参数校验失败）：你传的参数不合格（格式错、缺必填项）。
5000（服务异常）：后台代码崩了/服务器炸了。
"""
# 角色表接口层
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from Dao import role_dao
from database import get_db
from schema.req.role_req import RoleReq
from schema.resp.role_resp import RoleList, RoleResp

role_router = APIRouter()


@role_router.get("/", response_model=RoleList, summary="角色列表")
def get_roles(page: int = Query(..., ge=1, le=5), page_size: int = Query(..., ge=1, le=5),
              db: Session = Depends(get_db)):
    """
    分页查询角色列表。
    返回角色编号、名称与在职人数，仅含未删除角色。
    :param page: 页码（1~5）
    :param page_size: 每页条数（1~5）
    :param db: 数据库会话
    :return: 角色列表响应（RoleList）
    :author: 赵一帆
    """
    return role_dao.sel_role(page, page_size, db)


@role_router.post("/add", response_model=RoleResp, summary="新建角色")
def post_role(role: RoleReq, db: Session = Depends(get_db)):
    """
    新建角色。
    名称全局唯一且不超过 20 字。
    :param role: 角色请求体（RoleReq）
    :param db: 数据库会话
    :return: 新建结果（RoleResp）
    :author: 赵一帆
    """
    return role_dao.add_role(role, db)


@role_router.put("/put/{role_id}", response_model=RoleResp, summary="修改角色名称")
def put_role_by_id(role_id: int, role: RoleReq, db: Session = Depends(get_db)):
    """
    修改角色名称。
    改名不影响已绑定员工的关联关系。
    :param role_id: 角色编号
    :param role: 角色请求体（RoleReq）
    :param db: 数据库会话
    :return: 修改结果（RoleResp）
    :author: 赵一帆
    """
    return role_dao.update_role_by_id(role_id, role.role_name, db)


@role_router.delete("/del/{role_id}", response_model=RoleResp, summary="删除角色")
def del_role_by_id(role_id: int, db: Session = Depends(get_db)):
    """
    删除角色（软删除）。
    仍有在职员工绑定时拒绝删除。
    :param role_id: 角色编号
    :param db: 数据库会话
    :return: 删除结果（RoleResp）
    :author: 赵一帆
    """
    return role_dao.del_role_by_id(role_id, db)
