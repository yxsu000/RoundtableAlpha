# -*- coding: utf-8 -*-
"""
股票分析 Agent 演示

展示通过自然语言对话完成股票分析任务
"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import os
from dotenv import load_dotenv

load_dotenv()

print("=" * 80)
print("股票分析 Agent 演示")
print("=" * 80)

# 检查配置
if not os.getenv("LLM_API_KEY") or os.getenv("LLM_API_KEY") == "your-api-key-here":
    print("\n请先配置 .env 文件中的 API Key")
    sys.exit(0)

# 初始化
print("\n初始化中...")
from src.data import get_data_source
from src.llm import create_llm_client
from src.agent import StockAnalysisAgent

adapter = get_data_source()
llm = create_llm_client()
agent = StockAnalysisAgent(llm, adapter)

print("Agent 已就绪！\n")

# ============================================================================
# 演示对话
# ============================================================================
print("=" * 80)
print("【演示 1】分析单只股票")
print("=" * 80)

response = agent.chat("帮我分析平安银行")
print(f"\nAI回复:\n{response}\n")

print("-" * 80)
print("【演示 2】追问")
print("-" * 80)

response = agent.chat("适合长期持有吗？")
print(f"\nAI回复:\n{response}\n")

print("-" * 80)
print("【演示 3】选股筛选")
print("-" * 80)

response = agent.chat("帮我找几只低估值的股票")
print(f"\nAI回复:\n{response}\n")

print("-" * 80)
print("【演示 4】市场概览")
print("-" * 80)

response = agent.chat("今天大盘怎么样")
print(f"\nAI回复:\n{response}\n")

print("-" * 80)
print("【演示 5】股票对比")
print("-" * 80)

response = agent.chat("对比平安银行和招商银行")
print(f"\nAI回复:\n{response}\n")

# ============================================================================
# 功能说明
# ============================================================================
print("\n" + "=" * 80)
print("Agent 功能说明")
print("=" * 80)

print("""
StockAnalysisAgent 支持以下能力：

┌─────────────────────────────────────────────────────────────────┐
│  意图类型        │  示例问题                              │
├─────────────────────────────────────────────────────────────────┤
│  [ANALYSIS] 分析股票     │  "分析平安银行"                        │
│                  │  "帮我看看招商银行"                    │
├─────────────────────────────────────────────────────────────────┤
│  [SCREEN] 选股筛选     │  "找几只低估值的股票"                  │
│                  │  "推荐几只强势股"                      │
├─────────────────────────────────────────────────────────────────┤
│  [COMPARE] 股票对比     │  "对比平安银行和招商银行"              │
│                  │  "茅台和五粮液哪个好"                  │
├─────────────────────────────────────────────────────────────────┤
│  [INFO] 基本信息查询 │  "平安银行的基本信息"                  │
│                  │  "查一下宁德时代"                      │
├─────────────────────────────────────────────────────────────────┤
│  [MARKET] 市场概览     │  "今天大盘怎么样"                      │
│                  │  "市场整体情况"                        │
├─────────────────────────────────────────────────────────────────┤
│  [CHAT] 追问         │  "适合长期持有吗？"                    │
│                  │  "止损位设在哪里？"                    │
└─────────────────────────────────────────────────────────────────┘

使用方式:
---------
from src.agent import StockAnalysisAgent

# 初始化
agent = StockAnalysisAgent(llm, adapter)

# 对话
response = agent.chat("你的问题")
""")

print("\n" + "=" * 80)
print("演示完成！")
print("=" * 80)
