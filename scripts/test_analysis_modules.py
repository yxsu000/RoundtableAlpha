# -*- coding: utf-8 -*-
"""
分析模块测试演示脚本
测试000001平安银行 2025-03-19 到 2026-03-19 的数据
"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import pandas as pd
import numpy as np
from datetime import date

pd.set_option('display.max_columns', 20)
pd.set_option('display.width', 200)
pd.set_option('display.max_rows', 50)

print("=" * 80)
print("股票分析模块测试演示")
print("股票: 000001 平安银行")
print("时间: 2025-03-19 到 2026-03-19")
print("=" * 80)

# 1. 数据加载
print("\n" + "=" * 80)
print("一、数据加载")
print("=" * 80)

from src.data import get_data_source

adapter = get_data_source()

start_date = date(2025, 3, 19)
end_date = date(2026, 3, 19)

daily_data = adapter.get_stock_daily('000001', start_date, end_date)
stock_info = adapter.get_stock_info('000001')

print(f"\n加载数据成功!")
print(f"数据行数: {len(daily_data)}")
print(f"日期范围: {daily_data['date'].min()} 到 {daily_data['date'].max()}")
print(f"\n股票信息: 代码={stock_info.get('code')}, 名称={stock_info.get('name')}")
pe = stock_info.get('pe')
pb = stock_info.get('pb')
pe_str = f"{pe:.2f}" if isinstance(pe, (int, float)) else "N/A"
pb_str = f"{pb:.2f}" if isinstance(pb, (int, float)) else "N/A"
print(f"PE={pe_str}, PB={pb_str}")

print(f"\n最近5日数据:")
print(daily_data[['date', 'open', 'high', 'low', 'close', 'volume', 'pct_change']].tail().to_string())

# 2. 技术指标计算
print("\n" + "=" * 80)
print("二、技术指标计算 (TechnicalIndicators)")
print("=" * 80)

from src.analysis.indicators import TechnicalIndicators

df_with_indicators = TechnicalIndicators.add_all_indicators(daily_data)
latest = df_with_indicators.iloc[-1]

print(f"\n最新一日({latest['date']})技术指标:")
print(f"  价格: {latest['close']:.2f}, 涨跌幅: {latest['pct_change']*100:.2f}%")
print(f"\n  均线: MA5={latest['MA5']:.2f}, MA10={latest['MA10']:.2f}, MA20={latest['MA20']:.2f}, MA60={latest['MA60']:.2f}")
print(f"  MACD: DIF={latest['DIF']:.4f}, DEA={latest['DEA']:.4f}, MACD={latest['MACD']:.4f}")
print(f"  KDJ: K={latest['K']:.2f}, D={latest['D']:.2f}, J={latest['J']:.2f}")
print(f"  RSI: {latest['RSI']:.2f}")
print(f"  布林带: 上轨={latest['BOLL_UPPER']:.2f}, 中轨={latest['BOLL_MID']:.2f}, 下轨={latest['BOLL_LOWER']:.2f}")
print(f"  ATR: {latest['ATR']:.4f}")

# 3. K线形态识别
print("\n" + "=" * 80)
print("三、K线形态识别 (PatternRecognizer)")
print("=" * 80)

from src.analysis.patterns import PatternRecognizer

patterns = PatternRecognizer.recognize_all(df_with_indicators, lookback=10)
summary = PatternRecognizer.get_pattern_summary(patterns)

print(f"\n识别结果: {len(patterns)}个形态")
print(f"看涨: {summary['bullish_count']}个, 看跌: {summary['bearish_count']}个")
print(f"趋势偏向: {summary.get('trend_bias', '中性')}")
print(f"总结: {summary['summary']}")

if patterns:
    print(f"\n形态详情:")
    for p in patterns:
        print(f"  - {p['name']}: {p['signal']} ({p['strength']})")

# 单独形态测试
print(f"\n最近10日单独形态识别:")
recent_10 = df_with_indicators.tail(10)
print(f"  锤子线: {PatternRecognizer.hammer(recent_10).sum()}个")
print(f"  看涨吞没: {PatternRecognizer.bullish_engulfing(recent_10).sum()}个")
print(f"  十字星: {PatternRecognizer.doji(recent_10).sum()}个")
print(f"  红三兵: {PatternRecognizer.three_white_soldiers(recent_10).sum()}个")

# 4. 量价分析
print("\n" + "=" * 80)
print("四、量价分析 (VolumePriceAnalyzer)")
print("=" * 80)

from src.analysis.volume_price import VolumePriceAnalyzer

vp_analysis = VolumePriceAnalyzer.analyze(df_with_indicators, lookback=20)

print(f"\n【成交量状态】")
print(f"  趋势: {vp_analysis['volume_trend']}, 量比: {vp_analysis['volume_ma_ratio']}")

print(f"\n【OBV指标】")
print(f"  OBV趋势: {vp_analysis['obv_trend']}")

print(f"\n【VWAP指标】")
print(f"  VWAP值: {vp_analysis['vwap']:.2f}, 价格位置: {vp_analysis['vwap_position']}")

print(f"\n【量价关系】")
vp_relation = vp_analysis['volume_price_relation']
print(f"  当前关系: {vp_relation['relation']}")
print(f"  描述: {vp_relation['description']}")

print(f"\n【资金流向】")
money_flow = vp_analysis['money_flow']
print(f"  状态: {money_flow['status']}")
print(f"  描述: {money_flow['description']}")
print(f"  资金比率: {money_flow['money_ratio']:.3f}, MFI: {money_flow['mfi']:.2f}")

print(f"\n【换手率】")
turnover = vp_analysis['turnover_analysis']
if turnover['current_turnover']:
    print(f"  当前: {turnover['current_turnover']*100:.2f}%, 状态: {turnover['turnover_status']}")

print(f"\n【量价信号】")
vp_signals = VolumePriceAnalyzer.get_volume_signals(df_with_indicators)
if vp_signals:
    for s in vp_signals:
        print(f"  - {s['type']} ({s['direction']}): {s['description']}")
else:
    print("  暂无量价信号")

print(f"\n【综合总结】{vp_analysis['summary']}")

# 5. 个股综合分析
print("\n" + "=" * 80)
print("五、个股综合分析 (StockAnalyzer)")
print("=" * 80)

from src.analysis.stock import StockAnalyzer

analyzer = StockAnalyzer()
result = analyzer.analyze(
    code='000001',
    daily_data=daily_data,
    stock_info=stock_info,
    financial_data={'PE': stock_info.get('pe'), 'PB': stock_info.get('pb')}
)

print(f"\n【基本信息】代码: {result['code']}, 名称: {result['name']}")

print(f"\n【技术面】")
tech = result['technical']
print(f"  价格: {tech['price']}, 涨跌幅: {tech['change_pct']*100:.2f}%" if tech.get('change_pct') else f"  价格: {tech['price']}")
print(f"  趋势: 短期{tech['trend']['short']}, 中期{tech['trend']['medium']}, 长期{tech['trend']['long']}")
print(f"  支撑: {tech['support']:.2f}, 压力: {tech['resistance']:.2f}" if tech.get('support') else "  支撑/压力: N/A")

print(f"\n【增强趋势】")
et = result['enhanced_trend']
print(f"  方向: {et['direction']}, 强度: {et['strength']}分")
print(f"  描述: {et['description']}")
print(f"  均线: {et['ma_alignment']['description']}")
print(f"  MACD: {et['macd_status']['description']}")
print(f"  布林带: {et['boll_status']['description']}")

print(f"\n【K线形态】")
patterns_result = result['patterns']
print(f"  识别: {len(patterns_result['patterns'])}个, 看涨{patterns_result['bullish_count']}, 看跌{patterns_result['bearish_count']}")
print(f"  {patterns_result['summary']}")

print(f"\n【量价分析】")
vp_result = result['volume_price']
print(f"  成交量趋势: {vp_result['volume_trend']}, OBV: {vp_result['obv_trend']}")
print(f"  量价关系: {vp_result['volume_price_relation']}")
print(f"  资金: {vp_result['money_flow'].get('status', 'N/A')}")

print(f"\n【综合评分】")
score = result['score']
print(f"  技术面: {score['technical_score']:.0f}分")
print(f"  基本面: {score['fundamental_score']:.0f}分")
print(f"  K线形态: {score['pattern_score']:.0f}分")
print(f"  量价关系: {score['volume_price_score']:.0f}分")
print(f"  ─────────────────")
print(f"  综合: {score['overall_score']:.0f}分, 评级: {analyzer._rating_to_chinese(score['rating'])}")

# 6. 选股策略演示
print("\n" + "=" * 80)
print("六、选股策略演示 (StockScreener)")
print("=" * 80)

from src.analysis.strategies import StockScreener, ValueStrategy, TrendStrategy

screener = StockScreener(adapter)

# 获取市场数据并计算指标
print("\n正在获取市场数据并计算技术指标...")
market_data = adapter.get_market_daily(date=end_date)
print(f"获取 {len(market_data)} 只股票数据")

# 计算技术指标（取前200只演示）
market_with_indicators = []
symbols = market_data['symbol'].unique()[:200]

for symbol in symbols:
    try:
        hist = adapter.get_stock_daily(symbol)
        if len(hist) >= 60:
            hist_with_ind = TechnicalIndicators.add_all_indicators(hist)
            latest_row = hist_with_ind.iloc[-1].to_dict()
            latest_row['symbol'] = symbol
            # 获取名称
            name_row = market_data[market_data['symbol'] == symbol].iloc[0]
            latest_row['name'] = name_row.get('name', '')
            market_with_indicators.append(latest_row)
    except Exception as e:
        pass

market_df = pd.DataFrame(market_with_indicators)
print(f"成功计算 {len(market_df)} 只股票的技术指标\n")

if len(market_df) > 0:
    # 价值策略
    print("【价值策略筛选】PE<20, PB<2.0")
    value_strategy = ValueStrategy(pe_max=20, pb_max=2.0)
    value_result = screener.screen(value_strategy, data=market_df)
    print(f"  筛选结果: {len(value_result)} 只股票")
    if len(value_result) > 0:
        print(f"  前5只:")
        for _, row in value_result.head(5).iterrows():
            print(f"    {row['symbol']} {row.get('name', '')}: PE={row.get('pe', 0):.1f}, PB={row.get('pb', 0):.2f}, 评分={row.get('strategy_score', 0):.1f}")

    # 趋势策略
    print("\n【趋势策略筛选】均线多头排列 + MACD为正")
    trend_strategy = TrendStrategy(require_ma_alignment=True, require_macd_positive=True)
    trend_result = screener.screen(trend_strategy, data=market_df)
    print(f"  筛选结果: {len(trend_result)} 只股票")
    if len(trend_result) > 0:
        print(f"  前5只:")
        for _, row in trend_result.head(5).iterrows():
            print(f"    {row['symbol']} {row.get('name', '')}: MA5={row.get('MA5', 0):.2f}, MA20={row.get('MA20', 0):.2f}, 评分={row.get('strategy_score', 0):.1f}")

    # 自定义筛选
    print("\n【自定义条件筛选】PE 5-25, PB 0.5-3.0, 价格 5-50")
    custom_result = screener.custom_screen({
        'pe_range': (5, 25),
        'pb_range': (0.5, 3.0),
        'price_range': (5, 50),
    }, data=market_df)
    print(f"  筛选结果: {len(custom_result)} 只股票")

    # 组合策略
    print("\n【组合策略】价值(40%) + 趋势(60%)")
    combined_result = screener.screen_multi(
        strategies=[ValueStrategy(pe_max=25), TrendStrategy(require_ma_alignment=True)],
        weights=[0.4, 0.6],
        data=market_df,
        mode="weighted"
    )
    print(f"  筛选结果: {len(combined_result)} 只股票")
    if len(combined_result) > 0:
        print(f"  前10只推荐:")
        for _, row in combined_result.head(10).iterrows():
            print(f"    {row['symbol']} {row.get('name', '')}: 综合评分={row.get('combined_score', 0):.1f}")

    # 快捷方法
    print("\n【低估股票】PE<15, PB<1.5")
    undervalued = screener.get_undervalued(data=market_df, pe_max=15, pb_max=1.5)
    print(f"  筛选结果: {len(undervalued)} 只股票")

    print("\n【趋势强势股票】")
    strong = screener.get_strong_trend(data=market_df)
    print(f"  筛选结果: {len(strong)} 只股票")

print("\n" + "=" * 80)
print("测试演示完成!")
print("=" * 80)
