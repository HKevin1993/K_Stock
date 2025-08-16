from __future__ import annotations

import logging
from datetime import datetime, timedelta, time
from typing import Iterable, List, Set
from zoneinfo import ZoneInfo

import pandas as pd

from ..core.protocols import Timeframe
from ..core.utils import UTC, CN_TZ

log = logging.getLogger(__name__)


def _expected_closes_local(tf: Timeframe, start_local: datetime, end_local: datetime, use_trading_calendar: bool) -> List[datetime]:
    """
    生成“本地时区(Asia/Shanghai)”下的**收盘时间点序列**。
    约定：
    - timestamp 表示该周期“结束时刻”
    - 日线：15:00（简化）
    - 周线：周五 15:00（若节假日/停牌导致无交易，则该周无点；如未启用交易日历，则仍按自然周）
    - 月线：月末最后一个自然日的 15:00（未启用交易日历时）
    - 分钟线：分钟级连续（如未启用交易日历，不剔除午休/节假日）；启用交易日历则 09:30-11:30 与 13:00-15:00
    """
    out: list[datetime] = []
    cur = start_local

    # 对齐到周期边界（简单对齐，避免复杂对齐逻辑使示例过重）
    def align_day(d: datetime) -> datetime:
        return datetime(d.year, d.month, d.day, 15, 0, tzinfo=CN_TZ)

    if tf in (Timeframe.YEAR, Timeframe.QUARTER, Timeframe.MONTH, Timeframe.WEEK, Timeframe.DAY):
        # 自然时间步进（简化）
        while cur <= end_local:
            if tf == Timeframe.DAY:
                ts = align_day(cur)
                out.append(ts)
                cur += timedelta(days=1)
            elif tf == Timeframe.WEEK:
                # 每周五
                w = cur + timedelta(days=(4 - cur.weekday()) % 7)
                ts = align_day(w)
                if ts >= start_local and ts <= end_local:
                    out.append(ts)
                cur = datetime(ts.year, ts.month, ts.day, 15, 0, tzinfo=CN_TZ) + timedelta(days=1)
            elif tf == Timeframe.MONTH:
                # 月末自然日
                if cur.month == 12:
                    next_m = datetime(cur.year + 1, 1, 1, tzinfo=CN_TZ)
                else:
                    next_m = datetime(cur.year, cur.month + 1, 1, tzinfo=CN_TZ)
                last_day = next_m - timedelta(days=1)
                ts = align_day(last_day)
                if ts >= start_local and ts <= end_local:
                    out.append(ts)
                cur = next_m
            elif tf == Timeframe.QUARTER:
                # 季末：3/6/9/12月末
                month = ((cur.month - 1) // 3 + 1) * 3
                if month == 12:
                    next_q = datetime(cur.year + 1, 1, 1, tzinfo=CN_TZ)
                else:
                    next_q = datetime(cur.year, month + 1, 1, tzinfo=CN_TZ)
                last_day = next_q - timedelta(days=1)
                ts = align_day(last_day)
                if ts >= start_local and ts <= end_local:
                    out.append(ts)
                cur = next_q
            elif tf == Timeframe.YEAR:
                next_y = datetime(cur.year + 1, 1, 1, tzinfo=CN_TZ)
                last_day = next_y - timedelta(days=1)
                ts = align_day(last_day)
                if ts >= start_local and ts <= end_local:
                    out.append(ts)
                cur = next_y
    else:
        # 分钟线：未启用交易日历 -> 自然分钟步进；启用 -> 简化的交易时段
        step = {
            Timeframe.MIN1: timedelta(minutes=1),
            Timeframe.MIN30: timedelta(minutes=30),
            Timeframe.MIN60: timedelta(hours=1),
        }[tf]
        if not use_trading_calendar:
            log.warning("未启用交易日历：分钟级将按自然时间生成，可能包含非交易时段。")
            cur = cur.replace(second=0, microsecond=0)
            while cur <= end_local:
                out.append(cur)
                cur += step
        else:
            # 简化的 A 股交易时段：09:30-11:30, 13:00-15:00
            am_start, am_end = time(9, 30), time(11, 30)
            pm_start, pm_end = time(13, 0), time(15, 0)
            cur = cur.replace(second=0, microsecond=0)
            while cur <= end_local:
                # 仅工作日
                if cur.weekday() < 5:
                    for seg in [(am_start, am_end), (pm_start, pm_end)]:
                        # 对该段进行步进
                        sdt = datetime(cur.year, cur.month, cur.day, seg[0].hour, seg[0].minute, tzinfo=CN_TZ)
                        edt = datetime(cur.year, cur.month, cur.day, seg[1].hour, seg[1].minute, tzinfo=CN_TZ)
                        t = max(cur, sdt)
                        while t <= edt and t <= end_local:
                            out.append(t)
                            t += step
                cur = (cur + timedelta(days=1)).replace(hour=0, minute=0)
    return out


def expected_utc_closes(
    timeframe: Timeframe,
    start: datetime,
    end: datetime,
    use_trading_calendar: bool,
) -> list[datetime]:
    """
    生成 **UTC** 下的预期“收盘时刻”序列。
    - 输入 start/end 视为 UTC（服务层保证）
    - 返回一系列 UTC 时间戳
    """
    start_local = start.astimezone(CN_TZ)
    end_local = end.astimezone(CN_TZ)
    local_points = _expected_closes_local(timeframe, start_local, end_local, use_trading_calendar)
    return [p.astimezone(UTC) for p in local_points]


def compute_gaps(existing_ts: Iterable[datetime], expected_ts: Iterable[datetime]) -> list[tuple[datetime, datetime]]:
    """
    基于“期望时间点 - 已有时间点集合”，识别缺口段（连续缺失的 [start, end]）。
    - 输入均为 UTC 时间戳
    """
    exp = list(sorted(expected_ts))
    exist = set(existing_ts)
    gaps: list[tuple[datetime, datetime]] = []
    cur_gap_start = None

    for t in exp:
        if t not in exist:
            if cur_gap_start is None:
                cur_gap_start = t
        else:
            if cur_gap_start is not None:
                gaps.append((cur_gap_start, t))
                cur_gap_start = None
    if cur_gap_start is not None:
        gaps.append((cur_gap_start, exp[-1]))

    return gaps
