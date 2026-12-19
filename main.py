from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse, FileResponse
import uvicorn, os

from api.dept_api import dept_router
from api.role_api import role_router
from api.kanban_api import kanban_router
from api.salary_api import salary_router
from api.emp_api import emp_router
from api.attendance_api import attendance_router
from api.ai_query_api import ai_router
# from api.root_api import root_router
from database import create_tables

app = FastAPI()

# 跨域配置：允许前端以 file:// 或 http 方式跨域调用接口
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 子路由
app.include_router(dept_router, prefix='/depts', tags=['部门表'])
app.include_router(emp_router, prefix='/emps', tags=['员工表'])
app.include_router(role_router, prefix='/roles', tags=['角色表'])
app.include_router(kanban_router, prefix='/kanbans', tags=['看板表'])
app.include_router(attendance_router, prefix='/attendances', tags=['考勤表'])
app.include_router(salary_router, prefix='/salarys', tags=['薪资表'])
app.include_router(ai_router, prefix='/ai', tags=['自然语言查询'])


@app.get("/", include_in_schema=False)
def root():
    # 根路径直接返回控制台页面：同源访问，避免中文文件名/重定向/file:// 带来的浏览器差异
    return FileResponse(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', '人事系统控制台.html'))


# 挂载前端静态页面
app.mount('/static', StaticFiles(directory='static'), name='static')

create_tables()

if __name__ == '__main__':
    uvicorn.run(f'{os.path.basename(__file__).split('.')[0]}:app', host='localhost', port=8000,
                reload=False)
