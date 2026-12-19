# 角色表的增删改查
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy import and_, func
from schema.req.role_req import MAX_ROLE_NAME, RoleReq
from model.zhilian_model import Role, Emp

# archived=False 表示在职
IN_SERVICE = Emp.archived


def add_role(role: RoleReq, db: Session):
    """
    新建角色。
    名称全局唯一且不超过 20 字。
    :param role: 角色请求体模型
    :param db: 会话
    :return: 新建结果字典
    :author: 赵一帆
    """
    if not role.role_name or len(role.role_name) > MAX_ROLE_NAME:
        return {"code": 4001, "message": f"角色名称长度需在 1~{MAX_ROLE_NAME} 字之间"}

    new_role = Role(role_name=role.role_name)
    try:
        db.add(new_role)
        db.commit()
        db.refresh(new_role)
    except IntegrityError:
        db.rollback()
        return {"code": 4009, "message": "数据冲突,已有该数据."}
    return {"code": 2000, "message": "新建成功",
            "role_id": new_role.role_id,
            "role_name": new_role.role_name}


def sel_role(page: int, page_size: int, db: Session):
    """
    分页查询角色列表。
    返回角色编号、名称与在职人数，仅统计未删除角色。
    :param page: 页码
    :param page_size: 每页条数
    :param db: 数据库会话
    :return: 角色列表字典（含 data）
    :author: 赵一帆
    """
    roles = (db.query(Role.role_id,
                      Role.role_name,
                      func.count(Emp.emp_id).label("role_num")
                      ).filter(Role.is_del == 0)
             .outerjoin(Emp, and_(Emp.role_id == Role.role_id, IN_SERVICE == False))
             .group_by(Role.role_id, Role.role_name)
             .order_by(Role.role_id).offset((page - 1) * page_size).limit(page_size)
             .all())
    return {"code": 2000, "message": "查询成功",
            "data": [{"role_id": r.role_id,
                      "role_name": r.role_name,
                      "role_num": r.role_num} for r in roles]}


def update_role_by_id(role_id: int, role_name: str, db: Session):
    """
    修改角色名称。
    改名不影响已绑定员工的关联关系。
    :param role_id: 角色编号
    :param role_name: 新角色名称
    :param db: 数据库会话
    :return: 修改结果字典
    :author: 赵一帆
    """
    role_by_id = db.query(Role).filter(Role.role_id == role_id, Role.is_del == 0).first()
    if not role_by_id:
        return {"code": 4004, "message": "角色不存在"}
    if not role_name or len(role_name) > MAX_ROLE_NAME:
        return {"code": 4001, "message": f"角色名称长度需在 1~{MAX_ROLE_NAME} 字之间"}

    role_by_name = db.query(Role).filter(Role.role_name == role_name,
                                         Role.role_id != role_id).first()
    if role_by_name:
        return {"code": 4009, "message": "数据冲突,已有该数据."}
    role_by_id.role_name = role_name
    try:
        db.commit()
        db.refresh(role_by_id)
    except IntegrityError:
        db.rollback()
        return {"code": 4009, "message": "数据冲突,已有该数据."}
    return {"code": 2000, "message": "更改成功",
            "role_id": role_by_id.role_id,
            "role_name": role_by_id.role_name}


def del_role_by_id(role_id: int, db: Session):
    """
    删除角色（软删除）。
    仍有在职员工绑定时拒绝删除。
    :param role_id: 角色编号
    :param db: 数据库会话
    :return: 删除结果字典
    :author: 赵一帆
    """

    role_by_id = db.query(Role).filter(Role.role_id == role_id, Role.is_del == 0).first()
    if not role_by_id:
        return {"code": 4004, "message": "角色不存在"}
    role_num = db.query(Emp).filter(Emp.role_id == role_id, IN_SERVICE == False).count()
    if role_num > 0:
        return {"code": 4010, "message": "该角色仍有在职员工，无法删除"}
    role_by_id.is_del = True
    try:
        db.commit()
    except Exception:
        db.rollback()
        return {"code": 4010, "message": "该角色仍被引用，无法删除"}
    return {"code": 2000, "message": "删除成功"}
