# src/agents/utils/analyst_tools.py
"""
分析师工具函数

提供各分析师获取数据的统一接口
"""

from typing import Dict, Any, List, Optional, Union
from datetime import datetime, timedelta
import pandas as pd

from src.utils.logger import get_logger

logger = get_logger(__name__)


def get_stock_data(
    adapter,
    code: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    look_back_days: int = 120
) -> Dict[str, Any]:
    """
    获取股票历史数据

    Args:
        adapter: 数据适配器
        code: 股票代码
        start_date: 开始日期 (YYYY-MM-DD)
        end_date: 结束日期 (YYYY-MM-DD)
        look_back_days: 如果未指定日期，回看天数

    Returns:
        包含股票数据的字典
    """
    try:
        # 标准化代码
        code = _normalize_code(code)

        # 确定日期范围
        if end_date is None:
            end_date = datetime.now().strftime("%Y-%m-%d")
        if start_date is None:
            start_date = (datetime.now() - timedelta(days=look_back_days)).strftime("%Y-%m-%d")

        # 获取数据
        daily_data = adapter.get_stock_daily(code, start_date, end_date)

        if daily_data.empty:
            return {"success": False, "message": f"未找到股票 {code} 的数据"}

        # 获取股票信息
        stock_info = adapter.get_stock_info(code, end_date)

        return {
            "success": True,
            "code": code,
            "name": stock_info.get("name", ""),
            "start_date": start_date,
            "end_date": end_date,
            "data_count": len(daily_data),
            "daily_data": daily_data,
            "stock_info": stock_info,
        }

    except Exception as e:
        logger.error(f"获取股票数据失败: {e}")
        return {"success": False, "message": str(e)}


def get_technical_indicators(
    adapter,
    code: str,
    indicators: Optional[List[str]] = None,
    end_date: Optional[str] = None,
    look_back_days: int = 60
) -> Dict[str, Any]:
    """
    获取技术指标数据

    Args:
        adapter: 数据适配器
        code: 股票代码
        indicators: 指标列表，如 ['MA', 'MACD', 'KDJ', 'RSI', 'BOLL']
        end_date: 结束日期
        look_back_days: 回看天数

    Returns:
        技术指标数据
    """
    from src.analysis.indicators import TechnicalIndicators

    try:
        code = _normalize_code(code)

        if end_date is None:
            end_date = datetime.now().strftime("%Y-%m-%d")
        start_date = (datetime.now() - timedelta(days=look_back_days)).strftime("%Y-%m-%d")

        # 获取日线数据
        daily_data = adapter.get_stock_daily(code, start_date, end_date)

        if daily_data.empty:
            return {"success": False, "message": f"未找到股票 {code} 的数据"}

        # 添加技术指标
        df_with_indicators = TechnicalIndicators.add_all_indicators(daily_data)

        # 默认指标
        if indicators is None:
            indicators = ['MA', 'MACD', 'KDJ', 'RSI', 'BOLL', 'ATR']

        latest = df_with_indicators.iloc[-1]
        prev = df_with_indicators.iloc[-2] if len(df_with_indicators) > 1 else latest

        result = {
            "success": True,
            "code": code,
            "date": end_date,
            "price": {
                "close": float(latest.get("close", 0)),
                "open": float(latest.get("open", 0)),
                "high": float(latest.get("high", 0)),
                "low": float(latest.get("low", 0)),
                "volume": float(latest.get("volume", 0)),
                "amount": float(latest.get("amount", 0)),
                "pct_change": float(latest.get("pct_change", 0)) if latest.get("pct_change") else None,
            },
            "indicators": {},
        }

        # 提取指标数据
        if 'MA' in indicators:
            result["indicators"]["ma"] = {
                "ma5": float(latest.get("MA5", 0)) if latest.get("MA5") else None,
                "ma10": float(latest.get("MA10", 0)) if latest.get("MA10") else None,
                "ma20": float(latest.get("MA20", 0)) if latest.get("MA20") else None,
                "ma60": float(latest.get("MA60", 0)) if latest.get("MA60") else None,
            }

        if 'MACD' in indicators:
            result["indicators"]["macd"] = {
                "dif": float(latest.get("DIF", 0)) if latest.get("DIF") else None,
                "dea": float(latest.get("DEA", 0)) if latest.get("DEA") else None,
                "macd": float(latest.get("MACD", 0)) if latest.get("MACD") else None,
                "signal": _get_macd_signal(latest, prev),
            }

        if 'KDJ' in indicators:
            result["indicators"]["kdj"] = {
                "k": float(latest.get("K", 0)) if latest.get("K") else None,
                "d": float(latest.get("D", 0)) if latest.get("D") else None,
                "j": float(latest.get("J", 0)) if latest.get("J") else None,
                "status": _get_kdj_status(latest),
            }

        if 'RSI' in indicators:
            result["indicators"]["rsi"] = {
                "value": float(latest.get("RSI", 0)) if latest.get("RSI") else None,
                "status": _get_rsi_status(latest.get("RSI")),
            }

        if 'BOLL' in indicators:
            result["indicators"]["boll"] = {
                "upper": float(latest.get("BOLL_UPPER", 0)) if latest.get("BOLL_UPPER") else None,
                "mid": float(latest.get("BOLL_MID", 0)) if latest.get("BOLL_MID") else None,
                "lower": float(latest.get("BOLL_LOWER", 0)) if latest.get("BOLL_LOWER") else None,
                "position": _get_boll_position(latest),
            }

        if 'ATR' in indicators:
            result["indicators"]["atr"] = float(latest.get("ATR", 0)) if latest.get("ATR") else None

        # 趋势判断
        result["trend"] = _determine_trend(df_with_indicators)

        # 支撑压力位
        result["levels"] = {
            "support": _find_support(df_with_indicators),
            "resistance": _find_resistance(df_with_indicators),
        }

        return result

    except Exception as e:
        logger.error(f"获取技术指标失败: {e}")
        return {"success": False, "message": str(e)}


def get_fundamental_data(
    adapter,
    code: str,
    end_date: Optional[str] = None
) -> Dict[str, Any]:
    """
    获取基本面数据

    Args:
        adapter: 数据适配器
        code: 股票代码
        end_date: 结束日期

    Returns:
        基本面数据
    """
    try:
        code = _normalize_code(code)

        # 获取股票信息
        stock_info = adapter.get_stock_info(code, end_date)

        if not stock_info:
            return {"success": False, "message": f"未找到股票 {code} 的基本面数据"}

        pe = stock_info.get("pe")
        pb = stock_info.get("pb")

        # 估值评估
        evaluation = "未知"
        if pe and pb:
            if pe < 15 and pb < 1.5:
                evaluation = "低估"
            elif pe < 25 and pb < 3:
                evaluation = "合理偏低"
            elif pe > 50 or pb > 6:
                evaluation = "高估"
            elif pe > 35 or pb > 4:
                evaluation = "合理偏高"
            else:
                evaluation = "合理"

        return {
            "success": True,
            "code": code,
            "name": stock_info.get("name", ""),
            "pe": pe,
            "pb": pb,
            "circ_share": stock_info.get("circ_share"),
            "evaluation": evaluation,
        }

    except Exception as e:
        logger.error(f"获取基本面数据失败: {e}")
        return {"success": False, "message": str(e)}


def get_news_data(
    search_tool,
    stock_name: str,
    code: str,
    days: int = 7
) -> Dict[str, Any]:
    """
    获取新闻数据

    Args:
        search_tool: 搜索工具
        stock_name: 股票名称
        code: 股票代码
        days: 搜索最近几天的新闻

    Returns:
        新闻数据
    """
    try:
        if search_tool is None:
            return {"success": False, "message": "搜索工具未配置", "news": []}

        # 搜索新闻
        news_result = search_tool.search_stock_news(stock_name, code)

        if not news_result or not news_result.get("success"):
            return {"success": False, "message": "未找到相关新闻", "news": []}

        news_list = news_result.get("results", [])

        # 格式化新闻
        formatted_news = []
        for news in news_list[:10]:  # 最多10条
            formatted_news.append({
                "title": news.get("title", ""),
                "content": news.get("content", "")[:300] if news.get("content") else "",
                "url": news.get("url", ""),
                "source": news.get("source", ""),
                "date": news.get("date", ""),
            })

        return {
            "success": True,
            "code": code,
            "name": stock_name,
            "news_count": len(formatted_news),
            "news": formatted_news,
        }

    except Exception as e:
        logger.error(f"获取新闻数据失败: {e}")
        return {"success": False, "message": str(e), "news": []}


def get_money_flow_data(
    adapter,
    code: str,
    end_date: Optional[str] = None,
    look_back_days: int = 30
) -> Dict[str, Any]:
    """
    获取资金流向数据（A股特色）

    Args:
        adapter: 数据适配器
        code: 股票代码
        end_date: 结束日期
        look_back_days: 回看天数

    Returns:
        资金流向数据
    """
    from src.analysis.volume_price import VolumePriceAnalyzer

    try:
        code = _normalize_code(code)

        if end_date is None:
            end_date = datetime.now().strftime("%Y-%m-%d")
        start_date = (datetime.now() - timedelta(days=look_back_days)).strftime("%Y-%m-%d")

        # 获取日线数据
        daily_data = adapter.get_stock_daily(code, start_date, end_date)

        if daily_data.empty:
            return {"success": False, "message": f"未找到股票 {code} 的数据"}

        # 分析量价关系
        analysis = VolumePriceAnalyzer.analyze(daily_data)
        signals = VolumePriceAnalyzer.get_volume_signals(daily_data)

        latest = daily_data.iloc[-1]

        return {
            "success": True,
            "code": code,
            "date": end_date,
            "volume_trend": analysis.get("volume_trend", "unknown"),
            "volume_ma_ratio": analysis.get("volume_ma_ratio"),
            "obv_trend": analysis.get("obv_trend", "unknown"),
            "vwap": analysis.get("vwap"),
            "vwap_position": analysis.get("vwap_position"),
            "volume_price_relation": analysis.get("volume_price_relation", {}).get("relation", "unknown") if isinstance(analysis.get("volume_price_relation"), dict) else analysis.get("volume_price_relation", "unknown"),
            "money_flow": analysis.get("money_flow", {}),
            "turnover": analysis.get("turnover_analysis", {}),
            "signals": signals,
            "summary": analysis.get("summary", ""),
            "latest_volume": float(latest.get("volume", 0)),
            "latest_amount": float(latest.get("amount", 0)),
            "latest_turnover": float(latest.get("turnover", 0)) if latest.get("turnover") else None,
        }

    except Exception as e:
        logger.error(f"获取资金流向数据失败: {e}")
        return {"success": False, "message": str(e)}


def build_stock_context(code: str, name: str = "") -> str:
    """
    构建股票上下文信息

    Args:
        code: 股票代码
        name: 股票名称

    Returns:
        上下文字符串
    """
    return f"当前分析的股票代码是 {code}" + (f"，股票名称是 {name}" if name else "") + "。请在分析中始终使用这个股票代码。"


# ==================== 辅助函数 ====================

def _normalize_code(code: str) -> str:
    """标准化股票代码"""
    code = str(code).strip().upper()
    for prefix in ["SH", "SZ", "BJ"]:
        if code.startswith(prefix):
            code = code[len(prefix):]
            break
    code = code.split(".")[0]
    if code.isdigit() and len(code) < 6:
        code = code.zfill(6)
    return code


def _get_macd_signal(latest: pd.Series, prev: pd.Series) -> str:
    """获取MACD信号"""
    dif = latest.get("DIF", 0)
    dea = latest.get("DEA", 0)
    prev_dif = prev.get("DIF", 0)
    prev_dea = prev.get("DEA", 0)

    if dif > dea and prev_dif <= prev_dea:
        return "金叉"
    elif dif < dea and prev_dif >= prev_dea:
        return "死叉"
    elif dif > dea:
        return "多头运行"
    else:
        return "空头运行"


def _get_kdj_status(latest: pd.Series) -> str:
    """获取KDJ状态"""
    k = latest.get("K", 50)
    j = latest.get("J", 50)

    if j > 100 or k > 80:
        return "超买"
    elif j < 0 or k < 20:
        return "超卖"
    else:
        return "正常"


def _get_rsi_status(rsi: float) -> str:
    """获取RSI状态"""
    if rsi is None:
        return "未知"
    if rsi > 70:
        return "超买"
    elif rsi < 30:
        return "超卖"
    elif rsi > 50:
        return "偏强"
    else:
        return "偏弱"


def _get_boll_position(latest: pd.Series) -> str:
    """获取布林带位置"""
    close = latest.get("close", 0)
    upper = latest.get("BOLL_UPPER", 0)
    mid = latest.get("BOLL_MID", 0)
    lower = latest.get("BOLL_LOWER", 0)

    if not all([upper, mid, lower, close]):
        return "未知"

    if close >= upper:
        return "上轨上方"
    elif close >= mid:
        return "中轨与上轨之间"
    elif close >= lower:
        return "中轨与下轨之间"
    else:
        return "下轨下方"


def _determine_trend(df: pd.DataFrame) -> Dict[str, Any]:
    """判断趋势"""
    if len(df) < 20:
        return {"short": "unknown", "medium": "unknown", "long": "unknown", "strength": 50}

    latest = df.iloc[-1]
    close = latest.get("close", 0)
    ma5 = latest.get("MA5", 0)
    ma10 = latest.get("MA10", 0)
    ma20 = latest.get("MA20", 0)
    ma60 = latest.get("MA60", 0)

    # 短期趋势
    if ma5 > ma10:
        short_trend = "up"
    elif ma5 < ma10:
        short_trend = "down"
    else:
        short_trend = "sideways"

    # 中期趋势
    if close > ma20:
        medium_trend = "up"
    elif close < ma20:
        medium_trend = "down"
    else:
        medium_trend = "sideways"

    # 长期趋势
    if ma60:
        if close > ma60:
            long_trend = "up"
        elif close < ma60:
            long_trend = "down"
        else:
            long_trend = "sideways"
    else:
        long_trend = "unknown"

    # 趋势强度
    strength = 50
    if ma5 > 0 and ma10 > 0 and ma20 > 0:
        if ma5 > ma10 > ma20:
            strength += 20
            if ma60 and ma20 > ma60:
                strength += 10
        elif ma5 < ma10 < ma20:
            strength -= 20
            if ma60 and ma20 < ma60:
                strength -= 10

    if close > ma20:
        strength += 10
    elif close < ma20:
        strength -= 10

    strength = max(0, min(100, strength))

    return {
        "short": short_trend,
        "medium": medium_trend,
        "long": long_trend,
        "strength": strength,
        "description": f"短期{short_trend}，中期{medium_trend}，长期{long_trend}，强度{strength}分",
    }


def _find_support(df: pd.DataFrame, window: int = 20) -> Optional[float]:
    """寻找支撑位"""
    if len(df) < window:
        return None

    recent = df.tail(window)
    ma20 = recent["close"].mean()
    low_min = recent["low"].min()
    boll_lower = recent["BOLL_LOWER"].iloc[-1] if "BOLL_LOWER" in df.columns else None

    supports = [ma20, low_min]
    if boll_lower and boll_lower > 0:
        supports.append(boll_lower)

    valid_supports = [s for s in supports if s and s > 0]
    return min(valid_supports) if valid_supports else None


def _find_resistance(df: pd.DataFrame, window: int = 20) -> Optional[float]:
    """寻找压力位"""
    if len(df) < window:
        return None

    recent = df.tail(window)
    high_max = recent["high"].max()
    boll_upper = recent["BOLL_UPPER"].iloc[-1] if "BOLL_UPPER" in df.columns else None

    resistances = [high_max]
    if boll_upper and boll_upper > 0:
        resistances.append(boll_upper)

    valid_resistances = [r for r in resistances if r and r > 0]
    return min(valid_resistances) if valid_resistances else None


# ==================== 增强版数据接口 ====================

def get_enhanced_money_flow(
    adapter,
    code: str,
    days: int = 30
) -> Dict[str, Any]:
    """
    获取增强版资金流向数据

    包含：主力资金、散户资金、趋势分析

    Args:
        adapter: 数据适配器（支持 EnhancedDataAdapter）
        code: 股票代码
        days: 天数

    Returns:
        资金流向数据
    """
    if not hasattr(adapter, 'get_money_flow'):
        # 降级为基础资金分析
        return get_money_flow_data(adapter, code, look_back_days=days)

    return adapter.get_money_flow(code, days)


def get_north_holding_data(
    adapter,
    code: str
) -> Dict[str, Any]:
    """
    获取北向资金持股数据

    Args:
        adapter: 数据适配器
        code: 股票代码

    Returns:
        北向持股数据
    """
    if not hasattr(adapter, 'get_north_holding'):
        return {"success": False, "message": "适配器不支持北向持股数据"}

    return adapter.get_north_holding(code)


def get_lhb_data(
    adapter,
    code: str,
    days: int = 30
) -> Dict[str, Any]:
    """
    获取龙虎榜数据

    Args:
        adapter: 数据适配器
        code: 股票代码
        days: 天数

    Returns:
        龙虎榜数据
    """
    if not hasattr(adapter, 'get_lhb_data'):
        return {"success": False, "message": "适配器不支持龙虎榜数据"}

    return adapter.get_lhb_data(code, days)


def get_margin_data(
    adapter,
    code: str
) -> Dict[str, Any]:
    """
    获取融资融券数据

    Args:
        adapter: 数据适配器
        code: 股票代码

    Returns:
        融资融券数据
    """
    if not hasattr(adapter, 'get_margin_info'):
        return {"success": False, "message": "适配器不支持融资融券数据"}

    return adapter.get_margin_info(code)


def get_financial_summary(
    adapter,
    code: str
) -> Dict[str, Any]:
    """
    获取财务摘要

    Args:
        adapter: 数据适配器
        code: 股票代码

    Returns:
        财务摘要数据
    """
    if not hasattr(adapter, 'get_financial_summary'):
        return {"success": False, "message": "适配器不支持财务摘要数据"}

    return adapter.get_financial_summary(code)


def get_enhanced_sentiment_data(
    adapter,
    code: str,
    days: int = 30
) -> Dict[str, Any]:
    """
    获取增强版情绪分析数据

    整合资金流向、北向持股、龙虎榜、融资融券

    Args:
        adapter: 数据适配器
        code: 股票代码
        days: 天数

    Returns:
        情绪分析数据
    """
    result = {
        "code": code,
        "money_flow": {},
        "north_holding": {},
        "lhb": {},
        "margin": {},
    }

    # 资金流向
    if hasattr(adapter, 'get_money_flow'):
        try:
            result["money_flow"] = adapter.get_money_flow(code, days)
        except Exception as e:
            logger.warning(f"获取资金流向失败: {e}")

    # 北向持股
    if hasattr(adapter, 'get_north_holding'):
        try:
            result["north_holding"] = adapter.get_north_holding(code)
        except Exception as e:
            logger.warning(f"获取北向持股失败: {e}")

    # 龙虎榜
    if hasattr(adapter, 'get_lhb_data'):
        try:
            result["lhb"] = adapter.get_lhb_data(code, days)
        except Exception as e:
            logger.warning(f"获取龙虎榜失败: {e}")

    # 融资融券
    if hasattr(adapter, 'get_margin_info'):
        try:
            result["margin"] = adapter.get_margin_info(code)
        except Exception as e:
            logger.warning(f"获取融资融券失败: {e}")

    return result


def get_enhanced_fundamental_data(
    adapter,
    code: str
) -> Dict[str, Any]:
    """
    获取增强版基本面数据

    整合估值、财务报表、业绩预告

    Args:
        adapter: 数据适配器
        code: 股票代码

    Returns:
        基本面数据
    """
    result = {
        "code": code,
        "valuation": {},
        "financial": {},
        "earnings": {},
    }

    # 估值数据
    try:
        result["valuation"] = get_fundamental_data(adapter, code)
    except Exception as e:
        logger.warning(f"获取估值数据失败: {e}")

    # 财务摘要
    if hasattr(adapter, 'get_financial_summary'):
        try:
            result["financial"] = adapter.get_financial_summary(code)
        except Exception as e:
            logger.warning(f"获取财务摘要失败: {e}")

    # 业绩预告
    if hasattr(adapter, 'get_earnings_forecast'):
        try:
            result["earnings"] = adapter.get_earnings_forecast(code)
        except Exception as e:
            logger.warning(f"获取业绩预告失败: {e}")

    return result


def calculate_sentiment_score(data: Dict[str, Any]) -> float:
    """
    计算情绪评分

    基于资金流向、北向持股、龙虎榜等数据计算综合情绪评分

    Args:
        data: 情绪数据字典

    Returns:
        情绪评分 (0-100)
    """
    score = 50  # 基础分

    # 资金流向
    money_flow = data.get("money_flow", {})
    if money_flow.get("success"):
        trend = money_flow.get("trend", {})
        if trend.get("status") == "inflow":
            score += 10
        elif trend.get("status") == "outflow":
            score -= 10

    # 北向持股
    north = data.get("north_holding", {})
    if north.get("success"):
        change_ratio = north.get("持股变化比例")
        if change_ratio:
            try:
                change = float(change_ratio)
                if change > 0:
                    score += 5
                elif change < 0:
                    score -= 5
            except (ValueError, TypeError):
                pass

    # 龙虎榜
    lhb = data.get("lhb", {})
    if lhb.get("success"):
        net_buy = lhb.get("net_buy", 0)
        if net_buy > 0:
            score += 8
        elif net_buy < 0:
            score -= 8

    return max(0, min(100, score))