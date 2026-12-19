"""只读数据库连接。与 database.py 的读写账号分开，不建表、不写入。"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker

from tools.settings import settings

QUERY_TIMEOUT_MS = 5000


def _require_readonly_account() -> None:
    if not settings.AI_DB_USER or not settings.AI_DB_PASSWORD:
        raise RuntimeError("未配置只读数据库账号")


def _readonly_url() -> URL:
    _require_readonly_account()
    return URL.create(
        drivername="mysql+pymysql",
        username=settings.AI_DB_USER,
        password=settings.AI_DB_PASSWORD,
        host=settings.DB_HOST,
        port=int(settings.DB_PORT),
        database=settings.DB_NAME,
        query={"charset": settings.DB_CHARSET},
    )


def _build_engine():
    engine = create_engine(
        _readonly_url(),
        pool_size=5,
        pool_pre_ping=True,
    )

    @event.listens_for(engine, "connect")
    def _set_readonly(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("SET SESSION TRANSACTION READ ONLY")
            cursor.execute(f"SET SESSION MAX_EXECUTION_TIME={QUERY_TIMEOUT_MS}")
        finally:
            cursor.close()

    return engine


_engine = None
_session_factory = None


def _session_factory_or_create():
    global _engine, _session_factory
    if _session_factory is None:
        _engine = _build_engine()
        _session_factory = sessionmaker(bind=_engine, autocommit=False, autoflush=False)
    return _session_factory


@contextmanager
def ai_session() -> Iterator[Session]:
    """打开只读会话。连接建立时已设置只读事务和查询超时。"""
    factory = _session_factory_or_create()
    db = factory()
    try:
        db.execute(text("SET SESSION TRANSACTION READ ONLY"))
        db.execute(text(f"SET SESSION MAX_EXECUTION_TIME={QUERY_TIMEOUT_MS}"))
        yield db
    finally:
        db.close()
