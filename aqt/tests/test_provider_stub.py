from __future__ import annotations

from datetime import datetime, timezone

from aqt.config.settings import Settings
from aqt.core.protocols import Timeframe
from aqt.providers.stub_provider import StubProvider
from aqt.services.data_service import DataService
from aqt.storage.models import Base
from aqt.storage.repository import BarsRepository
from aqt.storage.session import SessionManager

UTC = timezone.utc


def test_stub_provider_flow(tmp_path):
    db_url = f"sqlite:///{tmp_path}/t.db"
    sm = SessionManager(db_url)
    Base.metadata.create_all(sm.engine)

    settings = Settings(default_provider="stub", database_url=db_url, use_trading_calendar=False)
    with sm.session_scope() as ses:
        repo = BarsRepository(ses)
        svc = DataService(repo, settings)

        # Stub 每 3 个点丢 1 个点，制造缺口
        # 通过 monkeypatch 替换 registry 也可以，这里直接实例化后 monkeypatch _get_adapter
        svc._get_adapter = lambda _: StubProvider(drop_every_n=3)  # type: ignore

        start = datetime(2024, 1, 1, 0, 0, tzinfo=UTC)
        end = datetime(2024, 1, 10, 23, 59, tzinfo=UTC)

        df = svc.get_bars("600000.SH", Timeframe.DAY, start, end, provider="stub", return_df=True)
        # 期望 10 天
        assert len(df) == 10
        # 存在缺口占位
        assert df["is_missing_proxy"].any()

        # 再次调用应为增量/幂等，条数不变
        df2 = svc.get_bars("600000.SH", Timeframe.DAY, start, end, provider="stub", return_df=True)
        assert len(df2) == 10
