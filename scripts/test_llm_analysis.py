# -*- coding: utf-8 -*-
"""
LLM增强分析测试脚本

配置文件: .env (项目根目录)
- LLM_API_KEY: API密钥
- LLM_BASE_URL: https://coding.dashscope.aliyuncs.com/v1
- LLM_MODEL: kimi-k2.5
"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import os
from datetime import date
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

print("=" * 80)
print("LLM增强股票分析测试")
print("=" * 80)

# ============================================================================
# 0. 检查配置
# ============================================================================
print("\n【步骤0】检查LLM配置...")

llm_api_key = os.getenv("LLM_API_KEY")
llm_base_url = os.getenv("LLM_BASE_URL")
llm_model = os.getenv("LLM_MODEL")

print(f"  Base URL: {llm_base_url}")
print(f"  模型: {llm_model}")
print(f"  API Key: {'已配置' if llm_api_key and llm_api_key != 'your-api-key-here' else '未配置'}")

if not llm_api_key or llm_api_key == "your-api-key-here":
    print("\n" + "!" * 80)
    print("请先在 .env 文件中配置您的 API Key")
    print("!" * 80)
    print("\n编辑文件: D:\\Cursorcode\\stock_analysis\\.env")
    print("将 LLM_API_KEY=your-api-key-here 改为您的实际密钥")
    sys.exit(0)

# ============================================================================
# 1. 初始化
# ============================================================================
print("\n【步骤1】初始化组件...")

from src.data import get_data_source
from src.llm import create_llm_client
from src.application import LLMStockAnalyzer, LLMReportGenerator, StockChatEngine

# 初始化数据适配器
print("  - 加载数据适配器...")
adapter = get_data_source()

# 初始化LLM客户端（自动读取环境变量）
print("  - 初始化LLM客户端...")
llm = create_llm_client()
print(f"  - 使用模型: {llm_model}")

# ============================================================================
# 2. 测试基础分析
# ============================================================================
print("\n【步骤2】获取基础分析数据...")

start_date = date(2025, 3, 19)
end_date = date(2026, 3, 19)

daily_data = adapter.get_stock_daily('000001', start_date, end_date)
stock_info = adapter.get_stock_info('000001')

print(f"  - 股票: {stock_info.get('name')}({stock_info.get('code')})")
print(f"  - 数据: {len(daily_data)}条")

# ============================================================================
# 3. 执行LLM增强分析
# ============================================================================
print("\n【步骤3】执行LLM增强分析...")
print("  (调用LLM中，请稍候...)")

analyzer = LLMStockAnalyzer(llm, adapter)

try:
    # 快速分析
    result = analyzer.analyze(
        code='000001',
        analysis_depth="quick",
        style="professional"
    )

    print("\n" + "=" * 80)
    print("【LLM解读结果】")
    print("=" * 80)
    print(result["interpretation"])

    print("\n" + "=" * 80)
    print("【投资建议】")
    print("=" * 80)
    print(result["advice"])

except Exception as e:
    print(f"LLM分析出错: {e}")
    import traceback
    traceback.print_exc()

# ============================================================================
# 4. 测试对话引擎（可选）
# ============================================================================
print("\n" + "=" * 80)
print("【步骤4】测试对话引擎（输入问题交互，输入q退出）")
print("=" * 80)

try:
    chat_engine = StockChatEngine(llm)

    if result.get("context"):
        chat_engine.set_context(result["context"])

        # 预设问题演示
        print("\n演示问答:")
        demo_questions = [
            "这只股票适合长期持有吗？",
            "MACD指标怎么看？"
        ]

        for q in demo_questions:
            print(f"\n用户: {q}")
            response = chat_engine.chat(q)
            print(f"AI: {response[:500]}..." if len(response) > 500 else f"AI: {response}")

        # 交互模式
        print("\n" + "-" * 40)
        print("进入交互模式（输入问题，输入q退出）")
        print("-" * 40)

        while True:
            try:
                user_input = input("\n您: ").strip()
                if user_input.lower() == 'q':
                    print("退出交互模式")
                    break
                if user_input:
                    response = chat_engine.chat(user_input)
                    print(f"AI: {response}")
            except KeyboardInterrupt:
                print("\n退出交互模式")
                break
            except Exception as e:
                print(f"错误: {e}")

except Exception as e:
    print(f"对话测试出错: {e}")

# ============================================================================
# 完成
# ============================================================================
print("\n" + "=" * 80)
print("测试完成!")
print("=" * 80)
