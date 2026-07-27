# 系统架构文档

> 最后更新: 2026-07-26 (v2.1.0 架构重构后)

## 分层架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        入口层 (Entry)                            │
│   interact.py / interact_simple.py / scripts/                    │
└────────────────────────────┬────────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────────┐
│                    应用编排层 (src/application/)                   │
│  LLMStockAnalyzer │ LLMReportGenerator │ StockChatEngine         │
│  AnalysisPipeline (选股→分析→推荐)                                │
└────────────────────────────┬────────────────────────────────────┘
                             │
          ┌──────────────────┼──────────────────┐
          ▼                                     ▼
┌─────────────────────┐           ┌─────────────────────────────┐
│ 对话Agent (v1轻量)   │           │ 多Agent系统 (v2深度)          │
│ src/conversation/    │           │ src/agents/ + src/orchestrator│
│ StockAnalysisAgent   │           │ AnalystTeam → Debate →       │
│ + Tools              │           │ RiskTeam → Trader → Portfolio │
└────────┬────────────┘           └──────────────┬──────────────┘
         │                                       │
┌────────▼───────────────────────────────────────▼────────────────┐
│                    核心分析层 (src/analysis/)                      │
│  StockAnalyzer │ MarketAnalyzer │ PositionAnalyzer               │
│  TechnicalIndicators │ PatternRecognizer │ VolumePriceAnalyzer    │
│  AnalysisContext │ strategies/ (选股策略)                         │
│  ⚠️ 纯量化计算，不依赖 LLM                                       │
└─────────────────────────────────────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────────┐
│                    基础设施层 (Infrastructure)                    │
│  src/llm/ (LLM客户端)  │  src/memory/ (经验记忆)                 │
│  src/data/ (数据源)     │  src/utils/ (日志/缓存/错误处理)         │
│  src/types.py (Protocol + TypedDict)                             │
└─────────────────────────────────────────────────────────────────┘
```

## 目录结构

```
src/
├── __init__.py              # 顶层导出
├── types.py                 # 类型定义 (DataSourceProtocol, TypedDict)
├── config.py                # 配置管理
│
├── analysis/                # 核心量化分析（无LLM依赖）
│   ├── indicators.py        # 技术指标 (MA/MACD/KDJ/RSI/BOLL/ATR)
│   ├── patterns.py          # K线形态识别 (14种经典形态)
│   ├── volume_price.py      # 量价分析 (OBV/VWAP/资金流)
│   ├── stock.py             # 个股综合分析 + 评分
│   ├── market.py            # 大盘分析
│   ├── position.py          # 持仓分析
│   ├── context.py           # AnalysisContext (分析结果数据对象)
│   ├── strategies/          # 选股策略 (Strategy模式)
│   │   ├── base.py          # BaseStrategy + CompositeStrategy
│   │   ├── value_strategy.py
│   │   ├── trend_strategy.py
│   │   ├── growth_strategy.py
│   │   └── screener.py      # StockScreener (Facade)
│   └── llm/                 # ⚠️ 已废弃，桥接到 src/application
│
├── application/             # 应用编排层
│   ├── llm_analyzer.py      # LLMStockAnalyzer (LLM增强分析)
│   ├── report_generator.py  # LLMReportGenerator (报告生成)
│   ├── chat_engine.py       # StockChatEngine (对话引擎)
│   └── pipeline.py          # AnalysisPipeline (选股→分析管道)
│
├── conversation/            # 对话式Agent (原 src/agent/)
│   ├── agent.py             # StockAnalysisAgent (意图识别+工具路由)
│   ├── context.py           # AgentContext (对话状态)
│   ├── tools/               # 工具集 (analyze/screen/compare/info/market)
│   └── utils/               # 格式化、股票名称解析
│
├── agents/                  # 多Agent深度分析系统
│   ├── base.py              # BaseAgent + AgentResult
│   ├── analysts/            # 分析团队 (技术/基本面/新闻/情绪)
│   ├── researchers/         # 多空辩论 (Bull vs Bear + 评审)
│   ├── risk/                # 风险辩论 (激进/保守/中性 + 评审)
│   ├── trader/              # 交易决策
│   └── portfolio/           # 组合管理 (最终裁决)
│
├── orchestrator/            # 工作流编排
│   ├── workflow.py          # AnalysisWorkflow (5步流水线)
│   ├── streaming.py         # StreamingWorkflow (实时事件)
│   └── progress_display.py  # 终端进度条
│
├── llm/                     # LLM客户端抽象
│   ├── base.py              # BaseLLMClient (ABC)
│   ├── openai_client.py
│   ├── claude_client.py
│   ├── qwen_client.py
│   └── prompt_manager.py
│
├── memory/                  # 经验记忆
│   ├── experience_memory.py # BM25经验检索
│   └── reflection.py        # LLM反思系统
│
├── data/                    # 数据源
│   ├── unified_data_source.py  # UnifiedDataSource (主数据源)
│   └── ...
│
├── utils/                   # 工具
│   ├── logger.py            # loguru日志
│   ├── cache.py             # 三层缓存 (内存/文件/分析)
│   ├── error_handler.py     # 错误处理 (retry/circuit_breaker/safe_execute)
│   └── helpers.py           # 通用工具函数
│
└── report/                  # 报告模板 (v1)
```

## 关键设计决策

### 1. 双路径分析模式

| 路径 | 模块 | 适用场景 | 耗时 |
|------|------|----------|------|
| v1 轻量 | `src/conversation/` + `src/application/LLMStockAnalyzer` | 快速问答、单股分析 | ~5s |
| v2 深度 | `src/agents/` + `src/orchestrator/` | 投资决策、多维度辩论 | ~30-60s |

### 2. 类型安全

- `src/types.py` 定义了 `DataSourceProtocol`（数据源接口契约）
- 分析结果使用 `TypedDict`（`StockAnalysisResult`, `ScoreResult` 等）
- 上层代码应依赖 Protocol 而非具体实现

### 3. 错误处理策略

- 核心分析层：`@safe_execute` 装饰器，单维度失败不影响整体
- 数据获取：`@retry` + `CircuitBreaker`
- LLM调用：try/except + 优雅降级文本

### 4. 评分权重可配置

```python
# 默认权重
DEFAULT_SCORE_WEIGHTS = {
    "technical_score": 0.35,
    "fundamental_score": 0.25,
    "pattern_score": 0.20,
    "volume_price_score": 0.20,
}

# 自定义
analyzer = StockAnalyzer(score_weights={
    "technical_score": 0.50,
    "fundamental_score": 0.20,
    "pattern_score": 0.15,
    "volume_price_score": 0.15,
})
```

## 迁移指南

| 旧导入 | 新导入 | 状态 |
|--------|--------|------|
| `from src.analysis.llm import LLMStockAnalyzer` | `from src.application import LLMStockAnalyzer` | 旧路径可用但废弃 |
| `from src.analysis.llm import AnalysisContext` | `from src.analysis.context import AnalysisContext` | 旧路径可用但废弃 |
| `from src.agent import StockAnalysisAgent` | `from src.conversation import StockAnalysisAgent` | 旧路径可用但废弃 |
