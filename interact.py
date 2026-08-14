#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
股票分析 Agent 交互式体验
"""

import sys
import os
from dotenv import load_dotenv

# 设置控制台编码为 UTF-8
if sys.platform == 'win32':
    os.system('chcp 65001 >nul')

# 减少日志输出
os.environ['LOGURU_LEVEL'] = 'WARNING'

load_dotenv()

print("=" * 80)
print("股票分析 Agent 交互式体验")
print("=" * 80)
print()
print("我可以帮你：")
print("  - 分析股票：说'分析平安银行'或'分析 000001'")
print("  - 追问：分析后直接问'适合长期持有吗？'")
print("  - 选股筛选：说'找几只低估值的股票'")
print("  - 股票对比：说'对比平安银行和招商银行'")
print("  - 市场概览：说'今天大盘怎么样'")
print()
print("输入 'quit' 或 'exit' 退出")
print("=" * 80)
print()

# 初始化
print("正在初始化...")
try:
    from src.data import get_data_source
    from src.llm import create_llm_pair
    from src.conversation import StockAnalysisAgent
    from src.analysis.stock import StockAnalyzer

    adapter = get_data_source()
    quick_llm, deep_llm = create_llm_pair()
    agent = StockAnalysisAgent(quick_llm, adapter, deep_llm=deep_llm)
    analyzer = StockAnalyzer()
    print("初始化完成！")
    print()
except Exception as e:
    print(f"初始化失败：{e}")
    print("请检查 .env 配置以及依赖安装情况；如需初始化本地数据仓可先运行 scripts/init_warehouse.py")
    sys.exit(1)


def print_help():
    """打印帮助信息"""
    print("\n" + "=" * 60)
    print("命令帮助")
    print("=" * 60)
    print("  分析个股    - '分析 000001', '看看平安银行怎么样'")
    print("  对比股票    - '对比 000001 和 600000'")
    print("  选股筛选    - '帮我选股', '筛选 PE 小于 20 的股票'")
    print("  市场概况    - '今天市场怎么样', '大盘如何'")
    print("  查询信息    - '000001 股价多少', '万科的 PE 是多少'")
    print()
    print("命令:")
    print("  help     - 显示帮助")
    print("  stats    - 显示数据统计")
    print("  q/quit   - 退出系统")
    print("=" * 60 + "\n")


def print_stats(adapter):
    """显示数据统计"""
    print("\n" + "=" * 40)
    print("数据统计")
    print("=" * 40)
    date_range = adapter.get_date_range()
    print(f"日期范围：{date_range[0]} 至 {date_range[1]}")
    latest = adapter.get_latest_trading_date()
    print(f"最新交易日：{latest}")
    stats = adapter.get_market_statistics()
    print(f"股票数量：{stats.get('total_count', 'N/A')}")
    print(f"上涨家数：{stats.get('up_count', 'N/A')}")
    print(f"下跌家数：{stats.get('down_count', 'N/A')}")
    print("=" * 40 + "\n")

# 交互式对话
print("-" * 80)
while True:
    try:
        user_input = input("你：").strip()

        if not user_input:
            continue

        if user_input.lower() in ["quit", "exit", "退出"]:
            print("再见！")
            break

        # 处理命令
        if user_input.lower() == 'help':
            print_help()
            continue

        if user_input.lower() == 'stats':
            print_stats(adapter)
            continue

        # 处理对话
        response = agent.chat(user_input)

        # 清理输出（移除 emoji 避免编码问题）
        response_clean = response.encode(sys.stdout.encoding, 'ignore').decode(sys.stdout.encoding)
        print(f"\nAI: {response_clean}\n")
        print("-" * 80)

    except KeyboardInterrupt:
        print("\n\n再见！")
        break
    except Exception as e:
        print(f"出错：{e}")
        print("-" * 80)
