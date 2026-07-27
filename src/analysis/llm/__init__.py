"""
LLM增强分析模块（向后兼容桥接）

注意：该模块已迁移至 src.application 包。
此文件保留仅为向后兼容，新代码请直接使用：
    from src.application import LLMStockAnalyzer, LLMReportGenerator, StockChatEngine
    from src.analysis.context import AnalysisContext
"""

import warnings

# 向后兼容：从新位置导入
from src.analysis.context import AnalysisContext
from src.application.llm_analyzer import LLMStockAnalyzer
from src.application.report_generator import LLMReportGenerator
from src.application.chat_engine import StockChatEngine

__all__ = [
    "AnalysisContext",
    "LLMStockAnalyzer",
    "LLMReportGenerator",
    "StockChatEngine",
]


def __getattr__(name):
    """延迟警告：提示使用新导入路径"""
    if name in __all__:
        warnings.warn(
            f"从 src.analysis.llm 导入 {name} 已废弃，"
            f"请改用 from src.application import {name}",
            DeprecationWarning,
            stacklevel=2,
        )
    return globals()[name]
