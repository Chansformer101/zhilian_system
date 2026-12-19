"""自然语言只读查询接口。"""

from fastapi import APIRouter

from schema.req.ai_query_req import AiQueryReq
from schema.resp.ai_query_resp import AiQueryResp
from services.nl2sql_service import CannotAnswer, QueryRejected, answer_question
from tools.log import logger
from tools.response import fail, wrap

ai_router = APIRouter()


@ai_router.post("/query", response_model=AiQueryResp, summary="自然语言只读查询")
def post_ai_query(body: AiQueryReq) -> dict:
    """
    把自然语言转成一条 SELECT 并在只读账号下执行。
    不执行任何写操作。失败时不返回堆栈、SQL 报错细节或密钥。
    :param body: 包含 question 的请求体
    :return: 统一响应字典
    """
    try:
        data = answer_question(body.question)
    except CannotAnswer:
        return fail(4222, "无法根据现有数据回答该问题")
    except QueryRejected:
        return fail(4222, "无法生成安全的查询，请换一种问法")
    except Exception as exc:
        logger.error("ai_query unexpected failure type=%s", type(exc).__name__)
        return fail(5000, "查询失败，请稍后重试")
    return wrap(data)
