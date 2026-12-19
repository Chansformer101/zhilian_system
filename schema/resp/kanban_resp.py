from pydantic import BaseModel
from typing import List, Optional


# 0. 统一响应外壳（所有接口最外层都包这层）
class KanbanBaseResp(BaseModel):
    code: int = 2000  # 业务码：默认 2000 成功
    msg: str = "操作成功"  # 提示语
    data: Optional[dict] = None  # 后面的子类会重写这个data，Optional是相当于Union[dict, None]


# 1. 人事概览 (Overview)
class OverviewData(BaseModel):
    month: str  # 月份 YYYY-MM
    headcount: int  # 在职人数
    department_count: int  # 部门数
    salary_total: float  # 当月薪资总额
    anomaly_employees: int  # 异常人数（去重）


class OverviewResp(KanbanBaseResp):
    # 重写 data 字段，让它指向具体的模型
    data: OverviewData  # 创建OverviewData类的对象，并重写父类的data


# 2. 部门人数分布 (Dept Headcount)


class DeptHeadcountItem(BaseModel):
    department_id: int
    name: str
    headcount: int


class DeptHeadcountResp(KanbanBaseResp):
    data: List[DeptHeadcountItem]


# 3. 部门人力成本 (Dept Cost)
class DeptCostItem(BaseModel):
    department_id: int
    name: str
    total_amount: float  # 薪资合计
    avg_amount: float  # 人均薪资
    headcount: int  # 人数


class DeptCostResp(KanbanBaseResp):
    data: List[DeptCostItem]


# 4. 考勤异常报表 (Attendance Exception)
class ExceptionItem(BaseModel):
    emp_name: str  # 员工姓名
    date: str  # 日期
    status: str  # 异常状态


class AttendanceExceptionData(BaseModel):
    department_id: int
    month: str
    items: List[ExceptionItem]  # 异常明细
    record_count: int  # 异常记录数
    employee_count: int  # 去重后的异常人数
    total: int  # 用于前端分页的总条数


class AttendanceExceptionResp(KanbanBaseResp):
    data: AttendanceExceptionData


# 5. 考勤月度汇总 (Attendance Monthly)
class AttendanceMonthlyData(BaseModel):
    department_id: int
    month: str
    total_records: int  # 考勤总记录数
    normal: int  # 正常数
    late: int  # 迟到数
    absent: int  # 旷工数
    anomaly_count: int  # 异常记录数
    anomaly_rate: float  # 异常率（百分比，如 12.5 代表 12.5%）


class AttendanceMonthlyResp(KanbanBaseResp):
    data: AttendanceMonthlyData
