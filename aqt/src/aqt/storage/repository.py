from __future__ import annotations

import logging
from datetime import datetime
from typing import Iterable, List, Sequence, Tuple

from sqlalchemy import select, and_, func
from sqlalchemy.orm import Session
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.dialects.postgresql import insert as pg_insert

from ..core.protocols import Bar, Timeframe
from ..core.utils import UTC, timeframe_to_timedelta
from .models import BarORM

log = logging.getLogger(__name__)


class BarsRepository:
    """
    仓储层：
    - get_range: 查询一段时间内的 Bar
    - upsert_many: 利用数据库原生 upsert 实现幂等写入
    - existing_time_spans: 粗略计算已覆盖的连续片段（基于时间序列连续性阈值）
    """

    def __init__(self, session: Session) -> None:
        self.session = session
        self.dialect = session.bind.dialect.name if session.bind else "sqlite"

    def get_range(
        self,
        symbol: str,
        timeframe: Timeframe,
        start: datetime,
        end: datetime,
    ) -> list[Bar]:
        stmt = (
            select(BarORM)
            .where(
                and_(
                    BarORM.symbol == symbol,
                    BarORM.timeframe == timeframe.value,
                    BarORM.ts >= start,
                    BarORM.ts <= end,
                )
            )
            .order_by(BarORM.ts.asc())
        )
        rows = self.session.execute(stmt).scalars().all()
        return [
            Bar(
                symbol=r.symbol,
                timeframe=Timeframe(r.timeframe),
                ts=r.ts.astimezone(UTC) if r.ts.tzinfo else r.ts.replace(tzinfo=UTC),
                open=r.open,
                high=r.high,
                low=r.low,
                close=r.close,
                volume=r.volume,
                turnover=r.turnover,
                provider=r.provider,
                raw=None,
            )
            for r in rows
        ]

    def upsert_many(self, bars: Iterable[Bar]) -> None:
        """
        幂等写入：
        - 利用 SQLite/PostgreSQL 的 on_conflict/on_conflict_do_update
        - 冲突策略：以“最新 ingest_time”替换（近似），这里采用覆盖写入
        """
        items = []
        for b in bars:
            items.append(
                dict(
                    symbol=b.symbol,
                    timeframe=b.timeframe.value,
                    ts=b.ts,
                    open=b.open,
                    high=b.high,
                    low=b.low,
                    close=b.close,
                    volume=float(b.volume),
                    turnover=b.turnover,
                    provider=b.provider,
                )
            )
        if not items:
            return

        if self.dialect == "postgresql":
            stmt = pg_insert(BarORM).values(items)
            stmt = stmt.on_conflict_do_update(
                index_elements=["symbol", "timeframe", "ts"],
                set_={
                    "open": stmt.excluded.open,
                    "high": stmt.excluded.high,
                    "low": stmt.excluded.low,
                    "close": stmt.excluded.close,
                    "volume": stmt.excluded.volume,
                    "turnover": stmt.excluded.turnover,
                    "provider": stmt.excluded.provider,
                    "ingest_time": func.now(),
                },
            )
            self.session.execute(stmt)
        else:
            # 默认 SQLite
            stmt = sqlite_insert(BarORM).values(items)
            stmt = stmt.on_conflict_do_update(
                index_elements=["symbol", "timeframe", "ts"],
                set_={
                    "open": stmt.excluded.open,
                    "high": stmt.excluded.high,
                    "low": stmt.excluded.low,
                    "close": stmt.excluded.close,
                    "volume": stmt.excluded.volume,
                    "turnover": stmt.excluded.turnover,
                    "provider": stmt.excluded.provider,
                    "ingest_time": func.now(),
                },
            )
            self.session.execute(stmt)

    def existing_time_spans(
        self,
        symbol: str,
        timeframe: Timeframe,
        start: datetime,
        end: datetime,
    ) -> list[tuple[datetime, datetime]]:
        """
        从库中计算已覆盖的连续片段（仅基于时间间隔阈值估算）
        - 用于优化缺口请求（可选）
        """
        stmt = (
            select(BarORM.ts)
            .where(
                and_(
                    BarORM.symbol == symbol,
                    BarORM.timeframe == timeframe.value,
                    BarORM.ts >= start,
                    BarORM.ts <= end,
                )
            )
            .order_by(BarORM.ts.asc())
        )
        ts_list = [t for (t,) in self.session.execute(stmt).all()]
        if not ts_list:
            return []

        # 连续性阈值：1.5 * 周期步长（分钟周期更可靠；月/季/年仅用于粗略）
        thr = timeframe_to_timedelta(timeframe) * 1.5
        spans: list[tuple[datetime, datetime]] = []
        s = ts_list[0]
        p = s
        for t in ts_list[1:]:
            if t - p > thr:
                spans.append((s, p))
                s = t
            p = t
        spans.append((s, p))
        return spans
