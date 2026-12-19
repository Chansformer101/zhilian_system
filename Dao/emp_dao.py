# 员工表的增删改查
from datetime import date, datetime

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from model.zhilian_model import Emp
from sqlalchemy import text


def sel_emp(db: Session, empno=None, name=None, dept_id=None,
            archived=False, page=1, page_size: int = 20):
    """
    分页查询员工列表。
    支持工号精确、姓名模糊、部门与在职状态组合筛选。
    :param db: 数据库会话
    :param empno: 工号（精确匹配）
    :param name: 姓名（模糊匹配）
    :param dept_id: 部门编号
    :param archived: 是否只查已归档员工
    :param page: 页码
    :param page_size: 每页条数
    :return: (员工对象列表, 命中总数)
    :author: 陈家烽
    """
    result = db.query(Emp).filter(Emp.archived == archived)  # # 默认仅在职
    if empno:
        result = result.filter(Emp.empno == empno)  # 工号精确
    if name:
        result = result.filter(Emp.name.like(f"%{name}%"))  # 姓名模糊
    if dept_id:
        result = result.filter(Emp.dept_id == dept_id)
    total_num = result.count()
    items = result.order_by(Emp.emp_id).offset((page - 1) * page_size).limit(page_size).all()
    return items, total_num


def list_employees(db: Session, empno=None, name=None, dept_id=None,
                   archived=False, page=1, page_size: int = 20):
    """
    分页查询员工列表（API 层兼容命名）。
    直接转发到 sel_emp。
    :param db: 数据库会话
    :param empno: 工号（精确匹配）
    :param name: 姓名（模糊匹配）
    :param dept_id: 部门编号
    :param archived: 是否只查已归档员工
    :param page: 页码
    :param page_size: 每页条数
    :return: (员工对象列表, 命中总数)
    :author: 陈家烽
    """
    return sel_emp(db, empno=empno, name=name, dept_id=dept_id,
                   archived=archived, page=page, page_size=page_size)


def add_emp(db: Session, emp_dic: dict):
    """
    新建员工档案。
    :param db: 数据库会话
    :param emp_dic: 员工字段字典
    :return: 新建的员工对象
    :author: 陈家烽
    """
    emp = Emp(**emp_dic)
    db.add(emp)
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    db.refresh(emp)
    return emp


def sel_emp_by_id(emp_id: int, db: Session):
    """
    按编号查询员工。
    :param emp_id: 员工编号
    :param db: 数据库会话
    :return: 员工对象；不存在返回 None
    :author: 陈家烽
    """
    return db.get(Emp, emp_id)


def sel_by_empno(db: Session, empno: int):
    """
    按工号查询员工。
    :param db: 数据库会话
    :param empno: 工号
    :return: 员工对象；不存在返回 None
    :author: 陈家烽
    """
    return db.query(Emp).filter(Emp.empno == empno).first()


def update_emp(db: Session, emp: Emp, fields: dict) -> Emp:
    """
    更新员工资料。
    局部更新姓名、岗位、部门（调岗）与角色（分配），只处理请求体中出现的字段；提交{'更新状态':True}即完成归档。
    :param emp_id: 路径参数
    :param emp: 员工表模型
    :param db: 会话
    :return: 返回格式：{'更新状态':True或False}
    :author: 陈家烽
    """
    # 部门变化才生成新版本,其他字段(姓名、岗位等)原地改
    today = date.today()
    new_version = ("dept_id" in fields
                   and fields["dept_id"] != emp.dept_id
                   and emp.start_date < today)  # 今天之前生效的才拆版本
    if new_version:
        # 1. 拷贝旧数据
        data = {c.name: getattr(emp, c.name)  # getattr(emp, c.name) -> emp.c.name(去掉字符串引号作为属性使用)
                for c in Emp.__table__.columns if c.name != "emp_id"}
        # 2. 覆盖新数据
        data.update(fields)
        data.update(archived=False, start_date=today, end_date=date(2099, 12, 31))
        # 3. 将老记录归档：保留原 empno，仅置归档标记与结束日期（身份与版本分离）
        emp.archived = True
        emp.end_date = today
        # 4. 新建新记录：沿用原 empno，新版本 start_date=today / end_date=2099-12-31；
        #    唯一性由 uk_empno_start(empno, start_date) 保证
        target = Emp(**data)
        db.add(target)
    else:
        for k, v in fields.items():
            setattr(emp, k, v)
        target = emp
        # fields 是要修改的字段字典,例如 {"name": "B", "role_id": 2}。
        # fields.items() 依次给出 (键, 值) 对,k 是字段名字符串,v 是新值。
        # setattr(emp, k, v) 等价于 emp.name = "B"。字段名是变量时只能用 setattr。
        # target = emp 把原记录记为"最终结果",后面的 commit()、refresh(target) 和 return target 统一使用 target,
        # 这样 if 和 else 两个分支共用同一套收尾代码。
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    db.refresh(target)
    return target


def role_exists(db: Session, role_id: int) -> bool:
    """
    判断角色是否存在。
    通过执行sql语句查询判断role_id是否存在
    :param db: 数据库会话
    :param role_id: 角色编号
    :return: 存在返回 True，否则 False
    :author: 陈家烽
    """
    return db.execute(text("SELECT 1 FROM role WHERE role_id = :id"), {"id": role_id}).first() is not None


def dept_exists(db: Session, dept_id: int) -> bool:
    """
    判断部门是否存在。
    通过执行sql语句查询判断dept_id是否存在
    :param db: 数据库会话
    :param dept_id: 部门编号
    :return: 存在返回 True，否则 False
    :author: 陈家烽
    """
    return db.execute(text("SELECT 1 FROM dept WHERE dept_id = :id"), {"id": dept_id}).first() is not None


def _scalar_or_none(db: Session, sql: str, **params):
    """
    执行原生 SQL 取单值。
    查询异常时回滚并返回 None。
    :param db: 数据库会话
    :param sql: SQL 语句
    :param params: SQL 命名参数
    :return: 标量结果；异常时返回 None
    :author: 陈家烽
    """
    try:
        return db.execute(text(sql), params).scalar()
    except SQLAlchemyError:
        db.rollback()
        return None


def get_detail_extras(db: Session, emp_id: int, dept_id, role_id) -> dict:
    """
    查询员工详情附加信息。
    返回部门名、角色名与最近一次薪资月份。
    :param db: 数据库会话
    :param emp_id: 员工编号
    :param dept_id: 部门编号
    :param role_id: 角色编号
    :return: 附加信息字典（部门名、角色名、最近一次薪资月份）
    :author: 陈家烽
    """
    return {
        "dept_name": _scalar_or_none(db, "SELECT dept_name FROM dept WHERE dept_id = :id", id=dept_id),
        "role_name": _scalar_or_none(db, "SELECT role_name FROM role WHERE role_id = :id", id=role_id),
        "latest_salary_month": _scalar_or_none(db, "SELECT MAX(salary_month) FROM salary WHERE emp_id = :id", id=emp_id)
    }


def archive_emp(db, emp: Emp):
    """
    归档员工。
    将员工标记为已归档。
    :param db: 数据库会话
    :param emp: 待归档的员工对象
    :return: 归档后的员工对象
    :author: 陈家烽
    """
    if not emp.archived:
        emp.archived = True
        db.commit()
        db.refresh(emp)
    return emp
