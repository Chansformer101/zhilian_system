"""用语法树校验只读 SQL。安全规则以这里的代码为准，不依赖提示词。"""

from __future__ import annotations

from dataclasses import dataclass

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

# 允许查询的表。salary 整表不在其中。
ALLOWED_TABLES: frozenset[str] = frozenset({"dept", "role", "emp", "attendance"})

# 敏感列。库中目前只有 salary.amount；其余名字用于拦住以后新增的同类字段。
SENSITIVE_COLUMNS: frozenset[str] = frozenset({
    "salary",
    "amount",
    "base_salary",
    "bonus",
    "password",
    "id_card",
    "bank_card",
    "salary_id",
    "salary_month",
})

BLOCKED_SCHEMAS: frozenset[str] = frozenset({
    "information_schema",
    "mysql",
    "performance_schema",
    "sys",
})

BLOCKED_FUNCTIONS: frozenset[str] = frozenset({
    "sleep",
    "benchmark",
    "load_file",
    "get_lock",
    "release_lock",
    "is_free_lock",
    "is_used_lock",
    "uuid",
    "uuid_short",
})

MAX_LIMIT = 100

_BLOCKED_STMT_TYPES: tuple[type, ...] = tuple(
    cls
    for name in (
        "Insert",
        "Update",
        "Delete",
        "Drop",
        "Alter",
        "TruncateTable",
        "Create",
        "Grant",
        "Command",
        "Set",
        "LoadData",
        "Replace",
        "Merge",
        "Copy",
        "Describe",
        "Show",
        "Use",
        "Kill",
    )
    if (cls := getattr(exp, name, None)) is not None
)


@dataclass
class GuardResult:
    """校验结果。reason 只给模型和日志，不直接返回给前端。"""

    ok: bool
    sql: str
    reason: str


def validate_sql(sql: str) -> GuardResult:
    """解析并校验一条 MySQL SELECT。通过时返回改写过 LIMIT 的 SQL。"""
    text = (sql or "").strip()
    if not text:
        return GuardResult(False, "", "SQL 为空")
    if _has_stacked_statement(text):
        return GuardResult(False, "", "只允许一条 SELECT 语句")
    if _has_executable_comment(text):
        return GuardResult(False, "", "不允许 MySQL 可执行注释或优化器提示")
    try:
        statements = sqlglot.parse(text, dialect="mysql")
    except SqlglotError as exc:
        return GuardResult(False, "", f"SQL 无法解析：{exc}")
    statements = [item for item in statements if item is not None]
    if len(statements) != 1:
        return GuardResult(False, "", "只允许一条 SELECT 语句")
    statement = statements[0]
    try:
        _reject_blocked_nodes(statement)
        _reject_locks_and_outfile(statement)
        _reject_functions(statement)
        _reject_star_projection(statement)
        _reject_tables_and_columns(statement)
        _force_limit(statement)
    except ValueError as exc:
        return GuardResult(False, "", str(exc))
    rewritten = statement.sql(dialect="mysql")
    return GuardResult(True, rewritten, "通过")


def _has_executable_comment(text: str) -> bool:
    """检测 MySQL 可执行注释 /*!...*/ 与优化器提示 /*+...*/。

    这两类注释 MySQL 会当作可执行内容或提示处理，可能绕过 AST 校验，
    因此在这里显式拒绝，而不是依赖提示词。
    """
    in_single = False
    in_double = False
    in_line_comment = False
    in_block_comment = False
    length = len(text)
    index = 0
    while index < length:
        char = text[index]
        nxt = text[index + 1] if index + 1 < length else ""
        if in_line_comment:
            if char == "\n":
                in_line_comment = False
            index += 1
            continue
        if in_block_comment:
            if char == "*" and nxt == "/":
                in_block_comment = False
                index += 2
                continue
            index += 1
            continue
        if not in_single and not in_double and char == "-" and nxt == "-":
            in_line_comment = True
            index += 2
            continue
        if not in_single and not in_double and char == "#":
            in_line_comment = True
            index += 1
            continue
        if not in_single and not in_double and char == "/" and nxt == "*":
            after = text[index + 2] if index + 2 < length else ""
            if after in ("!", "+"):
                return True
            in_block_comment = True
            index += 2
            continue
        if char == "'" and not in_double:
            in_single = not in_single
        elif char == '"' and not in_single:
            in_double = not in_double
        index += 1
    return False


def _has_stacked_statement(text: str) -> bool:
    """分号后如果还有非注释内容，视为多语句。字符串里的分号不算。"""
    in_single = False
    in_double = False
    in_line_comment = False
    in_block_comment = False
    length = len(text)
    index = 0
    while index < length:
        char = text[index]
        nxt = text[index + 1] if index + 1 < length else ""
        if in_line_comment:
            if char == "\n":
                in_line_comment = False
            index += 1
            continue
        if in_block_comment:
            if char == "*" and nxt == "/":
                in_block_comment = False
                index += 2
                continue
            index += 1
            continue
        if not in_single and not in_double and char == "-" and nxt == "-":
            in_line_comment = True
            index += 2
            continue
        if not in_single and not in_double and char == "#":
            in_line_comment = True
            index += 1
            continue
        if not in_single and not in_double and char == "/" and nxt == "*":
            in_block_comment = True
            index += 2
            continue
        if char == "'" and not in_double:
            in_single = not in_single
        elif char == '"' and not in_single:
            in_double = not in_double
        elif char == ";" and not in_single and not in_double:
            rest = text[index + 1:].strip()
            if rest and not rest.startswith("--") and not rest.startswith("#"):
                return True
        index += 1
    return False


def _reject_blocked_nodes(statement: exp.Expression) -> None:
    if not isinstance(statement, (exp.Select, exp.Union)):
        raise ValueError("语句类型必须是 SELECT")
    for node in statement.walk():
        if isinstance(node, _BLOCKED_STMT_TYPES):
            raise ValueError(f"不允许的语句：{type(node).__name__}")


def _reject_locks_and_outfile(statement: exp.Expression) -> None:
    if statement.find(exp.Lock) is not None or statement.args.get("locks"):
        raise ValueError("不允许 FOR UPDATE 或 LOCK IN SHARE MODE")
    into = statement.args.get("into")
    if into is not None or statement.find(exp.Into) is not None:
        raise ValueError("不允许 SELECT INTO OUTFILE 或 DUMPFILE")


def _function_name(node: exp.Expression) -> str:
    if isinstance(node, exp.Anonymous):
        return str(node.this).lower() if not isinstance(node.this, exp.Expression) else node.name.lower()
    if isinstance(node, exp.Func):
        return type(node).__name__.lower()
    return ""


def _reject_functions(statement: exp.Expression) -> None:
    for node in statement.walk():
        if isinstance(node, (exp.Anonymous, exp.Func)):
            name = _function_name(node)
            if name in BLOCKED_FUNCTIONS:
                raise ValueError(f"不允许使用函数 {name}")


def _reject_star_projection(statement: exp.Expression) -> None:
    """拒绝 SELECT * 和 t.*。聚合函数里的 COUNT(*) 保留。"""
    for select in statement.find_all(exp.Select):
        for projection in select.expressions:
            if _projection_is_star(projection):
                raise ValueError("不允许 SELECT *，必须显式列出字段")


def _projection_is_star(projection: exp.Expression) -> bool:
    if isinstance(projection, exp.Star):
        return True
    if isinstance(projection, exp.Column) and isinstance(projection.this, exp.Star):
        return True
    if isinstance(projection, exp.Alias):
        return _projection_is_star(projection.this)
    return False


def _cte_names(statement: exp.Expression) -> set[str]:
    names: set[str] = set()
    for cte in statement.find_all(exp.CTE):
        alias = cte.alias
        if alias:
            names.add(alias.lower())
    return names


def _reject_tables_and_columns(statement: exp.Expression) -> None:
    cte_names = _cte_names(statement)
    for table in statement.find_all(exp.Table):
        name = (table.name or "").lower()
        if not name or name in cte_names:
            continue
        db_name = (table.db or "").lower()
        catalog = (table.catalog or "").lower()
        if db_name or catalog:
            if db_name in BLOCKED_SCHEMAS or catalog in BLOCKED_SCHEMAS:
                raise ValueError("不允许访问系统库")
            raise ValueError("不允许跨库引用")
        if name in BLOCKED_SCHEMAS:
            raise ValueError("不允许访问系统库")
        if name not in ALLOWED_TABLES:
            raise ValueError(f"表不在白名单内：{name}")
    for column in statement.find_all(exp.Column):
        if isinstance(column.this, exp.Star):
            continue
        col_name = (column.name or "").lower()
        if col_name in SENSITIVE_COLUMNS:
            raise ValueError(f"不允许查询敏感字段：{col_name}")


def _force_limit(statement: exp.Expression) -> None:
    limit = statement.args.get("limit")
    if limit is None:
        statement.set("limit", exp.Limit(expression=exp.Literal.number(MAX_LIMIT)))
        return
    literal = limit.expression if isinstance(limit, exp.Limit) else None
    if not isinstance(literal, exp.Literal) or not literal.is_int:
        raise ValueError("LIMIT 必须是整数常量")
    value = int(literal.this)
    if value < 1 or value > MAX_LIMIT:
        literal.set("this", str(MAX_LIMIT))
