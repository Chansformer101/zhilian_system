# 员工表的响应体参数模型
from typing import Generic, Optional, TypeVar
from pydantic import BaseModel, ConfigDict
from datetime import date

T = TypeVar("T")  # 作用:类型占位符, 用于实现**输入什么类型, 输出就是什么类型**


# Generic[T] 类型占位符的泛类

class EmpResp(BaseModel, Generic[T]):  # 声明Resp是**带类型占位符T的类**, 且是BaseModel的子类, 类型可以不先确定
    code: int = 2000
    message: str = "操作成功"
    data: Optional[T] = None  # 校验 data的类型是T, 或者是None


def ok(data=None) -> dict:
    return {"code": 2000, "message": "操作成功", "data": data}


def fail(code: int, message: str) -> dict:
    return {"code": code, "message": message, "data": None}


class EmpReqOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    emp_id: int
    empno: int
    name: str
    dept_id: Optional[int] = None
    role_id: Optional[int] = None
    archived: bool
    job: str
    start_date: date
    end_date: Optional[date] = None
