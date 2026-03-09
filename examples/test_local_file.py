"""
本地文件数据加载器使用示例

数据目录结构：
data/
├── stocks/           # 股票日 K 线数据
│   ├── 600519.csv    # 单只股票文件
│   └── ...
├── indices/          # 指数数据
│   ├── 000001.csv    # 上证指数
│   └── ...
├── info/             # 股票基本信息
│   └── stock_info.csv
└── north_flow.csv    # 北向资金

CSV 文件格式示例：
date,open,high,low,close,volume,amount
2024-01-02,1850.00,1865.00,1845.00,1860.00,1234567,2300000000
2024-01-03,1862.00,1875.00,1858.00,1870.00,1345678,2500000000
...

支持的列名（自动识别）：
- 日期：date, 日期, 交易日期, trade_date
- 开盘：open, 开盘, 开盘价
- 最高：high, 最高, 最高价
- 最低：low, 最低, 最低价
- 收盘：close, 收盘, 收盘价
- 成交量：volume, 成交量, vol
- 成交额：amount, 成交额
- 涨跌幅：pct_change, 涨跌幅
"""

import sys
from pathlib import Path

# 将项目根目录加入路径
root_dir = Path(__file__).parent.parent
sys.path.insert(0, str(root_dir))

from datetime import date, timedelta
from src.data.collectors.local_file import LocalFileCollector


def create_sample_data():
    """创建示例数据文件"""
    import pandas as pd
    import numpy as np

    # 创建数据目录
    data_dir = Path(__file__).parent.parent / "data"
    stocks_dir = data_dir / "stocks"
    indices_dir = data_dir / "indices"
    info_dir = data_dir / "info"

    for d in [stocks_dir, indices_dir, info_dir]:
        d.mkdir(parents=True, exist_ok=True)

    # 创建示例股票数据
    dates = pd.date_range("2024-01-01", "2024-03-31", freq="B")

    # 贵州茅台
    np.random.seed(42)
    base_price = 1800
    prices = base_price + np.cumsum(np.random.randn(len(dates)) * 10)

    df_stock = pd.DataFrame({
        "date": dates,
        "open": prices + np.random.rand(len(dates)) * 5,
        "high": prices + np.random.rand(len(dates)) * 10 + 5,
        "low": prices - np.random.rand(len(dates)) * 10 - 5,
        "close": prices + np.random.rand(len(dates)) * 5 - 2.5,
        "volume": np.random.randint(1000000, 5000000, len(dates)),
        "amount": np.random.randint(2000000000, 5000000000, len(dates)),
    })

    df_stock.to_csv(stocks_dir / "600519.csv", index=False, encoding="utf-8")
    print(f"✓ 创建示例股票数据: {stocks_dir / '600519.csv'}")

    # 创建上证指数数据
    np.random.seed(43)
    base_index = 3000
    index_prices = base_index + np.cumsum(np.random.randn(len(dates)) * 15)

    df_index = pd.DataFrame({
        "date": dates,
        "open": index_prices + np.random.rand(len(dates)) * 10,
        "high": index_prices + np.random.rand(len(dates)) * 20 + 10,
        "low": index_prices - np.random.rand(len(dates)) * 20 - 10,
        "close": index_prices + np.random.rand(len(dates)) * 10 - 5,
        "volume": np.random.randint(100000000, 500000000, len(dates)),
        "amount": np.random.randint(30000000000, 50000000000, len(dates)),
    })

    df_index.to_csv(indices_dir / "000001.csv", index=False, encoding="utf-8")
    print(f"✓ 创建示例指数数据: {indices_dir / '000001.csv'}")

    # 创建股票信息文件
    df_info = pd.DataFrame({
        "code": ["600519", "000858", "000001"],
        "name": ["贵州茅台", "五粮液", "平安银行"],
        "industry": ["白酒", "白酒", "银行"],
        "market": ["上海", "深圳", "深圳"],
    })

    df_info.to_csv(info_dir / "stock_info.csv", index=False, encoding="utf-8")
    print(f"✓ 创建示例股票信息: {info_dir / 'stock_info.csv'}")

    print("\n示例数据创建完成！")


def test_local_file_collector():
    """测试本地文件数据加载器"""
    print("=" * 60)
    print("本地文件数据加载器测试")
    print("=" * 60)

    # 创建采集器
    collector = LocalFileCollector(data_dir="./data")

    # 查看数据摘要
    print("\n[数据摘要]")
    summary = collector.get_data_summary()
    print(f"  数据目录: {summary['data_dir']}")
    print(f"  股票数量: {summary['stocks']['count']}")
    print(f"  可用指数: {summary['indices']['available']}")

    # 测试获取股票数据
    print("\n[测试 1] 获取股票日 K 线数据 (600519)")
    start_date = date(2024, 1, 1)
    end_date = date(2024, 1, 31)

    df = collector.get_stock_daily(
        code="600519",
        start_date=start_date,
        end_date=end_date
    )

    if not df.empty:
        print(f"  ✓ 成功获取 {len(df)} 条数据")
        print(f"  列名: {list(df.columns)}")
        print(f"\n  前 5 行数据:")
        print(df.head().to_string())
    else:
        print("  ✗ 未获取到数据")

    # 测试获取股票信息
    print("\n[测试 2] 获取股票信息")
    info = collector.get_stock_info("600519")

    if info:
        print(f"  ✓ 获取到股票信息:")
        for k, v in info.items():
            print(f"    {k}: {v}")
    else:
        print("  ✗ 未获取到股票信息")

    # 测试获取指数数据
    print("\n[测试 3] 获取指数数据 (000001)")
    df = collector.get_index_daily(code="000001")

    if not df.empty:
        print(f"  ✓ 成功获取 {len(df)} 条数据")
    else:
        print("  ✗ 未获取到数据")

    # 列出可用股票
    print("\n[测试 4] 列出可用股票")
    stocks = collector.list_available_stocks()
    print(f"  可用股票代码: {stocks}")

    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)


if __name__ == "__main__":
    # 先创建示例数据
    create_sample_data()

    # 然后测试
    test_local_file_collector()