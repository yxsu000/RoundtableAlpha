"""测试共用替身：确定性 adapter + 记录 prompt 的假 LLM

不依赖 DuckDB、网络与真实 LLM，供 facts 相关测试使用。
"""

import math

import pandas as pd

FINANCIAL = {
    "roe": 23.57,
    "net_margin": 20.11,
    "revenue_growth": 12.5,
    "profit_growth": 30.2,
    "debt_ratio": 40.3,
    "report_date": "2026-09-30",
}


def make_daily(bars: int = 300) -> pd.DataFrame:
    """构造确定性的日线数据（有趋势、有波动，指标可算）"""
    rows = []
    for i in range(bars):
        close = 100 + 0.5 * i + 5 * math.sin(i / 7)
        rows.append({
            "open": close - 0.5,
            "high": close + 1.0,
            "low": close - 1.2,
            "close": close,
            "volume": 1_000_000 + 10_000 * (i % 13),
        })
    df = pd.DataFrame(rows)
    df["date"] = pd.date_range("2025-01-01", periods=bars, freq="D")
    df["pct_change"] = df["close"].pct_change() * 100
    df["amount"] = df["close"] * df["volume"]
    return df


class FakeAdapter:
    """确定性 adapter：不依赖 DuckDB 与网络"""

    def __init__(self, bars: int = 300, with_financial: bool = True):
        self.daily = make_daily(bars)
        self.with_financial = with_financial

    def get_stock_daily(self, code, start_date=None, end_date=None):
        return self.daily.copy()

    def get_stock_info(self, code, date_=None):
        return {
            "code": str(code).zfill(6),
            "name": "测试股份",
            "pe": 18.97,
            "pb": 5.21,
            "circ_share": 1.1e9,
        }

    def get_market_statistics(self, end_date=None):
        return {}

    def get_latest_financial(self, code, as_of=None):
        return dict(FINANCIAL) if self.with_financial else {}


class CapturingLLM:
    """记录每次 user_message 的假 LLM；结构化输出一律返回 None（走 fallback）"""

    model = "fake"

    def __init__(self, reply: str = "占位"):
        self.prompts = []
        self.reply = reply

    def chat_with_system(self, system_prompt="", user_message="", **kwargs):
        self.prompts.append(user_message)
        return self.reply

    def chat(self, *args, **kwargs):
        return self.reply

    def chat_with_system_structured(self, **kwargs):
        return None
