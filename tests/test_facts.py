"""确定性指标 facts 契约测试（问题 3.1）

覆盖三件事：
1. 指标提取与信号判断在缺数据（NaN / 列缺失 / 历史过短）时不给误导性结论
2. facts 的提取、合并、渲染口径
3. facts 从分析师 → 编排层 → 全部下游 agent → 最终报告的传递链路
"""

import json

import pandas as pd
import pytest

from src.agents.utils import analyst_tools as at


def test_to_float_rejects_non_finite():
    assert at.to_float(float("nan")) is None
    assert at.to_float(None) is None
    assert at.to_float(float("inf")) is None
    assert at.to_float("abc") is None
    assert at.to_float(0) == 0.0
    assert at.to_float(pd.Series([1.5]).iloc[0]) == 1.5


def test_macd_signal_never_bearish_on_missing_data():
    nan = float("nan")
    both_nan = pd.Series({"DIF": nan, "DEA": nan})
    assert at._get_macd_signal(both_nan, both_nan) == "数据不足"
    assert at._get_macd_signal(pd.Series(), pd.Series()) == "数据不足"  # 列缺失
    flat = pd.Series({"DIF": 0.0, "DEA": 0.0})
    assert at._get_macd_signal(flat, flat) == "中性"
    assert at._get_macd_signal(
        pd.Series({"DIF": 1.0, "DEA": 0.9}), pd.Series({"DIF": 0.8, "DEA": 0.9})
    ) == "金叉"
    assert at._get_macd_signal(
        pd.Series({"DIF": 1.0, "DEA": 0.9}), pd.Series({"DIF": 1.1, "DEA": 0.9})
    ) == "多头运行"


def test_rsi_kdj_status_on_nan_is_insufficient():
    assert at._get_rsi_status(float("nan")) == "数据不足"
    assert at._get_kdj_status(pd.Series({"K": float("nan"), "J": float("nan")})) == "数据不足"


def test_short_history_has_no_nan_in_result():
    df = pd.DataFrame({
        "open": [10.0] * 30,
        "high": [10.5] * 30,
        "low": [9.5] * 30,
        "close": [10.0 + 0.1 * i for i in range(30)],
        "volume": [1000.0] * 30,
        "amount": [10000.0] * 30,
    })
    result = at.get_technical_indicators(_Adapter(df), "000001")
    assert result["success"] is True
    assert result["indicators"]["ma"]["ma60"] is None
    assert result["bars"] == 30
    text = json.dumps(result, ensure_ascii=False, default=str)
    assert "NaN" not in text and "nan" not in text
    assert result["trend"]["long"] == "unknown"   # 现状：MA60 为 NaN 时被判成 sideways


class _Adapter:
    """只实现 get_stock_daily 的最小 adapter"""

    def __init__(self, df):
        self.df = df

    def get_stock_daily(self, code, start_date=None, end_date=None):
        return self.df
