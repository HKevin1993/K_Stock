from __future__ import annotations

import logging
from datetime import datetime, timezone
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
    import akshare as ak  # type: ignore
    _AK_AVAILABLE = True
except Exception as e:  # pragma: no cover - 测试环境通常未安装
    _AK_AVAILABLE = False
    _AK_IMPORT_ERROR = e


class AkshareAdapter(ProviderAdapter):
    """
    AKShare 适配器（简化实现）：
    - 出于可移植性，示例中仅给出结构与日志，并在未安装时抛出 ProviderNotAvailableError
    - 若需要真实请求，请根据 AKShare 文档完成: 不同周期接口 + 字段映射 + 时区对齐
    """
    name = "akshare"

    def to_provider_symbol(self, symbol: str) -> str:
        s = normalize_symbol(symbol)
        # akshare 常见股票代码格式如 "sh600000"/"sz000001"，此处演示转换
        code, suf = s.split(".")
        prefix = "sh" if suf == "SH" else "sz"
        return f"{prefix}{code}"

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
        if not _AK_AVAILABLE:
            # 未安装时给出清晰错误
            raise ProviderNotAvailableError(f"akshare 未安装: {_AK_IMPORT_ERROR}")

        # ==== 以下为占位逻辑 ====
        # 真实项目中，请按 AKShare 实际接口对接，并将结果统一为 Bar。
        # 这里为了保证仓库可运行，我们不发起真实网络请求，仅给提示。
        raise UnsupportedTimeframeError(
            f"示例适配器未实现 AKShare 周期 {timeframe} 的真实拉取。"
        )
