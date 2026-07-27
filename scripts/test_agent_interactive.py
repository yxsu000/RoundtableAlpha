"""
Agent 模块简单交互测试

运行后输入自然语言对话，测试 Agent 的意图识别功能
按 q 退出
"""

import sys
sys.path.insert(0, '.')

from src.agent import StockAnalysisAgent, AgentContext
from src.data import get_data_source
from src.llm.base import BaseLLMClient

# 创建 Mock LLM（仅用于测试意图识别，不实际调用 LLM）
class MockLLM(BaseLLMClient):
    def __init__(self):
        pass
    def chat(self, messages, **kwargs):
        return {"intent": "llm", "source": "llm", "reply": "LLM 备用路径"}
    def chat_with_system(self, system_prompt, user_message, **kwargs):
        return {"intent": "llm", "source": "llm", "reply": "LLM 备用路径"}

print("=" * 60)
print("Agent 意图识别测试")
print("=" * 60)
print("输入自然语言对话，测试意图识别功能")
print("输入 'q' 退出")
print("=" * 60)

# 初始化
adapter = get_data_source()
llm = MockLLM()
agent = StockAnalysisAgent(llm, adapter)

print(f"\n数据已加载：{adapter.get_latest_trading_date()}")
print("开始对话测试...\n")

while True:
    try:
        user_input = input("你：").strip()

        if user_input.lower() == 'q':
            print("\n退出测试")
            break

        if not user_input:
            continue

        # 意图识别
        result = agent._rule_based_intent(user_input)
        intent = result.get('intent', 'unknown')
        source = result.get('source', 'rule')
        tool = result.get('tool', '')
        args = result.get('arguments', {})

        print(f"意图：{intent}")
        print(f"来源：{source}")
        if tool:
            print(f"工具：{tool}")
        if args:
            print(f"参数：{args}")
        print("-" * 40)

    except KeyboardInterrupt:
        print("\n\n退出测试")
        break
    except Exception as e:
        print(f"错误：{e}")
        print("-" * 40)

print("\n测试完成!")
