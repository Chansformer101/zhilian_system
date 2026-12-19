"""自然语言查询的请求体。"""

from pydantic import BaseModel, Field


class AiQueryReq(BaseModel):
    """用户提出的一个问题。"""

    question: str = Field(..., min_length=1, max_length=500, description="自然语言问题")
