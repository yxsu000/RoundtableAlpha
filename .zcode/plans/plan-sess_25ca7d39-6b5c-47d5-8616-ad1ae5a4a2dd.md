## 改进每日更新 Pipeline 效率

### 问题分析
当前 `daily_update_pipeline.py` 逐只串行请求 5533 只股票，每次请求间隔 0.3-0.8s，总耗时 ~46 分钟。

### 改进方案

**目标**: 5533 只股票 3-5 分钟内完成更新，适合每日定时运行。

---

### 修改 1: `src/data/collectors/tencent_kline.py` — 线程安全改造

- 将 `self._session` 改为 `threading.local()` 存储，每个线程拥有独立的 `requests.Session`
- 降低单请求 sleep 间隔（从 0.3-0.8s 降为 0.1-0.3s），因为多线程本身已经分散了请求

### 修改 2: `src/data/pipelines/daily_update_pipeline.py` — 并发拉取 + 进度日志

- 使用 `ThreadPoolExecutor`（项目已有此模式，见 `team.py`）并发拉取股票日线
- `max_workers=8`（可通过参数调整）
- 每 200 只股票打印一次进度（已完成/总数/耗时/速率）
- 收集结果后批量 upsert 到 DuckDB（每 500 只写一次），减少 DB 锁竞争
- DuckDB client 已有 `threading.Lock()`，天然支持并发写入

### 修改 3: `scripts/daily_update.py` — 新增 `--workers` 参数

- 添加 `--workers` 参数（默认 8），控制并发线程数
- 传递给 pipeline 的 `run()` 方法

---

### 预期效果
| 指标 | 改进前 | 改进后 |
|------|--------|--------|
| 5533 只股票耗时 | ~46 分钟 | ~3-5 分钟 |
| 进度反馈 | 无 | 每 200 只打印 |
| 定时任务适配 | 不适合 | 适合 cron 每日 18:00 运行 |

### 不改动的部分
- Bootstrap pipeline（后续可单独优化）
- 数据源优先级逻辑（Tencent > AKShare > BaoStock）
- Watermark 机制