# 角色表的响应体参数模型
from pydantic import BaseModel


class RoleOut(BaseModel):
    role_id: int
    role_name: str
    role_num: int = 0


class RoleList(BaseModel):
    code: int = 2000
    message: str = "查询成功"
    data: list[RoleOut] = []


class RoleResp(BaseModel):
    code: int
    message: str
    role_id: int | None = None
    role_name: str | None = None
