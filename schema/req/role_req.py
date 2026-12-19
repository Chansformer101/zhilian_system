# 角色表的请求体参数模型
from pydantic import BaseModel, Field

MAX_ROLE_NAME = 20


class RoleReq(BaseModel):
    role_name: str = Field(..., min_length=1, max_length=MAX_ROLE_NAME)
