from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from typing import Iterable, Generator

from .protocols import Timeframe

CN_TZ = ZoneInfo("Asia/Shanghai")
UTC = timezone.utc


def normalize_symbol(symbol: str) -> str:
    """
    统一证券代码格式：
    - 输入可为 '600000.SH', 'sh600000', '600000' 等
    - 输出为 '600000.SH' 或 '000001.SZ'
    简化规则：长度 6 + 后缀（SH/SZ）；若缺后缀，通过首位判断：
      6 开头 -> 上交所 .SH
      0/3 开头 -> 深交所 .SZ
    """
    s = symbol.strip().upper()
    if s.endswith(".SH") or s.endswith(".SZ"):
        return s
    if s.startswith("SH") or s.startswith("SZ"):
        code = s[2:]
        suffix = ".SH" if s.startswith("SH") else ".SZ"
        return f"{code}.{suffix[1:]}"
    # 无后缀，基于首位猜测
    if len(s) >= 6 and s[:1] == "6":
        return f"{s[:6]}.SH"
    return f"{s[:6]}.SZ"


def timeframe_to_timedelta(tf: Timeframe) -> timedelta:
    """周期对应的自然时间跨度（用于步进）；分钟周期用于估算 gap，日/周/月见注释。"""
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
        # 月/季/年较特殊，这里仅用于“估算连续性阈值”，非精确序列生成
        return timedelta(days=31)
    if tf == Timeframe.QUARTER:
        return timedelta(days=92)
    if tf == Timeframe.YEAR:
        return timedelta(days=366)
    raise ValueError(f"未知 Timeframe: {tf}")


def local_to_utc(dt: datetime) -> datetime:
    """将本地(Asia/Shanghai)时间理解为本地时间点并转换为 UTC。"""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=CN_TZ)
    return dt.astimezone(UTC)


def utc_to_local(dt: datetime) -> datetime:
    """UTC -> 本地(Asia/Shanghai)。"""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(CN_TZ)


def chunk_by_points(ts_iter: Iterable[datetime], max_points: int) -> Generator[list[datetime], None, None]:
    """
    将时间点序列按“最大点数”切分成若干段，便于分段请求 provider。
    """
    buf: list[datetime] = []
    for t in ts_iter:
        buf.append(t)
        if len(buf) >= max_points:
            yield buf
            buf = []
    if buf:
        yield buf
