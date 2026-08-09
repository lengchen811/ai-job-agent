"""数据库引擎与会话管理。默认 SQLite，可通过 DATABASE_URL 切换 MySQL。"""
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import StaticPool

from .config import get_settings

settings = get_settings()

connect_args = {}
pool_kwargs = {}
if settings.database_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}
    if settings.database_url == "sqlite:///:memory:":
        # 内存库需共享同一个连接，否则每个 session 拿到的是独立空库
        pool_kwargs = {"poolclass": StaticPool}

engine = create_engine(
    settings.database_url, connect_args=connect_args, pool_pre_ping=True, **pool_kwargs
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    """FastAPI 依赖：提供一个会话。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()