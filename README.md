# 智联人事系统 · 项目说明文档（README.md）

> **事实基线**：`D:/项目文件/tmp1/zhilian_human_resources_system` 目录下的实际源码、`.env`、`requirements.txt` 与运行中的服务。
> **文档状态**：已按当前后端代码、OpenAPI 导出结果、MySQL `zhilian` 库真实 DDL 与 `static/` 目录清单同步更新。
> **编写原则**：以代码与实测为准；代码未体现的信息标注「待确认」，不推断、不编造。

---

## 1. 项目用途

`main.py` 用 6 个 `include_router` 挂载业务子路由，围绕 `model/zhilian_model.py` 的 5 张表提供 HTTP 接口。OpenAPI 实测 **23 个路径 / 29 个操作**。

| 数据域 | 路由标签（`main.py`） | ORM 表 | 前缀 | 接口数 |
|---|---|---|---|---:|
| 部门 | `部门表` | `dept` | `/depts` | 5 |
| 员工 | `员工表` | `emp` | `/emps` | 5 |
| 角色 | `角色表` | `role` | `/roles` | 4 |
| 看板 | `看板表` | 无独立表（聚合查询） | `/kanbans` | 5 |
| 考勤 | `考勤表` | `attendance` | `/attendances` | 5 |
| 薪资 | `薪资表` | `salary` | `/salarys` | 5 |
| **合计** | — | — | — | **29** |

另有 `GET /` 根路由（`include_in_schema=False`），直接以 `FileResponse` 返回 `static/人事系统控制台.html`，**不重定向、不进 OpenAPI**。

看板模块无独立数据表，由 `Dao/kanban_dao.py` 对 `emp` / `dept` / `salary` / `attendance` 做聚合查询，返回**中文字段**供前端直接渲染。前端仅一个 HTML：`static/人事系统控制台.html`（OA 风格控制台），页面内 29 个接口调用与 OpenAPI 的 29 个操作一一对应。

软删除字段统一为 `is_del`（`dept` / `role` / `salary` / `attendance`，0 正常 / 1 已删除）；员工用 `Emp.archived` 承担归档语义。公共工具为 `tools/response.py`（`fail`/`wrap`）、`tools/validators.py`（月份/分页/异常状态）、`tools/log.py`（双输出日志 + 测试报告接入）、`tools/settings.py`（配置）。`main.py` 启用 CORS 中间件并挂载 `/static`。

## 2. 核心功能与实现状态

| 模块 | 接口数 | 覆盖能力 | 实现状态 |
|---|---:|---|---|
| 部门 | 5 | 列表、详情、新建、改名（PUT）、删除（软删除） | 已实现 |
| 员工 | 5 | 列表、新建、详情、局部更新（PUT + Body 字典）、归档（DELETE） | 已实现 |
| 角色 | 4 | 分页列表、新建、改名、软删除 | 已实现 |
| 看板 | 5 | 人事概览、部门人数分布、部门人力成本、考勤异常报表、考勤月度汇总 | 已实现 |
| 考勤 | 5 | 明细查询、详情、录入、更正状态、软删除 | 已实现 |
| 薪资 | 5 | 组合查询、按部门汇总、录入、更正金额、删除 | 已实现 |
| 自然语言查询 | 1 | 自然语言 → SQL（只读），展示生成的 SQL 与结果 | 已实现 |
| **合计** | **30** | — | — |

> 部门模块**无 PATCH**：改名统一走 `PUT /depts/put/{dept_id}`；员工局部更新统一走 `PUT /emps/{emp_id}`（请求体为字段字典，白名单 `Updatable_Fields`）。角色模块无独立详情接口。完整清单见 `docs/接口文档.md`。

关键实现口径：

- **调岗版本化**（`Dao/emp_dao.py::update_emp`）：部门变化且原记录 `start_date` 早于今天时，归档旧版本并新建同 `empno` 的新版本（`start_date=today`、`end_date=2099-12-31`），唯一性由 `uk_empno_start(empno, start_date)` 保证。
- **部门快照**：薪资 `dept_id` 由服务端按员工当前部门写入，考勤 `dept_id` 由请求体写入；部门改名不影响历史记录。
- **单位/月份换算**：`salary.amount` 以「分」存储，DAO 用 `to_fen` / `to_dict` 对外换算为「元」；`salary_month` 为 `YYYYMM` 整数，薪资 API 传 `yyyy-MM` 经 `to_month_int` 转换，看板 API 直接传 `YYYYMM` 字符串。
- **软删除 / 归档**：查询默认过滤 `is_del == 0`；看板概览以「启用部门」子查询为口径，排除挂在已删除部门上的历史记录。

## 3. 技术栈与关键版本

以下版本来自 `requirements.txt`（**UTF-16LE** 编码，21540 字节，conda 环境 `pip freeze` 导出）。

| 组件 | 版本 / 形式 | 用途 |
|---|---|---|
| `fastapi` | `0.128.1` | Web 框架 |
| `starlette` | `0.50.0` | ASGI 底层 / `CORSMiddleware` / `StaticFiles` |
| `pydantic` | `2.14.4` | 请求 / 响应模型 |
| `pydantic_core` | `2.50.5` | Pydantic 运行时 |
| `pydantic-settings` | `file://` 本地路径 | 配置读取（`tools/settings.py`） |
| `python-dotenv` | `file://` 本地路径 | `.env` 读取 |
| `SQLAlchemy` | `2.1.10` | ORM 与会话 |
| `PyMySQL` | `1.2.4` | MySQL 驱动 |
| `uvicorn` | `file://` 本地路径 | ASGI 服务器 |
| `email-validator` | `2.4.0` | 依赖清单中列出 |
| `packaging` | `26.3` | 依赖清单中列出 |
| `openai` | `3.70.0` | 调用 DeepSeek（OpenAI 兼容接口，`temperature=0`） |
| `sqlglot` | `30.41.0` | SQL 语法树解析与安全校验 |

源码实际 import 的第三方库：`fastapi`、`pydantic`、`pydantic_settings`、`sqlalchemy`、`sqlalchemy.orm`、`uvicorn`，以及标准库 `os`、`re`、`logging`、`pathlib`、`datetime`、`enum`、`typing`、`abc`。`requirements.txt` 多数条目为 `file:///C:/Users/...` 本机绝对路径，跨机器不可直接 `pip install -r`；**可移植安装方式待确认**。

> **可运行环境**：`D:/Anaconda3/envs/fbb/python.exe`（Python 3.14）已具备全部依赖，可直接 `python main.py` 启动并完成全量回归测试。
> **Python 版本要求**：`main.py` 的 `f'...{.split('.')[0]}...'` 使用同名单引号嵌套，依赖 **Python 3.12+（PEP 701）**。

## 4. 目录结构

```
zhilian_human_resources_system/
├── .env                          # 数据库连接配置（7 个键）
├── requirements.txt              # 依赖清单（UTF-16LE）
├── database.py                   # engine、Base、get_db、create_tables
├── main.py                       # FastAPI app、CORS、6 个子路由、根路由、静态挂载、启动入口
├── model/
│   └── zhilian_model.py          # 5 张 ORM 表（Salary/Role/Dept/Attendance/Emp）
├── Dao/                          # 数据访问层（8 个 .py）
│   ├── repositories.py           # 6 个 ABC 接口 + 6 个 SqlAlchemyXxxDao 实现（34 个抽象方法）
│   ├── attendance_dao.py  dept_dao.py  emp_dao.py
│   └── kanban_dao.py      role_dao.py  salary_dao.py
├── api/                          # 接口层（8 个 .py）
│   ├── attendance_api.py  dept_api.py  emp_api.py  kanban_api.py
│   ├── role_api.py        salary_api.py
│   └── root_api.py               # 保留但未挂载（main.py 中 import/include_router 被注释）
├── schema/
│   ├── req/                      # 请求体模型（5 个）
│   │   ├── attendance_req.py    # AttendanceReq（4 字段全必填）+ AttendanceStatus 枚举
│   │   ├── dept_req.py          # DeptReq
│   │   ├── emp_req.py           # EmpReq（end_date 可选）
│   │   ├── role_req.py          # RoleReq + MAX_ROLE_NAME=20
│   │   └── salary_req.py        # SalaryReq / SalaryReq01
│   └── resp/                     # 响应体模型（6 个）
│       ├── attendance_resp.py   # AttendanceResp（空模型，未被路由引用）
│       ├── dept_resp.py         # DeptResp / DeptItem / DeptListData / DeptDetail
│       ├── emp_resp.py          # EmpResp[T] / EmpReqOut / ok / fail
│       ├── kanban_resp.py       # 看板英文键响应模型（未被路由引用）
│       ├── role_resp.py         # RoleResp / RoleList / RoleOut
│       └── salary_resp.py       # SalaryApiResp
├── tools/
│   ├── settings.py              # Settings(BaseSettings)
│   ├── response.py              # fail / wrap
│   ├── validators.py            # 月份 / 分页 / 异常状态校验
│   └── log.py                   # root logger、BUG=5、configure_test_report()
├── static/
│   └── 人事系统控制台.html       # 唯一前端页面（OA 风格控制台）
├── tests/                        # 接口自动化测试（含 run_tests.py 与 logs/）
└── docs/
    ├── 接口文档.md
    ├── 数据库设计文档.md
    ├── 系统架构与分层设计文档.md
    ├── 环境与部署文档.md
    ├── zhilian_建表及数据.sql     # 完整建表 + 全量初始数据
    ├── 重置数据.sql               # 多人测试后恢复初始数据
    └── 智联人事系统_ER图.png
```

> 项目另含 `.idea/`、`.slidep/`、各目录 `__pycache__/`（IDE 配置与字节码缓存），非源码，不展开。
> `Dao/repositories.py` 是 Dao 层自包含的抽象层：`SqlAlchemyXxxDao` 持有 `Session`，34 个抽象方法委托现有 `xxx_dao` 函数；**当前路由仍直接调用 `xxx_dao` 函数**，未切换到该实现类。

## 5. 主要配置

### 5.1 `.env`（11 个键）

| 键 | 值（非敏感项） | 说明 |
|---|---|---|
| `DB_USER` | `root` | 数据库用户 |
| `DB_PWD` | 〈见 `.env`，本文档不复述凭据值〉 | 数据库密码 |
| `DB_HOST` | `localhost` | 数据库主机 |
| `DB_PORT` | `3306` | 数据库端口 |
| `DB_NAME` | `zhilian` | 库名 |
| `DB_CHARSET` | `utf8mb4` | 字符集 |
| `DB_URL` | `mysql+pymysql://${DB_USER}:${DB_PWD}@${DB_HOST}:${DB_PORT}/${DB_NAME}?charset=${DB_CHARSET}` | SQLAlchemy 连接串 |
| `AI_DB_USER` | `ai_readonly` | 自然语言查询专用只读账号 |
| `AI_DB_PASSWORD` | 〈见 `.env`，本文档不复述凭据值〉 | 只读账号密码 |
| `DEEPSEEK_API_KEY` | 〈见 `.env`，本文档不复述凭据值〉 | DeepSeek 密钥，仅存 `.env` |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | DeepSeek API 地址 |
| `DEEPSEEK_MODEL` | `deepseek-chat` | 模型名 |

`DB_URL` 使用 `${VAR}` 占位符；本机实测 `localhost:3306/zhilian` 可正常连接。

### 5.2 `tools/settings.py`

`ENV_FILE = Path(__file__).resolve().parent.parent / '.env'`（绝对路径，不依赖工作目录）；`Settings(BaseSettings)` 声明 7 个字段（`DB_PORT` 为 `int`），`model_config = SettingsConfigDict(env_file=ENV_FILE)`，模块导入时实例化 `settings = Settings()`。

### 5.3 `database.py`

```python
engine = create_engine(settings.DB_URL, pool_size=10)
class Base(DeclarativeBase): ...
def get_db():
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db = Session()
    try:
        yield db
    finally:
        db.close()
def create_tables():
    Base.metadata.create_all(engine)
```

连接池 `pool_size=10`；会话经 `Depends(get_db)` 注入，请求结束在 `finally` 中关闭；建表由 `create_tables()` 完成，`model/zhilian_model.py` 末尾与 `main.py` 启动时各调用一次（`create_all` 幂等）。

### 5.4 `tools/log.py`

- 自定义 **`BUG = 5`** 等级（低于 DEBUG，为最低显示阈值），`logging.Logger.bug()` 可用；root logger `setLevel(BUG)`。
- 统一格式：`%(asctime)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s`，日期格式 `%Y-%m-%d %H:%M:%S`。
- 控制台 `StreamHandler` 与文件 `FileHandler`（`BUG` 及以上，UTF-8）双输出；文件写在**项目上级目录**的 `project_full_log.log`，避免触发热重载监视。
- `configure_test_report(path)` 复用同一 `log_format` 与 `BUG` 阈值安装测试报告 handler；`tests/` 下只允许通过它接入日志，不自建 Formatter/Handler。
- 模块导入时输出 4 行标注「日志测试」的中文样例；看板 `api/kanban_api.py` 关键查询前后写中文 `logger.info`。

## 6. 运行方式

`main.py`（当前版）关键代码：

```python
app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(dept_router, prefix='/depts', tags=['部门表'])
app.include_router(emp_router, prefix='/emps', tags=['员工表'])
app.include_router(role_router, prefix='/roles', tags=['角色表'])
app.include_router(kanban_router, prefix='/kanbans', tags=['看板表'])
app.include_router(attendance_router, prefix='/attendances', tags=['考勤表'])
app.include_router(salary_router, prefix='/salarys', tags=['薪资表'])
# app.include_router(root_router, tags=['首页/系统'])   # root_api.py 未启用

@app.get("/", include_in_schema=False)
def root():
    return FileResponse(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                     'static', '人事系统控制台.html'))

app.mount('/static', StaticFiles(directory='static'), name='static')
create_tables()

if __name__ == '__main__':
    uvicorn.run(f'{os.path.basename(__file__).split('.')[0]}:app',
                host='localhost', port=8000, reload=False)
```

| 项 | 值 |
|---|---|
| 启动命令 | `python main.py`（**须在项目根目录**，因 `StaticFiles(directory='static')` 为相对路径） |
| 监听地址 | `localhost:8000` |
| 热重载 | 关闭（`reload=False`） |
| 建表 | 启动时由 `create_tables()` 执行 |
| 根路径 | `GET /` 直接返回 `static/人事系统控制台.html`（同源、不重定向） |
| 前端页面 | `http://localhost:8000/` 或 `/static/人事系统控制台.html` |
| 交互式文档 | `/docs`、`/openapi.json` |

## 7. 快速开始

| 步骤 | 操作 | 说明 |
|---|---|---|
| 1 | 准备 Python 3.12+ 与 MySQL | 本机 `fbb` 环境（3.14）已验证；库 `zhilian` / `utf8mb4` |
| 2 | 核对 `.env` 的 7 个配置项 | 确保 `DB_URL` 可连本机 MySQL |
| 3 | 准备依赖 | 建议复用已验证环境；`requirements.txt` 含 `file://` 本机路径 |
| 4 | 在项目根目录执行 `python main.py` | 启动即 `create_tables()` 建表 |
| 5 | 访问 `http://localhost:8000/` | 打开 OA 控制台；`/docs` 查看交互式 API 文档 |
| 6 | 可选：执行自动化测试 | 服务启动后运行 `python tests/run_tests.py` |

## 8. 数据库与数据准备

| 文件 | 用途 |
|---|---|
| `docs/zhilian_建表及数据.sql` | 完整重建：`CREATE DATABASE/USE` + 反依赖 `DROP` + 5 张 `CREATE TABLE` + 5 段初始 `INSERT` + 核对 `SELECT` |
| `docs/重置数据.sql` | 多人测试污染数据后恢复初始快照：`DELETE` 反依赖顺序 → `ALTER TABLE ... AUTO_INCREMENT=1` → 重灌 5 段 `INSERT` → 核对行数与自增 |

初始数据实测：`dept 24 / role 25 / emp 60 / salary 140 / attendance 200` 行，主键 1~N 连续，6 个外键，自增计数器 `25/26/61/141/201`。

## 9. 测试

`tests/run_tests.py` 为自动化测试入口（服务启动后运行，支持 `--quick`、`--no-cleanup`），日志统一经 `tools/log.py` 的 `configure_test_report()` 输出到 `tests/logs/`。最近一次全量结果：**33 个用例 / 161 个检查点 / 161 PASS / 0 失败**，覆盖部门、角色、员工、薪资、考勤、报表与看板、压力测试，运行结束自动清理测试数据。

## 10. 已知问题与待确认项

| 编号 | 位置 | 现状 | 状态 |
|---|---|---|---|
| 1 | `main.py` | f-string 单引号嵌套需 Python 3.12+；CORS `allow_origins=["*"] + allow_credentials=True` 适合本地演示，生产需收紧 | 待确认（部署版本 / 生产配置） |
| 2 | `main.py` | `StaticFiles(directory='static')` 为相对路径，须从项目根目录启动 | 设计如此 |
| 3 | `api/root_api.py` | 文件保留但 `main.py` 中 `import` / `include_router` 两行被注释，首页由 `main.py` 的 `root()` 承担 | 设计如此 |
| 4 | `Dao/repositories.py` | 6 组 ABC 接口与实现类已就位，但路由仍直接调用 `xxx_dao` 函数，未切换到实现类注入 | 设计如此 |
| 5 | 考勤状态口径 | 请求枚举 `AttendanceStatus` 仅「正常/迟到/缺勤」，`ANOMALY_STATUS` 与看板汇总含「早退」，库中亦有「早退」记录；因此「早退」可由数据库/更正接口产生，但不作为录入口径 | 口径差异（已记录） |
| 6 | `schema/resp/attendance_resp.py`、`kanban_resp.py` | 空模型 / 英文键模型，均未被路由引用（考勤与看板直接返回字典） | 设计如此 |
| 7 | `requirements.txt` | UTF-16LE + 本机 `file://` 绝对路径，跨机器不可直接安装 | 待确认 |
| 8 | 全局 | 鉴权、健康检查、监控告警、生产进程管理 | 待确认 |

## 11. 文档索引

| 文档 | 路径 | 内容 |
|---|---|---|
| 项目说明 | `README.md`（本文件） | 用途、功能、目录、配置、运行、测试 |
| 接口文档 | `docs/接口文档.md` | 29 个接口的路径、参数、响应、业务码、示例 |
| 数据库设计文档 | `docs/数据库设计文档.md` | 表关系、ER 图、数据字典、约束与索引 |
| 系统架构与分层设计文档 | `docs/系统架构与分层设计文档.md` | 分层、调用关系、依赖注入、关键设计 |
| 环境与部署文档 | `docs/环境与部署文档.md` | 依赖环境、配置、部署/启动/停止、常见问题 |
| ER 图 | `docs/智联人事系统_ER图.png` | 5 张表 / 6 组外键的实体关系图 |
| 建表及数据 | `docs/zhilian_建表及数据.sql` | 完整建表 + 初始数据 |
| 数据重置 | `docs/重置数据.sql` | 恢复初始数据快照 |
