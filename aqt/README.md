# AQT: A 股 K 线数据获取内核

> **目标**：从零实现一个可扩展、工程化的 A 股 K 线数据获取工具，支持多周期、可插拔数据源、数据库缓存与缺口修复、细粒度可配置日志，并为后续“分析/筛选”功能预留清晰扩展点。

## 特性概览

- **统一数据协议**：`Timeframe`、`Bar`、`ProviderAdapter`
- **可插拔数据源**：`akshare`、`tushare`（示例占位）、`stub`（可运行演示与测试）
- **数据库缓存**：`SQLite`（默认）/ 可切换 `PostgreSQL`
- **幂等写入**：`ON CONFLICT/DO UPDATE` 实现 `upsert_many`
- **缺口识别与增量拉取**：先查库、按缺口对 provider 拉取、批量写库
- **分钟/日/周/月/季/年 多周期**（分钟周期可配置自然时间或简化交易时段）
- **日志体系**：`dictConfig` + `RotatingFileHandler` + 可配置粒度
- **CLI**：`Typer` 命令行
- **单测**：覆盖缺口切分与 upsert 幂等、provider stub

> ⚠️ `akshare`/`tushare` 适配器在示例中为**占位**，用于演示工程解耦结构；如需真实拉取，请按供应商接口补充字段映射与时区对齐逻辑。`stub` 适配器用于可运行示例与 CI 单测。

---

## 安装

```bash
# 建议使用 Python 3.10+
pip install -e .
# 或者仅安装运行依赖
pip install "sqlalchemy>=2" pydantic pydantic-settings typer tenacity pyyaml python-dateutil pandas tzdata
```

> 可选：安装真实数据源
>
> - `pip install akshare`
> - `pip install tushare` 并设置 `export AQT_TUSHARE_TOKEN=xxx`

---

## 配置

- `config/settings.yaml`：
  - `database_url`: 默认 `sqlite:///data/aqt.db`
  - `default_provider`: `akshare|tushare|stub`
  - `use_trading_calendar`: `false`（分钟周期是否启用简化交易时段）
  - `retry_max_attempts` / `retry_backoff_seconds`
- `config/logging.yaml`：日志格式、输出、级别

环境变量覆盖（示例）：

```bash
export AQT_DEFAULT_PROVIDER=stub
export AQT_DATABASE_URL="sqlite:///data/aqt.db"
export AQT_TUSHARE_TOKEN="your_token"
```

---

## 使用示例（CLI）

```bash
# 以 stub provider 生成 2024Q1 的日线数据并填充日历
python -m aqt.cli.main fetch \
  --symbol 600000.SH \
  --tf DAY \
  --start 2024-01-01 \
  --end 2024-03-31 \
  --provider stub \
  --db sqlite:///data/aqt.db \
  --log-level DEBUG
```

输出（示意）：

```
                         ts   symbol timeframe   open   high    low  close  volume  turnover provider  is_missing_proxy
0 2024-01-01 07:00:00+00:00  600000.SH       DAY  10.0  10.02  9.98  10.01  1000.0  10000.5     stub             False
...
```

> 注：时间戳为 **UTC**（内部统一），`DAY` 的 15:00(Asia/Shanghai) 会转换为 UTC。

---

## 设计说明

### 分层结构

```mermaid
flowchart LR
  CLI --> Service
  Service --> Repository
  Service --> Provider
  Repository --> DB[(SQLite/PostgreSQL)]
  Provider --> AKShare
  Provider --> TuShare
  Provider --> Stub
```

- **core/**：协议与领域模型（`Timeframe`、`Bar`、`ProviderAdapter`）
- **providers/**：适配器（内部依赖具体库，对外只返回 `Bar`）
- **storage/**：ORM Schema、仓储（`get_range` / `upsert_many` / `existing_time_spans`）
- **services/**：业务编排（缺口 -> 拉取 -> 入库 -> 合并返回）
- **cli/**：命令行入口
- **config/**：统一配置与日志

### 时间与时区约定

- **内部存储/传输**：`ts` 为 **UTC**，且表示“周期收盘时刻”
- **I/O 展示**：可在上层转换为 `Asia/Shanghai`
- **分钟级交易时段**：可选用“自然分钟”或“简化交易时段(09:30-11:30,13:00-15:00)”

### 缺口识别

- 先从 DB 读取 `[start, end]` 段内已有时间戳
- 基于 `timeframe` 生成“期望收盘时刻序列”
- 差集得到“缺口点”，聚合为连续的缺口段
- 按段调用 provider（并进一步按点数分批）

### 幂等写入

- `Unique(symbol, timeframe, ts)` + `ON CONFLICT DO UPDATE`
- 冲突时覆盖写入，并更新 `ingest_time`

---

## 扩展点

- 新增 Provider：实现 `ProviderAdapter`、注册到 `ProviderRegistry`
- 交易日历：可接入 `exchange-calendars` 或 `pandas-market-calendars`
- 数据质量：冲突来源比对（按 `ingest_time` 或数据可信度等级）
- 指标/筛选：在 `services/` 新增 `analysis` 子模块（见文末 TODO）

## 常见问题

- **为什么是 UTC？**  
  多源数据合并/回测更稳定，避免夏令时/跨时区导致的对齐问题。
- **AKShare/TuShare 未拉数据？**  
  示例中为结构占位，请根据供应商接口增加真实实现。
- **分钟级含非交易时间？**  
  若未启用 `use_trading_calendar`，将按自然分钟生成。建议开启并使用更精确的交易日历库。
