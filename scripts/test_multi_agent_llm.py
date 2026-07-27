# scripts/test_multi_agent_llm.py
"""
多智能体 LLM 调用测试

跳过数据获取，使用模拟数据，专注于测试多智能体工作流的 LLM 调用
支持 Mock LLM 模式（当真实 LLM 不可用时）
"""

import sys
import os
from pathlib import Path

# 设置控制台编码
if sys.platform == 'win32':
    os.system('chcp 65001 > nul')

sys.path.insert(0, str(Path(__file__).parent.parent))

from datetime import datetime
from src.utils.logger import get_logger

logger = get_logger(__name__)

# 是否使用 Mock LLM
USE_MOCK_LLM = False  # 设为 False 使用真实 LLM


def create_mock_llm():
    """创建模拟 LLM 客户端"""
    class MockLLMClient:
        def chat(self, message):
            return self._generate_response(message)

        def chat_with_system(self, system_prompt, user_message, **kwargs):
            return self._generate_response(user_message, system_prompt)

        def _generate_response(self, prompt, system_prompt=""):
            # 根据关键词生成模拟响应
            prompt_lower = (prompt + system_prompt).lower()

            if "看涨" in prompt or "bull" in prompt_lower:
                return """基于当前分析，我认为该股票具有买入价值：

1. 技术面支撑：股价在关键支撑位附近获得支撑，MACD指标显示动能转强
2. 基本面改善：业绩稳定增长，估值处于合理区间
3. 资金面积极：主力资金近期持续流入

**结论**：建议买入，目标价有10-15%上涨空间。"""

            elif "看跌" in prompt or "bear" in prompt_lower:
                return """基于当前分析，我认为该股票存在风险：

1. 技术面压力：股价面临重要阻力位，短期上涨动能不足
2. 估值偏高：当前PE高于行业平均，存在回调风险
3. 资金面谨慎：主力资金流出迹象明显

**结论**：建议观望，等待更好时机。"""

            elif "评判" in prompt or "manager" in prompt_lower or "研究主管" in prompt:
                return """## 投资建议：持有

## 决策理由：
看涨方在技术面支撑方面提出了有力论据。但看跌方指出的估值风险需关注。
综合来看，当前市场环境不确定性较高，建议持有观望。

## 执行策略：
1. 已持有者继续持有，设置止损位
2. 空仓者等待回调后再入场
3. 建议仓位不超过总资金的15%"""

            elif "风险" in prompt or "risk" in prompt_lower:
                return """**评级**：持有
**仓位建议**：30-50%
**风险提示**：关注市场波动和行业政策变化"""

            elif "技术" in prompt or "trend" in prompt_lower:
                return """## 技术分析报告

### 趋势判断
当前股票呈现震荡整理态势，短期趋势中性偏弱。

### 关键指标
- MACD：零轴附近，方向不明确
- RSI：50附近，多空均衡
- 均线：股价在MA20附近震荡

### 技术评分：52分
### 操作建议：观望为主，等待方向明确"""

            elif "基本面" in prompt or "fundamental" in prompt_lower:
                return """## 基本面分析报告

### 估值分析
当前PE、PB处于合理区间，估值水平适中。

### 财务状况
公司财务稳健，现金流良好。

### 基本面评分：55分
### 投资建议：持有观察"""

            elif "新闻" in prompt or "news" in prompt_lower:
                return """## 新闻分析报告

### 新闻概述
近期暂无重大新闻事件影响股价。

### 市场情绪
市场情绪相对平稳。

### 新闻面评分：50分"""

            elif "资金" in prompt or "flow" in prompt_lower or "情绪" in prompt:
                return """## 资金面分析报告

### 资金流向
主力资金近期有流出迹象。

### 市场情绪
当前市场情绪中性。

### 情绪评分：48分"""

            elif "交易" in prompt or "trader" in prompt_lower:
                return """FINAL TRANSACTION PROPOSAL: **HOLD**

操作建议：观望为主
仓位建议：轻仓
止损位：-5%
止盈位：+10%"""

            else:
                return "综合分析完成，建议根据市场情况谨慎决策。"

    return MockLLMClient()


def create_real_llm():
    """创建真实 LLM 客户端"""
    from dotenv import load_dotenv
    load_dotenv()

    from src.llm import create_llm_client
    return create_llm_client()


def create_mock_adapter():
    """创建模拟数据适配器"""
    class MockAdapter:
        def get_stock_info(self, code):
            stock_names = {
                "000001": "平安银行",
                "600519": "贵州茅台",
                "000002": "万科A",
            }
            return {
                "code": code,
                "name": stock_names.get(code, f"股票{code}"),
                "industry": "银行",
                "market": "SZ" if code.startswith("0") else "SH"
            }

        def get_daily_data(self, code, days=60):
            import pandas as pd
            import numpy as np
            from datetime import timedelta

            dates = pd.date_range(end=datetime.now(), periods=days, freq='D')
            np.random.seed(int(code) % 100)

            base_price = 10.0 if code == "000001" else 100.0
            returns = np.random.randn(days) * 0.02
            prices = base_price * np.exp(np.cumsum(returns))

            return pd.DataFrame({
                "date": dates,
                "open": prices * (1 + np.random.randn(days) * 0.01),
                "high": prices * (1 + np.abs(np.random.randn(days) * 0.02)),
                "low": prices * (1 - np.abs(np.random.randn(days) * 0.02)),
                "close": prices,
                "volume": np.random.randint(1000000, 10000000, days),
            })

        def get_money_flow(self, code, days=10):
            import pandas as pd
            return pd.DataFrame()

        def get_north_holding(self, code):
            return {}

    return MockAdapter()


def test_llm_connection():
    """测试 LLM 连接"""
    print("\n" + "="*60)
    print("测试 1: LLM 连接")
    print("="*60)

    try:
        if USE_MOCK_LLM:
            print("[INFO] 使用 Mock LLM 模式")
            llm = create_mock_llm()
            print(f"[OK] Mock LLM 客户端创建成功")

            # 测试 Mock LLM
            response = llm.chat_with_system("你是一个助手", "测试")
            print(f"[OK] Mock LLM 响应正常")
            return llm
        else:
            llm = create_real_llm()
            print(f"[OK] LLM 客户端创建成功: {type(llm).__name__}")

            print("\n测试简单调用...")
            response = llm.chat_with_system(
                "你是一个助手",
                "你好，请用一句话回复：测试成功"
            )
            print(f"[OK] LLM 响应: {response[:100]}..." if len(response) > 100 else f"[OK] LLM 响应: {response}")
            return llm

    except Exception as e:
        print(f"[FAIL] LLM 连接失败: {e}")
        if not USE_MOCK_LLM:
            print("[INFO] 提示: 可以设置 USE_MOCK_LLM = True 使用 Mock 模式测试")
        return None


def test_analyst_team(llm):
    """测试分析师团队"""
    print("\n" + "="*60)
    print("测试 2: 分析师团队")
    print("="*60)

    from src.agents.analysts.team import AnalystTeam
    from src.orchestrator.states import create_initial_state

    try:
        # 创建模拟适配器
        adapter = create_mock_adapter()

        # 创建分析师团队
        team = AnalystTeam(llm, adapter)
        print("[OK] 分析师团队创建成功")

        # 创建模拟状态
        state = create_initial_state("000001", "平安银行")

        # 添加模拟的分析数据
        state["technical_data"] = {
            "trend": "震荡整理",
            "ma5": 10.5,
            "ma20": 10.3,
            "macd": {"dif": 0.1, "dea": 0.05},
            "rsi": 52,
        }

        # 只测试技术分析师（快速）
        print("\n测试技术分析师...")
        result = team.analysts["technical"].execute(state)

        if result and result.content:
            print(f"[OK] 技术分析师响应成功")
            print(f"     置信度: {result.confidence}")
            print(f"     内容预览: {result.content[:200]}...")
        else:
            print("[WARN] 技术分析师返回空结果")

        return True

    except Exception as e:
        print(f"[FAIL] 分析师团队测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_debate(llm):
    """测试多空辩论"""
    print("\n" + "="*60)
    print("测试 3: 多空辩论")
    print("="*60)

    from src.agents.researchers import BullResearcher, BearResearcher, ResearchManager
    from src.memory import ExperienceMemory

    try:
        # 创建记忆系统（临时）
        memory = ExperienceMemory("test_bull")

        # 创建研究员
        bull = BullResearcher(llm, memory=memory)
        bear = BearResearcher(llm, memory=ExperienceMemory("test_bear"))
        manager = ResearchManager(llm)

        print("[OK] 研究员创建成功")

        # 创建模拟状态
        state = {
            "stock_code": "000001",
            "stock_name": "平安银行",
            "technical_report": "技术面呈现震荡整理态势，短期趋势偏弱",
            "fundamental_report": "基本面稳健，估值合理",
            "debate_state": {
                "bull_history": [],
                "bear_history": [],
                "history": "",
                "current_response": "",
                "round_count": 0
            }
        }

        # 测试看涨研究员
        print("\n测试看涨研究员...")
        bull_result = bull.execute(state)
        if bull_result and bull_result.content:
            print(f"[OK] 看涨研究员响应成功")
            print(f"     内容预览: {bull_result.content[:150]}...")
        else:
            print("[WARN] 看涨研究员返回空结果")

        # 更新状态
        state["debate_state"]["bull_history"].append(bull_result.content if bull_result else "")
        state["debate_state"]["current_response"] = bull_result.content if bull_result else ""

        # 测试看跌研究员
        print("\n测试看跌研究员...")
        bear_result = bear.execute(state)
        if bear_result and bear_result.content:
            print(f"[OK] 看跌研究员响应成功")
            print(f"     内容预览: {bear_result.content[:150]}...")
        else:
            print("[WARN] 看跌研究员返回空结果")

        return True

    except Exception as e:
        print(f"[FAIL] 多空辩论测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_full_workflow(llm, quick_mode=True):
    """测试完整工作流"""
    print("\n" + "="*60)
    print("测试 4: 完整工作流")
    print("="*60)

    from src.orchestrator.states import WorkflowConfig
    from src.orchestrator.workflow import AnalysisWorkflow

    try:
        # 创建配置
        config = WorkflowConfig(
            max_debate_rounds=1 if quick_mode else 2,  # 快速模式只辩论1轮
            max_risk_rounds=0 if quick_mode else 1,    # 快速模式跳过风险辩论
            selected_analysts=["technical"],            # 只用技术分析师
        )

        # 创建工作流
        workflow = AnalysisWorkflow(
            llm_client=llm,
            config=config,
            adapter=create_mock_adapter(),
        )

        print(f"[OK] 工作流创建成功")
        print(f"     配置: 辩论{config.max_debate_rounds}轮, 风险{config.max_risk_rounds}轮")

        # 执行分析
        print("\n开始执行分析...")
        start_time = datetime.now()

        result = workflow.run("000001")

        elapsed = (datetime.now() - start_time).total_seconds()
        print(f"\n[OK] 分析完成，耗时 {elapsed:.1f} 秒")

        # 检查结果
        if result.get("final_decision"):
            print(f"\n## 最终决策")
            print("-" * 40)
            decision = result["final_decision"]
            if len(decision) > 300:
                decision = decision[:300] + "..."
            print(decision)

        # 检查辩论状态
        debate = result.get("debate_state", {})
        if debate.get("judge_decision"):
            print(f"\n## 研究主管判断")
            print("-" * 40)
            judge = debate["judge_decision"]
            if len(judge) > 200:
                judge = judge[:200] + "..."
            print(judge)

        return True

    except Exception as e:
        print(f"[FAIL] 完整工作流测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def run_all_tests():
    """运行所有测试"""
    print("\n" + "#"*60)
    print("# 多智能体 LLM 调用测试")
    print("#"*60)
    print(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    results = {}

    # 测试 1: LLM 连接
    llm = test_llm_connection()
    results["LLM连接"] = llm is not None

    if llm is None:
        print("\n[ABORT] LLM 连接失败，跳过后续测试")
        return False

    # 测试 2: 分析师团队
    results["分析师团队"] = test_analyst_team(llm)

    # 测试 3: 多空辩论
    results["多空辩论"] = test_debate(llm)

    # 测试 4: 完整工作流
    results["完整工作流"] = test_full_workflow(llm, quick_mode=True)

    # 汇总
    print("\n" + "#"*60)
    print("# 测试结果汇总")
    print("#"*60)

    for name, passed in results.items():
        status = "[OK] 通过" if passed else "[FAIL] 失败"
        print(f"  {name}: {status}")

    total = len(results)
    passed = sum(1 for v in results.values() if v)
    print(f"\n总计: {passed}/{total} 通过")

    return all(results.values())


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)