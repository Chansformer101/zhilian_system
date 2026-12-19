'''
业务码说明：
2000（操作成功）：办妥了
4004（资源不存在）：你要找的东西没找到。
4009（数据冲突）：撞车了（比如用户名重复、重复录入）。
4222（参数校验失败）：你传的参数不合格（格式错、缺必填项）。
5000（服务异常）：后台代码崩了/服务器炸了。
'''
from typing import Annotated
from fastapi import APIRouter, Depends, Query
from Dao.salary_dao import add_salary, del_salary_by_id, sel_salary, sum_salary_by_dept, update_salary_by_id
from database import get_db
from schema.req.salary_req import SalaryReq, SalaryReq01
from schema.resp.salary_resp import SalaryApiResp

salary_router = APIRouter()


@salary_router.get('/summary', responses={200: {'model': SalaryApiResp}})
def get_salary_summary(query: Annotated[SalaryReq01, Query()], db=Depends(get_db)):
    '''
    按部门汇总薪资。
    返回各部门人数与金额合计，不传月份则统计当月。
    :param query: 薪资查询参数（SalaryReq）
    :param db: 数据库会话
    :return: 汇总结果（SalaryApiResp）
    :author: 董朝阳
    '''
    return sum_salary_by_dept(query.month, query.department_id, db)


@salary_router.get("/", responses={200: {'model': SalaryApiResp}})
def get_salary(query: Annotated[SalaryReq, Query()], db=Depends(get_db)):
    '''
    组合查询薪资记录。
    条件全部可选，支持金额区间与分页。
    :param query: 薪资查询参数（SalaryReq）
    :param db: 数据库会话
    :return: 薪资列表（SalaryApiResp）
    :author: 董朝阳
    '''
    return sel_salary(
        query.employee_id, query.department_id, query.month, query.amount,
        query.min_amount, query.max_amount,
        query.page, query.page_size, db,
    )


@salary_router.post("/", responses={200: {'model': SalaryApiResp}})
def post_salary(payload: SalaryReq, db=Depends(get_db)):
    '''
    录入月薪。
    部门由服务端按员工当前部门写入，同月不可重复。
    :param payload: 薪资请求体（SalaryReq）
    :param db: 数据库会话
    :return: 录入结果（SalaryApiResp）
    :author: 董朝阳
    '''
    return add_salary(payload.employee_id, payload.month, payload.amount, db)


@salary_router.put("/{salary_id}", responses={200: {'model': SalaryApiResp}})
def put_salary_by_id(salary_id: int, payload: SalaryReq, db=Depends(get_db)):
    '''
    更正薪资金额。
    仅允许修改金额，员工与月份不可变更。
    :param salary_id: 薪资记录编号
    :param payload: 薪资请求体（SalaryReq）
    :param db: 数据库会话
    :return: 更正结果（SalaryApiResp）
    :author: 董朝阳
    '''
    return update_salary_by_id(salary_id, payload.amount, payload.employee_id, payload.month, db)


@salary_router.delete('/{salary_id}', responses={200: {'model': SalaryApiResp}})
def del_salary(salary_id: int, db=Depends(get_db)):
    '''
    删除薪资记录。
    :param salary_id: 薪资记录编号
    :param db: 数据库会话
    :return: 删除结果（SalaryApiResp）
    :author: 董朝阳
    '''
    return del_salary_by_id(salary_id, db)
