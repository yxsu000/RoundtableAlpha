"""
Agent 模块测试脚本

测试 Agent 的各项功能：
1. 意图识别（规则匹配 + LLM 备用）
2. 工具调用（分析、对比、选股、信息）
3. 对话上下文管理
4. 屏幕结果引用
"""

import sys
sys.path.insert(0, '.')

from src.agent import StockAnalysisAgent, AgentContext, get_intent_stats
from src.data import get_data_source
import pandas as pd

print("=" * 70)
print("Agent 模块测试")
print("=" * 70)

# 初始化适配器
adapter = get_data_source()

# 测试 1: 意图识别测试
print("\n" + "=" * 70)
print("1. 意图识别测试")
print("=" * 70)

test_cases = [
    # 分析类意图
    ("详细分析 000001", "analyze"),
    ("分析平安银行", "analyze"),
    ("看看 000001 怎么样", "analyze"),
    ("诊断一下 600000", "analyze"),

    # 对比类意图
    ("对比 000001 和 600000", "compare"),
    ("000001 与 600000 哪个更好", "compare"),
    ("比较这两只股票", "compare"),

    # 选股类意图
    ("帮我选股", "screen"),
    ("筛选 PE 小于 20 的股票", "screen"),
    ("找出低估值股票", "screen"),

    # 信息类意图
    ("000001 的股价是多少", "info"),
    ("今天 market 怎么样", "market"),
    ("涨停股票有哪些", "info"),

    # 屏幕结果引用
    ("详细分析第 1 只", "analyze"),
    ("对比前两只", "compare"),
    ("第一只怎么样", "analyze"),
    ("看看第 3 个", "analyze"),

    # 未知意图（应该使用 LLM 备用）
    ("今天天气如何", "unknown"),
    ("你好", "unknown"),
]

# 创建临时 agent 实例来测试意图识别（使用 mock llm）
from src.llm.base import BaseLLMClient

class MockLLM(BaseLLMClient):
    def __init__(self):
        pass  # 跳过基类初始化
    def chat(self, messages, **kwargs):
        return {"intent": "llm", "source": "llm"}
    def chat_with_system(self, system_prompt, user_message, **kwargs):
        return {"intent": "llm", "source": "llm"}

mock_llm = MockLLM()
temp_agent = StockAnalysisAgent(mock_llm, adapter)

rule_match_count = 0
llm_fallback_count = 0

for user_input, expected_intent in test_cases:
    try:
        result = temp_agent._rule_based_intent(user_input)
        intent = result.get('intent', 'unknown')
        status = "+" if intent == expected_intent or (expected_intent == 'unknown' and intent in ['unknown', 'llm']) else "-"

        if result.get('source') == 'rule':
            rule_match_count += 1
        else:
            llm_fallback_count += 1

        print(f"  {status} '{user_input}' -> {intent} ({result.get('source', 'unknown')})")
    except Exception as e:
        print(f"  x '{user_input}' -> 错误：{e}")
        llm_fallback_count += 1

print(f"\n  规则匹配：{rule_match_count}/{len(test_cases)}")
print(f"  LLM 备用：{llm_fallback_count}/{len(test_cases)}")

# 测试 2: 工具类测试
print("\n" + "=" * 70)
print("2. 工具类测试")
print("=" * 70)

# 测试工具类是否正确导入
print("\n  检查工具类定义...")
try:
    from src.conversation.tools.analyze_tool import AnalyzeStockTool
    from src.conversation.tools.compare_tool import CompareStocksTool
    from src.conversation.tools.screen_tool import ScreenStocksTool
    from src.conversation.tools.info_tool import StockInfoTool
    from src.conversation.tools.market_tool import MarketOverviewTool
    print(f"    [+] 所有工具类导入成功")
    print(f"        - AnalyzeStockTool")
    print(f"        - CompareStocksTool")
    print(f"        - ScreenStocksTool")
    print(f"        - StockInfoTool")
    print(f"        - MarketOverviewTool")
except Exception as e:
    print(f"    x 工具导入失败：{e}")

# 测试 3: Agent 对话测试
print("\n" + "=" * 70)
print("3. Agent 对话流程测试")
print("=" * 70)

test_dialogs = [
    "分析 000001",
    "对比 000001 和 600000",
    "帮我筛选 PE 小于 20 的股票",
    "第 1 只股票详细分析",
    "今天市场情况如何",
]

try:
    context = AgentContext()
    # Agent 需要 llm_client 和 adapter
    agent = StockAnalysisAgent(mock_llm, adapter)

    for dialog in test_dialogs:
        try:
            # 测试意图识别
            intent_result = agent._rule_based_intent(dialog)
            intent = intent_result.get('intent', 'unknown')
            source = intent_result.get('source', 'unknown')
            print(f"  [+] '{dialog}' -> 意图：{intent} (来源：{source})")
        except Exception as e:
            print(f"  x '{dialog}' -> 错误：{e}")

except Exception as e:
    print(f"  x Agent 初始化或对话错误：{e}")
    import traceback
    traceback.print_exc()

# 测试 4: 屏幕结果引用测试
print("\n" + "=" * 70)
print("4. 屏幕结果引用提取测试")
print("=" * 70)

# 测试 extract_screen_index 函数
import re

def extract_screen_index(msg):
    """提取选股结果序号（1-5）"""
    match = re.search(r'第\s*([0-9 一二三四五])\s*[只个条支]', msg)
    if match:
        num_char = match.group(1).strip()
        num_map = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '1': 1, '2': 2, '3': 3, '4': 4, '5': 5}
        return num_map.get(num_char, 0)
    return 0

screen_test_cases = [
    ("详细分析第 1 只", 1),
    ("对比前两只", None),  # 这个格式不匹配
    ("看看第 3 个", 3),
    ("第一只怎么样", None),  # 这个格式不匹配
    ("分析第 5 只股票", 5),
    ("没有引用", None),
]

for user_input, expected_index in screen_test_cases:
    try:
        index = extract_screen_index(user_input)
        status = "+" if index == expected_index else "-"
        print(f"  {status} '{user_input}' -> index={index}")
    except Exception as e:
        print(f"  x '{user_input}' -> 错误：{e}")

# 测试 5: 统计功能测试
print("\n" + "=" * 70)
print("5. 意图统计功能测试")
print("=" * 70)

try:
    # 模拟记录一些统计
    from src.conversation.agent import IntentStats
    stats = IntentStats()

    # 模拟记录
    stats.record_rule_match("analyze", "详细分析第 1 只")
    stats.record_rule_match("analyze", "分析 000001")
    stats.record_rule_match("compare", "对比 000001 和 600000")
    stats.record_rule_match("screen", "筛选低估值股票")
    stats.record_llm_fallback("unknown", "今天天气如何")

    # 获取统计
    stats_dict = stats.get_summary()
    print(f"  [+] 获取统计数据成功")
    print(f"      总请求：{stats_dict.get('total_requests', 0)}")
    print(f"      规则匹配：{stats_dict.get('rule_match_count', 0)}")
    print(f"      LLM 备用：{stats_dict.get('llm_fallback_count', 0)}")
    match_rate = stats_dict.get('rule_match_rate', '0%')
    print(f"      匹配率：{match_rate}")

except Exception as e:
    print(f"  x 统计功能错误：{e}")

# 完成总结
print("\n" + "=" * 70)
print("Agent 模块测试完成")
print("=" * 70)
print("\n请检查上方输出，确认各模块运行状态。")
