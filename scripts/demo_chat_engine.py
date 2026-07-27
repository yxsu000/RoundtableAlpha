# -*- coding: utf-8 -*-
"""
对话引擎演示

展示 StockChatEngine 的交互式问答能力
"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import os
from datetime import date
from dotenv import load_dotenv

load_dotenv()

print("=" * 80)
print("股票分析对话引擎演示")
print("=" * 80)

# 检查配置
if not os.getenv("LLM_API_KEY") or os.getenv("LLM_API_KEY") == "your-api-key-here":
    print("\n请先配置 .env 文件中的 API Key")
    sys.exit(0)

# 初始化
from src.data import get_data_source
from src.llm import create_llm_client
from src.application import LLMStockAnalyzer, StockChatEngine

print("\n初始化中...")
adapter = get_data_source()
llm = create_llm_client()
analyzer = LLMStockAnalyzer(llm, adapter)

# 先进行快速分析获取上下文
print("正在分析 000001 平安银行...")
result = analyzer.analyze("000001", analysis_depth="quick")

# 初始化对话引擎
chat_engine = StockChatEngine(llm)
chat_engine.set_context(result["context"])

print("\n" + "=" * 80)
print("对话引擎已就绪！以下是演示问答：")
print("=" * 80)

# ============================================================================
# 演示对话
# ============================================================================
questions = [
    # 1. 投资相关问题
    "这只股票适合长期持有吗？",

    # 2. 买卖时机问题
    "现在是不是买入的好时机？什么价位适合建仓？",

    # 3. 技术指标解释
    "帮我解释一下MACD指标怎么看？",

    # 4. 风险相关
    "这只股票主要有什么风险？",

    # 5. 止损止盈
    "我应该在什么位置止损？什么位置止盈？",

    # 6. 对比问题
    "平安银行和招商银行相比怎么样？",

    # 7. 深度追问
    "你刚才说的估值陷阱是什么意思？能详细解释一下吗？",
]

for i, question in enumerate(questions, 1):
    print(f"\n{'─' * 80}")
    print(f"【问题 {i}】用户: {question}")
    print(f"{'─' * 80}")

    response = chat_engine.chat(question)
    print(f"\nAI回复:\n{response}")

# ============================================================================
# 功能说明
# ============================================================================
print("\n" + "=" * 80)
print("对话引擎功能说明")
print("=" * 80)

print("""
StockChatEngine 支持以下能力：

┌─────────────────────────────────────────────────────────────────┐
│  功能类别          │  示例问题                                  │
├─────────────────────────────────────────────────────────────────┤
│  [INVEST] 投资决策       │  "这只股票适合长期持有吗？"                │
│                    │  "现在应该买入还是观望？"                  │
├─────────────────────────────────────────────────────────────────┤
│  [TIMING] 买卖时机       │  "什么价位适合建仓？"                      │
│                    │  "现在是不是买入的好时机？"                │
├─────────────────────────────────────────────────────────────────┤
│  [TECH] 技术指标解释   │  "MACD指标怎么看？"                        │
│                    │  "KDJ金叉是什么意思？"                     │
│                    │  "布林带收窄说明什么？"                    │
├─────────────────────────────────────────────────────────────────┤
│  [RISK] 风险评估       │  "这只股票有什么风险？"                    │
│                    │  "现在买入风险大吗？"                      │
├─────────────────────────────────────────────────────────────────┤
│  [STOP] 止损止盈       │  "止损位应该设在哪里？"                    │
│                    │  "什么位置应该止盈？"                      │
├─────────────────────────────────────────────────────────────────┤
│  [TIP] 概念解释       │  "什么是估值陷阱？"                        │
│                    │  "量价背离是什么意思？"                    │
├─────────────────────────────────────────────────────────────────┤
│  [ASK] 追问           │  "能详细解释一下吗？"                      │
│                    │  "你刚才说的XXX是什么意思？"               │
└─────────────────────────────────────────────────────────────────┘

使用方式:
---------
from src.application import StockChatEngine

# 初始化
chat_engine = StockChatEngine(llm)
chat_engine.set_context(analysis_context)

# 交互问答
response = chat_engine.chat("你的问题")
""")

print("\n" + "=" * 80)
print("演示完成！")
print("=" * 80)
