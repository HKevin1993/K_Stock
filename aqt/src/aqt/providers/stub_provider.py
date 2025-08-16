from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Iterable, List, Optional, Set

from ..core.protocols import ProviderAdapter, Timeframe, Bar
from ..core.utils import normalize_symbol

log = logging.getLogger(__name__)
UTC = timezone.utc


class StubProvider(ProviderAdapter):
    """
    Stub 数据源：用于测试/演示
    - 生成“合成”的 K 线数据（正弦/线性走向），并可配置丢点以模拟停牌/节假日导致的缺口
    """
    name = "stub"

    def __init__(
        self,
        drop_every_n: Optional[int] = None,  # 每 N 个点丢 1 点，模拟数据缺口
        base_price: float = 10.0,
    ) -> None:
        self.drop_every_n = drop_every_n
        self.base_price = base_price

    def to_provider_symbol(self, symbol: str) -> str:
        return normalize_symbol(symbol)

    def _step(self, tf: Timeframe) -> timedelta:
        if tf == Timeframe.MIN1:
            return timedelta(minutes=1)
        if tf == Timeframe.MIN30:
            return timedelta(minutes=30)
        if tf == Timeframe.MIN60:
            return timedelta(hours=1)
        if tf == Timeframe.DAY:
            return timedelta(days=1)
        if tf == Timeframe.WEEK:
            return timedelta(weeks=1)
        if tf == Timeframe.MONTH:
            return timedelta(days=30)
        if tf == Timeframe.QUARTER:
            return timedelta(days=90)
        if tf == Timeframe.YEAR:
            return timedelta(days=365)
        raise ValueError(tf)

    def fetch_bars(
        self,
        symbol: str,
        timeframe: Timeframe,
        start: datetime,
        end: datetime,
    ) -> Iterable[Bar]:
        s = start.astimezone(UTC)
        e = end.astimezone(UTC)
        step = self._step(timeframe)

        out: List[Bar] = []
        i = 0
        ts = s
        while ts <= e:
            i += 1
            if self.drop_every_n and (i % self.drop_every_n == 0):
                # 丢弃该点，模拟缺口
                ts += step
                continue
            # 简单线性/波动生成
            base = self.base_price + (i % 10) * 0.1
            o = base
            c = base * (1 + ((i % 5) - 2) * 0.001)
            h = max(o, c) * 1.002
            l = min(o, c) * 0.998
            vol = 1_000 + (i % 100)
            out.append(
                Bar(
                    symbol=normalize_symbol(symbol),
                    timeframe=timeframe,
                    ts=ts.replace(tzinfo=UTC),
                    open=float(o),
                    high=float(h),
                    low=float(l),
                    close=float(c),
                    volume=vol,
                    turnover=float(vol) * ((o + c) / 2.0),
                    provider=self.name,
                    raw=None,
                )
            )
            ts += step
        log.debug("StubProvider 生成 %d 条 bars（可能包含已丢弃点）", len(out))
        return out
