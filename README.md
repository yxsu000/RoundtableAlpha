# A 股智能分析 Agent

基于 LLM 大模型的智能 A 股投资分析系统，通过自然语言对话完成股票分析、选股筛选、股票对比等任务。

![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)

---

## 核心功能

### 基础功能

| 功能 | 说明 | 示例 |
|------|------|------|
| **个股分析** | 技术面 + 基本面 + 资金面 + 新闻面综合评估 | `分析 000001` |
| **股票名称识别** | 支持股票名称/代码混合输入，自动从5500+只股票中匹配 | `分析华胜天成` |
| **选股筛选** | 价值/趋势/成长/综合多策略选股，支持板块筛选 | `找几只低估值的银行股` |
| **股票对比** | 多只股票横向对比分析 | `对比平安银行和招商银行` |
| **市场概览** | 大盘整体情况分析 | `今天大盘怎么样` |
| **智能追问** | 基于上下文的连续对话 | `适合长期持有吗？` |

### 多智能体深度分析

系统支持多智能体协作深度分析，提供专业级的投资决策报告：

| 智能体 | 角色 | 职责 |
|--------|------|------|
| **分析师团队** | 4个专业分析师 | 技术面、基本面、新闻面、情绪面并行分析 |
| **研究员团队** | 多空辩论 | Bull研究员 vs Bear研究员，多角度验证 |
| **交易员** | 交易决策 | 制定具体交易计划、止损止盈位 |
| **风险团队** | 风险评估 | 激进/保守/中性三方辩论，量化风险 |
| **投资组合经理** | 最终决策 | 综合所有信息给出投资建议，7档评级（强烈买入→强烈卖出） |

**触发方式**：`深度分析华胜天成` 或 `全面分析平安银行`

---

## 快速开始

### 1. 环境要求

- Python 3.10+
- 依赖：`pandas`, `numpy`, `pyarrow`, `loguru`, `python-dotenv`, `loguru`

### 2. 安装依赖

```bash
# 创建 conda 环境（推荐）
conda create -n stock_analysis python=3.10
conda activate stock_analysis

# 安装依赖
pip install -r requirements.txt
```

### 3. 配置

#### 3.1 LLM API 配置

在项目根目录创建 `.env` 文件：

```bash
# LLM API 配置（单模型，最简配置）
LLM_API_KEY=your-api-key-here
LLM_BASE_URL=https://coding.dashscope.aliyuncs.com/v1
LLM_MODEL=kimi-k2.5

# 可选：双层 LLM 配置（快速模型 + 深度模型，v2.3.0+）
# quick 用于分析师/辩论者/交易员等高频调用，deep 用于研究经理/组合经理等关键决策
# 配置后覆盖单模型设置；未配置则回退单模型（向后兼容）
LLM_QUICK_MODEL=deepseek-chat
LLM_QUICK_BASE_URL=https://api.deepseek.com
LLM_QUICK_API_KEY=your-quick-key-here
LLM_DEEP_MODEL=deepseek-reasoner
LLM_DEEP_BASE_URL=https://api.deepseek.com
LLM_DEEP_API_KEY=your-deep-key-here

# 可选：联网搜索（Tavily API）
TAVILY_API_KEY=your-tavily-key
```

#### 3.2 数据配置

初始化数据仓库：

```bash
# 全量初始化（首次使用：dim_stock + 个股日K + 指数日K）
python scripts/init_warehouse.py

# 每日增量更新（个股日K + 指数日K）
python scripts/daily_update.py --workers 8

# 估值（PE/PB）单独回补，可中断续传；数据源为百度股市通（baidu_ttm）
python scripts/backfill_valuation.py --start 2024-01-01
```

### 4. 运行

两种入口，都只在本机跑，共用同一套分析与数据：

```bash
python interact.py           # 命令行：一路滚屏，适合连续追问
python serve.py              # Web 工作台：http://127.0.0.1:8765
python serve.py --port 9000  # 换端口
```

Web 端把一次分析拆成「左侧历史 / 中间对话流 / 右侧结果工作区」：
对话流里能看五个阶段的进度（分析师 → 多空辩论 → 交易员 → 风控 → 终裁），
结果区看评级、K 线、辩论原文、关键事件与确定性指标。**深度分析在后台跑，刷新页面不会重跑**，
完成后在侧栏历史里还能打开。
Web 与 CLI **不要同时开**：两者共用一个 DuckDB 文件锁，同时启动会报 `Could not set lock`。

---

## 使用指南

### 基础分析

```
分析 000001
分析平安银行
分析一下贵州茅台
```

### 多智能体深度分析

```
深度分析华胜天成
全面分析平安银行
多智能体分析茅台
```

### 选股筛选

```
# 综合选股
帮我选股
筛选一些股票

# 策略选股
找几只低估值的股票
找出趋势向上的股票
筛选高成长股票

# 板块选股
找几只低估值的银行股
筛选电力板块的强势股
```

### 股票对比

```
对比 000001 和 600036
对比平安银行和招商银行
比较茅台和五粮液
```

### 市场概览

```
今天大盘怎么样
市场情绪如何
行情好不好
```

### 追问

```
# 分析后追问
适合长期持有吗？
止损位设在哪里？
目标价是多少？
```

### 命令

| 命令 | 说明 |
|------|------|
| `help` | 显示帮助信息 |
| `stats` | 显示数据统计 |
| `quit` / `exit` | 退出系统 |

---

## 项目架构

```
stock_analysis/
├── interact.py                 # 主入口（交互式命令行）
├── interact_simple.py          # 简化入口（单次查询）
├── serve.py                    # Web 工作台入口（仅绑定 127.0.0.1）
├── .env                        # 环境配置（需创建）
├── config/
│   └── config.yaml             # 系统配置
├── data/                       # 数据目录（gitignore）
│   ├── warehouse/stock.duckdb  # DuckDB 本地仓库（主路径）
│   ├── runs/                   # Web 每次运行的 JSON（事件与结果，gitignore）
│   ├── cache/                  # 旧采集缓存（已迁至 ~/.cache/stock_analysis/akshare）
│   └── memory/                 # 运行时记忆（辩论/风控经验）
├── src/
│   ├── conversation/           # 对话层（意图识别 + 工具分发）
│   │   ├── agent.py            # 规则优先 + LLM 兜底意图解析
│   │   ├── context.py          # 上下文管理
│   │   ├── tools/              # 8 个工具
│   │   │   ├── analyze_tool.py       # 标准分析
│   │   │   ├── multi_agent_analyze_tool.py  # 多智能体深度分析
│   │   │   ├── screen_tool.py        # 选股筛选
│   │   │   ├── compare_tool.py       # 股票对比
│   │   │   ├── market_tool.py        # 市场概览
│   │   │   ├── search_tool.py        # 联网搜索（Tavily）
│   │   │   ├── portfolio_tool.py     # 持仓复盘
│   │   │   └── info_tool.py          # 股票信息
│   │   └── utils/
│   │       └── stock_resolver.py     # 三级股票名称解析
│   ├── agents/                 # 多智能体模块
│   │   ├── analysts/           # 分析师团队（4个并行）
│   │   ├── researchers/        # 多空辩论
│   │   ├── trader/             # 交易员
│   │   ├── risk/               # 风险团队（三方辩论）
│   │   ├── portfolio/          # 投资组合经理
│   │   └── utils/              # facts 契约 / 报告渲染 / 事件区块
│   ├── orchestrator/           # 工作流编排
│   │   ├── workflow.py         # 5阶段分析流程
│   │   ├── states.py           # 状态定义
│   │   └── streaming.py        # 流式输出
│   ├── analysis/               # 量化分析引擎（不依赖 LLM）
│   │   ├── stock.py            # 技术分析核心
│   │   ├── indicators.py       # 技术指标计算
│   │   ├── patterns.py         # K线形态识别
│   │   ├── volume_price.py     # 量价分析
│   │   ├── position.py         # 持仓风险分析
│   │   └── strategies/         # 选股策略（价值/趋势/成长）
│   ├── application/            # 应用编排（标准分析 / 报告 / 选股管道）
│   ├── data/                   # 数据层
│   │   ├── unified_data_source.py  # 统一数据源（DuckDB 优先，AKShare 补缺）
│   │   ├── warehouse/          # DuckDB 仓库管理
│   │   ├── adapter/            # 数据适配器
│   │   ├── collectors/         # 采集器（AKShare/Tencent/BaoStock）
│   │   └── pipelines/          # ETL管道（bootstrap/每日更新）
│   ├── llm/                    # LLM 客户端（OpenAI 兼容单实现）
│   ├── memory/                 # 经验记忆 + 反思学习
│   ├── web/                    # Web 层（标准库 http.server，零新依赖）
│   │   ├── server.py           # 路由 / SSE / 静态文件（Host·Origin 双校验）
│   │   ├── service.py          # 对话、K 线、健康状态的门面
│   │   ├── runs.py             # 后台执行 + 事件缓存 + data/runs 落盘
│   │   ├── serialize.py        # 工具输出 → 严格 JSON（NaN/Inf 归一成 null）
│   │   └── static/             # 前端（零构建、零外链）
│   │       ├── index.html      # 三栏骨架
│   │       ├── app.js          # 对话流、五阶段、SSE 生命周期
│   │       ├── result.js       # 结果工作区（评级/K线/辩论/事件/指标）
│   │       ├── kline.js        # 手写 SVG K 线
│   │       ├── md.js           # 转义优先的极简 Markdown
│   │       └── styles.css      # shadcn token + 亮暗双主题
│   └── utils/                  # 通用工具（日志/缓存/错误处理）
└── scripts/                    # 12 个脚本
    ├── verify_*.py             # 6 个验收脚本（units/contracts/trend/data/offline/review_fixes）
    ├── daily_update.py         # 每日增量更新
    ├── init_warehouse.py       # 全量建仓
    ├── pull_valuation.py       # 腾讯 PE/PB 快照（备用；高频请求会被 403）
    └── backfill_*.py           # 财务/行业/估值历史回补（估值走百度 TTM，是表里的实际来源）
```

架构细节（深度分析 5 阶段、facts 数值契约、事件区块、数据与 LLM 层）见
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)。历史方案在 `docs/archive/`，仅供参考，不要按此实施。

---

## 数据说明

### 数据来源

| 数据源 | 类型 | 内容 | 特点 |
|--------|------|------|------|
| **DuckDB** | 本地仓库 | 日K、股票信息、PE/PB估值 | 离线高速查询，主路径 |
| **AKShare** | 网络数据 | 资金流向、北向持股、实时估值、公告研报 | 动态更新，DuckDB 无数据时补缺 |
| **Tencent** | 网络数据 | K线、估值批量拉取 | 每日更新管道使用 |
| **DeepSeek Search** | 网络数据 | 新闻与行业动态 | 新闻分析师专用，独立于对话模型 |

### 数据架构

```
数据请求 → UnifiedDataSource（统一调度）
              ├─ DuckDB 本地仓库（主路径）
              └─ AKShare 网络（补缺）
```

### 数据覆盖

- **股票数量**：5500+ 只A股
- **日期范围**：2024-01-01 至最新交易日
- **更新方式**：每日增量更新管道（`scripts/daily_update.py`）

### 数据字段

| 字段类型 | 字段 |
|----------|------|
| 行情数据 | 开盘价、收盘价、最高价、最低价、成交量、成交额 |
| 涨跌幅 | 日涨跌幅百分比 |
| 估值数据 | PE（市盈率）、PB（市净率） |
| 股本数据 | 流通股本、换手率 |
| 资金数据 | 主力资金流向、北向持股变动 |

---

## 多智能体分析流程

```
用户输入
    │
    ▼
┌─────────────────┐
│  意图识别引擎   │  ← 规则匹配 + LLM纠正
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  分析师团队     │  ← 4个分析师并行分析
│  (并行执行)     │     技术面 / 基本面 / 新闻面 / 资金面
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  多空辩论       │  ← Bull vs Bear 多轮辩论
│                 │     研究主管综合判断（deep模型）
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  交易员决策     │  ← 制定交易计划（quick模型）
│                 │     注入确定性行情快照
│                 │     入场/出场/止损/止盈
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  风险评估辩论   │  ← 激进/保守/中性三方辩论
│                 │     风险经理综合判断
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  投资组合经理   │  ← 最终决策（deep模型）
│                 │     注入确定性行情快照
│                 │     7档评级 / 仓位 / 执行策略
└─────────────────┘
```

---

## 配置说明

### LLM 配置

系统支持多种 LLM 提供商：

| 提供商 | 模型 | 特点 |
|--------|------|------|
| **Moonshot** | kimi-k2.5 | 中文优秀，推荐使用 |
| **DeepSeek** | deepseek-chat | 低成本，快速响应 |
| **通义千问** | qwen-plus | 中文能力强 |
| **OpenAI** | gpt-4 | 综合能力最强 |

### 双层 LLM 架构（v2.3.0+）

系统支持配置 **quick / deep 双模型**，兼顾成本与决策质量：

| 层级 | 适用角色 | 建议模型 |
|------|----------|----------|
| **quick**（快速/便宜） | 分析师团队、多空辩论、交易员、风险团队 | deepseek-chat |
| **deep**（强模型） | 研究经理、投资组合经理、反思系统 | deepseek-reasoner |

配置方式：`config.yaml` 的 `llm.quick` / `llm.deep` 分组，或环境变量 `LLM_QUICK_*` / `LLM_DEEP_*`。未配置时自动回退单一 `llm` 配置（向后兼容）。

### config.yaml 配置

```yaml
llm:
  provider: openai          # 默认提供商
  api_key: ${LLM_API_KEY}
  base_url: ${LLM_BASE_URL}
  model: ${LLM_MODEL}

  # v2.3.0+ 双层 LLM 配置（可选，未配置则回退上方单一 llm）
  quick:                    # 分析师/辩论者/交易员/风控
    model: "deepseek-chat"
    base_url: "https://api.deepseek.com"
    api_key: ""             # 留空则使用 LLM_API_KEY 或 LLM_QUICK_API_KEY
    temperature: 0.7
    max_tokens: 4000
  deep:                     # 研究经理/投资组合经理等关键决策
    model: "deepseek-reasoner"
    base_url: "https://api.deepseek.com"
    api_key: ""
    temperature: 0.7
    max_tokens: 8000

data:
  primary_source: csmar      # 主数据源
  cache_dir: ./data/cache    # 缓存目录

workflow:
  max_debate_rounds: 2       # 多空辩论轮数
  max_risk_rounds: 1         # 风险辩论轮数
  enable_memory: true        # 启用记忆系统
  enable_reflection: false   # 启用反思学习
```

---

## 分析报告示例

### 标准分析报告

```
[REPORT] 平安银行(000001) 分析报告
==================================================

## 技术面分析
- 趋势：震荡向上
- MA5: 10.85 | MA20: 10.72
- MACD: DIF=0.05, DEA=0.03
- 评分：72分

## 基本面分析
- PE: 4.9倍（低估值）
- PB: 0.38倍
- 评分：85分

## 综合评分：78分
评级：良好
```

### 多智能体分析报告

```
[AGENT] 华胜天成(600410) 多智能体分析报告
============================================================
[TIME] 分析耗时: 559.2秒

## [DECISION] 最终决策
----------------------------------------
评级：减持
建议仓位：10%-30%
置信度：75%

## [DEBATE] 多空辩论摘要
----------------------------------------
辩论轮数: 4
...

## [RISK] 风险评估摘要
----------------------------------------
...

## [ANALYSIS] 分析师观点汇总
----------------------------------------
技术分析师：...
基本面分析师：...
新闻分析师：...
资金面分析师：...
```

---

## 记忆系统

系统内置经验记忆系统，可存储和检索历史分析经验：

- **存储位置**：`data/memory/`
- **内容**：分析情境、决策建议、结果反思
- **用途**：相似情境下参考历史经验

---

## 性能指标

| 指标 | 数值 |
|------|------|
| 标准分析耗时 | 10-30秒 |
| 多智能体分析耗时 | 5-10分钟 |
| 股票名称识别准确率 | 95%+ |
| 意图识别准确率 | 90%+ |
| 支持股票数量 | 5500+ |

---

## 免责声明

1. 本系统仅供学习和研究使用
2. 不构成任何投资建议
3. 数据来源为公开渠道，可能存在延迟或错误
4. AI 分析结果仅供参考，投资决策需自行判断
5. 股市有风险，投资需谨慎

---

## 更新日志

### v2.4.0 (2026-11-27) 项目瘦身与规范化

**删除**
- 两份死代码：`src/agent/`（3,836 行，与 `src/conversation/` 已分叉）与 `src/analysis/llm/`（1,913 行）
- v1 报告链：`src/report/`、`src/analysis/market.py`、`StockAnalyzer.generate_report`
- 零引用模块：`src/agents/types.py`、`src/utils/helpers.py`、`src/data/storage/`、`ResultFormatter`
- 未使用的 LLM 客户端：`ClaudeClient`、`QwenClient` 与旧对话引擎 `StockChatEngine`
- `scripts/` 下 20 个一次性脚本（`scripts/` 从 32 个收敛到 12 个）
- `requirements.txt` 中 13 个零引用依赖

**修复**
- 文件缓存过期后既不复用也不删除，4 个月累积 219,406 个文件 / 1.8G；现在读时即删，每日更新启动再清扫一次

**规范化**
- `pyproject.toml` 统一 pytest 配置（`--basetemp`、`live` 标记），新增 `tests/test_project_layout.py` 布局守卫
- 文档收敛：`docs/ARCHITECTURE.md` 按当前实现重写，12 份过期文档移入 `docs/archive/`

### v2.3.0 (2026-08-14)

**新增功能**
- 双层 LLM 架构（quick/deep 双模型）：分析师/辩论者/交易员用快速模型，研究经理/组合经理用强模型，未配置自动回退单模型
- 结构化 LLM 决策输出：研究计划/交易提案/组合决策走 Pydantic Schema + JSON mode 校验（`src/agents/schemas.py`），失败自动回退正则解析
- 反幻觉数据快照：交易员与组合经理 prompt 注入确定性行情快照（OHLCV/MA/MACD/KDJ/RSI/BOLL），禁止模型编造行情
- 投资评级扩展为 7 档（新增 增持、强烈卖出）
- 新闻分析报告渲染：结构化新闻自动生成中文 Markdown 报告

**优化改进**
- 决策智能体输出统一 Markdown 渲染（render_research_plan / render_trader_proposal / render_pm_decision）
- 默认存储从 sqlite 切换为 DuckDB

**问题修复**
- 修复估值脚本写入 schema 不匹配问题（`pull_valuation.py` 按目标表列子集写入）
- 修复股票名称匹配引用不存在的 `symbol` 列（改为 `code`）

### v2.2.0 (2026-07-28)

**新增功能**
- DuckDB本地数据仓库（日K、股票信息、估值数据，离线高速查询）
- PE/PB估值数据端到端集成（`fact_stock_valuation`表，Tencent主源 + AKShare备源）
- 联网搜索工具（Tavily API，支持新闻/公告/行业动态检索）
- 多策略选股系统（价值/趋势/成长/综合策略，支持板块筛选）
- 每日增量更新管道（`daily_update_pipeline`，支持 `--workers` 并发控制）
- 组合分析工具（`portfolio_tool`）

**优化改进**
- LLM-first 意图解析重构（规则快速路径 + LLM单次调用兜底，修复非标股票名崩溃）
- StockResolver 三级解析（硬编码映射 → 数据源搜索 → LLM智能解析）
- 决策解析增强（正则提取结构化声明，7级评级映射，取末尾结论）
- 新闻分析多源增强（AKShare + Tavily 多源聚合，结构化情绪评分）
- 风险量化增强（三方辩论增加量化指标支撑）
- 持仓风险指标（最大回撤、波动率、夏普比率）
- 数据源三级降级（DuckDB → AKShare → CSMAR，自动切换）

**架构变更**
- 数据层重构：`UnifiedDataSource` 统一管理，`fact_stock_valuation` 估值表
- 对话层重构：`src/conversation/` 替代旧 `src/agent/`（意图识别 + 工具分发）

### v2.1.0 (2026-03-25)

**优化改进**
- 数据源架构优化（CSMAR + AKShare分层设计）
- 移除实时行情功能（非核心需求）
- 股票名称智能匹配（支持5500+只股票）
- Windows编码兼容性修复
- 意图识别准确率提升

**问题修复**
- 修复emoji编码错误（Windows GBK兼容）
- 修复股票名称提取逻辑
- 修复数据适配器路径问题

### v2.0.0 (2026-03-24)

**新增功能**
- 多智能体协作深度分析系统
- 4个专业分析师并行分析
- 多空辩论决策机制
- 风险评估团队辩论
- 经验记忆系统

详见 [CHANGELOG.md](CHANGELOG.md)

---

**最后更新**: 2026-11-28