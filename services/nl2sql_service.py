"""自然语言查询的总流程：生成、校验、EXPLAIN、执行、脱敏。"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from database_ai import ai_session
from services.nl2sql_prompt import build_messages, summary_messages
from services.sql_guard import SENSITIVE_COLUMNS, GuardResult, validate_sql
from tools.log import logger
from tools.settings import settings

MAX_ATTEMPTS = 3  # 首次生成 + 最多 2 次重试
CELL_LIMIT = 200
PREVIEW_ROWS = 5

CompleteFn = Callable[[list[dict[str, str]]], str]


class CannotAnswer(Exception):
    """模型明确表示现有数据回答不了。"""


class QueryRejected(Exception):
    """重试后仍然无法得到可执行的安全 SQL。"""


class ReadonlyRunner:
    """在只读连接上先 EXPLAIN，再取回结果。"""

    def run(self, sql: str) -> tuple[list[str], list[dict[str, Any]]]:
        with ai_session() as db:
            return explain_and_fetch(db, sql)


def explain_and_fetch(db: Session, sql: str) -> tuple[list[str], list[dict[str, Any]]]:
    """先检查语法和对象是否存在，再执行 SELECT。"""
    db.execute(text("EXPLAIN " + sql))
    result = db.execute(text(sql))
    columns = [str(key) for key in result.keys()]
    rows = [dict(row) for row in result.mappings()]
    return columns, rows


def answer_question(
    question: str,
    complete: CompleteFn | None = None,
    runner: ReadonlyRunner | None = None,
) -> dict[str, Any]:
    """把自然语言变成查询结果。失败原因写入日志，不把内部细节返回给调用方。"""
    started = time.perf_counter()
    completer = complete or complete_chat
    executor = runner or ReadonlyRunner()
    errors: list[str] = []
    last_sql = ""
    for _attempt in range(MAX_ATTEMPTS):
        messages = build_messages(question, errors)
        raw = completer(messages)
        cleaned = strip_sql(raw)
        if _is_cannot_answer(cleaned):
            _log(question, cleaned, "CANNOT_ANSWER", 0, started)
            raise CannotAnswer()
        guard: GuardResult = validate_sql(cleaned)
        last_sql = guard.sql or cleaned
        if not guard.ok:
            errors.append(guard.reason)
            _log(question, last_sql, f"拒绝：{guard.reason}", 0, started)
            continue
        try:
            columns, rows = executor.run(guard.sql)
        except Exception as exc:
            reason = _db_reason(exc)
            errors.append(reason)
            _log(question, guard.sql, f"执行失败：{reason}", 0, started)
            continue
        safe_columns, safe_rows = desensitize(columns, rows)
        summary = _summarize(completer, question, safe_columns, safe_rows)
        _log(question, guard.sql, "通过", len(safe_rows), started)
        return {
            "sql": guard.sql,
            "columns": safe_columns,
            "rows": safe_rows,
            "row_count": len(safe_rows),
            "summary": summary,
        }
    _log(question, last_sql, "重试后仍失败", 0, started)
    raise QueryRejected()


def complete_chat(messages: list[dict[str, str]]) -> str:
    """调用 DeepSeek。密钥只从配置读取，不写入日志。"""
    api_key = settings.DEEPSEEK_API_KEY
    if not api_key:
        raise RuntimeError("未配置模型密钥")
    from openai import OpenAI

    client = OpenAI(api_key=api_key, base_url=settings.DEEPSEEK_BASE_URL)
    response = client.chat.completions.create(
        model=settings.DEEPSEEK_MODEL,
        temperature=0,
        messages=messages,
    )
    content = response.choices[0].message.content or ""
    return content


def strip_sql(text_value: str) -> str:
    """去掉模型偶尔包上的 markdown 代码块。"""
    cleaned = (text_value or "").strip()
    fence = re.match(r"^```[a-zA-Z]*\s*(.*?)\s*```$", cleaned, re.S)
    if fence:
        return fence.group(1).strip()
    return cleaned


def desensitize(columns: list[str], rows: list[dict[str, Any]]) -> tuple[list[str], list[dict[str, Any]]]:
    """再次按敏感字段丢掉列，并限制行数和单元格长度。"""
    kept = [column for column in columns if column.lower() not in SENSITIVE_COLUMNS]
    trimmed: list[dict[str, Any]] = []
    for row in rows[:100]:
        item: dict[str, Any] = {}
        for column in kept:
            item[column] = _cell(row.get(column))
        trimmed.append(item)
    return kept, trimmed


def _summarize(complete: CompleteFn, question: str, columns: list[str], rows: list[dict[str, Any]]) -> str | None:
    try:
        preview = rows[:PREVIEW_ROWS]
        text_value = strip_sql(complete(summary_messages(question, columns, len(rows), preview)))
    except Exception:
        logger.info("ai_query summary skipped")
        return None
    if not text_value or _is_cannot_answer(text_value):
        return None
    return text_value[:CELL_LIMIT]


def _is_cannot_answer(text_value: str) -> bool:
    token = text_value.strip().strip("`").strip().upper()
    return token == "CANNOT_ANSWER" or token.startswith("CANNOT_ANSWER\n") or token.startswith("CANNOT_ANSWER ")


def _cell(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    if isinstance(value, str) and len(value) > CELL_LIMIT:
        return value[:CELL_LIMIT]
    return value


def _db_reason(exc: Exception) -> str:
    """给模型的简短原因。去掉可能夹带的连接信息。"""
    message = str(exc).replace("\n", " ")
    message = re.sub(r"(password|pwd|api[_-]?key)\s*[:=]\s*\S+", r"\1=***", message, flags=re.I)
    return message[:180] or "数据库拒绝了这条查询"


def _log(question: str, sql: str, status: str, row_count: int, started: float) -> None:
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    logger.info(
        "ai_query question=%s sql=%s status=%s rows=%s elapsed_ms=%s",
        _one_line(question),
        _one_line(sql),
        _one_line(status),
        row_count,
        elapsed_ms,
    )


def _one_line(value: str) -> str:
    return (value or "").replace("\n", " ").strip()[:500]
