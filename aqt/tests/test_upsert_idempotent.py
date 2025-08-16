from __future__ import annotations

from datetime import datetime, timezone, timedelta

from sqlalchemy.orm import Session

from aqt.core.protocols import Bar, Timeframe
from aqt.storage.session import SessionManager
from aqt.storage.models import Base
from aqt.storage.repository import BarsRepository

UTC = timezone.utc


def test_upsert_idempotent_sqlite(tmp_path):
    db_url = f"sqlite:///{tmp_path}/t.db"
    sm = SessionManager(db_url)
    Base.metadata.create_all(sm.engine)

    with sm.session_scope() as ses:
        repo = BarsRepository(ses)
        bars = []
        for i in range(3):
            ts = datetime(2024, 1, 1, 0, 0, tzinfo=UTC) + timedelta(days=i)
            bars.append(
                Bar(
                    symbol="600000.SH",
                    timeframe=Timeframe.DAY,
                    ts=ts,
                    open=10 + i,
                    high=10.2 + i,
                    low=9.8 + i,
                    close=10.1 + i,
                    volume=1000 + i,
                    turnover=10000 + i,
                    provider="stub",
                    raw=None,
                )
            )
        # 首次写入
        repo.upsert_many(bars)
        # 重复写入
        repo.upsert_many(bars)

        got = repo.get_range("600000.SH", Timeframe.DAY, bars[0].ts, bars[-1].ts)
        assert len(got) == 3
