from __future__ import annotations

import logging
from datetime import datetime
from typing import Iterable, Optional

from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from ..core.protocols import (
    ProviderAdapter,
    Timeframe,
    Bar,
    UnsupportedTimeframeError,
    ProviderNotAvailableError,
)
from ..core.utils import normalize_symbol

log = logging.getLogger(__name__)

try:
    import tushare as ts  # type: ignore
    _TS_AVAILABLE = True
except Exception as e:  # pragma: no cover
    _TS_AVAILABLE = False
    _TS_IMPORT_ERROR = e


class TushareAdapter(ProviderAdapter):
    name = "tushare"

    def __init__(self, token: Optional[str] = None) -> None:
        self._token = token
        if _TS_AVAILABLE and token:
            ts.set_token(token)

    def to_provider_symbol(self, symbol: str) -> str:
        # TuShare 日常格式通常为 '600000.SH' 形式即可
        return normalize_symbol(symbol)

    @retry(
        retry=retry_if_exception_type((ConnectionError, TimeoutError)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        reraise=True,
    )
    def fetch_bars(
        self,
        symbol: str,
        timeframe: Timeframe,
        start: datetime,
        end: datetime,
    ) -> Iterable[Bar]:
        if not _TS_AVAILABLE:
            raise ProviderNotAvailableError(f"tushare 未安装: {_TS_IMPORT_ERROR}")

        # 同 AKShare，占位。真实实现需调用 pro.bar, pro.daily, pro.weekly 等，并完成字段与时区对齐
        raise UnsupportedTimeframeError(
            f"示例适配器未实现 TuShare 周期 {timeframe} 的真实拉取。"
        )
