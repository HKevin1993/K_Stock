from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import DateTime, Float, Integer, String, UniqueConstraint, Index, func


class Base(DeclarativeBase):
    pass


class BarORM(Base):
    """
    bars 表定义（强制）：
    - 唯一约束: (symbol, timeframe, ts)
    - ts 存储 UTC（timezone=True 在 SQLite 上不强制，但语义保持）
    """
    __tablename__ = "bars"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(16), nullable=False)
    timeframe: Mapped[str] = mapped_column(String(16), nullable=False)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    open: Mapped[float] = mapped_column(Float, nullable=False)
    high: Mapped[float] = mapped_column(Float, nullable=False)
    low: Mapped[float] = mapped_column(Float, nullable=False)
    close: Mapped[float] = mapped_column(Float, nullable=False)
    volume: Mapped[float] = mapped_column(Float, nullable=False)
    turnover: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    ingest_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        UniqueConstraint("symbol", "timeframe", "ts", name="uq_symbol_tf_ts"),
        Index("idx_symbol_tf_ts", "symbol", "timeframe", "ts"),
        Index("idx_symbol_tf", "symbol", "timeframe"),
    )
