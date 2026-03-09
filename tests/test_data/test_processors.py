"""
数据模块测试
"""

import pytest
import pandas as pd
from datetime import date

from src.data.processors.cleaner import DataCleaner
from src.data.processors.transformer import DataTransformer


class TestDataCleaner:
    """数据清洗器测试"""

    def test_clean_ohlc_data(self):
        """测试OHLC数据清洗"""
        # 创建测试数据
        df = pd.DataFrame({
            "date": ["2024-01-01", "2024-01-02", "2024-01-02", "2024-01-03"],
            "open": [10.0, 11.0, 11.0, 12.0],
            "high": [11.0, 12.0, 12.0, 13.0],
            "low": [9.0, 10.0, 10.0, 11.0],
            "close": [10.5, 11.5, 11.5, 12.5],
            "volume": [1000, 1100, 1100, 1200],
        })

        result = DataCleaner.clean_ohlc_data(df)

        # 检查重复数据已移除
        assert len(result) == 3
        # 检查已排序
        assert result["date"].tolist() == ["2024-01-01", "2024-01-02", "2024-01-03"]

    def test_clean_ohlc_data_with_zeros(self):
        """测试包含零值的OHLC数据清洗"""
        df = pd.DataFrame({
            "date": ["2024-01-01", "2024-01-02"],
            "open": [10.0, 0.0],
            "high": [11.0, 12.0],
            "low": [9.0, 10.0],
            "close": [10.5, 11.5],
            "volume": [1000, 1100],
        })

        result = DataCleaner.clean_ohlc_data(df)

        # 零值数据应被移除
        assert len(result) == 1


class TestDataTransformer:
    """数据转换器测试"""

    def test_calculate_returns(self):
        """测试收益率计算"""
        df = pd.DataFrame({
            "date": ["2024-01-01", "2024-01-02", "2024-01-03"],
            "close": [100.0, 110.0, 105.0],
        })

        result = DataTransformer.calculate_returns(df)

        # 检查日收益率
        assert result["daily_return"].iloc[1] == pytest.approx(0.1)
        assert result["daily_return"].iloc[2] == pytest.approx(-0.04545, rel=1e-4)

    def test_normalize_volume(self):
        """测试成交量标准化"""
        df = pd.DataFrame({
            "date": range(30),
            "volume": [1000] * 30,
        })

        result = DataTransformer.normalize_volume(df, window=20)

        # 检查成交量比率
        assert result["volume_ratio"].iloc[-1] == pytest.approx(1.0)