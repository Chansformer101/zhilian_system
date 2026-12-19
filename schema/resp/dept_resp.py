# 部门表的响应体参数模型
from typing import List, Optional

from pydantic import BaseModel, Field


class DeptItem(BaseModel):
    """列表项：部门编号、名称与当前在职人数。"""

    dept_id: int = Field(description='部门编号')
    dept_name: str = Field(description='部门名称')
    headcount: int = Field(description='当前在职人数')


class DeptListData(BaseModel):
    items: List[DeptItem]
    total: int = Field(description='命中总数，用于前端分页')
    page: int
    page_size: int


class DeptDetail(BaseModel):
    """详情：在列表项基础上增加指定月份的薪资总额与考勤异常人数。"""

    dept_id: int
    dept_name: str
    headcount: int
    month: str = Field(description='统计月份 yyyy-MM')
    salary_total: int = Field(description='该部门当月薪资总额，单位：元')
    anomaly_employees: int = Field(description='该部门当月考勤异常人数（按员工去重）')


class DeptResp(BaseModel):
    """统一响应外壳：失败时 code 非 2000、msg 为原因、data 为 None。"""

    code: int = 2000
    msg: str = '操作成功'
    data: Optional[DeptDetail] = None
