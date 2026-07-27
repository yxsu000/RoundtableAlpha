# scripts/test_unified_data_source.py
"""
统一数据源测试脚本

验证数据源优先级和接口功能
"""

import sys
import os
from pathlib import Path

# 设置控制台编码
if sys.platform == 'win32':
    os.system('chcp 65001 > nul')

sys.path.insert(0, str(Path(__file__).parent.parent))

from datetime import datetime, timedelta
from src.data import get_data_source, UnifiedDataSource
from src.utils.logger import get_logger

logger = get_logger(__name__)


def test_data_source_status():
    """测试数据源状态"""
    print("\n" + "="*60)
    print("测试1: 数据源状态检查")
    print("="*60)

    data = get_data_source()

    # 检查CSMAR
    csmar_available = data.csmar is not None
    print(f"\nCSMAR本地数据: {'[OK] 可用' if csmar_available else '[X] 不可用'}")
    if csmar_available:
        try:
            date_range = data.csmar.get_date_range()
            print(f"  日期范围: {date_range[0]} ~ {date_range[1]}")
        except Exception as e:
            print(f"  获取日期范围失败: {e}")

    # 检查AKShare
    akshare_available = data.akshare is not None
    print(f"\nAKShare网络数据: {'[OK] 可用' if akshare_available else '[X] 不可用'}")

    return True


def test_stock_daily():
    """测试日K数据获取"""
    print("\n" + "="*60)
    print("测试2: 日K数据获取（优先CSMAR本地）")
    print("="*60)

    data = get_data_source()
    code = "000001"

    print(f"\n获取 {code} 日K数据...")
    start = datetime.now()
    df = data.get_stock_daily(code)
    elapsed = (datetime.now() - start).total_seconds()

    if not df.empty:
        print(f"[OK] 获取成功，耗时 {elapsed:.2f}秒")
        print(f"   数据源: {df.attrs.get('source', 'unknown')}")
        print(f"   记录数: {len(df)}")
        print(f"   日期范围: {df['date'].min()} ~ {df['date'].max()}")
        print(f"   列名: {list(df.columns)}")
        return True
    else:
        print(f"[FAIL] 获取失败")
        return False


def test_stock_info():
    """测试股票信息获取"""
    print("\n" + "="*60)
    print("测试3: 股票信息获取")
    print("="*60)

    data = get_data_source()
    code = "000001"

    print(f"\n获取 {code} 股票信息...")
    info = data.get_stock_info(code)

    if info:
        print(f"[OK] 获取成功")
        print(f"   代码: {info.get('code', info.get('symbol'))}")
        print(f"   名称: {info.get('name', info.get('股票简称'))}")
        if 'pe' in info:
            print(f"   PE: {info.get('pe')}")
        if 'pb' in info:
            print(f"   PB: {info.get('pb')}")
        return True
    else:
        print(f"[WARN] 未获取到股票信息")
        return True  # 信息为空不算失败


def test_money_flow():
    """测试资金流向获取"""
    print("\n" + "="*60)
    print("测试4: 资金流向获取（AKShare）")
    print("="*60)

    data = get_data_source()
    code = "000001"

    print(f"\n获取 {code} 资金流向...")
    result = data.get_money_flow(code, days=10)

    if result.get("success"):
        print(f"[OK] 获取成功")
        print(f"   数据源: {result.get('source')}")
        print(f"   主力净流入: {result.get('main_net_inflow')}")
        print(f"   主力净流入占比: {result.get('main_net_ratio')}%")
        trend = result.get('trend', {})
        print(f"   趋势: {trend.get('description', 'N/A')}")
        return True
    else:
        print(f"[FAIL] 获取失败: {result.get('message')}")
        return False


def test_north_holding():
    """测试北向持股获取"""
    print("\n" + "="*60)
    print("测试5: 北向持股获取（AKShare）")
    print("="*60)

    data = get_data_source()
    code = "600519"  # 茅台

    print(f"\n获取 {code} 北向持股...")
    result = data.get_north_holding(code)

    if result.get("success"):
        print(f"[OK] 获取成功")
        print(f"   数据源: {result.get('source')}")
        # 显示部分数据
        for key in list(result.keys())[:6]:
            if key not in ['success', 'source', 'code']:
                print(f"   {key}: {result.get(key)}")
        return True
    else:
        print(f"[WARN] {result.get('message')}")
        return True  # 北向持股为空不算失败


def test_statistics():
    """测试统计信息"""
    print("\n" + "="*60)
    print("测试6: 数据源统计信息")
    print("="*60)

    data = get_data_source()
    stats = data.get_statistics()

    print(f"\nCSMAR可用: {stats['csmar_available']}")
    print(f"AKShare可用: {stats['akshare_available']}")
    print(f"缓存大小: {stats['cache_size']}")
    print(f"\n命中统计:")
    print(f"  CSMAR命中: {stats['stats']['csmar_hits']}")
    print(f"  AKShare命中: {stats['stats']['akshare_hits']}")
    print(f"  缓存命中: {stats['stats']['cache_hits']}")
    print(f"  未命中: {stats['stats']['misses']}")

    return True


def run_all_tests():
    """运行所有测试"""
    print("\n" + "#"*60)
    print("# 统一数据源测试")
    print("#"*60)
    print(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    tests = [
        ("数据源状态", test_data_source_status),
        ("日K数据", test_stock_daily),
        ("股票信息", test_stock_info),
        ("资金流向", test_money_flow),
        ("北向持股", test_north_holding),
        ("统计信息", test_statistics),
    ]

    results = {}
    for name, test_func in tests:
        try:
            results[name] = test_func()
        except Exception as e:
            print(f"\n[FAIL] 测试 [{name}] 发生异常: {e}")
            results[name] = False

    # 汇总结果
    print("\n" + "#"*60)
    print("# 测试结果汇总")
    print("#"*60)

    passed = sum(1 for v in results.values() if v)
    total = len(results)

    for name, result in results.items():
        status = "[OK] 通过" if result else "[FAIL] 失败"
        print(f"  {name}: {status}")

    print(f"\n总计: {passed}/{total} 通过")

    return passed == total


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)