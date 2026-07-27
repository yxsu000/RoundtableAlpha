## PE/PB 估值数据本地存储方案

### 目标
新建 `fact_stock_valuation` 表，每日批量拉取全市场 PE/PB 快照存入 DuckDB，消除当前对 AKShare 实时接口的依赖。

---

### 设计决策

| 决策点 | 选择 | 理由 |
|--------|------|------|
| 表结构 | 新建 `fact_stock_valuation` | PE/PB 每日变化，属于事实数据；不污染 dim_stock |
| 主键 | `(trade_date, code)` | 与 fact_stock_daily 一致，支持历史查询 |
| 数据源 | `stock_zh_a_spot_em()` (已有 `get_spot_valuation()`) | 1次调用获取全A股，已有完整实现 |
| 历史回填 | 暂不做 | 该接口只返回当日快照；历史需 stock_zh_valuation_baidu（10000+次调用），性价比低 |
| AKShare 降级 | 保留为二级 fallback | DuckDB 无数据时（新股等）仍可兜底 |

---

### 实现步骤

#### Step 1: Schema 注册 (`src/data/warehouse/schemas.py`)

新增表定义：
```sql
CREATE TABLE IF NOT EXISTS fact_stock_valuation (
    trade_date DATE,
    code VARCHAR,
    pe DOUBLE,
    pb DOUBLE,
    total_market_cap DOUBLE,
    circ_market_cap DOUBLE,
    turnover_rate DOUBLE,
    source VARCHAR,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
```

注册到三个字典：
- `TABLE_SQL["fact_stock_valuation"]`
- `PRIMARY_KEYS["fact_stock_valuation"] = ["trade_date", "code"]`
- `REQUIRED_COLUMNS["fact_stock_valuation"] = ["trade_date", "code", "pe"]`

#### Step 2: 独立拉取脚本 (`scripts/pull_valuation.py`)

- 调用 `EnhancedAkShareCollector.get_spot_valuation()` 获取全市场快照
- 添加 `trade_date` 列（默认今天，可 `--date` 指定）
- 添加 `source = "akshare"` 列
- 调用 `upsert_dataframe(client, "fact_stock_valuation", df)` 写入
- 更新 watermark: `("akshare", "fact_stock_valuation", date)`
- 输出统计：写入行数、PE 非空数、PB 非空数

CLI 参数：
- `--date`: 指定日期（默认今天）
- `--db-path`: DuckDB 路径（默认 `./data/warehouse/stock.duckdb`）

#### Step 3: 集成到日更管道 (`src/data/pipelines/daily_update_pipeline.py`)

在 `run()` 方法的 stock_daily 刷新之后、watermark 更新之前，新增估值刷新步骤：
- 调用 `self.collector.akshare_collector.get_spot_valuation()`
- 添加 trade_date 和 source 列
- upsert 到 `fact_stock_valuation`
- 记录 etl_runs 和 watermark

注意：`MarketDataCollector` 内部持有 `akshare_collector` 实例，直接复用。

#### Step 4: 消费端适配 (`src/data/adapter/duckdb_adapter.py`)

**4a. `get_stock_info()`** — 补充 PE/PB：
在现有 dim_stock 查询后，追加估值查询（取最新一条）：
```sql
SELECT pe, pb, total_market_cap, circ_market_cap
FROM fact_stock_valuation WHERE code = ? ORDER BY trade_date DESC LIMIT 1
```
将结果合并到 info dict。

**4b. `get_market_daily()`** — 替换 `NULL AS pe, NULL AS pb`：
```sql
LEFT JOIN fact_stock_valuation v ON d.code = v.code AND d.trade_date = v.trade_date
```
SELECT 中改为 `v.pe AS pe, v.pb AS pb`。

#### Step 5: UnifiedDataSource 降级逻辑（无需修改）

- `get_stock_info()` 和 `get_market_daily()` 中的 AKShare fallback 条件不变
- DuckDB 有数据后自然不触发 fallback，仅新股/缺失时兜底

---

### 文件变更清单

| 文件 | 操作 |
|------|------|
| `src/data/warehouse/schemas.py` | 修改：新增表定义 + PK + 必需列 |
| `scripts/pull_valuation.py` | **新建**：独立估值拉取脚本 |
| `src/data/pipelines/daily_update_pipeline.py` | 修改：新增估值刷新步骤 |
| `src/data/adapter/duckdb_adapter.py` | 修改：get_stock_info + get_market_daily 读取估值表 |

---

### 验证方式

```bash
# 1. 手动拉取一次估值数据
python scripts/pull_valuation.py

# 2. 验证 DuckDB 中有数据
python -c "from src.data.warehouse.duckdb_client import DuckDBClient; c = DuckDBClient(); print(c.query_df('SELECT COUNT(*) as cnt, COUNT(pe) as pe_cnt FROM fact_stock_valuation'))"

# 3. 验证 adapter 返回 PE/PB
python -c "from src.data.adapter.duckdb_adapter import DuckDBWarehouseAdapter; a = DuckDBWarehouseAdapter(); info = a.get_stock_info('600519'); print(f'PE={info.get(\"pe\")}, PB={info.get(\"pb\")}')"
```