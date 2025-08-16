from __future__ import annotations

from datetime import datetime, timezone

from aqt.services.gap import expected_utc_closes, compute_gaps
from aqt.core.protocols import Timeframe

UTC = timezone.utc


def test_expected_and_gaps_day_simple():
    start = datetime(2024, 1, 1, 0, 0, tzinfo=UTC)
    end = datetime(2024, 1, 5, 23, 59, tzinfo=UTC)

    expected = expected_utc_closes(Timeframe.DAY, start, end, use_trading_calendar=False)
    # 1~5 共 5 个收盘点
    assert len(expected) == 5

    # 模拟已有 1,2,5
    exist = {expected[0], expected[1], expected[4]}
    gaps = compute_gaps(exist, expected)
    # 缺口段应为 [第3天] 与 [第4天] 合并为一个连续段
    assert len(gaps) == 1
    g0 = gaps[0]
    assert g0[0] == expected[2]
    assert g0[1] == expected[4]
