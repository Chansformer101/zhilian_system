from fastapi import APIRouter
from fastapi.responses import RedirectResponse

# 创建子路由实例
root_router = APIRouter()


@root_router.get("/", summary="访问首页")
def read_root():
    # 重定向到看板页面
    '''
    访问首页。
    重定向到看板页面。
    :return: 重定向响应
    '''
    return RedirectResponse(url="/static/zhilian_hr_dashboard.html")
