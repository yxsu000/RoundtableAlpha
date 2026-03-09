"""
辅助工具函数
"""

from typing import List, Optional
from datetime import date, datetime, timedelta
import pandas as pd

from src.utils.logger import get_logger

logger = get_logger(__name__)


def format_number(value: float, decimal: int = 2) -> str:
    """
    格式化数字（添加千分位）

    Args:
        value: 数值
        decimal: 小数位数

    Returns:
        格式化后的字符串
    """
    if value is None:
        return "N/A"

    if abs(value) >= 1e8:
        return f"{value / 1e8:.{decimal}f}亿"
    elif abs(value) >= 1e4:
        return f"{value / 1e4:.{decimal}f}万"
    else:
        return f"{value:,.{decimal}f}"


def format_percent(value: float, decimal: int = 2) -> str:
    """
    格式化百分比

    Args:
        value: 数值（小数形式）
        decimal: 小数位数

    Returns:
        格式化后的字符串
    """
    if value is None:
        return "N/A"

    return f"{value * 100:.{decimal}f}%"


def format_date(d: date, fmt: str = "%Y-%m-%d") -> str:
    """
    格式化日期

    Args:
        d: 日期对象
        fmt: 格式字符串

    Returns:
        格式化后的字符串
    """
    if d is None:
        return "N/A"

    return d.strftime(fmt)


def trading_days_between(
    start_date: date,
    end_date: date
) -> int:
    """
    计算两个日期之间的交易日数量（粗略估计）

    Args:
        start_date: 开始日期
        end_date: 结束日期

    Returns:
        交易日数量
    """
    if start_date > end_date:
        return 0

    # 粗略计算：每周5个交易日
    days = (end_date - start_date).days
    weeks = days // 7
    remaining_days = days % 7

    trading_days = weeks * 5

    # 处理剩余天数
    start_weekday = start_date.weekday()
    for i in range(remaining_days + 1):
        weekday = (start_weekday + i) % 7
        if weekday < 5:  # 周一到周五
            trading_days += 1

    return trading_days


def is_trading_day(d: date) -> bool:
    """
    判断是否为交易日（仅排除周末，不含节假日）

    Args:
        d: 日期

    Returns:
        是否为交易日
    """
    # 简单判断：周一到周五
    return d.weekday() < 5


def normalize_stock_code(code: str) -> str:
    """
    标准化股票代码

    Args:
        code: 原始股票代码

    Returns:
        标准化后的股票代码
    """
    # 移除前缀
    code = code.replace("SH", "").replace("SZ", "")
    code = code.replace("sh", "").replace("sz", "")
    code = code.replace(".SH", "").replace(".SZ", "")

    # 补齐6位
    return code.zfill(6)


def get_market_code(code: str) -> str:
    """
    根据股票代码判断市场

    Args:
        code: 股票代码

    Returns:
        市场代码 (SH/SZ)
    """
    code = normalize_stock_code(code)

    if code.startswith("6"):
        return "SH"
    elif code.startswith(("0", "3")):
        return "SZ"
    elif code.startswith("4") or code.startswith("8"):
        return "BJ"
    else:
        return "SZ"  # 默认深圳


def calculate_change(current: float, previous: float) -> float:
    """
    计算涨跌幅

    Args:
        current: 当前值
        previous: 前一值

    Returns:
        涨跌幅（小数形式）
    """
    if previous == 0:
        return 0

    return (current - previous) / previous


def safe_divide(numerator: float, denominator: float, default: float = 0) -> float:
    """
    安全除法

    Args:
        numerator: 分子
        denominator: 分母
        default: 默认值（分母为0时返回）

    Returns:
        除法结果
    """
    if denominator == 0:
        return default
    return numerator / denominator


def chunks(lst: List, n: int):
    """
    将列表分割成n大小的块

    Args:
        lst: 列表
        n: 每块大小

    Yields:
        列表块
    """
    for i in range(0, len(lst), n):
        yield lst[i:i + n]


def retry_on_failure(func, max_retries: int = 3, delay: float = 1.0):
    """
    失败重试装饰器

    Args:
        func: 要执行的函数
        max_retries: 最大重试次数
        delay: 重试间隔（秒）

    Returns:
        装饰器
    """
    import time
    from functools import wraps

    @wraps(func)
    def wrapper(*args, **kwargs):
        last_error = None
        for i in range(max_retries):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                last_error = e
                if i < max_retries - 1:
                    logger.warning(f"函数执行失败，{delay}秒后重试 ({i+1}/{max_retries}): {e}")
                    time.sleep(delay)
        raise last_error

    return wrapper