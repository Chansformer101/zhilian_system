# 月薪表的请求体参数模型
from typing import Optional
from pydantic import BaseModel, Field


class SalaryReq(BaseModel):
    employee_id: Optional[int] = Field(default=None, description="员工ID")
    month: Optional[str] = Field(default=None, description="月份，格式 2026-01")
    amount: Optional[float] = Field(default=None, description="金额，单位元")
    department_id: Optional[int] = Field(default=None, description="部门ID（查询时比的是录入时的快照部门）")
    min_amount: Optional[float] = Field(default=None, description="金额下限（元，含这个数）")
    max_amount: Optional[float] = Field(default=None, description="金额上限（元，含这个数）")
    page: int = Field(default=1, ge=1, description="第几页，从 1 开始")
    page_size: int = Field(default=10, ge=1, le=100, description="每页几条")

class SalaryReq01(BaseModel):
    month: Optional[str] = Field(default=None, description="月份，格式 2026-01")
    department_id: Optional[int] = Field(default=None, description="部门ID（查询时比的是录入时的快照部门）")
