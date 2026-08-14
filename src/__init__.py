"""
A股智能股票分析系统

基于多Agent + LLM的智能投资分析工具

架构层次:
    src/analysis/       - 纯量化分析（技术指标、形态、量价、策略）
    src/application/    - 应用编排（LLM分析、报告、对话、管道）
    src/conversation/   - 对话式Agent（轻量级单Agent交互）
    src/agents/         - 多Agent系统（分析师团队、多空辩论、风险评估）
    src/orchestrator/   - 工作流编排（5步分析流水线）
    src/llm/            - LLM客户端抽象
    src/memory/         - 经验记忆系统
    src/data/           - 数据源（DuckDB仓库 + AKShare）
    src/utils/          - 工具（日志、缓存、错误处理）
"""

__version__ = "2.3.0"
__author__ = "Stock Analysis Team"

# 数据层
from src.data import AkShareCollector, AkShareStorage

# 核心分析层
from src.analysis import (
    PositionAnalyzer,
    MarketAnalyzer,
    StockAnalyzer,
    TechnicalIndicators,
    PatternRecognizer,
    VolumePriceAnalyzer,
    AnalysisContext,
)

# 应用编排层
from src.application import (
    LLMStockAnalyzer,
    LLMReportGenerator,
    StockChatEngine,
    AnalysisPipeline,
)

# LLM层
from src.llm import OpenAIClient, ClaudeClient, QwenClient, PromptManager

# 报告层
from src.report import ReportGenerator

__all__ = [
    # 数据
    "AkShareCollector",
    "AkShareStorage",
    # 核心分析
    "PositionAnalyzer",
    "MarketAnalyzer",
    "StockAnalyzer",
    "TechnicalIndicators",
    "PatternRecognizer",
    "VolumePriceAnalyzer",
    "AnalysisContext",
    # 应用编排
    "LLMStockAnalyzer",
    "LLMReportGenerator",
    "StockChatEngine",
    "AnalysisPipeline",
    # LLM
    "OpenAIClient",
    "ClaudeClient",
    "QwenClient",
    "PromptManager",
    # 报告
    "ReportGenerator",
]
