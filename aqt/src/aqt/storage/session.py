from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator, Optional

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker


class SessionManager:
    """
    统一管理 SQLAlchemy Engine / Session
    - 生产中建议复用 Engine
    """

    def __init__(self, database_url: str, echo: bool = False, future: bool = True) -> None:
        self.engine: Engine = create_engine(database_url, echo=echo, future=future)
        self.SessionLocal = sessionmaker(bind=self.engine, expire_on_commit=False, class_=Session)

    @contextmanager
    def session_scope(self) -> Iterator[Session]:
        """上下文管理，自动提交/回滚/关闭。"""
        session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
