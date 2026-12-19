# 月薪表的响应体参数模型
from typing import Any, Optional
from pydantic import BaseModel, Field


class SalaryApiResp(BaseModel):
    code: int = Field()
    message: str = Field()
    data: Optional[Any] = Field()
