"""自然语言查询的响应体。"""

from typing import Any, Optional

from pydantic import BaseModel, Field


class AiQueryData(BaseModel):
    """一次只读查询的结果。"""

    sql: str = ""
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0
    summary: Optional[str] = None


class AiQueryResp(BaseModel):
    """与 tools.response 相同的 code / message / data 外壳。"""

    code: int = 2000
    message: str = "操作成功"
    data: Optional[AiQueryData] = None
