"""
分析模块测试脚本

测试各个分析模块是否正常工作：
1. 技术指标计算
2. K 线形态识别
3. 量价分析
4. 个股分析
5. 市场分析
"""

import pandas as pd
import numpy as np
from datetime import datetime

print("=" * 70)
print("分析模块测试")
print("=" * 70)
print(f"开始时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

# 加载数据
print("加载数据...")
df = pd.read_parquet("data/merged/stock_daily_integrated.parquet")
print(f"  数据总量：{len(df):,} 条")

# 获取某只股票的数据进行测试
test_stock = df[df['symbol'] == '000001'].copy()
test_stock = test_stock.sort_values('trade_date').tail(100)  # 取最近 100 天

if test_stock.empty:
    # 如果 000001 不存在，随机选一只
    first_symbol = df['symbol'].mode().iloc[0]
    test_stock = df[df['symbol'] == first_symbol].copy()
    test_stock = test_stock.sort_values('trade_date').tail(100)
    print(f"  测试股票：{first_symbol}")
else:
    print(f"  测试股票：000001")

print(f"  测试数据：{len(test_stock)} 条")

# =============================================================================
# 1. 技术指标测试
# =============================================================================
print("\n" + "=" * 70)
print("1. 技术指标测试")
print("=" * 70)

from src.analysis.indicators import TechnicalIndicators

try:
    # 准备数据
    tech_df = test_stock.copy()

    # 测试 MA
    tech_df['MA5'] = TechnicalIndicators.MA(tech_df, 5)
    tech_df['MA10'] = TechnicalIndicators.MA(tech_df, 10)
    tech_df['MA20'] = TechnicalIndicators.MA(tech_df, 20)
    print("  [OK] MA 指标计算成功")

    # 测试 MACD
    macd = TechnicalIndicators.MACD(tech_df)
    tech_df['DIF'] = macd['DIF']
    tech_df['DEA'] = macd['DEA']
    tech_df['MACD'] = macd['MACD']
    print("  [OK] MACD 指标计算成功")

    # 测试 KDJ
    kdj = TechnicalIndicators.KDJ(tech_df)
    tech_df['K'] = kdj['K']
    tech_df['D'] = kdj['D']
    tech_df['J'] = kdj['J']
    print("  [OK] KDJ 指标计算成功")

    # 测试 RSI
    tech_df['RSI'] = TechnicalIndicators.RSI(tech_df)
    print("  [OK] RSI 指标计算成功")

    # 测试 BOLL
    boll = TechnicalIndicators.BOLL(tech_df)
    tech_df['BOLL_UPPER'] = boll['UPPER']
    tech_df['BOLL_MID'] = boll['MID']
    tech_df['BOLL_LOWER'] = boll['LOWER']
    print("  [OK] BOLL 指标计算成功")

    # 测试 ATR
    tech_df['ATR'] = TechnicalIndicators.ATR(tech_df)
    print("  [OK] ATR 指标计算成功")

    # 测试 add_all_indicators
    full_df = test_stock.copy()
    full_df = TechnicalIndicators.add_all_indicators(full_df)
    print("  [OK] add_all_indicators 批量计算成功")

    # 验证结果
    latest = full_df.iloc[-1]
    print(f"\n  最新指标值 (测试股票):")
    print(f"    MA5: {latest.get('MA5', 'N/A'):.2f}" if pd.notna(latest.get('MA5')) else "    MA5: N/A")
    print(f"    MACD DIF: {latest.get('DIF', 'N/A'):.4f}" if pd.notna(latest.get('DIF')) else "    MACD DIF: N/A")
    print(f"    KDJ K: {latest.get('K', 'N/A'):.2f}" if pd.notna(latest.get('K')) else "    KDJ K: N/A")
    print(f"    RSI: {latest.get('RSI', 'N/A'):.2f}" if pd.notna(latest.get('RSI')) else "    RSI: N/A")

except Exception as e:
    print(f"  [FAIL] 技术指标测试失败：{e}")
    import traceback
    traceback.print_exc()

# =============================================================================
# 2. K 线形态识别测试
# =============================================================================
print("\n" + "=" * 70)
print("2. K 线形态识别测试")
print("=" * 70)

from src.analysis.patterns import PatternRecognizer

try:
    patterns = PatternRecognizer.recognize_all(test_stock)
    print(f"  [OK] 形态识别成功，共识别到 {len(patterns)} 个形态")

    if patterns:
        for p in patterns[:5]:  # 显示前 5 个
            print(f"    - {p.get('name')}: {p.get('signal')} ({p.get('strength')})")

    summary = PatternRecognizer.get_pattern_summary(patterns)
    print(f"  形态总结：{summary.get('summary', 'N/A')}")

except Exception as e:
    print(f"  [FAIL] K 线形态识别失败：{e}")
    import traceback
    traceback.print_exc()

# =============================================================================
# 3. 量价分析测试
# =============================================================================
print("\n" + "=" * 70)
print("3. 量价分析测试")
print("=" * 70)

from src.analysis.volume_price import VolumePriceAnalyzer

try:
    analysis = VolumePriceAnalyzer.analyze(test_stock)
    print(f"  [OK] 量价分析成功")
    print(f"    成交量趋势：{analysis.get('volume_trend', 'N/A')}")
    print(f"    OBV 趋势：{analysis.get('obv_trend', 'N/A')}")
    print(f"    量价关系：{analysis.get('volume_price_relation', {}).get('relation', 'N/A')}")
    print(f"    资金流向：{analysis.get('money_flow', {}).get('status', 'N/A')}")

    # 测试量价信号
    signals = VolumePriceAnalyzer.get_volume_signals(test_stock)
    print(f"  [OK] 量价信号生成成功，共 {len(signals)} 个信号")
    for s in signals[:3]:
        print(f"    - {s.get('type')}: {s.get('direction')}")

except Exception as e:
    print(f"  [FAIL] 量价分析失败：{e}")
    import traceback
    traceback.print_exc()

# =============================================================================
# 4. 个股分析测试
# =============================================================================
print("\n" + "=" * 70)
print("4. 个股分析测试")
print("=" * 70)

from src.analysis.stock import StockAnalyzer

try:
    analyzer = StockAnalyzer()

    # 准备测试数据
    test_symbol = test_stock['symbol'].iloc[0] if 'symbol' in test_stock.columns else '000001'
    stock_info = {
        'name': test_stock['name'].iloc[-1] if 'name' in test_stock.columns else '测试股票',
        'pe': test_stock['pe'].iloc[-1] if 'pe' in test_stock.columns else None,
        'pb': test_stock['pb'].iloc[-1] if 'pb' in test_stock.columns else None,
    }

    financial_data = {
        'PE': stock_info.get('pe'),
        'PB': stock_info.get('pb'),
    }

    # 执行分析
    result = analyzer.analyze(
        code=str(test_symbol),
        daily_data=test_stock,
        stock_info=stock_info,
        financial_data=financial_data
    )

    print(f"  [OK] 个股分析成功")
    print(f"    股票：{result.get('name', 'N/A')} ({result.get('code', 'N/A')})")
    print(f"    综合评分：{result.get('score', {}).get('overall_score', 0):.0f}分")
    print(f"    评级：{result.get('score', {}).get('rating', 'N/A')}")

    # 测试报告生成
    report = analyzer.generate_report(result)
    print(f"  [OK] 报告生成成功，长度：{len(report)} 字符")

except Exception as e:
    print(f"  [FAIL] 个股分析失败：{e}")
    import traceback
    traceback.print_exc()

# =============================================================================
# 5. 市场分析测试
# =============================================================================
print("\n" + "=" * 70)
print("5. 市场分析测试")
print("=" * 70)

from src.analysis.market import MarketAnalyzer
from src.data import get_data_source

try:
    market_analyzer = MarketAnalyzer()
    adapter = get_data_source()

    # 获取最新交易日的数据
    latest_date = adapter.get_latest_trading_date()
    market_df = adapter.get_market_daily(date=latest_date)

    print(f"  测试日期：{latest_date.strftime('%Y-%m-%d')}")
    print(f"  样本股票数：{len(market_df)}")

    # 准备市场宽度数据
    up_count = len(market_df[market_df['pct_change'] > 0])
    down_count = len(market_df[market_df['pct_change'] < 0])
    limit_up = len(market_df[market_df['pct_change'] > 0.095])
    limit_down = len(market_df[market_df['pct_change'] < -0.095])

    market_breadth = {
        "up_count": up_count,
        "down_count": down_count,
        "flat_count": len(market_df) - up_count - down_count,
        "limit_up": limit_up,
        "limit_down": limit_down,
    }

    # 执行市场分析（传入市场宽度数据）
    market_result = market_analyzer.analyze(
        index_data={},  # 指数数据需要单独获取
        market_breadth=market_breadth
    )

    print(f"  [OK] 市场分析成功")
    print(f"    上涨家数：{up_count}")
    print(f"    下跌家数：{down_count}")
    print(f"    涨停家数：{limit_up}")
    print(f"    跌停家数：{limit_down}")

except Exception as e:
    print(f"  [FAIL] 市场分析失败：{e}")
    import traceback
    traceback.print_exc()

# =============================================================================
# 6. 数据适配器测试
# =============================================================================
print("\n" + "=" * 70)
print("6. 数据适配器测试")
print("=" * 70)

from src.data import get_data_source

try:
    adapter = get_data_source()

    # 测试获取股票数据
    stock_data = adapter.get_stock_daily('000001')
    print(f"  [OK] 获取股票数据成功：{len(stock_data)} 条记录")

    # 测试获取日期范围
    date_range = adapter.get_date_range()
    print(f"  [OK] 日期范围：{date_range[0]} 至 {date_range[1]}")

    # 测试获取最新交易日
    latest = adapter.get_latest_trading_date()
    print(f"  [OK] 最新交易日：{latest}")

    # 测试获取市场统计
    market_stats = adapter.get_market_statistics()
    print(f"  [OK] 市场统计：{market_stats.get('total_count', 'N/A')} 只股票")

except Exception as e:
    print(f"  [FAIL] 数据适配器测试失败：{e}")
    import traceback
    traceback.print_exc()

# =============================================================================
# 测试总结
# =============================================================================
print("\n" + "=" * 70)
print("测试完成")
print("=" * 70)
print(f"结束时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print("\n所有模块测试完成，请检查上方输出确认各模块运行状态。")
