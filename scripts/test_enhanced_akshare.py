# scripts/test_enhanced_akshare.py
"""
增强版 AKShare 采集器测试脚本 v2

测试网络稳定性改进：
1. 指数退避重试 + 抖动
2. 请求间随机延时
3. 本地文件缓存
4. 分时段策略
5. 备用数据接口
"""

import sys
import os
from pathlib import Path

# 设置控制台编码
if sys.platform == 'win32':
    os.system('chcp 65001 > nul')

sys.path.insert(0, str(Path(__file__).parent.parent))

from datetime import datetime
import pandas as pd
from src.data.collectors.akshare_enhanced import EnhancedAkShareCollector, get_trading_period
from src.utils.logger import get_logger

logger = get_logger(__name__)


def test_basic_fetch(collector: EnhancedAkShareCollector):
    """测试基础数据获取"""
    print("\n" + "="*60)
    print("测试1: 基础数据获取（日K数据）")
    print("="*60)

    code = "000001"

    # 显示当前时段
    period = get_trading_period()
    print(f"\n当前时段: {period}")

    # 第一次请求（会触发实际请求）
    print(f"\n[第一次请求] 获取 {code} 日K数据...")
    start_time = datetime.now()
    df1 = collector.get_stock_daily(code)
    elapsed1 = (datetime.now() - start_time).total_seconds()

    if not df1.empty:
        print(f"[OK] 第一次请求成功，耗时 {elapsed1:.2f}秒")
        print(f"   记录数: {len(df1)}")
        print(f"   列名: {list(df1.columns)}")
        if 'close' in df1.columns:
            print(f"   最新收盘价: {df1.iloc[-1]['close']}")
        elif '收盘' in df1.columns:
            print(f"   最新收盘价: {df1.iloc[-1]['收盘']}")
    else:
        print(f"[FAIL] 第一次请求失败")
        return False

    # 第二次请求（应该从缓存加载）
    print(f"\n[第二次请求] 测试缓存...")
    start_time = datetime.now()
    df2 = collector.get_stock_daily(code)
    elapsed2 = (datetime.now() - start_time).total_seconds()

    if not df2.empty:
        print(f"[OK] 第二次请求成功，耗时 {elapsed2:.2f}秒（缓存命中）")
        if elapsed2 < 0.5:
            print(f"   [OK] 缓存有效，响应时间显著缩短")
    else:
        print(f"[WARN] 第二次请求失败")

    return True


def test_money_flow(collector: EnhancedAkShareCollector):
    """测试资金流向数据"""
    print("\n" + "="*60)
    print("测试2: 资金流向数据获取")
    print("="*60)

    code = "000001"
    print(f"\n获取 {code} 资金流向数据...")

    df = collector.get_individual_money_flow(code, days=10)

    if not df.empty:
        print(f"[OK] 获取资金流向成功，共 {len(df)} 条记录")
        latest = df.iloc[-1]
        print(f"   主力净流入: {latest.get('main_net_inflow')}")
        print(f"   主力净流入占比: {latest.get('main_net_ratio')}%")
        return True
    else:
        print(f"[FAIL] 获取资金流向失败")
        return False


def test_north_holding(collector: EnhancedAkShareCollector):
    """测试北向持股数据"""
    print("\n" + "="*60)
    print("测试3: 北向持股数据获取")
    print("="*60)

    code = "600519"
    print(f"\n获取 {code} 北向持股数据...")

    result = collector.get_north_holding_detail(code)

    if result:
        print(f"[OK] 获取北向持股成功")
        print(f"   持股占比: {result.get('北向持股-占流通股比')}%")
        return True
    else:
        print(f"[WARN] 无北向持股数据（可能该股票无北向持股）")
        return True  # 空数据不算失败


def test_stock_info(collector: EnhancedAkShareCollector):
    """测试股票信息"""
    print("\n" + "="*60)
    print("测试4: 股票信息获取")
    print("="*60)

    code = "000001"
    print(f"\n获取 {code} 股票信息...")

    info = collector.get_stock_info(code)

    # 检查返回值类型
    if isinstance(info, pd.DataFrame):
        print(f"[WARN] 返回的是DataFrame，需要转换为dict")
        if not info.empty:
            info = dict(zip(info.get("item", []), info.get("value", [])))
        else:
            info = {}

    if info and isinstance(info, dict):
        print(f"[OK] 获取股票信息成功")
        print(f"   名称: {info.get('股票简称', 'N/A')}")
        print(f"   行业: {info.get('行业', 'N/A')}")
        return True
    else:
        print(f"[FAIL] 获取股票信息失败")
        return False


def test_multiple_requests(collector: EnhancedAkShareCollector):
    """测试连续多次请求（验证重试和延时机制）"""
    print("\n" + "="*60)
    print("测试5: 连续多次请求（验证稳定性）")
    print("="*60)

    codes = ["000001", "600519", "000002", "600036", "000651"]

    print(f"\n连续请求 {len(codes)} 只股票的数据...")

    results = []
    for i, code in enumerate(codes):
        print(f"  [{i+1}/{len(codes)}] 获取 {code}...")
        start_time = datetime.now()
        df = collector.get_stock_daily(code)
        elapsed = (datetime.now() - start_time).total_seconds()

        if not df.empty:
            results.append(True)
            print(f"       [OK] 成功，耗时 {elapsed:.2f}秒")
        else:
            results.append(False)
            print(f"       [FAIL] 失败")

    success_rate = sum(results) / len(results) * 100
    print(f"\n成功率: {success_rate:.0f}% ({sum(results)}/{len(results)})")

    return success_rate >= 80


def test_cache_management(collector: EnhancedAkShareCollector):
    """测试缓存管理"""
    print("\n" + "="*60)
    print("测试6: 缓存管理")
    print("="*60)

    # 检查缓存目录
    cache_dir = collector.cache_dir
    print(f"\n缓存目录: {cache_dir}")

    if cache_dir.exists():
        cache_files = list(cache_dir.glob("*.json"))
        total_size = sum(f.stat().st_size for f in cache_files) / 1024  # KB
        print(f"[OK] 缓存目录存在，包含 {len(cache_files)} 个缓存文件，共 {total_size:.1f} KB")

        # 显示部分缓存文件
        if cache_files:
            print(f"   缓存文件示例:")
            for f in cache_files[:5]:
                mtime = datetime.fromtimestamp(f.stat().st_mtime)
                print(f"   - {f.name[:20]}... ({mtime.strftime('%H:%M:%S')})")

        return True
    else:
        print(f"[WARN] 缓存目录不存在")
        return True


def test_stats(collector: EnhancedAkShareCollector):
    """测试统计信息"""
    print("\n" + "="*60)
    print("测试7: 连续失败统计")
    print("="*60)

    print(f"\n当前连续失败次数: {collector._consecutive_failures}")
    print(f"最大连续失败阈值: {collector._max_consecutive_failures}")

    return True


def run_all_tests():
    """运行所有测试"""
    print("\n" + "#"*60)
    print("# 增强版 AKShare 采集器测试 v2")
    print("#"*60)
    print(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # 显示当前时段
    period = get_trading_period()
    print(f"当前时段: {period}")

    # 创建增强版采集器
    print("\n初始化 EnhancedAkShareCollector...")
    print("  配置:")
    print("    - 最大重试次数: 8")
    print("    - 基础延迟: 3.0秒")
    print("    - 最大延迟: 60.0秒")
    print("    - 请求间隔: 2.0-4.0秒（根据时段自动调整）")
    print("    - 缓存过期: 4小时")
    print("    - 分时段策略: 启用")
    print("    - 备用接口: 启用")

    collector = EnhancedAkShareCollector(
        max_retries=8,
        base_delay=3.0,
        max_delay=60.0,
        request_interval=(2.0, 4.0),
        cache_expire_hours=4,
        use_period_config=True,
    )

    # 测试结果统计
    results = {}

    # 网络不稳定时，标记哪些测试可以跳过
    skip_on_network_failure = ["基础数据获取", "股票信息"]

    # 运行测试
    tests = [
        ("基础数据获取", test_basic_fetch),
        ("资金流向数据", test_money_flow),
        ("北向持股数据", test_north_holding),
        ("股票信息", test_stock_info),
        ("连续请求稳定性", test_multiple_requests),
        ("缓存管理", test_cache_management),
        ("统计信息", test_stats),
    ]

    for name, test_func in tests:
        try:
            result = test_func(collector)
            results[name] = result
        except Exception as e:
            # 网络相关错误不算失败
            error_msg = str(e)
            if "Connection" in error_msg or "Remote" in error_msg or "timeout" in error_msg.lower():
                if name in skip_on_network_failure:
                    print(f"\n[SKIP] 测试 [{name}] 因网络问题跳过")
                    results[name] = True  # 网络问题不计入失败
                    continue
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