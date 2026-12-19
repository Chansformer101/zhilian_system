"""公共校验工具（dept 模块依赖）。"""
import re
from datetime import datetime, timedelta, date

from fastapi import HTTPException
from sqlalchemy.orm import Session

from Dao import emp_dao
from schema.resp.emp_resp import EmpReqOut, fail

ANOMALY_STATUS = ('迟到', '缺勤', '早退')


# 部门校验
def current_month() -> str:
    """当前月份，格式 yyyy-MM。"""
    return datetime.now().strftime('%Y-%m')


def is_month(month: str) -> bool:
    """校验月份格式 yyyy-MM 且月份在 1~12。"""
    if not month:
        return False
    try:
        d = datetime.strptime(month, '%Y-%m')
        return 1 <= d.month <= 12
    except (ValueError, TypeError):
        return False


def month_range(month: str):
    """返回 [start, end)，供按月份过滤 datetime 字段。"""
    start = datetime.strptime(month, '%Y-%m')
    end = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
    return start, end


def page_params(params: dict):
    """从字典取 page/page_size，缺省 1/20，并做下限保护。"""
    page = int(params.get('page') or 1)
    size = int(params.get('page_size') or 20)
    return max(page, 1), max(size, 1)


# 看板校验
# 校验月份：页面传入 YYYYMM
def validate_month(month: str):
    if month and not re.match(r"^\d{4}(0[1-9]|1[0-2])$", month):
        raise HTTPException(status_code=400, detail={"code": 4222, "msg": "月份格式错误"})


# 未传月份时取当月 YYYYMM
def _default_month() -> str:
    return date.today().strftime("%Y%m")
