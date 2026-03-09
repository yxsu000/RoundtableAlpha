"""
个股分析模块
"""

from typing import Dict, List, Optional, Any
from datetime import date, datetime
import pandas as pd
import numpy as np

from src.analysis.indicators import TechnicalIndicators
from src.utils.logger import get_logger

logger = get_logger(__name__)


class StockAnalyzer:
    """个股分析器"""

    def __init__(self):
        """初始化个股分析器"""
        pass

    def analyze(
        self,
        code: str,
        daily_data: pd.DataFrame,
        stock_info: Optional[Dict[str, Any]] = None,
        financial_data: Optional[Dict[str, Any]] = None,
        news_data: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        执行个股分析

        Args:
            code: 股票代码
            daily_data: 日K数据
            stock_info: 股票基本信息
            financial_data: 财务数据
            news_data: 新闻数据

        Returns:
            分析结果字典
        """
        result = {
            "code": code,
            "name": stock_info.get("名称") or stock_info.get("name") if stock_info else code,
            "date": datetime.now().strftime("%Y-%m-%d"),
            "basic_info": self._analyze_basic(stock_info),
            "technical": self._analyze_technical(daily_data),
            "fundamental": self._analyze_fundamental(financial_data),
            "news_sentiment": self._analyze_news(news_data),
            "score": {},
            "suggestion": "",  # 由LLM模块填充
        }

        # 计算综合评分
        result["score"] = self._calculate_score(result)

        return result

    def _analyze_basic(self, stock_info: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """基本面信息"""
        if not stock_info:
            return {}

        return {
            "name": stock_info.get("名称") or stock_info.get("name"),
            "industry": stock_info.get("行业") or stock_info.get("industry"),
            "sector": stock_info.get("板块") or stock_info.get("sector"),
            "list_date": stock_info.get("上市时间") or stock_info.get("list_date"),
            "market_cap": stock_info.get("总市值") or stock_info.get("market_cap"),
        }

    def _analyze_technical(self, daily_data: pd.DataFrame) -> Dict[str, Any]:
        """技术面分析"""
        if daily_data.empty:
            return {}

        # 添加技术指标
        df = TechnicalIndicators.add_all_indicators(daily_data)

        latest = df.iloc[-1]
        prev = df.iloc[-2] if len(df) > 1 else latest

        result = {
            "price": latest.get("close"),
            "change_pct": latest.get("pct_change"),
            "volume": latest.get("volume"),
            "amount": latest.get("amount"),
            "turnover": latest.get("turnover"),
            "ma": {
                "ma5": latest.get("MA5"),
                "ma10": latest.get("MA10"),
                "ma20": latest.get("MA20"),
                "ma60": latest.get("MA60"),
            },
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
            "atr": latest.get("ATR"),
            "trend": self._determine_trend(df),
            "support": self._find_support(df),
            "resistance": self._find_resistance(df),
            "signals": self._generate_signals(df),
        }

        return result

    def _determine_trend(self, df: pd.DataFrame) -> Dict[str, Any]:
        """判断趋势"""
        if len(df) < 20:
            return {"short": "unknown", "medium": "unknown", "long": "unknown"}

        latest = df.iloc[-1]
        close = latest.get("close", 0)
        ma5 = latest.get("MA5", 0)
        ma10 = latest.get("MA10", 0)
        ma20 = latest.get("MA20", 0)
        ma60 = latest.get("MA60", 0) if "MA60" in df.columns else None

        # 短期趋势（MA5与MA10关系）
        if ma5 > ma10:
            short_trend = "up"
        elif ma5 < ma10:
            short_trend = "down"
        else:
            short_trend = "sideways"

        # 中期趋势（价格与MA20关系）
        if close > ma20:
            medium_trend = "up"
        elif close < ma20:
            medium_trend = "down"
        else:
            medium_trend = "sideways"

        # 长期趋势（价格与MA60关系）
        if ma60:
            if close > ma60:
                long_trend = "up"
            elif close < ma60:
                long_trend = "down"
            else:
                long_trend = "sideways"
        else:
            long_trend = "unknown"

        return {
            "short": short_trend,
            "medium": medium_trend,
            "long": long_trend,
            "description": f"短期{short_trend}，中期{medium_trend}，长期{long_trend}",
        }

    def _find_support(self, df: pd.DataFrame, window: int = 20) -> float:
        """寻找支撑位"""
        if len(df) < window:
            return None

        recent = df.tail(window)
        ma20 = recent["close"].mean()
        low_min = recent["low"].min()
        boll_lower = recent["BOLL_LOWER"].iloc[-1] if "BOLL_LOWER" in df.columns else None

        # 取较低的支撑位
        supports = [ma20, low_min]
        if boll_lower:
            supports.append(boll_lower)

        return min([s for s in supports if s and s > 0])

    def _find_resistance(self, df: pd.DataFrame, window: int = 20) -> float:
        """寻找压力位"""
        if len(df) < window:
            return None

        recent = df.tail(window)
        high_max = recent["high"].max()
        boll_upper = recent["BOLL_UPPER"].iloc[-1] if "BOLL_UPPER" in df.columns else None

        # 取较高的压力位
        resistances = [high_max]
        if boll_upper:
            resistances.append(boll_upper)

        return min([r for r in resistances if r and r > 0])

    def _generate_signals(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """生成交易信号"""
        signals = []

        if len(df) < 2:
            return signals

        latest = df.iloc[-1]
        prev = df.iloc[-2]

        # MACD金叉/死叉
        dif = latest.get("DIF", 0)
        dea = latest.get("DEA", 0)
        dif_prev = prev.get("DIF", 0)
        dea_prev = prev.get("DEA", 0)

        if dif > dea and dif_prev <= dea_prev:
            signals.append({
                "type": "MACD金叉",
                "strength": "medium",
                "direction": "buy",
                "description": "MACD金叉，短期趋势可能转强",
            })
        elif dif < dea and dif_prev >= dea_prev:
            signals.append({
                "type": "MACD死叉",
                "strength": "medium",
                "direction": "sell",
                "description": "MACD死叉，短期趋势可能转弱",
            })

        # KDJ超买超卖
        k = latest.get("K", 50)
        d = latest.get("D", 50)
        j = latest.get("J", 50)

        if j > 100 or k > 80:
            signals.append({
                "type": "KDJ超买",
                "strength": "weak",
                "direction": "sell",
                "description": f"KDJ超买区(K={k:.1f}, D={d:.1f}, J={j:.1f})",
            })
        elif j < 0 or k < 20:
            signals.append({
                "type": "KDJ超卖",
                "strength": "weak",
                "direction": "buy",
                "description": f"KDJ超卖区(K={k:.1f}, D={d:.1f}, J={j:.1f})",
            })

        # RSI超买超卖
        rsi = latest.get("RSI", 50)
        if rsi > 70:
            signals.append({
                "type": "RSI超买",
                "strength": "weak",
                "direction": "sell",
                "description": f"RSI超买区({rsi:.1f})",
            })
        elif rsi < 30:
            signals.append({
                "type": "RSI超卖",
                "strength": "weak",
                "direction": "buy",
                "description": f"RSI超卖区({rsi:.1f})",
            })

        return signals

    def _analyze_fundamental(self, financial_data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """基本面分析"""
        if not financial_data:
            return {}

        result = {
            "pe": financial_data.get("PE"),
            "pb": financial_data.get("PB"),
            "roe": financial_data.get("ROE"),
            "net_profit_margin": financial_data.get("net_profit_margin"),
            "revenue_growth": financial_data.get("revenue_growth"),
            "profit_growth": financial_data.get("profit_growth"),
            "debt_ratio": financial_data.get("debt_ratio"),
            "evaluation": "",
        }

        # 估值评估
        pe = result.get("pe")
        pb = result.get("pb")

        if pe and pb:
            if pe < 15 and pb < 1.5:
                result["evaluation"] = "低估"
            elif pe < 25 and pb < 3:
                result["evaluation"] = "合理"
            elif pe > 50 or pb > 6:
                result["evaluation"] = "高估"
            else:
                result["evaluation"] = "中等"

        return result

    def _analyze_news(self, news_data: Optional[List[Dict[str, Any]]]) -> Dict[str, Any]:
        """新闻情绪分析"""
        if not news_data:
            return {"sentiment": "neutral", "summary": "暂无新闻数据"}

        # TODO: 实现新闻情绪分析
        # 可以使用LLM进行情感分析

        return {
            "sentiment": "neutral",
            "summary": f"共有{len(news_data)}条相关新闻",
            "news_count": len(news_data),
        }

    def _calculate_score(self, analysis_result: Dict[str, Any]) -> Dict[str, Any]:
        """计算综合评分"""
        scores = {
            "technical_score": 0,
            "fundamental_score": 0,
            "overall_score": 0,
            "rating": "neutral",
        }

        # 技术面评分
        technical = analysis_result.get("technical", {})
        if technical:
            tech_score = 50  # 基础分

            # 趋势得分
            trend = technical.get("trend", {})
            if trend.get("short") == "up":
                tech_score += 10
            elif trend.get("short") == "down":
                tech_score -= 10

            if trend.get("medium") == "up":
                tech_score += 15
            elif trend.get("medium") == "down":
                tech_score -= 15

            # 信号得分
            signals = technical.get("signals", [])
            for signal in signals:
                if signal.get("direction") == "buy":
                    if signal.get("strength") == "strong":
                        tech_score += 10
                    elif signal.get("strength") == "medium":
                        tech_score += 5
                elif signal.get("direction") == "sell":
                    if signal.get("strength") == "strong":
                        tech_score -= 10
                    elif signal.get("strength") == "medium":
                        tech_score -= 5

            scores["technical_score"] = max(0, min(100, tech_score))

        # 基本面评分
        fundamental = analysis_result.get("fundamental", {})
        if fundamental:
            fund_score = 50

            pe = fundamental.get("pe")
            pb = fundamental.get("pb")
            roe = fundamental.get("roe")

            if pe and pe < 20:
                fund_score += 15
            elif pe and pe > 50:
                fund_score -= 10

            if roe and roe > 0.15:
                fund_score += 15

            scores["fundamental_score"] = max(0, min(100, fund_score))

        # 综合评分
        if scores["technical_score"] > 0 and scores["fundamental_score"] > 0:
            scores["overall_score"] = (scores["technical_score"] + scores["fundamental_score"]) / 2
        elif scores["technical_score"] > 0:
            scores["overall_score"] = scores["technical_score"]
        elif scores["fundamental_score"] > 0:
            scores["overall_score"] = scores["fundamental_score"]

        # 评级
        overall = scores["overall_score"]
        if overall >= 70:
            scores["rating"] = "bullish"
        elif overall >= 55:
            scores["rating"] = "slightly_bullish"
        elif overall >= 45:
            scores["rating"] = "neutral"
        elif overall >= 30:
            scores["rating"] = "slightly_bearish"
        else:
            scores["rating"] = "bearish"

        return scores

    def generate_report(
        self,
        analysis_result: Dict[str, Any]
    ) -> str:
        """
        生成个股分析报告

        Args:
            analysis_result: 分析结果

        Returns:
            Markdown格式的报告
        """
        technical = analysis_result.get("technical", {})
        fundamental = analysis_result.get("fundamental", {})
        score = analysis_result.get("score", {})

        report = f"""# {analysis_result.get('name', analysis_result.get('code'))} 分析报告

## 基本信息
- 股票代码：{analysis_result.get('code')}
- 分析日期：{analysis_result.get('date')}
- 综合评分：{score.get('overall_score', 0):.0f}分
- 评级：{self._rating_to_chinese(score.get('rating', 'neutral'))}

## 技术面分析

### 价格与趋势
- 当前价格：{technical.get('price', 'N/A')}
- 涨跌幅：{technical.get('change_pct', 'N/A')}%
- 短期趋势：{technical.get('trend', {}).get('short', 'unknown')}
- 中期趋势：{technical.get('trend', {}).get('medium', 'unknown')}
- 长期趋势：{technical.get('trend', {}).get('long', 'unknown')}

### 技术指标
- MACD：DIF={technical.get('macd', {}).get('dif', 'N/A'):.2f}, DEA={technical.get('macd', {}).get('dea', 'N/A'):.2f}
- KDJ：K={technical.get('kdj', {}).get('k', 'N/A'):.1f}, D={technical.get('kdj', {}).get('d', 'N/A'):.1f}, J={technical.get('kdj', {}).get('j', 'N/A'):.1f}
- RSI：{technical.get('rsi', 'N/A'):.1f}

### 支撑与压力
- 支撑位：{technical.get('support', 'N/A')}
- 压力位：{technical.get('resistance', 'N/A')}

### 交易信号
"""
        signals = technical.get("signals", [])
        if signals:
            for signal in signals:
                report += f"- {signal.get('type')}：{signal.get('description')}\n"
        else:
            report += "- 暂无明显信号\n"

        report += f"""
## 基本面分析

- PE：{fundamental.get('pe', 'N/A')}
- PB：{fundamental.get('pb', 'N/A')}
- ROE：{fundamental.get('roe', 'N/A')}
- 估值评估：{fundamental.get('evaluation', 'N/A')}

## 综合建议

{analysis_result.get('suggestion', '待AI分析')}

---

*本报告由系统自动生成，仅供参考，不构成投资建议。*
"""

        return report

    def _rating_to_chinese(self, rating: str) -> str:
        """评级转中文"""
        rating_map = {
            "bullish": "看涨",
            "slightly_bullish": "偏多",
            "neutral": "中性",
            "slightly_bearish": "偏空",
            "bearish": "看跌",
        }
        return rating_map.get(rating, "中性")