# -*- coding: utf-8 -*-
"""
深度分析模式演示

对比展示三种分析深度的输出差异
"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import os
from datetime import date
from dotenv import load_dotenv

load_dotenv()

print("=" * 80)
print("LLM股票分析 - 三种深度对比演示")
print("=" * 80)

# 检查配置
llm_api_key = os.getenv("LLM_API_KEY")
llm_base_url = os.getenv("LLM_BASE_URL")
llm_model = os.getenv("LLM_MODEL")

if not llm_api_key or llm_api_key == "your-api-key-here":
    print("\n请先配置 .env 文件中的 API Key")
    sys.exit(0)

print(f"\n配置信息:")
print(f"  Base URL: {llm_base_url}")
print(f"  模型: {llm_model}")

# 初始化
from src.data import get_data_source
from src.llm import create_llm_client
from src.application import LLMStockAnalyzer

adapter = get_data_source()
llm = create_llm_client()
analyzer = LLMStockAnalyzer(llm, adapter)

code = "000001"
print(f"\n分析股票: {code}")
print("=" * 80)

# ============================================================================
# 1. 快速分析
# ============================================================================
print("\n【模式一】快速分析 (Quick)")
print("-" * 80)
print("特点: 简洁高效，3-5句话，适合快速筛选")
print("-" * 80)

result_quick = analyzer.analyze(code, analysis_depth="quick")
print(result_quick["interpretation"])

# ============================================================================
# 2. 标准分析
# ============================================================================
print("\n" + "=" * 80)
print("\n【模式二】标准分析 (Standard)")
print("-" * 80)
print("特点: 完整分析，5个维度，适合日常使用")
print("-" * 80)

result_standard = analyzer.analyze(code, analysis_depth="standard")
print(result_standard["interpretation"])

# ============================================================================
# 3. 深度分析
# ============================================================================
print("\n" + "=" * 80)
print("\n【模式三】深度分析 (Deep)")
print("-" * 80)
print("特点: 全面深入，情景推演，适合重要决策")
print("-" * 80)

result_deep = analyzer.analyze(code, analysis_depth="deep")
print(result_deep["interpretation"])

# ============================================================================
# 对比总结
# ============================================================================
print("\n" + "=" * 80)
print("【对比总结】")
print("=" * 80)

quick_len = len(result_quick["interpretation"])
standard_len = len(result_standard["interpretation"])
deep_len = len(result_deep["interpretation"])

print(f"""
| 模式 | 输出长度 | 分析维度 | 适用场景 |
|------|----------|----------|----------|
| Quick | {quick_len}字 | 3个 | 快速筛选、初判 |
| Standard | {standard_len}字 | 5个 | 日常分析 |
| Deep | {deep_len}字 | 8个+ | 重要决策、深度研究 |

深度分析额外提供:
[+] 量价关系深度解读
[+] 多空博弈量化分析
[+] 情景推演（乐观/基准/悲观）
[+] 风险评估矩阵
[+] 分批建仓策略
""")
