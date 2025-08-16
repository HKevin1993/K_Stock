from __future__ import annotations

import logging
from typing import Callable, Dict, Type

from ..core.protocols import ProviderAdapter

log = logging.getLogger(__name__)


class ProviderRegistry:
    """
    Provider 注册表：
    - 通过字符串名称获取适配器实例
    - 适合扩展其它供应商（同花顺/米筐/掘金等）
    """
    _registry: Dict[str, Callable[[], ProviderAdapter]] = {}

    @classmethod
    def register(cls, name: str, factory: Callable[[], ProviderAdapter]) -> None:
        log.debug("注册 provider: %s", name)
        cls._registry[name] = factory

    @classmethod
    def get(cls, name: str) -> ProviderAdapter:
        if name not in cls._registry:
            raise KeyError(f"未知 provider: {name}; 已注册: {list(cls._registry.keys())}")
        return cls._registry[name]()


# 懒注册（避免未安装第三方库时报错）
def _try_register_builtins() -> None:
    from .akshare_adapter import AkshareAdapter  # noqa: F401
    from .tushare_adapter import TushareAdapter  # noqa: F401
    from .stub_provider import StubProvider  # noqa: F401

_try_register_builtins()
