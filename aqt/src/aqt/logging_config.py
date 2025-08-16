from __future__ import annotations

import logging
import logging.config
from pathlib import Path
from typing import Any, Optional

import yaml

DEFAULT_DICT_CONFIG: dict[str, Any] = {
    # 使用 dictConfig 提供默认日志配置，支持控制台与滚动文件
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "rich": {
            "format": (
                "%(asctime)s | %(levelname)-8s | %(name)s:%(funcName)s:%(lineno)d | "
                "%(message)s"
            )
        },
        "json": {
            # 简易结构化日志（非严格 json 序列化），方便下游收集
            "format": (
                '{"ts":"%(asctime)s","lvl":"%(levelname)s","logger":"%(name)s",'
                '"fn":"%(funcName)s","ln":%(lineno)d,"msg":"%(message)s"}'
            )
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "level": "INFO",
            "formatter": "rich",
        },
        "file": {
            "class": "logging.handlers.RotatingFileHandler",
            "level": "DEBUG",
            "formatter": "rich",
            "filename": "aqt.log",
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 3,
            "encoding": "utf-8",
        },
    },
    "root": {
        "level": "INFO",
        "handlers": ["console", "file"],
    },
}


def setup_logging(config_path: Optional[str] = None, level: Optional[str] = None) -> None:
    """
    读取 YAML 或使用默认字典配置日志。
    - config_path: 指定 YAML 配置文件路径（可为空）
    - level: 动态覆盖 root.level，支持 DEBUG/INFO/WARNING/ERROR
    """
    if config_path and Path(config_path).exists():
        with open(config_path, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
        if level:
            # 允许 CLI 覆盖根日志级别
            cfg.setdefault("root", {}).update({"level": level})
        logging.config.dictConfig(cfg)
    else:
        cfg = DEFAULT_DICT_CONFIG.copy()
        if level:
            cfg.setdefault("root", {}).update({"level": level})
        logging.config.dictConfig(cfg)

    logging.getLogger(__name__).debug("日志系统已初始化: config=%s, level=%s", config_path, level)
