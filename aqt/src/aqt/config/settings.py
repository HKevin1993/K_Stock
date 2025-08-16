from __future__ import annotations

import os
from typing import Literal, Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    统一配置对象，支持：
    - .env 与环境变量
    - 默认 YAML 可由 CLI 传入路径加载（在 CLI 层合并）
    """

    # 基础
    app_name: str = "aqt"
    timezone: str = "Asia/Shanghai"  # 业务展示时区；内部统一用 UTC 存储
    use_trading_calendar: bool = False  # 是否使用交易日历（简版实现，默认 False）

    # 数据库
    database_url: str = "sqlite:///data/aqt.db"

    # Provider
    default_provider: Literal["akshare", "tushare", "stub"] = "akshare"
    tushare_token: Optional[str] = None  # 从环境变量或 settings.yaml 中读取，严禁硬编码

    # 重试/分段拉取策略
    retry_max_attempts: int = 3
    retry_backoff_seconds: float = 1.0
    chunk_max_points: int = 5000  # 分段拉取时单段最大点数（分钟级防止内存/接口压力）

    # 日志
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    model_config = SettingsConfigDict(env_prefix="AQT_", env_file=".env", extra="ignore")


def load_settings(
    yaml_path: Optional[str] = None,
    overrides: Optional[dict] = None,
) -> Settings:
    """
    从 YAML（可选）加载基础配置，再用环境变量与 overrides 覆盖。
    """
    base = {}
    if yaml_path and os.path.exists(yaml_path):
        import yaml

        with open(yaml_path, "r", encoding="utf-8") as f:
            base = yaml.safe_load(f) or {}

    if overrides:
        base.update(overrides)

    return Settings(**base)
