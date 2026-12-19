"""构造发给大模型的提示词。表结构只含白名单表和非敏感字段。"""

from __future__ import annotations

import re
from pathlib import Path

from services.sql_guard import ALLOWED_TABLES, SENSITIVE_COLUMNS

_SQL_FILE = Path(__file__).resolve().parent.parent / "docs" / "zhilian_建表及数据.sql"

# 字段中文说明。只覆盖白名单列，工资相关列不在这里。
_COLUMN_NOTES: dict[tuple[str, str], str] = {
    ("dept", "dept_id"): "部门编号，主键",
    ("dept", "dept_name"): "部门名称，唯一",
    ("dept", "is_del"): "软删除，0 正常，1 已删除",
    ("role", "role_id"): "角色编号，主键",
    ("role", "role_name"): "角色名称",
    ("role", "is_del"): "软删除，0 正常，1 已删除",
    ("emp", "emp_id"): "员工记录主键。调岗会产生新记录",
    ("emp", "empno"): "工号。考勤表用这个字段关联，不是 emp_id",
    ("emp", "name"): "姓名",
    ("emp", "dept_id"): "当前部门，外键 dept.dept_id",
    ("emp", "role_id"): "当前角色，外键 role.role_id",
    ("emp", "archived"): "归档标记，0 在职，1 已归档",
    ("emp", "job"): "岗位",
    ("emp", "start_date"): "本版本起始日期",
    ("emp", "end_date"): "本版本结束日期，在职时为空",
    ("attendance", "attendance_id"): "考勤记录主键",
    ("attendance", "empno"): "工号，外键 emp.empno",
    ("attendance", "dept_id"): "部门快照，外键 dept.dept_id",
    ("attendance", "time"): "考勤日期，date 类型",
    ("attendance", "attendance_status"): "考勤状态：正常、迟到、缺勤、早退",
    ("attendance", "is_del"): "软删除，0 正常，1 已删除",
}

_FEW_SHOTS: tuple[tuple[str, str], ...] = (
    (
        "研发中心有多少名在职员工",
        "SELECT COUNT(*) AS headcount FROM emp AS e "
        "JOIN dept AS d ON e.dept_id = d.dept_id "
        "WHERE d.dept_name = '研发中心' AND e.archived = 0 AND d.is_del = 0 LIMIT 100",
    ),
    (
        "列出所有未删除的部门编号和名称",
        "SELECT dept_id, dept_name FROM dept WHERE is_del = 0 ORDER BY dept_id LIMIT 100",
    ),
    (
        "每个部门各有多少名在职员工",
        "SELECT d.dept_id, d.dept_name, COUNT(e.emp_id) AS headcount "
        "FROM dept AS d LEFT JOIN emp AS e ON e.dept_id = d.dept_id AND e.archived = 0 "
        "WHERE d.is_del = 0 GROUP BY d.dept_id, d.dept_name ORDER BY headcount DESC LIMIT 100",
    ),
    (
        "本月迟到次数最多的 5 个人",
        "SELECT e.empno, e.name, COUNT(*) AS late_count FROM attendance AS a "
        "JOIN emp AS e ON a.empno = e.empno AND e.archived = 0 "
        "WHERE a.is_del = 0 AND a.attendance_status = '迟到' "
        "AND a.time >= DATE_FORMAT(CURDATE(), '%Y-%m-01') "
        "AND a.time < DATE_ADD(DATE_FORMAT(CURDATE(), '%Y-%m-01'), INTERVAL 1 MONTH) "
        "GROUP BY e.empno, e.name ORDER BY late_count DESC LIMIT 5",
    ),
    (
        "岗位名称里包含工程师的在职员工",
        "SELECT empno, name, job, dept_id FROM emp "
        "WHERE archived = 0 AND job LIKE '%工程师%' ORDER BY empno LIMIT 100",
    ),
    (
        "每个角色有多少名在职员工",
        "SELECT r.role_id, r.role_name, COUNT(e.emp_id) AS headcount "
        "FROM role AS r LEFT JOIN emp AS e ON e.role_id = r.role_id AND e.archived = 0 "
        "WHERE r.is_del = 0 GROUP BY r.role_id, r.role_name LIMIT 100",
    ),
    (
        "今天考勤不是正常的员工",
        "SELECT e.empno, e.name, d.dept_name, a.attendance_status FROM attendance AS a "
        "JOIN emp AS e ON a.empno = e.empno AND e.archived = 0 "
        "JOIN dept AS d ON a.dept_id = d.dept_id "
        "WHERE a.is_del = 0 AND a.time = CURDATE() AND a.attendance_status <> '正常' LIMIT 100",
    ),
    (
        "最近 7 天的缺勤记录",
        "SELECT e.name, e.empno, a.time, a.attendance_status FROM attendance AS a "
        "JOIN emp AS e ON a.empno = e.empno AND e.archived = 0 "
        "WHERE a.is_del = 0 AND a.attendance_status = '缺勤' "
        "AND a.time >= DATE_SUB(CURDATE(), INTERVAL 7 DAY) ORDER BY a.time DESC LIMIT 100",
    ),
)


def schema_summary(sql_text: str | None = None) -> str:
    """从建表脚本抽出白名单表的字段、类型和关系。敏感列不会出现。"""
    source = sql_text if sql_text is not None else _read_sql_file()
    tables = _parse_tables(source)
    lines: list[str] = []
    for table in ("dept", "role", "emp", "attendance"):
        columns = tables.get(table, [])
        lines.append(f"表 {table}:")
        if not columns:
            lines.append("  （建表脚本中未找到该表）")
            continue
        for column in columns:
            note = _COLUMN_NOTES.get((table, column["name"]), "")
            suffix = f"，{note}" if note else ""
            lines.append(f"  - {column['name']} {column['type']}{suffix}")
        for relation in column_relations(columns):
            lines.append(f"  - 关系：{relation}")
    return "\n".join(lines)


def column_relations(columns: list[dict[str, str]]) -> list[str]:
    """把白名单表上的外键整理成一行说明。"""
    return [item["relation"] for item in columns if item.get("relation")]


def system_prompt(sql_text: str | None = None) -> str:
    """系统提示词：角色、规则、表结构摘要、少量示例。"""
    examples = "\n".join(
        f"问：{question}\n答：{sql}" for question, sql in _FEW_SHOTS
    )
    return (
        "你是 MySQL 专家，只为智联人事系统把问题转成一条查询。\n"
        "规则：\n"
        "1. 只输出一条 SELECT，可以带 WITH。不要解释，不要使用 markdown。\n"
        "2. 必须显式写出字段名，不要使用 SELECT *。COUNT(*) 可以。\n"
        "3. 只能使用下面给出的表和字段。不要编造表或字段。\n"
        "4. 不确定、或问题涉及工资、金额、证件、银行卡、密码时，只输出 CANNOT_ANSWER。\n"
        "5. 默认加上 LIMIT，且不要超过 100。\n"
        "6. 日期用 MySQL 函数，例如 CURDATE()、DATE_FORMAT()、DATE_SUB()。\n"
        "7. 在职员工是 emp.archived = 0。未删除记录是 is_del = 0。\n"
        "8. 考勤关联员工用 attendance.empno = emp.empno，不要用 emp_id。\n"
        "可用表结构：\n"
        f"{schema_summary(sql_text)}\n"
        "示例：\n"
        f"{examples}"
    )


def build_messages(question: str, errors: list[str] | None = None, sql_text: str | None = None) -> list[dict[str, str]]:
    """组装对话。失败重试时把校验原因附在用户消息里。"""
    user = question.strip()
    if errors:
        joined = "\n".join(f"- {item}" for item in errors if item)
        user = f"{user}\n上一次生成的 SQL 被拒绝，请按原因改正后只输出一条 SELECT：\n{joined}"
    return [
        {"role": "system", "content": system_prompt(sql_text)},
        {"role": "user", "content": user},
    ]


def summary_messages(question: str, columns: list[str], row_count: int, preview: list[dict]) -> list[dict[str, str]]:
    """请模型用一句话概括已经查出的结果。"""
    return [
        {
            "role": "system",
            "content": "你是人事助手。根据查询结果用一句中文概括，不要输出 SQL，不要编造未给出的数字。",
        },
        {
            "role": "user",
            "content": (
                f"问题：{question}\n列：{', '.join(columns)}\n行数：{row_count}\n"
                f"样例：{preview}"
            ),
        },
    ]


def _read_sql_file() -> str:
    return _SQL_FILE.read_text(encoding="utf-8")


def _parse_tables(sql_text: str) -> dict[str, list[dict[str, str]]]:
    tables: dict[str, list[dict[str, str]]] = {}
    pattern = re.compile(r"CREATE TABLE\s+`(?P<name>\w+)`\s*\((?P<body>.*?)\)\s*ENGINE=", re.S | re.I)
    for match in pattern.finditer(sql_text):
        name = match.group("name").lower()
        if name not in ALLOWED_TABLES:
            continue
        tables[name] = _parse_columns(match.group("body"))
    return tables


def _parse_columns(body: str) -> list[dict[str, str]]:
    columns: list[dict[str, str]] = []
    relations: list[str] = []
    for raw_line in body.splitlines():
        line = raw_line.strip().rstrip(",")
        if not line:
            continue
        fk = re.search(
            r"FOREIGN KEY\s+\(`(?P<col>\w+)`\)\s+REFERENCES\s+`(?P<table>\w+)`\s+\(`(?P<ref>\w+)`\)",
            line,
            re.I,
        )
        if fk:
            ref_table = fk.group("table").lower()
            if ref_table in ALLOWED_TABLES:
                relations.append(f"{fk.group('col')} -> {ref_table}.{fk.group('ref')}")
            continue
        col = re.match(r"`(?P<name>\w+)`\s+(?P<type>[a-zA-Z0-9()]+)", line)
        if not col:
            continue
        col_name = col.group("name").lower()
        if col_name in SENSITIVE_COLUMNS:
            continue
        columns.append({"name": col_name, "type": col.group("type").lower(), "relation": ""})
    if columns and relations:
        columns[-1]["relation"] = "；".join(relations)
    elif relations:
        columns.append({"name": "", "type": "", "relation": "；".join(relations)})
    return [item for item in columns if item["name"] or item["relation"]]
