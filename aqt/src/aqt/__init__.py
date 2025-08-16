"""
AQ-Toolkit (aqt): A 股 K 线数据获取内核
- 提供统一数据协议与领域模型
- 可插拔数据源适配器（AKShare、Tushare、Stub）
- 持久化与幂等 Upsert
- 缺口识别与增量拉取
- 可配置日志体系
"""
__all__ = [
    "logging_config",
]
