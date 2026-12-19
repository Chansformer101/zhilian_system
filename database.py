from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from tools.settings import settings

engine = create_engine(settings.DB_URL, pool_size=10)


class Base(DeclarativeBase):
    """
    基类，所有模型类的父类。
    :author: 方碧波
    """
    ...


def get_db():
    """
    获取数据库会话（依赖注入使用）。
    为每个请求创建一个独立的会话，在请求结束后自动关闭。
    :yield: 返回数据库会话对象
    :author: 方碧波
    """
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db = Session()
    try:
        yield db
    finally:
        db.close()


def create_tables():
    """
    创建所有的表。
    :author: 方碧波
    :return:
    """
    Base.metadata.create_all(engine)
