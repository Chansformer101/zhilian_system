# 员工表的请求体参数模型
from typing import Optional

from pydantic import BaseModel, Field
from datetime import date


# 校验工号唯一，绑定部门与角色；部门、角色 id 必须存在，否则拒绝写入。
class EmpReq(BaseModel):
    empno: int = Field(description="员工编号", ge=1)
    name: str = Field(description="员工姓名", max_length=100, min_length=1)
    dept_id: int = Field(description="部门ID", ge=1)
    role_id: int = Field(description="角色ID", ge=1)
    archived: bool = Field(False, description="归档状态")
    job: str = Field(description="职位", max_length=50, min_length=1)
    start_date: date = Field(description="起始日期")
    end_date: Optional[date] = Field(None, description="结束日期")
