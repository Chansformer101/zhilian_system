# 考勤表的请求体参数模型
from pydantic import BaseModel, Field
from datetime import date
from enum import Enum


class AttendanceStatus(str, Enum):
    NORMAL = "正常"
    LATE = "迟到"
    ABSENT = "缺勤"


class AttendanceReq(BaseModel):
    empno: int = Field(..., description='员工工号')
    dept_id: int = Field(..., description='部门id')
    time: date = Field(..., description='日期')
    attendance_status: AttendanceStatus = Field(..., description='考勤状态')
