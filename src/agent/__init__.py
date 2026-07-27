# -*- coding: utf-8 -*-
"""
Agent 模块（向后兼容桥接）

注意：该模块已迁移至 src.conversation 包。
此文件保留仅为向后兼容，新代码请直接使用：
    from src.conversation import StockAnalysisAgent
"""

import warnings

# 向后兼容：从新位置导入
from src.conversation import (
    StockAnalysisAgent,
    AgentContext,
    BaseTool,
    ToolResult,
    AnalyzeStockTool,
    ScreenStocksTool,
    CompareStocksTool,
    StockInfoTool,
    MarketOverviewTool,
    get_intent_stats,
    print_intent_stats,
    IntentStats,
)

__all__ = [
    "StockAnalysisAgent",
    "AgentContext",
    "BaseTool",
    "ToolResult",
    "AnalyzeStockTool",
    "ScreenStocksTool",
    "CompareStocksTool",
    "StockInfoTool",
    "MarketOverviewTool",
    "get_intent_stats",
    "print_intent_stats",
    "IntentStats",
]


def __getattr__(name):
    """延迟警告：提示使用新导入路径"""
    if name in __all__:
        warnings.warn(
            f"从 src.agent 导入 {name} 已废弃，"
            f"请改用 from src.conversation import {name}",
            DeprecationWarning,
            stacklevel=2,
        )
    return globals()[name]
