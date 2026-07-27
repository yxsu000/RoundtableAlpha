# scripts/test_akshare_stability.py
# -*- coding: utf-8 -*-
"""
AKShare 稳定性压力测试

测试目标：
1. 单股日K数据拉取 — 验证基础可用性
2. PE/PB 衍生指标拉取 — 验证能否替代 CSMAR 估值数据
3. 批量拉取 (10/20/50 只) — 模拟实际更新场景
4. 重试/缓存机制验证 — 验证 EnhancedAkShareCollector 的容错能力
5. 失败模式分析 — 记录失败类型，为后续优化提供依据

运行方式：
    python scripts/test_akshare_stability.py
    python scripts/test_akshare_stability.py --batch-size 20
    python scripts/test_akshare_stability.py --no-cache
    python scripts/test_akshare_stability.py --full  (跑全部50只+PE/PB+资金面)
"""

import sys
import os
import time
import json
import argparse
import traceback
from pathlib import Path
from datetime import datetime, timedelta
from collections import defaultdict

# 设置控制台编码
if sys.platform == 'win32':
    os.system('chcp 65001 > nul')

sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd

from src.data.collectors.akshare_enhanced import (
    EnhancedAkShareCollector,
    get_trading_period,
)
from src.data.collectors.baostock import BaoStockCollector
from src.utils.logger import get_logger

logger = get_logger(__name__)


# ============================================================
# 测试用股票池（覆盖不同板块和市值）
# ============================================================

TEST_STOCKS_SMALL = [
    "000001",  # 平安银行
    "600519",  # 贵州茅台
    "000002",  # 万科A
    "600036",  # 招商银行
    "000651",  # 格力电器
]

TEST_STOCKS_MEDIUM = [
    "000001", "600519", "000002", "600036", "000651",
    "601398",  # 工商银行
    "601318",  # 中国平安
    "000858",  # 五粮液
    "600276",  # 恒瑞医药
    "002594",  # 比亚迪
    "300750",  # 宁德时代
    "000333",  # 美的集团
    "600887",  # 伊利股份
    "002415",  # 海康威视
]

TEST_STOCKS_LARGE = [
    # 银行
    "000001", "600036", "601398", "601328", "601288",
    # 白酒
    "600519", "000858", "000568", "002304", "000596",
    # 科技
    "000063", "002415", "300750", "000333", "002230",
    # 医药
    "600276", "000538", "600085", "002007", "300015",
    # 消费
    "600887", "000651", "603288", "600061", "002714",
    # 新能源
    "002594", "601012", "601877", "002709", "300274",
    # 地产
    "000002", "001979", "600048", "600340", "000069",
    # 券商
    "600030", "601688", "000776", "600837", "601211",
    # 制造
    "601766", "600009", "601111", "600004", "601003",
    # 其他
    "600028", "601857", "600585", "601618", "601668",
]


# ============================================================
# 测试结果记录
# ============================================================

class TestResult:
    """单个测试的结果记录"""

    def __init__(self, name: str):
        self.name = name
        self.success = False
        self.elapsed = 0.0
        self.record_count = 0
        self.error = None
        self.error_type = None
        self.retries_used = 0
        self.data_sample = None  # 前几行数据的摘要

    def to_dict(self):
        return {
            "name": self.name,
            "success": self.success,
            "elapsed_sec": round(self.elapsed, 2),
            "record_count": self.record_count,
            "error": self.error,
            "error_type": self.error_type,
        }


class StabilityReport:
    """稳定性测试报告"""

    def __init__(self):
        self.start_time = datetime.now()
        self.end_time = None
        self.results: list[TestResult] = []
        self.config = {}
        self.summary = {}

    def add(self, result: TestResult):
        self.results.append(result)

    def generate(self) -> dict:
        self.end_time = datetime.now()
        total = len(self.results)
        success = sum(1 for r in self.results if r.success)
        failed = [r for r in self.results if not r.success]

        # 错误类型统计
        error_types = defaultdict(int)
        for r in failed:
            if r.error_type:
                error_types[r.error_type] += 1
            else:
                error_types["unknown"] += 1

        # 成功率
        success_rate = (success / total * 100) if total > 0 else 0

        # 平均延迟
        success_results = [r for r in self.results if r.success]
        avg_latency = (
            sum(r.elapsed for r in success_results) / len(success_results)
            if success_results else 0
        )

        self.summary = {
            "test_period": f"{self.start_time.strftime('%H:%M:%S')} - {self.end_time.strftime('%H:%M:%S')}",
            "total_elapsed_sec": round((self.end_time - self.start_time).total_seconds(), 1),
            "total_requests": total,
            "success_count": success,
            "fail_count": len(failed),
            "success_rate": f"{success_rate:.1f}%",
            "avg_latency_sec": round(avg_latency, 2),
            "max_latency_sec": round(max(r.elapsed for r in success_results), 2) if success_results else 0,
            "min_latency_sec": round(min(r.elapsed for r in success_results), 2) if success_results else 0,
            "error_types": dict(error_types),
            "failed_details": [r.to_dict() for r in failed],
        }

        return self.summary

    def print_report(self):
        """打印报告到控制台"""
        summary = self.generate()

        print("\n" + "=" * 70)
        print("AKShare 稳定性测试报告")
        print("=" * 70)
        print(f"测试时段: {summary['test_period']}")
        print(f"总耗时: {summary['total_elapsed_sec']} 秒")
        print(f"总请求数: {summary['total_requests']}")
        print(f"成功: {summary['success_count']} | 失败: {summary['fail_count']}")
        print(f"成功率: {summary['success_rate']}")
        print(f"平均延迟: {summary['avg_latency_sec']} 秒")
        print(f"最大延迟: {summary['max_latency_sec']} 秒")
        print(f"最小延迟: {summary['min_latency_sec']} 秒")

        if summary["error_types"]:
            print(f"\n失败类型分布:")
            for etype, count in summary["error_types"].items():
                print(f"  - {etype}: {count} 次")

        if summary["failed_details"]:
            print(f"\n失败详情:")
            for detail in summary["failed_details"][:10]:
                print(f"  - {detail['name']}: {detail['error'] or '未知错误'}")

        # 评估结论
        rate = float(summary["success_rate"].rstrip("%"))
        print(f"\n{'=' * 70}")
        if rate >= 95:
            print("[PASS] 稳定性评估: 优秀 (>95%)")
            print("  结论: AKShare 可以作为主力数据源，配合 BaoStock 兜底即可")
        elif rate >= 85:
            print("[PASS] 稳定性评估: 良好 (85-95%)")
            print("  结论: 可用，但需要优化重试策略，建议增加请求间隔")
        elif rate >= 70:
            print("[WARN] 稳定性评估: 一般 (70-85%)")
            print("  结论: 需要配合 BaoStock 频繁兜底，建议增加重试次数和延迟")
        else:
            print("[FAIL] 稳定性评估: 不稳定 (<70%)")
            print("  结论: AKShare 不适合作为主力，建议以 BaoStock 为主或考虑 Tushare")
        print("=" * 70)

    def save_report(self, filepath: str = "akshare_stability_report.json"):
        """保存报告到 JSON"""
        summary = self.generate()
        report = {
            "generated_at": datetime.now().isoformat(),
            "config": self.config,
            "summary": summary,
            "all_results": [r.to_dict() for r in self.results],
        }
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2, default=str)
        print(f"\n报告已保存: {filepath}")


# ============================================================
# 测试函数
# ============================================================

def test_single_stock_daily(collector, code: str) -> TestResult:
    """测试单只股票日K数据"""
    result = TestResult(f"日K-{code}")
    start = time.time()

    try:
        df = collector.get_stock_daily(code)
        result.elapsed = time.time() - start
        result.record_count = len(df) if df is not None else 0

        if df is not None and not df.empty:
            result.success = True
            result.data_sample = {
                "rows": len(df),
                "date_range": f"{df['date'].min()} ~ {df['date'].max()}" if "date" in df.columns else "N/A",
                "columns": list(df.columns)[:10],
                "latest_close": float(df.iloc[-1]["close"]) if "close" in df.columns else None,
            }
        else:
            result.success = False
            result.error = "返回空数据"
            result.error_type = "empty_data"

    except Exception as e:
        result.elapsed = time.time() - start
        result.success = False
        result.error = str(e)[:200]
        result.error_type = type(e).__name__

    return result


def test_stock_indicator(collector, code: str) -> TestResult:
    """
    测试个股估值数据拉取 (PE/PB)

    替代 CSMAR STK_MKT_DALYR 表的关键接口
    使用 ak.stock_zh_valuation_baidu(symbol, indicator, period)

    indicator 选项: "总市值", "市盈率(TTM)", "市盈率(静)", "市净率", "净资产"
    period 选项: "近一年", "近三年", "近五年", "近十年", "全部"
    """
    result = TestResult(f"PE/PB-{code}")
    start = time.time()

    try:
        ak = collector._get_akshare()
        normalized_code = collector._normalize_code(code)

        # 拉取 PE(TTM)
        def _fetch_pe():
            return ak.stock_zh_valuation_baidu(
                symbol=normalized_code,
                indicator="\u5e02\u76c8\u7387(TTM)",  # 市盈率(TTM)
                period="\u8fd1\u4e00\u5e74",  # 近一年
            )

        df_pe = collector._request_with_retry(
            _fetch_pe,
            use_cache=True,
            cache_key=f"stock_zh_valuation_baidu_pe_{normalized_code}",
        )

        # 拉取 PB(市净率)
        def _fetch_pb():
            return ak.stock_zh_valuation_baidu(
                symbol=normalized_code,
                indicator="\u5e02\u51c0\u7387",  # 市净率
                period="\u8fd1\u4e00\u5e74",  # 近一年
            )

        df_pb = collector._request_with_retry(
            _fetch_pb,
            use_cache=True,
            cache_key=f"stock_zh_valuation_baidu_pb_{normalized_code}",
        )

        result.elapsed = time.time() - start

        # 判断结果
        pe_rows = len(df_pe) if df_pe is not None else 0
        pb_rows = len(df_pb) if df_pb is not None else 0
        result.record_count = pe_rows + pb_rows

        if pe_rows > 0 or pb_rows > 0:
            result.success = True
            result.data_sample = {
                "pe_rows": pe_rows,
                "pb_rows": pb_rows,
                "pe_columns": list(df_pe.columns) if df_pe is not None else [],
                "pb_columns": list(df_pb.columns) if df_pb is not None else [],
                "latest_pe": float(df_pe.iloc[-1]["value"]) if df_pe is not None and len(df_pe) > 0 and "value" in df_pe.columns else None,
                "latest_pb": float(df_pb.iloc[-1]["value"]) if df_pb is not None and len(df_pb) > 0 and "value" in df_pb.columns else None,
            }
        else:
            result.success = False
            result.error = "PE/PB 数据均返回空"
            result.error_type = "empty_data"

    except Exception as e:
        result.elapsed = time.time() - start
        result.success = False
        result.error = str(e)[:200]
        result.error_type = type(e).__name__

    return result


def test_batch_daily(
    collector,
    codes: list[str],
    batch_name: str = "批量日K"
) -> list[TestResult]:
    """批量测试日K数据"""
    results = []
    total = len(codes)

    print(f"\n  开始批量拉取 {total} 只股票日K数据...")

    for i, code in enumerate(codes):
        result = test_single_stock_daily(collector, code)
        results.append(result)

        status = "[OK]" if result.success else "[FAIL]"
        print(f"    [{i+1}/{total}] {code} {status} {result.elapsed:.1f}s"
              + (f" ({result.record_count} rows)" if result.success else f" [{result.error_type}]"))

    # 汇总
    success = sum(1 for r in results if r.success)
    print(f"\n  批量结果: {success}/{total} 成功 ({success/total*100:.0f}%)")

    return results


def test_batch_indicator(
    collector,
    codes: list[str],
    batch_name: str = "批量PE/PB"
) -> list[TestResult]:
    """批量测试 PE/PB 数据"""
    results = []
    total = len(codes)

    print(f"\n  开始批量拉取 {total} 只股票 PE/PB 数据...")

    for i, code in enumerate(codes):
        result = test_stock_indicator(collector, code)
        results.append(result)

        status = "[OK]" if result.success else "[FAIL]"
        pe_info = ""
        if result.success and result.data_sample:
            pe_info = f" PE={result.data_sample.get('latest_pe')} PB={result.data_sample.get('latest_pb')}"
        print(f"    [{i+1}/{total}] {code} {status} {result.elapsed:.1f}s{pe_info}"
              + (f" [{result.error_type}]" if not result.success else ""))

    success = sum(1 for r in results if r.success)
    print(f"\n  批量结果: {success}/{total} 成功 ({success/total*100:.0f}%)")

    return results


def test_baostock_fallback(codes: list[str]) -> list[TestResult]:
    """测试 BaoStock 兜底能力"""
    results = []
    print(f"\n  测试 BaoStock 兜底 ({len(codes)} 只)...")

    bs_collector = BaoStockCollector()

    for i, code in enumerate(codes):
        result = TestResult(f"BaoStock-{code}")
        start = time.time()

        try:
            df = bs_collector.get_stock_daily(code)
            result.elapsed = time.time() - start
            result.record_count = len(df) if df is not None else 0

            if df is not None and not df.empty:
                result.success = True
            else:
                result.success = False
                result.error = "空数据"
                result.error_type = "empty_data"

        except Exception as e:
            result.elapsed = time.time() - start
            result.success = False
            result.error = str(e)[:200]
            result.error_type = type(e).__name__

        status = "[OK]" if result.success else "[FAIL]"
        print(f"    [{i+1}/{len(codes)}] {code} {status} {result.elapsed:.1f}s")
        results.append(result)

    try:
        bs_collector._disconnect()
    except Exception:
        pass

    success = sum(1 for r in results if r.success)
    print(f"\n  BaoStock 结果: {success}/{len(codes)} 成功")

    return results


def test_cache_effectiveness(collector, code: str) -> list[TestResult]:
    """测试缓存有效性"""
    results = []
    code = collector._normalize_code(code)

    print(f"\n  测试缓存有效性 (股票: {code})...")

    # 第一次请求（无缓存）
    print(f"    第一次请求（冷启动）...")
    r1 = test_single_stock_daily(collector, code)
    r1.name = f"缓存-冷启动-{code}"
    results.append(r1)

    # 第二次请求（有缓存）
    print(f"    第二次请求（缓存命中）...")
    r2 = test_single_stock_daily(collector, code)
    r2.name = f"缓存-热命中-{code}"
    results.append(r2)

    # 对比
    if r1.success and r2.success:
        speedup = r1.elapsed / r2.elapsed if r2.elapsed > 0 else 0
        print(f"    冷启动: {r1.elapsed:.2f}s → 缓存命中: {r2.elapsed:.2f}s (加速 {speedup:.1f}x)")
    else:
        print(f"    冷启动: {'OK' if r1.success else 'FAIL'} | 缓存: {'OK' if r2.success else 'FAIL'}")

    return results


# ============================================================
# 主函数
# ============================================================

def main():
    parser = argparse.ArgumentParser(description="AKShare 稳定性压力测试")
    parser.add_argument(
        "--batch-size", type=int, default=15,
        choices=[5, 10, 15, 20, 50],
        help="批量测试股票数量 (默认15)"
    )
    parser.add_argument(
        "--no-cache", action="store_true",
        help="禁用缓存（每次都实际请求）"
    )
    parser.add_argument(
        "--full", action="store_true",
        help="完整测试 (50只 + PE/PB + 资金面 + BaoStock兜底)"
    )
    parser.add_argument(
        "--skip-indicator", action="store_true",
        help="跳过 PE/PB 测试"
    )
    parser.add_argument(
        "--skip-baostock", action="store_true",
        help="跳过 BaoStock 兜底测试"
    )
    parser.add_argument(
        "--retries", type=int, default=8,
        help="最大重试次数 (默认8)"
    )
    parser.add_argument(
        "--interval-min", type=float, default=2.0,
        help="最小请求间隔秒 (默认2.0)"
    )
    parser.add_argument(
        "--interval-max", type=float, default=4.0,
        help="最大请求间隔秒 (默认4.0)"
    )
    args = parser.parse_args()

    # 选择股票池
    if args.full or args.batch_size == 50:
        stock_pool = TEST_STOCKS_LARGE
    elif args.batch_size >= 20:
        stock_pool = TEST_STOCKS_LARGE[:args.batch_size]
    elif args.batch_size >= 10:
        stock_pool = TEST_STOCKS_MEDIUM
    else:
        stock_pool = TEST_STOCKS_SMALL

    # 显示配置
    print("\n" + "#" * 70)
    print("# AKShare 稳定性压力测试")
    print("#" * 70)
    print(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    period = get_trading_period()
    print(f"当前时段: {period}")
    print(f"股票数量: {len(stock_pool)}")
    print(f"重试次数: {args.retries}")
    print(f"请求间隔: {args.interval_min}-{args.interval_max} 秒")
    print(f"缓存: {'禁用' if args.no_cache else '启用'}")
    print(f"完整测试: {'是' if args.full else '否'}")

    # 初始化采集器
    print("\n初始化 EnhancedAkShareCollector...")
    collector = EnhancedAkShareCollector(
        max_retries=args.retries,
        base_delay=3.0,
        max_delay=60.0,
        request_interval=(args.interval_min, args.interval_max),
        cache_expire_hours=4,
        use_period_config=True,
        check_version=True,
    )

    # 如果禁用缓存，清除已有缓存
    if args.no_cache:
        print("清除缓存...")
        collector.clear_cache()

    # 报告对象
    report = StabilityReport()
    report.config = {
        "batch_size": len(stock_pool),
        "max_retries": args.retries,
        "request_interval": [args.interval_min, args.interval_max],
        "cache_enabled": not args.no_cache,
        "period": period,
        "full_test": args.full,
    }

    # ============================================================
    # 测试 1: 单股基础验证
    # ============================================================
    print("\n" + "=" * 70)
    print("测试 1: 单股基础验证")
    print("=" * 70)

    r = test_single_stock_daily(collector, "000001")
    report.add(r)
    print(f"  结果: {'[OK]' if r.success else '[FAIL]'} 耗时 {r.elapsed:.2f}s"
          + (f" ({r.record_count} rows)" if r.success else f" [{r.error_type}]"))

    # ============================================================
    # 测试 2: PE/PB 衍生指标（替代 CSMAR 的关键接口）
    # ============================================================
    if not args.skip_indicator:
        print("\n" + "=" * 70)
        print("测试 2: PE/PB 估值指标拉取 (stock_zh_valuation_baidu)")
        print("  此接口用于替代 CSMAR 的 STK_MKT_DALYR 表")
        print("=" * 70)

        r = test_stock_indicator(collector, "000001")
        report.add(r)
        print(f"  结果: {'[OK]' if r.success else '[FAIL]'} 耗时 {r.elapsed:.2f}s"
              + (f" ({r.record_count} rows)" if r.success else f" [{r.error_type}]"))

        if r.success and r.data_sample:
            print(f"  PE数据行数: {r.data_sample.get('pe_rows', 0)}")
            print(f"  PB数据行数: {r.data_sample.get('pb_rows', 0)}")
            print(f"  最新PE(TTM): {r.data_sample.get('latest_pe')}")
            print(f"  最新PB: {r.data_sample.get('latest_pb')}")

    # ============================================================
    # 测试 3: 批量日K拉取
    # ============================================================
    print("\n" + "=" * 70)
    print(f"测试 3: 批量日K拉取 ({len(stock_pool)} 只)")
    print("=" * 70)

    batch_results = test_batch_daily(collector, stock_pool, "批量日K")
    report.results.extend(batch_results)

    # ============================================================
    # 测试 4: 批量 PE/PB 拉取
    # ============================================================
    if not args.skip_indicator:
        print("\n" + "=" * 70)
        print(f"测试 4: 批量 PE/PB 拉取 ({len(stock_pool)} 只)")
        print("=" * 70)

        indicator_results = test_batch_indicator(collector, stock_pool, "批量PE/PB")
        report.results.extend(indicator_results)

    # ============================================================
    # 测试 5: 缓存有效性
    # ============================================================
    if not args.no_cache:
        print("\n" + "=" * 70)
        print("测试 5: 缓存有效性验证")
        print("=" * 70)

        cache_results = test_cache_effectiveness(collector, "000001")
        report.results.extend(cache_results)

    # ============================================================
    # 测试 6: BaoStock 兜底能力
    # ============================================================
    if not args.skip_baostock:
        print("\n" + "=" * 70)
        print("测试 6: BaoStock 兜底能力")
        print("=" * 70)

        # 取前 10 只测试
        bs_codes = stock_pool[:10]
        bs_results = test_baostock_fallback(bs_codes)
        report.results.extend(bs_results)

    # ============================================================
    # 生成报告
    # ============================================================
    report.print_report()
    report.save_report()

    # 返回退出码
    rate = float(report.summary["success_rate"].rstrip("%"))
    return 0 if rate >= 85 else 1


if __name__ == "__main__":
    try:
        exit_code = main()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n\n用户中断测试")
        sys.exit(130)
    except Exception as e:
        print(f"\n测试发生未预期异常: {e}")
        traceback.print_exc()
        sys.exit(1)
