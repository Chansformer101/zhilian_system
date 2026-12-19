from datetime import date
from sqlalchemy import func
from model.zhilian_model import Dept, Emp, Salary


def to_month_int(month: str):
    try:
        year, mon = month.split("-")
        mon = int(mon)
    except Exception:
        return None
    if mon < 1 or mon > 12:
        return None
    return int(year) * 100 + mon

def to_month_str(month_int: int) -> str:
    return f"{month_int // 100:04d}-{month_int % 100:02d}"

def to_fen(amount_yuan) -> int:
    return int(round(amount_yuan * 100))

def to_dict(row) -> dict:
    return {
        "salary_id": row.salary_id,
        "employee_id": row.emp_id,
        "department_id": row.dept_id,  # 录入时记下的快照部门
        "month": to_month_str(row.salary_month),
        "amount": round(row.amount / 100, 2),
    }

#  1. 查询薪资
def sel_salary(employee_id, department_id, month, amount, min_amount, max_amount, page, page_size, db):
    '''
    组合查询薪资记录。
    按非空条件筛选并分页，返回列表与金额合计。
    :param employee_id: 员工编号
    :param department_id: 部门编号（快照）
    :param month: 月份（yyyy-MM）
    :param amount: 精确金额（元）
    :param min_amount: 金额下限（元）
    :param max_amount: 金额上限（元）
    :param page: 页码
    :param page_size: 每页条数
    :param db: 数据库会话
    :return: 查询结果字典（含 items/total/total_amount）
    :author: 董朝阳
    '''
    if min_amount is not None and max_amount is not None and min_amount > max_amount:
        return {"code": 4222, "message": "金额下限不能大于上限", "data": None}
    conds = [Salary.is_del==False]
    if employee_id is not None:
        conds.append(Salary.emp_id == employee_id)
    if department_id is not None:
        conds.append(Salary.dept_id == department_id)
    if month:
        month_int = to_month_int(month)
        if month_int is None:
            return {"code": 4222, "message": "月份格式应为 2026-01", "data": None}
        conds.append(Salary.salary_month == month_int)
    if amount is not None:
        conds.append(Salary.amount == to_fen(amount))
    if min_amount is not None:
        conds.append(Salary.amount >= to_fen(min_amount))
    if max_amount is not None:
        conds.append(Salary.amount <= to_fen(max_amount))

    total = db.query(func.count(Salary.salary_id)).filter(*conds).scalar()
    rows = (db.query(Salary)
            .filter(*conds)
            .order_by(Salary.salary_month.desc())
            .limit(page_size)
            .offset((page - 1) * page_size)
            .all())
    total_fen = db.query(func.sum(Salary.amount)).filter(*conds).scalar() or 0

    return {
        "code": 2000,
        "message": "查询成功",
        "data": {
            "items": [to_dict(r) for r in rows],
            "total_amount": round(float(total_fen) / 100, 2),
            "total": total,
            "page": page}}


#  2. 录入薪资
def add_salary(employee_id, month, amount, db):
    # 三个字段必填
    '''
    录入月薪。
    校验必填、金额与员工，部门按员工当前部门快照写入。
    :param employee_id: 员工编号
    :param month: 月份（yyyy-MM）
    :param amount: 金额（元）
    :param db: 数据库会话
    :return: 录入结果字典
    :author: 董朝阳
    '''
    if employee_id is None or month is None or amount is None:
        return {"code": 4222, "message": "employee_id、month、amount 三个都要传", "data": None}
    if amount < 0:
        return {"code": 4222, "message": "金额不能是负数", "data": None}

    month_int = to_month_int(month)
    if month_int is None:
        return {"code": 4222, "message": "月份格式应为 2026-01", "data": None}

    # 员工必须存在，顺便拿到他现在的部门做快照
    emp = db.query(Emp).filter(Emp.emp_id == employee_id).first()
    if emp is None:
        return {"code": 4004, "message": f"员工不存在：{employee_id}", "data": None}

    # 同一个员工同一个月只能有一条
    old = db.query(Salary).filter(Salary.emp_id == employee_id, Salary.salary_month == month_int).first()
    if old is not None:
        return {"code": 4009, "message": f"该员工 {month} 的薪资已经录过了", "data": None}

    row = Salary(
        emp_id=employee_id,
        dept_id=emp.dept_id,  # 快照：用员工此刻的部门，不用前端传
        salary_month=month_int,
        amount=to_fen(amount),
    )
    db.add(row)
    db.commit()
    db.refresh(row)  # 回读一次，拿到自增的 salary_id
    return {"code": 2000, "message": "添加成功", "data": to_dict(row)}


#  3. 更改金额
def update_salary_by_id(salary_id, amount, employee_id, month, db):
    '''
    更正薪资金额。
    仅允许修改金额，员工与月份与库中不符时拒绝。
    :param salary_id: 薪资记录编号
    :param amount: 新金额（元）
    :param employee_id: 员工编号（校验用）
    :param month: 月份（校验用）
    :param db: 数据库会话
    :return: 更正结果字典
    :author: 董朝阳
    '''
    row = db.query(Salary).filter(Salary.salary_id == salary_id
                                  ,Salary.is_del==False).first()
    if row is None:
        return {"code": 4004, "message": f"薪资记录不存在：{salary_id}", "data": None}
    if amount is None:
        return {"code": 4222, "message": "必须传 amount", "data": None}
    if amount < 0:
        return {"code": 4222, "message": "金额不能是负数", "data": None}
    # 员工或月份需要是已经存在的
    if employee_id is not None and employee_id != row.emp_id:
        return {"code": 4222, "message": "员工不能改，只能改金额", "data": None}
    if month is not None and to_month_int(month) != row.salary_month:
        return {"code": 4222, "message": "月份不能改，只能改金额", "data": None}

    row.amount = to_fen(amount)
    db.commit()
    db.refresh(row)
    return {"code": 2000, "message": "更正成功", "data": to_dict(row)}


#  4.删除
def del_salary_by_id(salary_id, db):
    '''
    删除薪资记录（物理删除）。
    :param salary_id: 薪资记录编号
    :param db: 数据库会话
    :return: 删除结果字典
    :author: 董朝阳
    '''
    row = db.query(Salary).filter(Salary.salary_id == salary_id,Salary.is_del==False).first()
    if row is None:
        return {"code": 4004, "message": f"薪资记录不存在：{salary_id}", "data": None}
    row.is_del = True
    db.commit()
    return {"code": 2000, "message": "删除成功", "data": {"deleted": True}}


# 5.薪资汇总(按部门分组返回人数与金额合计，可按月份或指定部门收窄范围。)
def sum_salary_by_dept(month, department_id, db):
    '''
    按部门汇总薪资。
    返回各部门人数与金额合计，不传月份统计当月。
    :param month: 月份（yyyy-MM），为空取当月
    :param department_id: 部门编号（可选）
    :param db: 数据库会话
    :return: 汇总结果字典（含 items/total_amount）
    :author: 董朝阳
    '''
    if month:
        month_int = to_month_int(month)
        if month_int is None:
            return {"code": 4222, "message": "月份格式应为 2026-01", "data": None}
    else:
        today = date.today()
        month_int = today.year * 100 + today.month

    # 按部门分组：人数、金额合计
    query = db.query(Salary.dept_id,
                     func.count(Salary.emp_id),
                     func.sum(Salary.amount)).filter(Salary.salary_month == month_int
                                                     ,Salary.is_del==False)
    if department_id is not None:
        query = query.filter(Salary.dept_id == department_id)
    rows = query.group_by(Salary.dept_id).all()

    # 部门名单独查一次，做成 {id: 名称}，比写 join 简单
    names = {d.dept_id: d.dept_name for d in db.query(Dept).all()}

    items = []
    for dept_id, count, total_fen in rows:
        items.append({
            "department_id": dept_id,
            "name": names.get(dept_id, "未知部门"),
            "headcount": count,
            "total_amount": round(float(total_fen or 0) / 100, 2),
        })
    items.sort(key=lambda x: x["total_amount"], reverse=True)  # 花钱多的排前面

    return {
        "code": 2000,
        "message": f"{to_month_str(month_int)} 薪资汇总成功",
        "data": {"items": items, "total_amount": round(sum(i["total_amount"] for i in items), 2)},
    }
