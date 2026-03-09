"""
大盘分析模块
"""

from typing import Dict, List, Optional, Any
from datetime import date, datetime
import pandas as pd
import numpy as np

from src.analysis.indicators import TechnicalIndicators
from src.utils.logger import get_logger

logger = get_logger(__name__)


class MarketAnalyzer:
    """大盘分析器"""

    # 默认监控指数
    DEFAULT_INDICES = [
        {"code": "000001", "name": "上证指数"},
        {"code": "399001", "name": "深证成指"},
        {"code": "399006", "name": "创业板指"},
        {"code": "000300", "name": "沪深300"},
        {"code": "000016", "name": "上证50"},
        {"code": "399005", "name": "中小板指"},
    ]

    def __init__(self, indices: Optional[List[Dict[str, str]]] = None):
        """
        初始化大盘分析器

        Args:
            indices: 监控指数列表
        """
        self.indices = indices or self.DEFAULT_INDICES

    def analyze(
        self,
        index_data: Dict[str, pd.DataFrame],
        north_flow: Optional[pd.DataFrame] = None,
        market_breadth: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        执行大盘分析

        Args:
            index_data: 指数数据字典 {index_code: DataFrame}
            north_flow: 北向资金数据
            market_breadth: 市场宽度数据

        Returns:
            分析结果字典
        """
        result = {
            "date": datetime.now().strftime("%Y-%m-%d"),
            "technical": self._analyze_technical(index_data),
            "capital_flow": self._analyze_capital_flow(north_flow),
            "market_breadth": self._analyze_breadth(market_breadth),
            "sentiment": {},
            "suggestion": "",  # 由LLM模块填充
        }

        return result

    def _analyze_technical(
        self,
        index_data: Dict[str, pd.DataFrame]
    ) -> Dict[str, Any]:
        """技术面分析"""
        result = {}

        for code, df in index_data.items():
            if df.empty:
                continue

            # 添加技术指标
            df = TechnicalIndicators.add_all_indicators(df)

            latest = df.iloc[-1]
            prev = df.iloc[-2] if len(df) > 1 else latest

            index_result = {
                "code": code,
                "date": latest.get("date"),
                "close": latest.get("close"),
                "change_pct": latest.get("pct_change"),
                "volume": latest.get("volume"),
                "amount": latest.get("amount"),
                "ma5": latest.get("MA5"),
                "ma10": latest.get("MA10"),
                "ma20": latest.get("MA20"),
                "ma60": latest.get("MA60"),
                "macd": {
                    "dif": latest.get("DIF"),
                    "dea": latest.get("DEA"),
                    "macd": latest.get("MACD"),
                },
                "kdj": {
                    "k": latest.get("K"),
                    "d": latest.get("D"),
                    "j": latest.get("J"),
                },
                "rsi": latest.get("RSI"),
                "boll": {
                    "upper": latest.get("BOLL_UPPER"),
                    "mid": latest.get("BOLL_MID"),
                    "lower": latest.get("BOLL_LOWER"),
                },
                "trend": self._determine_trend(df),
                "signal": self._generate_signal(df),
            }

            result[code] = index_result

        return result

    def _determine_trend(self, df: pd.DataFrame) -> str:
        """判断趋势"""
        if len(df) < 20:
            return "unknown"

        latest = df.iloc[-1]
        close = latest.get("close", 0)
        ma5 = latest.get("MA5", 0)
        ma10 = latest.get("MA10", 0)
        ma20 = latest.get("MA20", 0)

        if close > ma5 > ma10 > ma20:
            return "strong_up"
        elif close > ma20 and ma5 > ma10:
            return "up"
        elif close < ma5 < ma10 < ma20:
            return "strong_down"
        elif close < ma20 and ma5 < ma10:
            return "down"
        else:
            return "sideways"

    def _generate_signal(self, df: pd.DataFrame) -> str:
        """生成技术信号"""
        if len(df) < 2:
            return "hold"

        latest = df.iloc[-1]
        prev = df.iloc[-2]

        # MACD金叉/死叉
        macd = latest.get("MACD", 0)
        macd_prev = prev.get("MACD", 0)

        dif = latest.get("DIF", 0)
        dea = latest.get("DEA", 0)
        dif_prev = prev.get("DIF", 0)
        dea_prev = prev.get("DEA", 0)

        # 金叉
        if dif > dea and dif_prev <= dea_prev:
            return "golden_cross"
        # 死叉
        if dif < dea and dif_prev >= dea_prev:
            return "death_cross"

        # 量价关系
        volume = latest.get("volume", 0)
        volume_prev = prev.get("volume", 0)
        close = latest.get("close", 0)
        close_prev = prev.get("close", 0)

        if close > close_prev and volume > volume_prev:
            return "volume_up"
        elif close < close_prev and volume > volume_prev:
            return "volume_down"

        return "hold"

    def _analyze_capital_flow(
        self,
        north_flow: Optional[pd.DataFrame] = None
    ) -> Dict[str, Any]:
        """资金面分析"""
        result = {
            "north_bound": {},
            "summary": "",
        }

        if north_flow is not None and not north_flow.empty:
            # 计算北向资金统计
            recent_flow = north_flow.tail(5)  # 最近5天
            total_flow = recent_flow["净流入"].sum() if "净流入" in recent_flow.columns else 0
            avg_flow = recent_flow["净流入"].mean() if "净流入" in recent_flow.columns else 0

            result["north_bound"] = {
                "today_flow": north_flow.iloc[-1]["净流入"] if not north_flow.empty else 0,
                "recent_5d_flow": total_flow,
                "recent_5d_avg": avg_flow,
                "trend": "inflow" if total_flow > 0 else "outflow",
            }

            if total_flow > 0:
                result["summary"] = f"北向资金近5日净流入{total_flow:.2f}亿，资金面偏积极"
            else:
                result["summary"] = f"北向资金近5日净流出{abs(total_flow):.2f}亿，资金面偏谨慎"

        return result

    def _analyze_breadth(
        self,
        market_breadth: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """市场宽度分析"""
        result = {
            "up_count": 0,
            "down_count": 0,
            "flat_count": 0,
            "limit_up": 0,
            "limit_down": 0,
            "advance_decline_ratio": 0,
            "sentiment": "neutral",
        }

        if market_breadth:
            result.update(market_breadth)

            # 计算涨跌比
            up = market_breadth.get("up_count", 0)
            down = market_breadth.get("down_count", 0)

            if down > 0:
                result["advance_decline_ratio"] = up / down

            # 判断市场情绪
            ratio = result["advance_decline_ratio"]
            if ratio > 2:
                result["sentiment"] = "bullish"
            elif ratio > 1:
                result["sentiment"] = "slightly_bullish"
            elif ratio > 0.5:
                result["sentiment"] = "slightly_bearish"
            else:
                result["sentiment"] = "bearish"

        return result

    def generate_market_report(
        self,
        analysis_result: Dict[str, Any]
    ) -> str:
        """
        生成市场分析报告

        Args:
            analysis_result: 分析结果

        Returns:
            Markdown格式的报告
        """
        report = f"""# 大盘分析报告

## 日期：{analysis_result.get('date', 'N/A')}

## 一、技术面分析

"""

        # 技术面详情
        technical = analysis_result.get("technical", {})
        for code, data in technical.items():
            report += f"""### {data.get('code', code)}

- 收盘价：{data.get('close', 'N/A')}
- 涨跌幅：{data.get('change_pct', 'N/A')}%
- 趋势判断：{data.get('trend', 'N/A')}
- 技术信号：{data.get('signal', 'N/A')}

"""

        # 资金面
        capital = analysis_result.get("capital_flow", {})
        report += f"""## 二、资金面分析

{capital.get('summary', '暂无数据')}

"""

        # 市场宽度
        breadth = analysis_result.get("market_breadth", {})
        report += f"""## 三、市场情绪

- 涨跌比：{breadth.get('advance_decline_ratio', 0):.2f}
- 涨停：{breadth.get('limit_up', 0)}家
- 跌停：{breadth.get('limit_down', 0)}家
- 情绪判断：{breadth.get('sentiment', 'neutral')}

## 四、综合建议

{analysis_result.get('suggestion', '待AI分析')}

---

*本报告由系统自动生成，仅供参考，不构成投资建议。*
"""

        return report