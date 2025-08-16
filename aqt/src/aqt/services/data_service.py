from __future__ import annotations

import logging
from dataclasses import asdict
from datetime import datetime
from typing import Iterable, List, Optional

import pandas as pd
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from ..config.settings import Settings
from ..core.protocols import Bar, ProviderAdapter, Timeframe
from ..core.utils import normalize_symbol, chunk_by_points, UTC
from ..providers.base import ProviderRegistry
from ..storage.repository import BarsRepository
from .gap import expected_utc_closes, compute_gaps

log = logging.getLogger(__name__)


class DataService:
    """
    数据服务：串起“查库 → 缺口 → 请求 → 写库 → 再查 → 合并返回”
    - 该服务对外隐藏 provider/存储细节，暴露统一接口
    """

    def __init__(self, repo: BarsRepository, settings: Settings) -> None:
        self.repo = repo
        self.settings = settings

    def _get_adapter(self, provider: str) -> ProviderAdapter:
        if provider == "tushare":
            # 需要 token 的 provider，可以在 Registry 返回工厂时闭包携带 token
            from ..providers.tushare_adapter import TushareAdapter

            return TushareAdapter(token=self.settings.tushare_token)
        return ProviderRegistry.get(provider)

    def get_bars(
        self,
        symbol: str,
        timeframe: Timeframe,
        start: datetime,
        end: datetime,
        provider: Optional[str] = None,
        fill_calendar: bool = True,
        return_df: bool = True,
    ):
        """
        主要流程：
        1) 规范 symbol；将 start/end 视为 UTC（在 CLI/上层统一转换）
        2) 先查库（已有数据）
        3) 生成期望时间序列，计算缺口段
        4) 对每个缺口段分段请求 provider，批量 upsert
        5) 再查库，按需填充日历并返回 DataFrame 或 Bar 列表
        """
        provider = provider or self.settings.default_provider
        symbol = normalize_symbol(symbol)
        start = start.astimezone(UTC)
        end = end.astimezone(UTC)

        log.info(
            "获取 K 线：symbol=%s timeframe=%s start=%s end=%s provider=%s",
            symbol,
            timeframe.value,
            start.isoformat(),
            end.isoformat(),
            provider,
        )

        # 先查库
        existing_bars = self.repo.get_range(symbol, timeframe, start, end)
        existing_ts = [b.ts for b in existing_bars]
        log.debug("命中缓存条数: %d", len(existing_bars))

        # 期望序列 + 缺口
        expected_ts = expected_utc_closes(timeframe, start, end, self.settings.use_trading_calendar)
        gaps = compute_gaps(existing_ts, expected_ts)
        log.info("识别缺口段数: %d", len(gaps))
        for s, e in gaps:
            log.debug("缺口段: %s ~ %s", s.isoformat(), e.isoformat())

        # 缺口增量拉取
        if gaps:
            adapter = self._get_adapter(provider)
            for (g_s, g_e) in gaps:
                # 对缺口段再细分为“最大点数”批次，避免接口/内存压力
                # 这里按 expected_ts 的顺序切片
                sub_ts = [t for t in expected_ts if g_s <= t <= g_e]
                for chunk in chunk_by_points(sub_ts, self.settings.chunk_max_points):
                    if not chunk:
                        continue
                    sub_start, sub_end = chunk[0], chunk[-1]
                    log.info("请求 provider: %s  子段 %s ~ %s 点数=%d", adapter.name, sub_start, sub_end, len(chunk))
                    # 实际请求
                    fetched = adapter.fetch_bars(symbol, timeframe, sub_start, sub_end)
                    fetched_list = list(fetched)
                    log.debug("provider 返回条数: %d", len(fetched_list))
                    # upsert
                    self.repo.upsert_many(fetched_list)

        # 再查库
        final_bars = self.repo.get_range(symbol, timeframe, start, end)
        log.info("最终返回条数（未填充）: %d", len(final_bars))

        if not return_df:
            return final_bars

        # 转为 DataFrame
        df = pd.DataFrame(
            [
                dict(
                    symbol=b.symbol,
                    timeframe=b.timeframe.value,
                    ts=b.ts,
                    open=b.open,
                    high=b.high,
                    low=b.low,
                    close=b.close,
                    volume=b.volume,
                    turnover=b.turnover,
                    provider=b.provider,
                )
                for b in final_bars
            ]
        ).sort_values("ts")

        if not fill_calendar:
            return df.reset_index(drop=True)

        # 按期望序列进行对齐填充（缺失点以 NaN 表示，并增加 is_missing_proxy 列）
        exp_df = pd.DataFrame({"ts": expected_ts})
        merged = exp_df.merge(df, on="ts", how="left")
        merged["symbol"] = merged["symbol"].ffill().bfill().fillna(symbol)
        merged["timeframe"] = merged["timeframe"].ffill().bfill().fillna(timeframe.value)
        merged["provider"] = merged["provider"].ffill().bfill()
        merged["is_missing_proxy"] = merged["open"].isna()
        log.info(
            "对齐后返回: 期望点数=%d, 实际点数=%d, 缺失点=%d",
            len(expected_ts),
            len(final_bars),
            int(merged["is_missing_proxy"].sum()),
        )
        return merged.reset_index(drop=True)
