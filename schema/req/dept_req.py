# 部门表的请求体参数模型
from typing import Optional

from pydantic import BaseModel, Field


class DeptReq(BaseModel):
    """部门模块的入参：列表用 name 模糊匹配，新增/改名用 name 必填。"""

    name: Optional[str] = Field(None, max_length=20, description='部门名称；列表时模糊匹配，新增/改名时必填，最长 20 字')
    month: Optional[str] = Field(None, description='详情统计月份，格式 yyyy-MM，不传默认当月')
    page: int = Field(1, ge=1, description='页码，从 1 开始')
    page_size: int = Field(20, ge=1, le=100, description='每页条数，最大 100')
