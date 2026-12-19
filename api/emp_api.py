"""
业务码说明：
2000（操作成功）：办妥了
4004（资源不存在）：你要找的东西没找到。
4009（数据冲突）：撞车了（比如用户名重复、重复录入）。
4222（参数校验失败）：你传的参数不合格（格式错、缺必填项）。
5000（服务异常）：后台代码崩了/服务器炸了。
"""
from fastapi import APIRouter, Depends, Query, Body
from pydantic import ValidationError
from sqlalchemy.orm.session import Session

from Dao import emp_dao
from database import get_db
from schema.req.emp_req import EmpReq
from schema.resp.emp_resp import EmpReqOut, EmpResp, fail, ok
from sqlalchemy.exc import IntegrityError

# 创建子路由
emp_router = APIRouter()
Updatable_Fields = {"name", "dept_id", "role_id", "job", "archived", "end_date"}


# 员工校验
# 接口返回前校验并更改字典emp_dao.get_detail_extras: 部门名、角色名、最近一次薪资月份
def _detail(db: Session, emp) -> EmpReqOut:
    extras = emp_dao.get_detail_extras(db, emp.emp_id, emp.dept_id, emp.role_id)
    return EmpReqOut.model_validate(emp).model_copy(update=extras)


# 检查输入的dept_id和role_id非空, 且表中不存在用户所查询的dept_id和role_id, 返回错误信息, 如果查询的dept_id和role_id已存在于员工表,返回None
def _check_refs(db: Session, dept_id, role_id):
    if dept_id is not None and not emp_dao.dept_exists(db, dept_id):
        return fail(4222, "部门不存在")
    if role_id is not None and not emp_dao.role_exists(db, role_id):
        return fail(4222, "角色不存在")
    return None


# 业务逻辑
@emp_router.get("/", response_model=EmpResp[dict])
async def get_emp(empno: int | None = Query(None, ge=1, description="工号（精确）"),
                  name: str | None = Query(None, description="姓名（模糊）"),
                  dept_id: int | None = Query(None, ge=1),
                  archived: bool = False,
                  page: int = Query(1, ge=1),
                  page_size: int = Query(20, ge=1, le=100),
                  db=Depends(get_db)):
    """
    分页查询员工列表。
    支持工号精确、姓名模糊、部门与在职状态组合筛选。
    :param empno: 工号（精确匹配）
    :param name: 姓名（模糊匹配）
    :param dept_id: 部门编号
    :param archived: 是否只查已归档员工
    :param page: 页码
    :param page_size: 每页条数
    :param db: 数据库会话
    :return: 员工列表响应（EmpResp）
    :author: 陈家烽
    """
    items, total = emp_dao.list_employees(db, empno=empno, name=name, dept_id=dept_id, archived=archived, page=page,
                                          page_size=page_size)
    return ok({"items": [EmpReqOut.model_validate(item) for item in items],
               "total": total, "page": page, "page_size": page_size})  # 调用ok方法, 传入data


@emp_router.post("/", response_model=EmpResp[EmpReqOut])
async def post_emp(emp_req: EmpReq, db=Depends(get_db)):
    """
    新建员工档案。
    校验工号唯一，部门与角色编号必须存在。
    :param emp_req: 员工请求体（EmpReq）
    :param db: 数据库会话
    :return: 新员工信息（EmpResp）
    :author: 陈家烽
    """
    if emp_dao.sel_by_empno(db, emp_req.empno):  # 检查工号是否已存在
        return fail(4009, "工号已存在")
    err = _check_refs(db, emp_req.dept_id, emp_req.role_id)
    if err:  # 检查员工表表中dept_id和role_id是否不存在, 不存在为None的话进入该语句
        return err
    # 调用model_dump(), 把请求体参数 ** 模型 ** 对象body转成 ** 字典 **, 用字典作为add_emp()的参数,创建新的员工表记录并提交
    emp = emp_dao.add_emp(db, emp_req.model_dump())
    return ok(_detail(db, emp))  # 调用ok方法,给返回前端的新增的员工(包括调岗的员工)的信息附加上状态码2000


@emp_router.get("/{emp_id}", response_model=EmpResp[EmpReqOut])
async def get_emp_by_id(emp_id: int, db=Depends(get_db)):
    """
    查询员工详情。
    附部门名、角色名与最近一次薪资月份。
    :param emp_id: 员工编号
    :param db: 数据库会话
    :return: 员工详情（EmpResp）
    :author: 陈家烽
    """
    emp = emp_dao.sel_emp_by_id(emp_id, db)
    if not emp:
        return fail(4004, "员工不存在")
    return ok(_detail(db, emp))  # _detail()的作用在于如果被查询的员工调过岗, 则返回调岗后的员工信息, ok用于加状态码2000


@emp_router.put("/{emp_id}", response_model=EmpResp[EmpReqOut])
async def put_emp_by_id(emp_id: int, emp_req: dict = Body(..., examples=[{"dept_id": 2, "role_id": 1}]),
                        archived: bool = False, db=Depends(get_db)):
    """
    局部更新员工资料。
    按请求体出现的字段更新姓名、岗位、部门与角色。
    :param emp_id: 员工编号
    :param emp_req: 待更新字段字典
    :param archived: 归档标记
    :param db: 数据库会话
    :return: 更新后的员工信息（EmpResp）
    :author: 陈家烽
    """
    emp = emp_dao.sel_emp_by_id(emp_id, db)
    if not emp:
        return fail(4004, "员工不存在")
    if not emp_req:
        return fail(4222, "请求体至少包含一个字段")
    illegal = set(emp_req) - Updatable_Fields
    if illegal:
        return fail(4222, f"不允许修改的字段：{', '.join(sorted(illegal))}")
    # getattr作用是emp.field,这里filed是变量,只能用getattr,而不能用emp.field
    current = {field: getattr(emp, field) for field in EmpReq.model_fields}
    try:
        # 调用函数时,**为字典解包, 同名字段由body覆盖, 类型转换为响应模型,并检验merged
        merged = EmpReq.model_validate({**current, **emp_req})
    except ValidationError as e:
        return fail(4222, e.errors()[0]["msg"])  # 取出第一个错误的错误说明文字
    err = _check_refs(db, emp_req.get("dept_id"), emp_req.get("role_id"))
    empty = [k for k, v in emp_req.items() if v is None and k != "end_date"]
    if empty:
        return fail(4222, f"字段不能为空：{', '.join(empty)}")
    if err:  # 如果更新后的dept_id和role_id存在于表则返回None, 不存在则进入该语句, 说明更新的该字段不合法
        return err
    if emp.archived:
        return fail(4009, "该记录已归档，请使用最新版本的员工记录")
    # 对merged进行类型转换为字典, 字典字段必须包含更新后的字段body
    try:
        emp = emp_dao.update_emp(db, emp, merged.model_dump(include=set(emp_req)))
    except IntegrityError:
        return fail(4009, "数据冲突：该员工当天已存在同一版本记录")
    return ok(_detail(db, emp))  # 返回该员工的最新记录并添加状态码2000


@emp_router.delete("/{emp_id}", response_model=EmpResp[dict])  # -> 自定义响应模型, 实现**删**什么就返回什么状态, 而不是字段全返回
def del_emp(emp_id: int, db: Session = Depends(get_db)):
    """
    归档员工（软删除）。
    将员工标记为已归档，不物理删除。
    :param emp_id: 员工编号
    :param db: 数据库会话
    :return: 归档结果（EmpResp）
    :author: 陈家烽
    """
    emp = emp_dao.sel_emp_by_id(emp_id, db)
    if not emp:
        return fail(4004, "员工不存在")
    emp_dao.archive_emp(db, emp)
    return ok({"archived": True, "id": emp.emp_id})  # 调用ok方法, 传入data
