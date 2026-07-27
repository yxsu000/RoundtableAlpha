# src/agents/types.py
"""
智能体类型定义

定义智能体相关的类型和枚举
"""

from enum import Enum
from typing import TypedDict, List, Optional, Dict, Any


class AgentType(Enum):
    """智能体类型枚举"""
    # 分析师
    TECHNICAL_ANALYST = "technical_analyst"
    FUNDAMENTAL_ANALYST = "fundamental_analyst"
    NEWS_ANALYST = "news_analyst"
    SENTIMENT_ANALYST = "sentiment_analyst"

    # 研究员
    BULL_RESEARCHER = "bull_researcher"
    BEAR_RESEARCHER = "bear_researcher"
    RESEARCH_MANAGER = "research_manager"

    # 交易员
    TRADER = "trader"

    # 风险管理
    AGGRESSIVE_ANALYST = "aggressive_analyst"
    CONSERVATIVE_ANALYST = "conservative_analyst"
    NEUTRAL_ANALYST = "neutral_analyst"
    RISK_MANAGER = "risk_manager"

    # 投资组合
    PORTFOLIO_MANAGER = "portfolio_manager"


class DecisionType(Enum):
    """决策类型枚举"""
    STRONG_BUY = "强烈买入"
    BUY = "买入"
    HOLD = "持有"
    REDUCE = "减持"
    SELL = "卖出"


class TrendDirection(Enum):
    """趋势方向枚举"""
    UP = "上升"
    DOWN = "下降"
    SIDEWAYS = "横盘"


@TypedDict
class AnalystReport:
    """分析师报告"""
    analyst_type: str
    content: str
    score: float
    signals: List[str]
    confidence: float


@TypedDict
class DebateRound:
    """辩论轮次"""
    speaker: str
    content: str
    round_number: int


@TypedDict
class RiskAssessment:
    """风险评估"""
    risk_level: str  # low, medium, high
    risk_factors: List[str]
    mitigation_suggestions: List[str]
    position_suggestion: float  # 0.0 - 1.0