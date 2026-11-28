# Web 工作台界面修复计划（反馈 #4–#7）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 修掉用户实测反馈的五个问题：进度行看不出进行中、K 线与最终决策并排、风控评级露英文、K 线副标题重复、非交易日市场统计 NaN 报错。

**Architecture:** 进度中间态在后端流式层补 `STARTED` 子事件（前端已有渲染分支，无需改状态机）；版式与文案三处在 `result.js` 一处文件内收口，另用 node 直接调 `SA.result.render` 做字符串级契约测试（项目无 jsdom，不引入新依赖）。

**Tech Stack:** Python 3.12（`src/orchestrator/streaming.py`）、原生 JS（`src/web/static/result.js`）、pytest + node 子进程断言。

**Spec:** 用户反馈清单 #4–#8，记录在 `.workbuddy/memory/2026-11-28.md`「用户反馈问题清单」「#5–#7」「#8」三节。#8 已选定方案 A（最小修，不回退交易日）。

## Global Constraints

- 解释器只用 `<conda-env>/bin/python`；前端零依赖、零构建、经典脚本。
- `src/` 不得 import fastapi / uvicorn / streamlit（`tests/test_project_layout.py` 会拦）。
- 不改变 CLI 行为：`streaming.py` 只新增事件，不删改既有事件的 stage/status 组合。
- 不引入新依赖；node 测试用 `shutil.which("node")`，找不到就 `pytest.skip`。
- 所有前端渲染出来的字符串必须经 `esc()`；行情色只用于结果区（涨红跌绿）。

## Review Focus

1. **并行分析师的中间态**：四个分析师同时跑，四个子行会同时转圈；实现必须保证 `STARTED` 在 `_run_analysts` 之前发出，否则事件在结果返回后才到，等于没发。
2. **失败阶段的语义**：子阶段只补 `STARTED`，不得改变失败路径——失败时父行 `failed`、不得出现假的子阶段 `completed`（`test_analyst_failure_emits_no_false_completion` 守）。
3. **缺数据**：`risk.rating` 为空/null 时仍显示「数据不足」，`decisionOf("")` 必须返回空串而不是 `undefined`。
4. **K 线根数**：副标题去重后，图内说明必须显示真实根数（250），不能写死；`bars` 为空时仍显示「K 线数据不足」。
5. **旧运行回看**：历史 run 的事件里没有新增的子 `STARTED`，回看时必须仍然全 ✓ 且不报错。
6. **零行聚合**：查询日期无数据时 DuckDB 返回一行「COUNT=0 + SUM=NULL」，pandas 读成 NaN 且 `bool(nan)` 为真；任何一处漏判都会让整块市场统计变 `{}`，非交易日必现。

---

### Task 1: 进度子阶段补 STARTED（反馈 #4）

**Files:**
- Modify: `src/orchestrator/streaming.py:143-150`（分析师）、`src/orchestrator/streaming.py:316-322`（辩论 `speech_started` 分支）、`src/orchestrator/streaming.py:351-355`（风险 `speech_started` 分支）
- Test: `tests/test_web_agent_trace.py`（新增一条用例）

**Interfaces:**
- Consumes: `StreamingWorkflow._emit(stage: str, status: StageStatus, data=None, message="") -> StreamEvent`（现有）。
- Produces: 事件序列新增 `analyst_<type> STARTED`、`debate_<stance> STARTED`、`risk_<stance> STARTED`；不新增 stage 名称。

- [x] **Step 1: 写失败测试**

在 `tests/test_web_agent_trace.py` 末尾追加（复用文件里已有的 `ScriptedLLM` / `FakeAdapter` / `MultiAgentAnalyzeTool`）：

```python
def test_every_substage_starts_before_it_completes():
    events = []
    cfg = WorkflowConfig(max_debate_rounds=1, max_risk_rounds=1,
                         enable_memory=False, enable_reflection=False)
    tool = MultiAgentAnalyzeTool(llm_client=ScriptedLLM("quick"), adapter=FakeAdapter(), config=cfg)
    tool.execute("000001", debate_rounds=1, risk_rounds=1, save_memory=False, event_sink=events.append)

    seen = {}
    for event in events:
        seen.setdefault(event.stage, []).append(event.status)
    subs = [s for s in seen if s.startswith(("analyst_", "debate_", "risk_"))]
    assert subs, "没有子阶段事件"
    for stage in subs:
        statuses = seen[stage]
        assert StageStatus.STARTED in statuses, f"{stage} 没有 started 事件"
        assert statuses.index(StageStatus.STARTED) < statuses.index(StageStatus.COMPLETED)

    # 四个分析师的 STARTED 必须都在第一个 COMPLETED 之前（否则是跑完才补发，等于没发）
    flat = [(event.stage, event.status) for event in events]
    last_start = max(i for i, (st, status) in enumerate(flat)
                     if st.startswith("analyst_") and status == StageStatus.STARTED)
    first_done = min(i for i, (st, status) in enumerate(flat)
                     if st.startswith("analyst_") and status == StageStatus.COMPLETED)
    assert last_start < first_done


def test_analyst_failure_emits_no_false_completion(monkeypatch):
    """分析师抛错时不能先发 completed 再发 failed；失败阶段语义不能被新事件打乱。"""
    cfg = WorkflowConfig(max_debate_rounds=1, max_risk_rounds=1,
                         enable_memory=False, enable_reflection=False)
    workflow = StreamingWorkflow(ScriptedLLM("quick"), config=cfg, adapter=FakeAdapter())
    monkeypatch.setattr(workflow.analyst_team, "analyze",
                        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("analyst boom")))
    events = list(workflow.run_streaming("000001"))
    stages = [(e.stage, e.status) for e in events]
    assert ("workflow", StageStatus.FAILED) in stages
    assert not [1 for stage, status in stages if stage.startswith("analyst_") and status == StageStatus.COMPLETED]
```

- [x] **Step 2: 跑测试确认失败**

Run: `<conda-env>/bin/python -m pytest tests/test_web_agent_trace.py::test_every_substage_starts_before_it_completes -q`
Expected: FAIL，`analyst_technical_report 没有 started 事件`。

- [x] **Step 3: 实现**

分析师：在 `analysts STARTED` 之后、`self._run_analysts(state)` 之前插入。键名必须与 `_run_analysts` 返回的字典键一致（`technical_report` 等），不能直接用 `selected_analysts` 的 `technical`：

```python
_ANALYST_STAGE_MAP = {
    "technical": "technical_report", "fundamental": "fundamental_report",
    "news": "news_report", "sentiment": "sentiment_report",
}
selected = self.config.selected_analysts or ["technical", "fundamental", "news", "sentiment"]
for name in selected:
    yield self._emit(
        stage=f"analyst_{_ANALYST_STAGE_MAP.get(name, name)}",
        status=StageStatus.STARTED,
        message=f"{name} 分析中",
    )
```

`_ANALYST_STAGE_MAP` 放在 `src/orchestrator/workflow.py` 模块级，与 `_run_analysts` 里的 `mapping` 合并为同一常量（`_run_analysts` 改为引用它），避免两处漂移。

辩论/风险：在 `speech_started` 分支里，除现有 `debate`/`risk` 的 `IN_PROGRESS` 外，再补一条子阶段 `STARTED`：

```python
yield self._emit(stage=f"debate_{stance}", status=StageStatus.STARTED, message=f"{speaker}发言中")
```

风险同理 `stage=f"risk_{stance}"`。

- [x] **Step 4: 跑测试确认通过，并跑相邻回归**

Run: `<conda-env>/bin/python -m pytest tests/test_web_agent_trace.py tests/test_streaming.py -q`
Expected: 全绿（`test_streaming.py` 现有断言不受新增事件影响；如受影响，断言应按「包含」而非「等于」调整，不得删除断言）。

- [x] **Step 5: Commit**

```bash
git add src/orchestrator/streaming.py tests/test_web_agent_trace.py
git commit -m "feat: 子阶段补 started 事件，进度行能看到逐个分析师/辩手在跑"
```

---

### Task 2: 概览改为「最终决策 → 日K线」上下排列（反馈 #5）

**Files:**
- Modify: `src/web/static/result.js:518`（`deepPanels` 的 overview）
- Test: `tests/test_web_static.py`（新增 node 契约用例，Task 3 继续复用同一用例）

**Interfaces:**
- Consumes: `decisionCard(payload) -> str`、`klineCard(sub) -> str`（现有，`result.js:156/316`）。
- Produces: overview 面板 HTML 的第一段子树固定为 `decisionCard` 紧接 `klineCard`，两者都不在 `.grid2` 内。

- [x] **Step 1: 写失败测试**

在 `tests/test_web_static.py` 增加 `_render_result(payload: dict) -> str`：写入临时 HTML/JS，用 node 加载 `md.js`→`kline.js`→`result.js`，传一个 stub workspace，返回 `ws.innerHTML`：

```python
def _render_result(payload):
    node = shutil.which("node")
    if not node:
        pytest.skip("本机没有 node")
    script = TMPL.replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False))
    ...  # subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    return json.loads(result.stdout)["html"]
```

stub 的写法（脚本内）：

```js
const ws = { classList: { add(){}, remove(){} }, innerHTML: "", querySelectorAll(){ return []; } };
SA.result.render(ws, { status: "completed", result: { payload: __PAYLOAD__ } }, { onPick(){}, kline: SA.kline });
```

断言：

```python
def test_overview_stacks_decision_above_kline():
    html = _render_result(DEEP_PAYLOAD)
    assert html.index("最终决策") < html.index("日K线")
    # 两张卡都不在并排网格里：overview 面板以决策卡开头
    assert 'data-panel="overview"><div class="card card-pad"><h3>最终决策' in html
```

- [x] **Step 2: 跑测试确认失败**

Run: `pytest tests/test_web_static.py::test_overview_stacks_decision_above_kline -q`
Expected: FAIL，`assert '<div class="grid2">' ...`（当前是并排）。

- [x] **Step 3: 实现**

`result.js:518` 改为：

```js
html: decisionCard(payload) + klineCard() +
  debateSummary(payload) + eventsCard(payload) +
  '<div class="grid2">' + analystsSummary(payload) + factsCard(payload.facts) + "</div>"
```

标准分析页（`result.js:576`）保持不变：评分卡很矮，并排不挤；如需统一另开任务。

- [x] **Step 4: 跑测试确认通过**

Run: `pytest tests/test_web_static.py -q`
Expected: PASS。

- [x] **Step 5: Commit**

```bash
git add src/web/static/result.js tests/test_web_static.py
git commit -m "fix: 概览页最终决策与日K线改为上下排列"
```

---

### Task 3: 风控评级中文化 + K 线副标题去重（反馈 #6/#7）

**Files:**
- Modify: `src/web/static/result.js:333`（决策卡 风控评级）、`src/web/static/result.js:503`（风险页 风险经理判断标题）、`src/web/static/result.js:156`（`klineCard` 删掉 `sub` 形参与 `<small>` 输出）、`src/web/static/result.js:576`（标准分析页调用改为 `klineCard()`）
- Test: `tests/test_web_static.py`（在 Task 2 的 `_render_result` 上追加两条断言）

**Interfaces:**
- Consumes: `decisionOf(value) -> str`（`result.js:41`，已存在，映射 `strong_buy/buy/hold/sell/strong_sell`）。
- Produces: 无新函数；`klineCard()` 不再接收副标题。

- [x] **Step 1: 写失败测试**

```python
def test_risk_rating_is_chinese_and_kline_caption_not_duplicated():
    html = _render_result(DEEP_PAYLOAD)
    assert ">卖出<" in html          # 决策卡的风控评级
    assert ">sell<" not in html      # 不再透传英文枚举

    # 卡头不再重复「近 250 个交易日」；图内说明由 kline.js 单独渲染
    assert "日K线<small>近" not in html
    assert html.count("近 250 个交易日") == 0

    container = _render_kline(DEEP_BARS)   # 同文件内：stub 容器调 SA.kline.render
    assert container.count("近 250 个交易日") == 1

    # 缺数据：评级为空时显示「数据不足」，K 线空数组也有兜底
    sparse = {"kind": "deep", "stock": {"code": "000001"}, "risk": {}, "debate": {}}
    empty_html = _render_result(sparse)
    assert "数据不足" in empty_html and ">None<" not in empty_html
    assert "K 线数据不足" in _render_kline([])
```

`_render_kline(bars)` 复用 Task 2 的 node 机制，调用 `SA.kline.render({ innerHTML: "" }, bars)` 并返回 `innerHTML`。`DEEP_PAYLOAD["risk"]["rating"] = "sell"`、`DEEP_BARS` 造 250 根。

- [x] **Step 2: 跑测试确认失败**

Run: `pytest tests/test_web_static.py::test_risk_rating_is_chinese_and_kline_caption_not_duplicated -q`
Expected: FAIL，`assert '>sell<' not in html`。

- [x] **Step 3: 实现**

- `result.js:333`：`["风控评级", decisionOf(risk.rating)]`
- `result.js:503`：`card("风险经理判断", decisionOf(risk.rating), ...)`
- `klineCard(sub)` 改为 `klineCard()`：删形参、删 `(sub ? "<small>" + esc(sub) + "</small>" : "")`；调用处（Task 2 已改为无参）与 `result.js:576` 统一无参。

- [x] **Step 4: 跑测试确认通过**

Run: `pytest tests/test_web_static.py tests/test_web_server.py -q`
Expected: PASS。

- [x] **Step 5: Commit**

```bash
git add src/web/static/result.js tests/test_web_static.py
git commit -m "fix: 风控评级显示中文，K线副标题去重"
```

---

### Task 4: 市场统计零行聚合的 NaN 兜底（反馈 #8，方案 A）

**Files:**
- Modify: `src/data/adapter/duckdb_adapter.py:308-351`（抽出纯函数 `_stats_from_frame`，`get_market_statistics` 只负责查询）
- Test: `tests/test_market_stats.py`（新建）

**Interfaces:**
- Produces: `_stats_from_frame(df: pd.DataFrame, target_date: Any) -> Dict[str, Any]`（模块级）
  - `df` 为空或 `total_count` 为 0/NaN → 返回 `{}`；
  - 其余数值单元格 NaN → 0；`date` 为 `str(target_date)`。
- Consumes: 现有查询 SQL 不变。

- [x] **Step 1: 写失败测试**

```python
import pandas as pd
from src.data.adapter.duckdb_adapter import _stats_from_frame

COLUMNS = ["total_count", "up_count", "down_count", "flat_count", "limit_up",
           "limit_down", "avg_pct_change", "total_amount"]

def _row(**overrides):
    base = {name: float("nan") for name in COLUMNS}
    base.update(overrides)
    return pd.DataFrame([base])

def test_zero_row_aggregate_returns_empty():
    """非交易日：DuckDB 仍返回一行 COUNT=0 + SUM=NULL，必须当作"没有数据"。"""
    assert _stats_from_frame(_row(total_count=0), "2026-11-28") == {}

def test_nan_cells_become_zero_and_keep_the_row():
    stats = _stats_from_frame(_row(total_count=10, up_count=6, down_count=4), "2026-11-27")
    assert stats["total_count"] == 10 and stats["up_count"] == 6 and stats["down_count"] == 4
    assert stats["flat_count"] == 0 and stats["limit_up"] == 0
    assert stats["avg_pct_change"] == 0 and stats["total_amount"] == 0
    assert stats["advance_decline_ratio"] == 1.5
    assert stats["date"] == "2026-11-27"
```

- [x] **Step 2: 跑测试确认失败**

Run: `pytest tests/test_market_stats.py -q`
Expected: FAIL，`ImportError: cannot import name '_stats_from_frame'`。

- [x] **Step 3: 实现**

把 `get_market_statistics` 从 `row = df.iloc[0]` 到 `return {...}` 的部分移到模块级：

```python
def _num(cell) -> float:
    return 0.0 if cell is None or pd.isna(cell) else float(cell)

def _int(cell) -> int:
    return 0 if cell is None or pd.isna(cell) else int(cell)

def _stats_from_frame(df: pd.DataFrame, target_date: Any) -> Dict[str, Any]:
    if df is None or df.empty:
        return {}
    row = df.iloc[0]
    total = _int(row["total_count"])
    if total == 0:
        return {}
    up, down = _int(row["up_count"]), _int(row["down_count"])
    return {
        "total_count": total,
        "up_count": up,
        "down_count": down,
        "flat_count": _int(row["flat_count"]),
        "limit_up": _int(row["limit_up"]),
        "limit_down": _int(row["limit_down"]),
        "advance_decline_ratio": round(up / max(down, 1), 2),
        "avg_pct_change": round(_num(row["avg_pct_change"]), 2),
        "total_amount": _num(row["total_amount"]),
        "date": str(target_date),
    }
```

`get_market_statistics` 末尾改为 `return _stats_from_frame(df, target_date)`；`pd` 已在该模块导入（若无则补 `import pandas as pd`）。

- [x] **Step 4: 跑测试与相邻回归**

Run: `pytest tests/test_market_stats.py tests/test_data tests/test_duckdb_client.py -q`
Expected: 全绿（`test_data` 为目录，若 pytest 报 not found 则只跑前两个文件）。

- [x] **Step 5: 真数据冒烟**

```bash
<conda-env>/bin/python -c "from src.data.unified_data_source import UnifiedDataSource as U; d=U(); print(d.get_market_statistics('2026-11-28')); print(d.get_market_statistics('2026-11-27')['total_count'])"
```
Expected: 第一个输出 `{}` 且无异常；第二个输出 `5192`（或最新交易日的实际数量）。

- [x] **Step 6: Commit**

```bash
git add src/data/adapter/duckdb_adapter.py tests/test_market_stats.py
git commit -m "fix: 非交易日市场统计不再因 NaN 转 int 抛错，改为返回空统计"
```

---

### Task 5: 验收

**Files:** 不改代码；产出截图与验收记录。

- [x] **Step 1: 跑全部相关测试**

Run: `pytest tests/test_web_*.py tests/test_streaming.py tests/test_project_layout.py tests/test_market_stats.py -q`
Expected: 全绿（基线 7 个 Mock 失败不在这些文件里）。

- [x] **Step 2: 视觉核对（1400×900，亮/暗各一次）**

用 Task 2 的 `DEEP_PAYLOAD`（或 `output/_preview_layout.html`，若还在）渲染，确认：决策在上、K 线在下且通栏；风控评级显示「卖出」；K 线副标题只剩图内一处；进度行在跑动时有 ≥1 个 spinner、未开始的子行为 ○。

- [x] **Step 3: 真跑一次深度分析（可选但推荐）**

`python serve.py` → 浏览器 `深度分析 601398`，观察分析师阶段四个子行是否转圈；跑完后历史回看仍是全 ✓。

- [x] **Step 4: Commit（仅当有截图/文档变更）**

如无代码变更，跳过；验收结论写进 `.workbuddy/memory/2026-11-28.md`。

## Self-Review

- **Spec coverage**：#4 → Task 1；#5 → Task 2；#6/#7 → Task 3；#8 → Task 4；验收 → Task 5。
- **未覆盖/明确不做**：标准分析页并排（用户未确认）；历史 run 的旧事件不含子 STARTED（回看仍全 ✓，属预期）；#8 的方案 B（回退最近交易日）按用户要求后续再议。
- **类型一致**：`decisionOf`、`klineCard()`、`_render_result` 在 Task 2/3 中命名一致；`DEEP_PAYLOAD` 只定义一次。
- **风险**：Task 1 可能影响 `test_streaming.py` 对事件序列的等值断言，Step 4 已要求改为包含式断言，不得删断言；Task 4 抽取纯函数时不得改变 SQL 口径与返回字段名（`market_tool.py` 与情绪分析师都依赖）。

## 执行记录（2026-11-28 22:05–22:12）

| 任务 | 提交 | 验证 |
|---|---|---|
| Task 1 子阶段 started | `92d24e3` | `tests/test_web_agent_trace.py` 9 passed；真实深度分析（601398）事件里四个 `analyst_* started` 都早于任何 `completed` |
| Task 2 决策/K线上下 | `f030087` | node 契约测试：overview 以决策卡开头、决策在 K 线之前 |
| Task 3 评级中文化 + 副标题去重 | `d65a472` | node 契约测试：`>卖出<` 存在、`>sell<` 不存在、说明只出现一次、空数据回落 |
| Task 4 市场统计 NaN | `7281fdf` | `tests/test_market_stats.py` 2 passed；真数据 `2026-11-28 → {}`、`2026-11-27 → 5192` |
| Task 5 验收 | — | web/streaming/layout/market 测试全绿；1400×1300 亮暗截图确认版式与滚动条 |

**未验证到的点**：运行中的 spinner 没截到图（截图落在完成之后），但事件层与前端映射都有测试/代码依据。
**附带发现**：恢复运行中的 run 时，会话区「用时」从页面打开时刻起算（截图 0:37，实际 2:41）；
阶段耗时取自事件时间戳仍然正确。已记为反馈 #9，待查 `startedAt` 来源。
