from __future__ import annotations

import logging
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import Optional

import typer
import pandas as pd

from ..config.settings import load_settings, Settings
from ..logging_config import setup_logging
from ..core.protocols import Timeframe
from ..core.utils import local_to_utc
from ..providers.base import ProviderRegistry
from ..storage.session import SessionManager
from ..storage.models import Base
from ..storage.repository import BarsRepository
from ..services.data_service import DataService

app = typer.Typer(add_completion=False, no_args_is_help=True)


@app.command("fetch")
def fetch(
    symbol: str = typer.Option(..., help="如 600000.SH"),
    tf: Timeframe = typer.Option(Timeframe.DAY, "--tf", case_sensitive=False, help="周期"),
    start: str = typer.Option(..., help="起始(本地时区) YYYY-MM-DD 或 YYYY-MM-DD HH:MM"),
    end: str = typer.Option(..., help="结束(本地时区)"),
    provider: Optional[str] = typer.Option(None, help="数据源名称（akshare/tushare/stub）"),
    db: Optional[str] = typer.Option(None, "--db", help="数据库连接串（默认读 settings.yaml）"),
    cfg: Optional[str] = typer.Option("config/settings.yaml", "--config", help="配置文件路径"),
    log_cfg: Optional[str] = typer.Option("config/logging.yaml", "--log-config", help="日志配置文件"),
    log_level: Optional[str] = typer.Option(None, "--log-level", help="日志级别覆盖"),
    return_df: bool = typer.Option(True, "--return-df/--no-return-df", help="返回 DataFrame 并填充日历"),
):
    """
    示例：
    aqt fetch --symbol 600000.SH --tf DAY --start 2024-01-01 --end 2024-03-31 --provider stub --db sqlite:///data/aqt.db --log-level DEBUG
    """
    setup_logging(log_cfg, log_level)
    logger = logging.getLogger(__name__)

    # 加载配置
    overrides = {}
    if db:
        overrides["database_url"] = db
    if provider:
        overrides["default_provider"] = provider
    settings: Settings = load_settings(cfg, overrides=overrides)
    logger.info("配置: %s", settings.model_dump())

    # 解析时间并转 UTC（输入视为 Asia/Shanghai）
    tz = ZoneInfo(settings.timezone)
    s_local = datetime.fromisoformat(start).replace(tzinfo=tz) if " " in start else datetime.strptime(start, "%Y-%m-%d").replace(tzinfo=tz)
    e_local = datetime.fromisoformat(end).replace(tzinfo=tz) if " " in end else datetime.strptime(end, "%Y-%m-%d").replace(tzinfo=tz)
    s_utc = local_to_utc(s_local)
    e_utc = local_to_utc(e_local)

    # DB
    sm = SessionManager(settings.database_url)
    Base.metadata.create_all(sm.engine)

    with sm.session_scope() as ses:
        repo = BarsRepository(ses)
        svc = DataService(repo, settings)
        df_or_list = svc.get_bars(
            symbol=symbol,
            timeframe=tf,
            start=s_utc,
            end=e_utc,
            provider=provider,
            fill_calendar=True,
            return_df=return_df,
        )

    # 输出
    if isinstance(df_or_list, pd.DataFrame):
        typer.echo(df_or_list.head().to_string())
    else:
        typer.echo(f"返回 Bar 数量: {len(df_or_list)}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
