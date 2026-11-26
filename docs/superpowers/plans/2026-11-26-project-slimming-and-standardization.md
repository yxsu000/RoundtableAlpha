# 项目规范化与瘦身 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 按冗余审查结论删掉 5,749 行死代码与 20 个一次性脚本，清理 2.1G 陈旧数据，并把测试配置、依赖清单、文档三层收敛到当前实现（v2.4）的状态。

**Architecture:** 先建验收护栏（pyproject + 布局守卫测试），再按"依赖方向"自外向内删除：整目录死代码 → 依赖它们的脚本 → 门面导入（`src/__init__.py`）→ 零引用模块 → 可选能力（多 provider / 旧对话引擎）→ 数据与依赖 → 文档。每个任务以一次可回滚的 commit 结束，删完即跑验收，不攒到最后。

**Tech Stack:** Python 3.10+ / pytest / DuckDB / pandas+pyarrow / DeepSeek（OpenAI 兼容）/ Rich

**Spec:** `docs/redundancy_audit_2026-11-26.md`（本计划的每一项删除都能在该文件中找到对应证据行）

## Global Constraints

- 解释器固定 `<conda-env>/bin/python`；系统默认 python 无 pandas。
- 6 个 `verify_*.py` **必须串行、逐个执行**（共用 DuckDB 单进程锁，并行会报 `Could not set lock` 的假失败）。`verify_trend.py` 需要 90 秒以上。
- 验收基线（开工前实测记录在 Task 1）：6 个 verify 均为 `0 failed`；pytest 为 `14 failed / 12 errors / 146 passed`。**清理只允许让这个数字变好，不允许变差。**
- pytest 必须带 `--basetemp=./.pytest_tmp`（受限沙箱下 `/tmp/pytest-of-*` 的 mkdir 会被拦，11 个用 `tmp_path` 的测试会误报 `FileExistsError`）。Task 1 之后由 `pyproject.toml` 统一提供。
- 所有删除用 `git rm`（保留 git 历史），禁止对已跟踪目录直接 `rm -rf`。
- 不改 `.env`、不改指标算法、不改 facts 契约（`src/agents/utils/facts.py`）、不动 `tests/` 里既有的失败用例。
- 每个任务结束跑一次 `git status` 确认只动了本任务声明的文件。

## Review Focus

- **`src/__init__.py` 是急切导入门面**：任何 `from src.xxx import ...` 都会先执行它。删掉它导出的任何一个对象而不改它，全项目会一起 `ImportError`。Task 3、4、6 各自包含"改门面 + `import src` 验证"。
- **`scripts/verify_contracts.py` 依赖 `src/application/pipeline.py` 的 `AnalysisPipeline` 与 `src/analysis/strategies/value_strategy.py`**：这两个模块看起来"没人用"，但删了验收脚本直接崩。本计划明确保留。
- **缓存清理只按 mtime 判过期（TTL 4 小时）**：误删 TTL 内的文件不会报错，只会让当天更新全部走网络、超时后才暴露。Task 8 的两个测试分别锁定"仅删过期"和"读时即删"。
- **`__pycache__` 残留**：`src/agent/__pycache__/*.pyc` 若不同时删，删除后仍可能被 import 到，表现为"明明删了还能跑"。Task 2 的守卫测试同时断言 `.pyc` 不存在。
- **文档归档后相对路径失效**：README / ARCHITECTURE 里指向 `docs/xxx.md` 的链接在归档后必须改指 `docs/archive/xxx.md`。Task 10 用 grep 步骤验证没有悬空引用。

---

### Task 1: 验收护栏与测试配置

**Files:**
- Create: `pyproject.toml`
- Create: `tests/test_project_layout.py`
- Modify: `tests/test_workflow.py:12`（`load_dotenv()` 之后）
- Modify: `tests/test_debate_live.py:18`（`load_dotenv()` 之后）

**Interfaces:**
- Produces: `tests/test_project_layout.py` 里的模块常量 `ROOT: Path`、`DELETED_PATHS: list[str]` 与函数 `test_package_imports()`、`test_dead_paths_absent()`；后续所有删除任务只往 `DELETED_PATHS` 追加字符串并跑这一个测试。
- Produces: `pyproject.toml` 的 `[tool.pytest.ini_options]`，后续任务统一用 `pytest`（不带参数）执行。

- [ ] **Step 1: 记录开工基线**

先跑 pytest 记录数字，再逐个跑 verify（串行，一条一条来）：

```bash
cd <repo-root>
<conda-env>/bin/python -m pytest tests/ -q \
  --basetemp=./.pytest_tmp \
  --ignore=tests/test_debate_live.py --ignore=tests/test_workflow.py
for s in verify_units verify_contracts verify_trend verify_data verify_offline verify_review_fixes; do
  echo "== $s"; <conda-env>/bin/python scripts/$s.py 2>&1 | tail -2
done
```

把两段输出原样贴进本次 commit 的 message body。后续每个任务都和这份数字比。

- [ ] **Step 2: 写布局守卫测试**

Create `tests/test_project_layout.py`：

```python
"""项目布局守卫：已清理的模块不得复活。"""
import importlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

# 每个删除任务把自己的路径追加到这里
DELETED_PATHS: list[str] = []


def test_package_imports():
    """门面导入链必须完好：任何 from src.xxx import 都会先执行它。"""
    importlib.import_module("src")


@pytest.mark.parametrize("rel", DELETED_PATHS)
def test_dead_paths_absent(rel):
    assert not (ROOT / rel).exists(), f"{rel} 应已删除，但文件仍在"
```

- [ ] **Step 3: 运行确认通过**

Run: `<conda-env>/bin/python -m pytest tests/test_project_layout.py -q --basetemp=./.pytest_tmp`
Expected: PASS（`DELETED_PATHS` 为空，parametrize 不产生用例）

- [ ] **Step 4: 把两个 live 测试标成 `live` 并用 pyproject 统一配置**

在 `tests/test_workflow.py` 与 `tests/test_debate_live.py` 的 import 段末尾各加一行：

```python
pytestmark = pytest.mark.live  # 需要真实 LLM/网络，默认不跑
```

（两个文件都要补 `import pytest`，若尚未导入。）

Create `pyproject.toml`：

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
# --basetemp 不能省：受限沙箱下 /tmp/pytest-of-* 的 mkdir 会被拦
addopts = "-q --basetemp=./.pytest_tmp -m 'not live'"
markers = [
    "live: 需要真实 LLM/网络，默认不跑（pytest -m live 手动执行）",
]
```

- [ ] **Step 5: 全量跑一次，与基线对比**

Run: `<conda-env>/bin/python -m pytest`
Expected: passed 数与基线一致，failed ≤ 14，errors ≤ 12；`test_project_layout.py` 2 个用例 PASS。

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml tests/test_project_layout.py tests/test_workflow.py tests/test_debate_live.py
git commit -m "chore: 统一 pytest 配置（basetemp/live 标记），加项目布局守卫测试"
```

---

### Task 2: 删除两个整目录死代码 `src/agent/`、`src/analysis/llm/`

**Files:**
- Delete: `src/agent/`（17 文件）
- Delete: `src/analysis/llm/`（5 文件）
- Delete: `scripts/test_agent.py`、`scripts/demo_agent.py`、`scripts/test_agent_interactive.py`
- Modify: `tests/test_project_layout.py`（`DELETED_PATHS`）

**Interfaces:**
- Consumes: `DELETED_PATHS`（Task 1）
- Produces: 无新接口。`src/conversation/` 与 `src/application/` 是唯一对话层实现，后续任务以此为唯一基准。

- [ ] **Step 1: 先加守卫条目，确认它失败**

在 `tests/test_project_layout.py` 的 `DELETED_PATHS` 里改成：

```python
DELETED_PATHS: list[str] = [
    "src/agent",
    "src/analysis/llm",
]
```

并在文件末尾追加（锁定 `__pycache__` 残留）：

```python
def test_no_stale_pyc_in_legacy_dirs():
    assert list(ROOT.glob("src/agent/**/*.pyc")) == []
    assert list(ROOT.glob("src/analysis/llm/**/*.pyc")) == []
```

Run: `<conda-env>/bin/python -m pytest tests/test_project_layout.py -q --basetemp=./.pytest_tmp`
Expected: FAIL —— 4 个用例失败（两个目录存在 + 两个 `.pyc` 存在）

- [ ] **Step 2: 删除目录与依赖它们的脚本**

```bash
git rm -r src/agent src/analysis/llm
git rm scripts/test_agent.py scripts/demo_agent.py scripts/test_agent_interactive.py
find src -name __pycache__ -type d -prune -exec rm -rf {} +
```

（`.pyc` 属于未跟踪产物，只能直接删；`src/` 下的 `__pycache__` 全部重建也无损。）

- [ ] **Step 3: 确认没有残留引用**

```bash
grep -rn "src\.agent\b\|src\.agent\.\|analysis\.llm" --include=*.py src tests scripts examples
```
Expected: 无输出（`docs/` 与 `CHANGELOG.md` 里的历史记录由 Task 10 处理）

- [ ] **Step 4: 跑守卫测试与门面导入**

Run: `<conda-env>/bin/python -m pytest tests/test_project_layout.py -q --basetemp=./.pytest_tmp`
Expected: PASS（4 项全过）
Run: `<conda-env>/bin/python -c "import src; print('ok')"`
Expected: `ok`

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "refactor: 删除 src/agent 与 src/analysis/llm 两份死代码（5,749 行的主体），连带 3 个一次性脚本"
```

---

### Task 3: 移除 v1 报告链（`src/report/` + `MarketAnalyzer` + `StockAnalyzer.generate_report`）

**Files:**
- Delete: `src/report/`（整目录）
- Delete: `src/analysis/market.py`
- Delete: `scripts/test_analysis.py`
- Modify: `src/analysis/stock.py:836-978`（删 `generate_report`）
- Modify: `src/analysis/__init__.py:9,28`
- Modify: `src/__init__.py:25-33,47,49-73`
- Modify: `examples/basic_usage.py:40-98,101-130,173-192`
- Modify: `examples/position_review.py:7,115-126`
- Modify: `tests/test_project_layout.py`（`DELETED_PATHS`）

**Interfaces:**
- Consumes: `DELETED_PATHS`（Task 1）
- Produces: `src/analysis/__init__.py` 不再导出 `MarketAnalyzer`；`StockAnalyzer` 只剩 `analyze()`（`generate_report` 删除后，报告一律走 `src.agents.utils.reports`）。Task 4 会继续改同一个 `src/__init__.py`。

- [ ] **Step 1: 加守卫条目**

`DELETED_PATHS` 追加：

```python
    "src/report",
    "src/analysis/market.py",
```

Run: `pytest tests/test_project_layout.py -q --basetemp=./.pytest_tmp`
Expected: FAIL —— `src/report`、`src/analysis/market.py` 仍存在

- [ ] **Step 2: 删文件与废弃方法**

```bash
git rm -r src/report src/analysis/market.py scripts/test_analysis.py
```

删 `src/analysis/stock.py` 的 `def generate_report(self, analysis_result: Dict[str, Any]) -> str:` 整个方法（第 836–978 行，到 `_rating_to_chinese` 之前结束）。同时删该文件顶部因它而存在的 `import warnings`（若 `warnings` 在别处未使用，`grep -n "warnings\." src/analysis/stock.py` 确认后再删）。

- [ ] **Step 3: 改两个门面文件**

`src/analysis/__init__.py`：删第 9 行 `from src.analysis.market import MarketAnalyzer` 与 `__all__` 里的 `"MarketAnalyzer",`。

`src/__init__.py`：删 `MarketAnalyzer,`（第 27 行）与 `from src.report import ReportGenerator`（第 47 行），以及 `__all__` 里对应的 `"MarketAnalyzer"`、`"ReportGenerator"`。

- [ ] **Step 4: 改写两个示例**

`examples/position_review.py`：删第 7 行 `from src.report import ReportGenerator`；把第 115–126 行（`generator = ReportGenerator()` 到末尾 `print(report)`）替换为：

```python
    print("\n提示：需要 Markdown 报告请使用 python interact.py 的深度分析，")
    print("或直接消费 result 字典（summary / profit_analysis / trade_analysis）。")
```

`examples/basic_usage.py`：删 `position_review()` 里的 `ReportGenerator` 用法（第 44、94–98 行），改为 `print(result["summary"])`；删整个 `market_analysis()` 函数（第 101–130 行）与 `__main__` 里对应段落（第 184–187 行）。

- [ ] **Step 5: 跑守卫与导入，再跑一次全量**

```bash
<conda-env>/bin/python -m pytest tests/test_project_layout.py -q --basetemp=./.pytest_tmp   # PASS
<conda-env>/bin/python -c "import src; print('ok')"                                        # ok
<conda-env>/bin/python -c "from src.analysis import StockAnalyzer; print(hasattr(StockAnalyzer,'generate_report'))"  # False
<conda-env>/bin/python examples/position_review.py | tail -5                                # 无 ImportError
<conda-env>/bin/python scripts/verify_contracts.py | tail -2                                 # 8/0（该脚本依赖 AnalysisPipeline，不能受牵连）
<conda-env>/bin/python -m pytest                                                           # 不劣于基线
```

- [ ] **Step 6: Commit**

```bash
git add -A && git commit -m "refactor: 移除 v1 报告链（ReportGenerator/MarketAnalyzer/generate_report），示例改用 result 字典"
```

---

### Task 4: 移除零引用模块（types / helpers / storage / formatter）

**Files:**
- Delete: `src/agents/types.py`、`src/utils/helpers.py`、`src/data/storage/`（整目录）、`src/conversation/utils/formatter.py`
- Modify: `src/utils/__init__.py:6-11,13-21`
- Modify: `src/data/__init__.py:11,34`
- Modify: `src/conversation/utils/__init__.py:7,9`
- Modify: `src/__init__.py:22,49-73`
- Modify: `tests/test_project_layout.py`（`DELETED_PATHS`）

**Interfaces:**
- Consumes: `DELETED_PATHS`（Task 1）、`src/__init__.py` 已被 Task 3 改过一次
- Produces: `src.utils` 只导出 `get_logger` / `setup_logger`；`src.data` 只导出 `get_data_source` / `UnifiedDataSource` / `AkShareCollector`；`src.conversation.utils` 只导出 `StockResolver`。

- [ ] **Step 1: 加守卫条目**

`DELETED_PATHS` 追加：

```python
    "src/agents/types.py",
    "src/utils/helpers.py",
    "src/data/storage",
    "src/conversation/utils/formatter.py",
```

Run: `pytest tests/test_project_layout.py -q --basetemp=./.pytest_tmp`
Expected: FAIL —— 4 项仍存在

- [ ] **Step 2: 删文件并同步导出**

```bash
git rm src/agents/types.py src/utils/helpers.py src/conversation/utils/formatter.py
git rm -r src/data/storage
```

`src/utils/__init__.py`：删 `from src.utils.helpers import (...)` 整块（5 个函数），`__all__` 只留 `"get_logger"`、`"setup_logger"`。

`src/data/__init__.py`：删第 11 行 `from src.data.storage.akshare_storage import AkShareStorage` 与 `__all__` 里的 `"AkShareStorage"`。

`src/conversation/utils/__init__.py`：删 `from src.conversation.utils.formatter import ResultFormatter`，`__all__` 改为 `["StockResolver"]`。

`src/__init__.py`：删第 22 行的 `AkShareStorage`（保留 `AkShareCollector`）与 `__all__` 里的 `"AkShareStorage"`。

- [ ] **Step 3: 验证**

```bash
<conda-env>/bin/python -m pytest tests/test_project_layout.py -q --basetemp=./.pytest_tmp
<conda-env>/bin/python -c "import src; from src.utils import get_logger; from src.data import get_data_source; from src.conversation.utils import StockResolver; print('ok')"
```
Expected: PASS / `ok`

- [ ] **Step 4: 全量回归**

Run: `<conda-env>/bin/python -m pytest`
Expected: 不劣于基线（`tests/test_analysis/test_indicators.py` 用的是 `PositionAnalyzer`，与本次删除无关）

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "refactor: 删除零引用模块（agents/types、utils/helpers、data/storage、ResultFormatter）"
```

---

### Task 5: LLM 客户端收敛（去掉 claude / qwen）

**Files:**
- Delete: `src/llm/claude_client.py`、`src/llm/qwen_client.py`
- Modify: `src/llm/__init__.py`（import、`__all__`、`configs` 表、provider 分支、自动探测列表）
- Modify: `src/llm/prompt_manager.py:258-289`（删重复的 `create_llm_client`）
- Modify: `src/config.py:126-133`
- Modify: `tests/test_researcher_debate.py:19`
- Modify: `tests/test_project_layout.py`（`DELETED_PATHS`）

**Interfaces:**
- Consumes: `create_llm_client(provider=None, api_key=None, model=None, base_url=None, **kwargs) -> BaseLLMClient`（签名不变）
- Produces: `create_llm_client` 支持的 provider 收敛为 `custom`、`openai`、`deepseek`、`kimi`、`minimax`；传入 `"claude"` / `"qwen"` 时抛 `ValueError: 不支持的LLM提供商`。`create_llm_pair()` 签名不变。

- [ ] **Step 1: 加守卫条目 + 写失败测试**

`DELETED_PATHS` 追加 `"src/llm/claude_client.py"`、`"src/llm/qwen_client.py"`。

在 `tests/test_project_layout.py` 追加：

```python
def test_removed_providers_rejected(monkeypatch):
    from src.llm import create_llm_client

    # 这两个变量存在时 create_llm_client 会走"方式1"直接返回，不校验 provider
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("LLM_BASE_URL", raising=False)

    for provider in ("claude", "qwen"):
        with pytest.raises(ValueError, match="不支持的LLM提供商"):
            create_llm_client(provider=provider, api_key="x", model="y")
```

Run: `pytest tests/test_project_layout.py -q --basetemp=./.pytest_tmp`
Expected: FAIL —— 目录项仍存在；`test_removed_providers_rejected` 因为 `claude`/`qwen` 仍在 `configs` 里而返回客户端（未抛错）

- [ ] **Step 2: 删客户端文件**

```bash
git rm src/llm/claude_client.py src/llm/qwen_client.py
```

- [ ] **Step 3: 改 `src/llm/__init__.py`**

- 删 `from src.llm.claude_client import ClaudeClient`、`from src.llm.qwen_client import QwenClient`
- `__all__` 删 `"ClaudeClient"`、`"QwenClient"`
- 自动探测列表删 `("qwen", "QWEN_API_KEY")` 一项
- `configs` 字典删 `"qwen"`、`"claude"` 两项
- 末尾分支改为只保留 OpenAI 兼容：`return OpenAIClient(api_key=api_key, model=model, base_url=base_url, **kwargs)`
- `list_available_models()` 的 `providers` 字典删 `"qwen"`、`"claude"`

- [ ] **Step 4: 删 `prompt_manager.py` 里的重复工厂**

`src/llm/prompt_manager.py` 第 258 行起整个 `def create_llm_client(provider: str = "openai", **kwargs) -> Any:` 到文件末尾全部删除（它是 `src/llm/__init__.py` 同名函数的影子副本，无人从 `prompt_manager` 导入它）。

- [ ] **Step 5: 清 config 与测试里的残留**

`src/config.py` 删 `# Claude` 与 `# Qwen` 两段（第 126–133 行）。

`tests/test_researcher_debate.py:19` 删 `from src.llm import QwenClient`（该文件只用 `MockLLMClient`，这个 import 从未被使用）。

- [ ] **Step 6: 验证**

```bash
<conda-env>/bin/python -m pytest tests/test_project_layout.py -q --basetemp=./.pytest_tmp   # PASS
<conda-env>/bin/python -m pytest tests/test_researcher_debate.py -q --basetemp=./.pytest_tmp  # 与改动前一致
grep -rn "ClaudeClient\|QwenClient\|ANTHROPIC_API_KEY\|QWEN_API_KEY" --include=*.py src tests scripts examples   # 无输出
```

- [ ] **Step 7: Commit**

```bash
git add -A && git commit -m "refactor: LLM 客户端收敛为 OpenAI 兼容单实现，删除 claude/qwen 客户端与影子工厂"
```

---

### Task 6: 删除旧对话引擎 `StockChatEngine`

**Files:**
- Delete: `src/application/chat_engine.py`
- Delete: `scripts/demo_chat_engine.py`、`scripts/test_llm_analysis.py`
- Modify: `src/application/__init__.py:10,16`
- Modify: `src/__init__.py:36-41,62-65`
- Modify: `tests/test_project_layout.py`（`DELETED_PATHS`）

**Interfaces:**
- Consumes: `src/application` 导出（Task 3/4 未动过它）
- Produces: `src.application` 只导出 `LLMStockAnalyzer`、`LLMReportGenerator`、`AnalysisPipeline`、`PipelineResult`；`src/__init__.py` 同步去掉 `StockChatEngine`。

- [ ] **Step 1: 加守卫条目**

`DELETED_PATHS` 追加 `"src/application/chat_engine.py"`。

Run: `pytest tests/test_project_layout.py -q --basetemp=./.pytest_tmp`
Expected: FAIL —— 该文件仍存在

- [ ] **Step 2: 删文件并改导出**

```bash
git rm src/application/chat_engine.py scripts/demo_chat_engine.py scripts/test_llm_analysis.py
```

`src/application/__init__.py` 删 `from src.application.chat_engine import StockChatEngine` 与 `__all__` 里的 `"StockChatEngine"`。

`src/__init__.py` 的应用编排导入块删 `StockChatEngine,`，`__all__` 删 `"StockChatEngine",`。

- [ ] **Step 3: 验证**

```bash
<conda-env>/bin/python -m pytest tests/test_project_layout.py -q --basetemp=./.pytest_tmp   # PASS
<conda-env>/bin/python -c "import src; from src.application import LLMStockAnalyzer, AnalysisPipeline; print('ok')"  # ok
grep -rn "StockChatEngine" --include=*.py src scripts tests examples   # 无输出
```

- [ ] **Step 4: Commit**

```bash
git add -A && git commit -m "refactor: 删除旧版 StockChatEngine 与两个只服务它的 demo 脚本"
```

---

### Task 7: 清理一次性脚本（剩余 14 个）

**Files:**
- Delete（14 个脚本 + 1 个产物）：
  - `scripts/demo_analysis_depth.py`
  - `scripts/test_akshare_data.py`、`scripts/test_akshare_stability.py`
  - `scripts/test_analysis_modules.py`
  - `scripts/test_analyst_team.py`、`scripts/test_analyst_team_v2.py`
  - `scripts/test_baostock_conn.py`、`scripts/test_enhanced_akshare.py`
  - `scripts/test_indicator_apis.py`、`scripts/test_llm_connection.py`、`scripts/test_multi_agent_llm.py`
  - `scripts/test_unified_data_source.py`
  - `scripts/integrate_csmar_data.py`、`scripts/process_data.py`
  - 根目录 `akshare_stability_report.json`（产物，随生成脚本一起删）
- Modify: `tests/test_project_layout.py`（`DELETED_PATHS`）

**Interfaces:**
- Consumes: 无
- Produces: `scripts/` 最终只剩 12 个文件：`verify_units/contracts/trend/data/offline/review_fixes.py`（6）+ `daily_update.py`、`init_warehouse.py`、`pull_valuation.py`、`backfill_financials.py`、`backfill_industry.py`、`backfill_valuation.py`（6）。
  **`init_warehouse.py` 与 `pull_valuation.py` 必须保留**：前者是 `BootstrapPipeline` 的唯一 CLI 入口，后者是 `fact_stock_valuation` 单日快照的唯一写入方（`DailyUpdatePipeline` 不含估值）。

- [ ] **Step 1: 加守卫条目**

`DELETED_PATHS` 追加这 14 个脚本路径与 `"akshare_stability_report.json"`。

Run: `pytest tests/test_project_layout.py -q --basetemp=./.pytest_tmp`
Expected: FAIL —— 15 项仍存在

- [ ] **Step 2: 删除**

```bash
git rm scripts/demo_analysis_depth.py scripts/test_akshare_data.py scripts/test_akshare_stability.py \
       scripts/test_analysis_modules.py scripts/test_analyst_team.py scripts/test_analyst_team_v2.py \
       scripts/test_baostock_conn.py scripts/test_enhanced_akshare.py scripts/test_indicator_apis.py \
       scripts/test_llm_connection.py scripts/test_multi_agent_llm.py scripts/test_unified_data_source.py \
       scripts/integrate_csmar_data.py scripts/process_data.py akshare_stability_report.json
```

- [ ] **Step 3: 验证**

```bash
<conda-env>/bin/python -m pytest tests/test_project_layout.py -q --basetemp=./.pytest_tmp   # PASS
ls scripts/*.py | wc -l   # 12
grep -rn "scripts/test_\|scripts/demo_" --include=*.py src tests   # 无输出
```

- [ ] **Step 4: Commit**

```bash
git add -A && git commit -m "chore: 清理 14 个 2026-07-29 的一次性脚本，scripts/ 收敛到 6 个验收 + 6 个运维"
```

---

### Task 8: 缓存自清理与数据目录清空

**Files:**
- Modify: `src/data/collectors/base.py`（新增 `purge_expired_cache()`，`_read_cache()` 过期即删）
- Modify: `scripts/daily_update.py`（启动时清扫）
- Test: `tests/test_data/test_collectors.py`（新增 2 个用例）

**Interfaces:**
- Produces: `purge_expired_cache(cache_dir: Path | str, ttl_seconds: float) -> int`（模块级函数，位于 `src/data/collectors/base.py`，返回删除的文件数）。`BaseCollector._read_cache(cache_key: str) -> Optional[pd.DataFrame]` 签名不变，行为增加"过期即 unlink"。

- [ ] **Step 1: 写两个失败测试**

在 `tests/test_data/test_collectors.py` 末尾追加：

```python
import os
import time


def test_purge_expired_cache_removes_only_stale(tmp_path):
    from src.data.collectors.base import purge_expired_cache

    old, new = tmp_path / "old.parquet", tmp_path / "new.parquet"
    old.write_bytes(b"")
    new.write_bytes(b"")
    stale = time.time() - 7200
    os.utime(old, (stale, stale))

    removed = purge_expired_cache(tmp_path, ttl_seconds=3600)

    assert removed == 1
    assert not old.exists()
    assert new.exists()


def test_read_cache_deletes_expired_entry(tmp_path):
    from src.data.collectors.base import BaseCollector

    collector = BaseCollector(cache_dir=str(tmp_path), cache_ttl_hours=0.001)
    f = tmp_path / "abc.parquet"
    f.write_bytes(b"")
    stale = time.time() - 600
    os.utime(f, (stale, stale))

    assert collector._read_cache("abc") is None
    assert not f.exists()
```

Run: `pytest tests/test_data/test_collectors.py::test_purge_expired_cache_removes_only_stale tests/test_data/test_collectors.py::test_read_cache_deletes_expired_entry -q --basetemp=./.pytest_tmp`
Expected: FAIL —— `ImportError: cannot import name 'purge_expired_cache'`；第二个用例 `assert f.exists()` 失败

- [ ] **Step 2: 实现**

`src/data/collectors/base.py`：在 `class BaseCollector` 之前加模块级函数：

```python
def purge_expired_cache(cache_dir, ttl_seconds: float) -> int:
    """删除 cache_dir 下 mtime 早于 ttl 的 parquet，返回删除数量。"""
    root = Path(cache_dir)
    if not root.is_dir():
        return 0
    cutoff = time.time() - ttl_seconds
    removed = 0
    for f in root.glob("*.parquet"):
        try:
            if f.stat().st_mtime < cutoff:
                f.unlink()
                removed += 1
        except OSError:
            continue
    return removed
```

`_read_cache` 里把过期分支改成：

```python
        age = time.time() - cache_file.stat().st_mtime
        if age > self.cache_ttl_seconds:
            cache_file.unlink(missing_ok=True)
            return None
```

- [ ] **Step 3: 让每日更新启动时清扫**

`scripts/daily_update.py`：在 `DailyUpdatePipeline(...).run(...)` 之前插入（`src.data.collectors.base` 的 TTL 与 pipeline 默认一致，取 4 小时）：

```python
from src.data.collectors.base import purge_expired_cache

removed = purge_expired_cache("./data/cache/akshare", ttl_seconds=4 * 3600)
logger.info(f"清理过期缓存 {removed} 个")
```

- [ ] **Step 4: 跑测试**

Run: `pytest tests/test_data/test_collectors.py -q --basetemp=./.pytest_tmp`
Expected: 两个新用例 PASS（其余用例依赖网络的既有失败不变）

- [ ] **Step 5: 一次性清空历史垃圾**

```bash
cd <repo-root>
find data/cache -type f -mmin +240 -delete            # 214,202 个，约 1.7G（TTL 4 小时，过期文件永不复用）
find data/cache -type d -empty -delete
rm -f data/warehouse/stock.duckdb.bak-20261124        # 310M，代码零引用
rm -f data/warehouse/.bootstrap_checkpoint.json       # 2026-07-29 的陈旧断点
rm -f data/memory/test_memory.json                    # 测试残留
rmdir practice 2>/dev/null
rm -rf __pycache__                                    # 根目录残留（已 gitignore）
```

Expected: `du -sh data/cache` 降到几十 MB；`ls data/warehouse` 只剩 `stock.duckdb`

- [ ] **Step 6: 离线验收**

Run: `<conda-env>/bin/python scripts/verify_offline.py`
Expected: 14 / 0（与基线一致；缓存清理不影响离线验收）

- [ ] **Step 7: Commit**

```bash
git add src/data/collectors/base.py scripts/daily_update.py tests/test_data/test_collectors.py
git commit -m "fix: 缓存过期即删，每日更新启动时清扫历史缓存；清理 1.7G 过期文件与陈旧备份"
```

---

### Task 9: 依赖瘦身与 .gitignore

**Files:**
- Modify: `requirements.txt`
- Modify: `.gitignore`
- Test: `tests/test_project_layout.py`（新增依赖守卫）

**Interfaces:**
- Consumes: 无
- Produces: `requirements.txt` 为唯一依赖清单（本项目不打包，不引入 `[project]` 段）。

- [ ] **Step 1: 写依赖守卫测试**

在 `tests/test_project_layout.py` 追加：

```python
REMOVED_DEPS = [
    "tushare", "aiohttp", "pandas_ta", "langchain", "sqlalchemy",
    "matplotlib", "plotly", "fastapi", "uvicorn", "streamlit",
    "apscheduler", "tqdm", "anthropic",
]


def test_removed_dependencies_not_imported():
    offenders = []
    for py in (ROOT / "src").rglob("*.py"):
        text = py.read_text(encoding="utf-8", errors="ignore")
        for dep in REMOVED_DEPS:
            if f"import {dep}" in text or f"from {dep}" in text:
                offenders.append(f"{py.relative_to(ROOT)}: {dep}")
    assert offenders == []
```

Run: `pytest tests/test_project_layout.py -q --basetemp=./.pytest_tmp`
Expected: PASS（这些包本来就没被 import —— 该测试是防回流护栏，不是失败驱动）

- [ ] **Step 2: 重写 `requirements.txt`**

```text
# 数据获取
akshare>=1.12.0
requests>=2.28.0

# 数据处理（pyarrow 必须保留：pandas 的 parquet 读写依赖它，尽管代码里没有 import）
pandas>=2.0.0
numpy>=1.24.0
pyarrow>=15.0.0

# 存储
duckdb>=1.0.0

# LLM（DeepSeek 走 OpenAI 兼容协议）
openai>=1.0.0
tavily-python>=0.3.0

# 配置与日志
pyyaml>=6.0
python-dotenv>=1.0.0
loguru>=0.7.0
pydantic>=2.0.0

# 终端渲染
rich>=13.0.0

# 记忆检索
rank-bm25>=0.2.2

# 测试
pytest>=7.4.0
```

- [ ] **Step 3: 补 `.gitignore`**

在 `# Output files` 段之前插入：

```gitignore
# 运行时产物（由 conversation/agent.py 的 export_report 每次退出重写）
intent_stats_report.json
*.bak-*

# 文档归档（保留在仓库但不参与检索时可放开；当前保留入库）
```

- [ ] **Step 4: 把已入库的产物移出索引并验证安装**

```bash
git rm --cached intent_stats_report.json
<conda-env>/bin/python -c "import src; print('ok')"
```

再在一个干净 venv 里验证依赖清单可用（可选，需网络）：

```bash
python3 -m venv /tmp/slimcheck && /tmp/slimcheck/bin/pip install -q -r requirements.txt && echo install-ok
```

- [ ] **Step 5: Commit**

```bash
git add requirements.txt .gitignore tests/test_project_layout.py
git commit -m "chore: 依赖从 33 个收敛到 17 个（删 13 个零引用包），运行产物移出 git 索引"
```

---

### Task 10: 文档归档与重写

**Files:**
- Create: `docs/archive/`（移入 8 份）
- Create: `docs/reference/`（移入 1 份）
- Delete: `memory/MEMORY.md`
- Rewrite: `docs/ARCHITECTURE.md`、`README.md`（架构图与版本段）、`CHANGELOG.md`（补 8 月至今）
- Modify: `src/__init__.py:18`（版本号）

**Interfaces:**
- Consumes: Task 2–9 的最终目录结构（文档必须描述删完之后的状态）
- Produces: `docs/ARCHITECTURE.md` 成为唯一架构正典；`docs/archive/` 存放历史方案；`__version__ = "2.4.0"`。

- [ ] **Step 1: 归档**

```bash
mkdir -p docs/archive docs/reference
git mv UPGRADE_PLAN.md docs/archive/
git mv docs/UPGRADE_PROGRESS.md docs/archive/
git mv docs/QUICK_REFERENCE.md docs/archive/
git mv docs/data_enhancement_plan.md docs/archive/
git mv docs/data_source_architecture.md docs/archive/
git mv docs/network_stability_solution.md docs/archive/
git mv docs/news_sentiment_optimization.md docs/archive/
git mv docs/deep_analysis_issues_2026-11-24.md docs/archive/
git mv docs/superpowers/plans/2026-11-24-analyst-facts-contract.md docs/archive/
git mv docs/superpowers/plans/2026-11-25-news-search-deepseek.md docs/archive/
git mv docs/superpowers/plans/2026-11-26-news-role-in-report.md docs/archive/
git mv docs/superpowers/plans/2026-11-26-remove-news-relevance.md docs/archive/
# 注意：本计划自身（2026-11-26-project-slimming-and-standardization.md）留在 plans/ 不动
git mv DEEP_RESEARCH_TradingAgents_架构解析.md docs/reference/
git rm memory/MEMORY.md
```

`docs/archive/README.md` 新建，内容：

```markdown
# 归档文档

这些文档描述的是已经不存在或已被取代的实现，仅作追溯用途。**不要按此实施。**

| 文件 | 冻结于 | 被什么取代 |
|---|---|---|
| UPGRADE_PLAN.md | 2026-03 | 实际实现（v2.0–v2.3） |
| UPGRADE_PROGRESS.md / QUICK_REFERENCE.md | 2026-03 / 07 | docs/ARCHITECTURE.md |
| data_enhancement_plan.md / data_source_architecture.md | 2026-03 / 07 | DuckDB 本地仓主路径 |
| network_stability_solution.md | 2026-07 | src/data/collectors/base.py 重试与缓存 |
| news_sentiment_optimization.md | 2026-07 | DeepSeek Search（2026-11-25） |
| deep_analysis_issues_2026-11-24.md | 2026-11 | facts 契约与事件区块（问题 3.1 已修） |
| plans/2026-11-*.md | 2026-11 | 执行记录 |
```

- [ ] **Step 2: 重写 `docs/ARCHITECTURE.md`**

按删完之后的真实结构写四段：入口层（`interact.py` → `src/conversation/`）→ 编排层（`src/orchestrator/` 5 阶段）→ 智能体层（`src/agents/`）→ 数据与 LLM 层（`src/data/`、`src/llm/`）。必须写进三条当前实现才有的内容：

- 数值契约：`AgentResult.metadata["facts"]` → `state["xxx_report"]["facts"]` → `reports.format_analyst_reports` 渲染的"确定性指标快照"，缺数据渲染 `数据不足`。
- 事件区块：`news_events.collect_evidence/attach_evidence/render_events`，由 `reports.events_block` 单一通道注入 9 个下游与最终报告。
- LLM：只有 OpenAI 兼容实现，quick/deep 双层由 `create_llm_pair()` 读 `config.yaml` 的 `llm.quick/deep`。

顶部标注 `> 最后更新: 2026-11-26（v2.4.0 瘦身后）`。

- [ ] **Step 3: 修 README**

三处必改：
1. "项目架构"代码块：删 `data/raw`、`data/processed`、`data/merged`（已不存在），DuckDB 路径改为 `data/warehouse/stock.duckdb`，`scripts/` 只列 `daily_update.py` / `init_warehouse.py` / `pull_valuation.py` / `backfill_*.py` / `verify_*.py`；`src/` 下去掉 `report/`、`data/storage/`、`llm/claude_client.py` 的暗示（`llm/` 注明"OpenAI 兼容单实现"）。
2. "更新日志"段顶部补 v2.4.0 一条：删死代码 5,749 行、脚本 20 个、依赖 13 个、文档归档 12 份。
3. 全文 `pull_valuation.py` 的引用保留（脚本仍在）。

- [ ] **Step 4: 补 CHANGELOG 与版本号**

`CHANGELOG.md` 顶部新增：

```markdown
## [v2.4.0] - 2026-11-26 项目瘦身与规范化

### 删除
- `src/agent/`（3,836 行）与 `src/analysis/llm/`（1,913 行）两份死代码
- `src/report/`、`src/analysis/market.py`、`src/agents/types.py`、`src/utils/helpers.py`、`src/data/storage/`
- `StockChatEngine`、`ClaudeClient`、`QwenClient`
- `scripts/` 下 20 个 2026-07-29 的一次性脚本
- `requirements.txt` 中 13 个零引用依赖

### 修复
- 文件缓存过期后不再被复用也不被删除，导致 4 个月累积 219,406 个文件 / 1.8G
- `pyproject.toml` 统一 pytest 配置（`--basetemp`、`live` 标记），`tests/test_project_layout.py` 守卫已删模块

### 文档
- 12 份冻结在 7 月的文档移入 `docs/archive/`，外部研究笔记移入 `docs/reference/`，`docs/ARCHITECTURE.md` 按当前实现重写
```

`src/__init__.py:18` 改 `__version__ = "2.4.0"`。

- [ ] **Step 5: 验证没有悬空引用**

```bash
grep -rn "docs/UPGRADE_PROGRESS\|docs/QUICK_REFERENCE\|docs/data_enhancement_plan\|docs/network_stability\|docs/news_sentiment_optimization\|docs/data_source_architecture" README.md USAGE.md docs/*.md
```
Expected: 无输出，或只指向 `docs/archive/...`

```bash
grep -rn "src/agent/\|analysis/llm\|src/report" README.md docs/ARCHITECTURE.md
```
Expected: 无输出

- [ ] **Step 6: Commit**

```bash
git add -A && git commit -m "docs: 归档 10 份过期文档，ARCHITECTURE/README/CHANGELOG 对齐 v2.4 实现"
```

---

### Task 11: 最终验收

**Files:**
- 无代码改动（只跑验收 + 收尾 commit）

**Interfaces:**
- Consumes: 前 10 个任务的全部产出
- Produces: 一份可复核的验收记录（写进 commit message）

- [ ] **Step 1: 逐个跑 6 个 verify（串行）**

```bash
cd <repo-root>
for s in verify_units verify_contracts verify_trend verify_data verify_offline verify_review_fixes; do
  echo "== $s"; <conda-env>/bin/python scripts/$s.py 2>&1 | tail -2
done
```
Expected: 均为 `14/0`、`8/0`、`7/0`、`8/0`、`14/0`、`8/0` 形式（与 Task 1 基线一致；若 `verify_contracts` 因网络落到 2/3，先重跑一次确认是网络而非代码）

- [ ] **Step 2: 全量 pytest**

Run: `<conda-env>/bin/python -m pytest`
Expected: failed ≤ 14、errors ≤ 12（不得新增失败）；`test_project_layout.py` 全 PASS

- [ ] **Step 3: 规模与磁盘对账**

```bash
find src -name "*.py" | wc -l          # 期望 ~100（原 133）
find src -name "*.py" | xargs wc -l | tail -1   # 期望 ~28,000（原 33,746）
ls scripts/*.py | wc -l                # 期望 12
du -sh data/                            # 期望 < 600M（原 2.5G）
git diff --stat HEAD~10 | tail -1
```

- [ ] **Step 4: 收尾提交（把验收数字写进 message body）**

```bash
git commit --allow-empty -m "chore: v2.4.0 瘦身验收

verify: units 14/0 · contracts 8/0 · trend 7/0 · data 8/0 · offline 14/0 · review_fixes 8/0
pytest: 14 failed / 12 errors / N passed（不劣于 v2.3 基线 14/12/146）
src: 133 → N 文件，33,746 → N 行
scripts: 32 → 12；data: 2.5G → N"
```

（把 N 换成 Step 3 的实测值。）

---

## 附：不删除但需要知道的三件事

1. **`scripts/init_warehouse.py` 与 `scripts/pull_valuation.py` 保留**：前者是 `BootstrapPipeline` 唯一 CLI 入口，后者是单日估值快照唯一写入方。审查报告 3.3 节曾把它们列进"07-29 一批"，本计划已按实际依赖纠正。
2. **`src/application/pipeline.py` 与 `src/analysis/strategies/` 保留**：`verify_contracts.py` 直接依赖它们，属验收基线的一部分。
3. **`docs/superpowers/plans/` 归档而非删除**：4 份计划是 11 月三次重构的决策记录（含被否决的方案与实测数字），追溯价值高于维护成本。
