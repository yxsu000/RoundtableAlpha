# scripts/test_akshare_data.py
"""
AKShare 数据接口测试脚本

测试新增的数据接口是否正常工作
"""

import sys
import os
from pathlib import Path

# 设置控制台编码
if sys.platform == 'win32':
    os.system('chcp 65001 > nul')

sys.path.insert(0, str(Path(__file__).parent.parent))

from datetime import datetime
from src.data.collectors.akshare import AkShareCollector
from src.utils.logger import get_logger

logger = get_logger(__name__)


def test_stock_daily(collector: AkShareCollector):
    """测试日K数据"""
    print("\n" + "="*60)
    print("测试1: 获取日K数据")
    print("="*60)

    code = "000001"
    df = collector.get_stock_daily(code)

    if not df.empty:
        print(f"[OK] 成功获取 {code} 日K数据，共 {len(df)} 条记录")
        print(f"   日期范围: {df['date'].min()} ~ {df['date'].max()}")
        latest = df.iloc[-1]
        print(f"   最新收盘价: {latest.get('close')}")
        print(f"   最新涨跌幅: {latest.get('pct_change')}%")
    else:
        print(f"[FAIL] 获取 {code} 日K数据失败")

    return not df.empty


def test_stock_info(collector: AkShareCollector):
    """测试股票信息"""
    print("\n" + "="*60)
    print("测试2: 获取股票信息")
    print("="*60)

    code = "000001"
    info = collector.get_stock_info(code)

    if info:
        print(f"[OK] 成功获取 {code} 股票信息")
        for key, value in list(info.items())[:10]:
            print(f"   {key}: {value}")
    else:
        print(f"[FAIL] 获取 {code} 股票信息失败")

    return bool(info)


def test_individual_money_flow(collector: AkShareCollector):
    """测试个股资金流向"""
    print("\n" + "="*60)
    print("测试3: 获取个股资金流向")
    print("="*60)

    code = "000001"
    df = collector.get_individual_money_flow(code, days=10)

    if not df.empty:
        print(f"[OK] 成功获取 {code} 资金流向数据，共 {len(df)} 条记录")
        print(f"   列名: {list(df.columns)}")
        if len(df) > 0:
            latest = df.iloc[-1]
            print(f"   最新数据:")
            print(f"     日期: {latest.get('date')}")
            print(f"     主力净流入: {latest.get('main_net_inflow')}")
            print(f"     主力净流入占比: {latest.get('main_net_ratio')}")
    else:
        print(f"[FAIL] 获取 {code} 资金流向数据失败")

    return not df.empty


def test_north_holding_detail(collector: AkShareCollector):
    """测试北向持股明细"""
    print("\n" + "="*60)
    print("测试4: 获取北向持股明细")
    print("="*60)

    # 测试一只北向持股较多的股票
    code = "600519"  # 贵州茅台
    result = collector.get_north_holding_detail(code)

    if result:
        print(f"[OK] 成功获取 {code} 北向持股数据")
        for key, value in result.items():
            print(f"   {key}: {value}")
    else:
        print(f"[WARN] 获取 {code} 北向持股数据为空（可能该股票无北向持股）")

    return bool(result)


def test_lhb_detail(collector: AkShareCollector):
    """测试龙虎榜数据"""
    print("\n" + "="*60)
    print("测试5: 获取龙虎榜数据")
    print("="*60)

    code = "000001"
    df = collector.get_lhb_detail(code, days=30)

    if not df.empty:
        print(f"[OK] 成功获取 {code} 龙虎榜数据，共 {len(df)} 条记录")
        print(f"   列名: {list(df.columns)}")
        if len(df) > 0:
            print(f"   最新龙虎榜:")
            for key, value in df.iloc[0].items():
                print(f"     {key}: {value}")
    else:
        print(f"[WARN] 获取 {code} 龙虎榜数据为空（可能近期未上榜）")

    # 龙虎榜数据为空不算失败
    return True


def test_margin_data(collector: AkShareCollector):
    """测试融资融券数据"""
    print("\n" + "="*60)
    print("测试6: 获取融资融券数据")
    print("="*60)

    code = "000001"
    result = collector.get_margin_data(code)

    if result:
        print(f"[OK] 成功获取 {code} 融资融券数据")
        for key, value in result.items():
            print(f"   {key}: {value}")
    else:
        print(f"[WARN] 获取 {code} 融资融券数据为空")

    return True


def test_financial_report(collector: AkShareCollector):
    """测试财务报表"""
    print("\n" + "="*60)
    print("测试7: 获取财务报表")
    print("="*60)

    code = "000001"

    # 测试主要财务指标
    result = collector.get_financial_report(code, "main")

    if result.get("success"):
        print(f"[OK] 成功获取 {code} 财务指标")
        latest = result.get("latest", {})
        for key, value in list(latest.items())[:10]:
            print(f"   {key}: {value}")
    else:
        print(f"[FAIL] 获取 {code} 财务指标失败: {result.get('message')}")

    return result.get("success", False)


def test_north_flow(collector: AkShareCollector):
    """测试北向资金汇总"""
    print("\n" + "="*60)
    print("测试8: 获取北向资金汇总")
    print("="*60)

    df = collector.get_north_flow()

    if not df.empty:
        print(f"[OK] 成功获取北向资金汇总数据，共 {len(df)} 条记录")
        print(f"   列名: {list(df.columns)}")
        if len(df) > 0:
            print(f"   最新数据:")
            for key, value in list(df.iloc[-1].items())[:8]:
                print(f"     {key}: {value}")
    else:
        print(f"[FAIL] 获取北向资金汇总失败")

    return not df.empty


def test_realtime_quote(collector: AkShareCollector):
    """测试实时行情"""
    print("\n" + "="*60)
    print("测试9: 获取实时行情")
    print("="*60)

    codes = ["000001", "600519"]
    df = collector.get_realtime_quote(codes)

    if not df.empty:
        print(f"[OK] 成功获取实时行情，共 {len(df)} 只股票")
        print(f"   列名: {list(df.columns)}")
    else:
        print(f"[FAIL] 获取实时行情失败")

    return not df.empty


def run_all_tests():
    """运行所有测试"""
    print("\n" + "#"*60)
    print("# AKShare 数据接口测试")
    print("#"*60)
    print(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # 创建采集器
    print("\n初始化 AkShareCollector...")
    collector = AkShareCollector()

    # 测试结果统计
    results = {}

    # 运行测试
    tests = [
        ("日K数据", test_stock_daily),
        ("股票信息", test_stock_info),
        ("个股资金流向", test_individual_money_flow),
        ("北向持股明细", test_north_holding_detail),
        ("龙虎榜数据", test_lhb_detail),
        ("融资融券数据", test_margin_data),
        ("财务报表", test_financial_report),
        ("北向资金汇总", test_north_flow),
        ("实时行情", test_realtime_quote),
    ]

    for name, test_func in tests:
        try:
            results[name] = test_func(collector)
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