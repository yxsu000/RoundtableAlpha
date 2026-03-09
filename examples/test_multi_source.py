"""
多数据源采集器测试脚本
"""

import sys
from pathlib import Path

# 将项目根目录加入路径
root_dir = Path(__file__).parent.parent
sys.path.insert(0, str(root_dir))

from datetime import date, timedelta
from src.data.collectors.multi_source import MultiSourceCollector


def test_multi_source():
    """测试多数据源采集器"""
    print("=" * 60)
    print("多数据源采集器测试")
    print("=" * 60)

    # 创建采集器（如果有 Tushare token，可以传入）
    # collector = MultiSourceCollector(tushare_token="your_token")
    collector = MultiSourceCollector()

    print(f"\n可用的数据源：{collector._get_available_sources()}")
    print(f"优先级：{collector.priority}")

    # 测试 1: 获取股票数据
    print("\n" + "-" * 60)
    print("[测试 1] 获取股票日 K 线数据 (600519 - 贵州茅台)")
    print("-" * 60)
    end_date = date.today() - timedelta(days=1)
    start_date = end_date - timedelta(days=30)

    df = collector.get_stock_daily(
        code="600519",
        start_date=start_date,
        end_date=end_date
    )

    if not df.empty:
        print(f"✓ 成功获取 {len(df)} 条数据")
        print(f"  列名：{list(df.columns[:8])}")
        print(f"  日期范围：{df['date'].min()} 至 {df['date'].max()}")
        print(f"\n  最近 5 日数据:")
        print(df[['date', 'open', 'high', 'low', 'close']].tail(5).to_string())
    else:
        print("✗ 所有数据源都无法获取数据")

    # 测试 2: 获取股票信息
    print("\n" + "-" * 60)
    print("[测试 2] 获取股票信息 (600519)")
    print("-" * 60)

    info = collector.get_stock_info("600519")

    if info:
        print(f"✓ 成功获取股票信息")
        for k, v in list(info.items())[:8]:
            print(f"  {k}: {v}")
    else:
        print("✗ 无法获取股票信息")

    # 测试 3: 获取指数数据
    print("\n" + "-" * 60)
    print("[测试 3] 获取指数数据 (000001 - 上证指数)")
    print("-" * 60)

    df = collector.get_index_daily(code="000001")

    if not df.empty:
        print(f"✓ 成功获取 {len(df)} 条数据")
        print(f"\n  最近 5 日数据:")
        print(df[['date', 'open', 'high', 'low', 'close']].tail(5).to_string())
    else:
        print("✗ 所有数据源都无法获取指数数据")

    # 测试 4: 实时行情
    print("\n" + "-" * 60)
    print("[测试 4] 获取实时行情")
    print("-" * 60)

    df = collector.get_realtime_quote(["600519", "000858"])

    if not df.empty:
        print(f"✓ 成功获取 {len(df)} 条实时行情")
    else:
        print("✗ 无法获取实时行情（可能市场休市）")

    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)


if __name__ == "__main__":
    test_multi_source()
