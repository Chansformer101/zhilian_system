from sqlalchemy.orm import relationship

from database import Base, create_tables
from sqlalchemy import Column, Integer, ForeignKey, String, Boolean, Date, UniqueConstraint


class Salary(Base):
    """
    【模块】月薪表
    【负责人】董朝阳
    """
    __tablename__ = 'salary'
    salary_id = Column(Integer, primary_key=True, autoincrement=True)
    salary_month = Column(Integer, nullable=False)
    emp_id = Column(Integer, ForeignKey('emp.emp_id'))
    dept_id = Column(Integer, ForeignKey('dept.dept_id'))
    amount = Column(Integer)  # 默认为分
    is_del = Column(Boolean, nullable=False, default=False)  # 软删除标记


class Role(Base):
    """
    【模块】角色表
    【负责人】赵一帆
    """
    __tablename__ = 'role'
    role_id = Column(Integer, primary_key=True, autoincrement=True)
    role_name = Column(String(50), unique=True, nullable=True)
    is_del = Column(Boolean, nullable=False, default=False)  # 软删除标记


class Dept(Base):
    """
    【模块】部门表
    【负责人】徐瑞根
    """
    __tablename__ = 'dept'
    dept_id = Column(Integer, primary_key=True, autoincrement=True)
    dept_name = Column(String(20), unique=True, nullable=False)
    is_del = Column(Boolean, nullable=False, default=False)  # 软删除标记


class Attendance(Base):
    """
    【模块】考勤表
    【负责人】赖建宏
    """
    __tablename__ = 'attendance'
    # attendance_id: int - PK,auto_increment
    attendance_id = Column(Integer, primary_key=True, autoincrement=True)
    # empno: int - 员工工号（外键）
    empno = Column(Integer, ForeignKey('emp.empno'))
    # dept_id: int - FK
    dept_id = Column(Integer, ForeignKey('dept.dept_id'))
    # time: date - check,not null
    time = Column(Date, nullable=False)
    # attendance_status: str - check,not null【考勤状态】
    attendance_status = Column(String(20), nullable=False)
    is_del = Column(Boolean, nullable=False, default=False)
    # 关联关系：员工-考勤
    emp = relationship('Emp', back_populates='attendance')

    def __repr__(self):
        return f'Attendance:{self.attendance_id},{self.empno},{self.dept_id},{self.time},{self.attendance_status}'


class Emp(Base):
    """
    【模块】员工表
    【负责人】陈家烽
    """
    __tablename__ = 'emp'
    # 工号唯一性 = 同一 (empno, start_date) 仅一条当前版本；
    # 调岗保留原empno生成新版本，历史版本靠archived/end_date区分，所以empno不做单列唯一。
    __table_args__ = (UniqueConstraint('empno', 'start_date', name='uk_empno_start'),)
    emp_id = Column(Integer, primary_key=True, autoincrement=True)
    empno = Column(Integer, nullable=False, index=True)
    name = Column(String(50), nullable=False)
    dept_id = Column(Integer, ForeignKey('dept.dept_id'))
    role_id = Column(Integer, ForeignKey('role.role_id'))
    archived = Column(Boolean, nullable=False, default=False)
    job = Column(String(50), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date)
    # 关联关系：员工-考勤
    attendance = relationship('Attendance', back_populates='emp')

    def __repr__(self):
        return f"<Employee: {self.emp_id},{self.empno},{self.name},{self.dept_id},{self.role_id},{self.archived},{self.job}, {self.start_date},{self.end_date}>"


create_tables()
