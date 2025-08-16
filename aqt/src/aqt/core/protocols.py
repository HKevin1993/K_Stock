from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Iterable, Protocol, runtime_checkable, Optional, Dict, Any


class Timeframe(str, Enum):
    """
    标准化周期定义（必须）：支持年/季/月/周/日/分钟
    约定：时间戳 ts 表示 “该周期的收盘/结束时刻（本地时区）对应的 UTC 时间”。
    """
    YEAR = "YEAR"
    QUARTER = "QUARTER"
    MONTH = "MONTH"
    WEEK = "WEEK"
    DAY = "DAY"
    MIN60 = "MIN60"
    MIN30 = "MIN30"
    MIN1 = "MIN1"


EXCHANGE_TZ = "Asia/Shanghai"  # 记录交易所本地时区（用于 I/O 展示）
UTC = timezone.utc


@dataclass(slots=True)
class Bar:
    """
    统一 K 线数据结构（强制）：
    - 所有时间戳 ts **统一存储为 UTC**（且代表该周期的“收盘/结束”时间）
    - symbol 规范：`600000.SH`、`000001.SZ`（适配器负责转换为各自供应商的内部代码）
    - raw 字段保留原始字段（可选），便于数据追溯
    """
    symbol: str
    timeframe: Timeframe
    ts: datetime  # UTC
    open: float
    high: float
    low: float
    close: float
    volume: float | int
    turnover: Optional[float]
    provider: str
    raw: Optional[Dict[str, Any]] = field(default=None)

    def __post_init__(self) -> None:
        # 校验时间戳必须是 UTC（tzinfo = UTC）
        if self.ts.tzinfo is None or self.ts.tzinfo.utcoffset(self.ts) is None:
            raise ValueError("Bar.ts 必须带有 tzinfo=UTC")
        if self.ts.tzinfo != UTC:
            # 统一转换为 UTC
            self.ts = self.ts.astimezone(UTC)
        # 基本数值校验
        if self.high < self.low:
            raise ValueError("high < low 数据非法")
        # OHLC 基本范围校验
        for v in [self.open, self.high, self.low, self.close]:
            if v < 0:
                raise ValueError("OHLC 不应为负数")

    def to_dict(self) -> dict:
        """用于持久化/序列化的字典视图（不含 raw）。"""
        d = asdict(self).copy()
        d.pop("raw", None)
        return d


# 适配器异常体系
class ProviderError(Exception):
    """数据源通用错误基类"""


class UnsupportedTimeframeError(ProviderError):
    """数据源不支持目标周期"""


class UnsupportedMarketError(ProviderError):
    """数据源不支持目标市场/证券代码"""


class ProviderNotAvailableError(ProviderError):
    """依赖库未安装或网络不可用等"""


class RateLimitError(ProviderError):
    """速率限制触发"""


@runtime_checkable
class ProviderAdapter(Protocol):
    """
    数据转换协议（强制）：
    - 适配器需负责：代码映射、字段映射、时区/频率对齐
    - 严格返回统一的 Bar（UTC ts）
    """

    name: str

    def to_provider_symbol(self, symbol: str) -> str:
        """将标准 symbol（如 600000.SH）映射为 provider 内部代码。"""

    def fetch_bars(
        self,
        symbol: str,
        timeframe: Timeframe,
        start: datetime,
        end: datetime,
    ) -> Iterable[Bar]:
        """
        核心获取接口：
        - 输入 start/end 为 UTC 时间（服务层保证）
        - 返回严格的 Bar 序列（UTC ts）
        - 适配器内部完成周期/字段/时区对齐；需处理网络重试/限速
        """
