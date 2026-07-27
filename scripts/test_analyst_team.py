# scripts/test_analyst_team.py
"""
分析师团队模块测试脚本

测试各分析师和团队协调器是否正常工作
"""

import sys
import os
from pathlib import Path

# 设置控制台编码
if sys.platform == 'win32':
    os.system('chcp 65001 > nul')

sys.path.insert(0, str(Path(__file__).parent.parent))

from datetime import datetime
from src.data.collectors.akshare import AkShareCollector
from src.data.adapter.enhanced_adapter import EnhancedDataAdapter
from src.agents.analysts import (
    TechnicalAnalyst,
    FundamentalAnalyst,
    NewsAnalyst,
    SentimentAnalyst,
    AnalystTeam,
)
from src.agents.base import AgentResult
from src.utils.logger import get_logger

logger = get_logger(__name__)


def create_mock_llm():
    """创建模拟LLM客户端"""
    class MockLLMClient:
        def chat_with_system(self, system_prompt, user_message):
            # 模拟LLM响应
            return self._generate_mock_response(user_message)

        def _generate_mock_response(self, prompt):
            # 根据prompt内容生成简单响应
            if "技术" in prompt or "趋势" in prompt:
                return """## 技术分析报告

### 趋势判断
当前股票呈现震荡整理态势，短期趋势偏弱，中期趋势中性，长期趋势有待观察。

### 关键指标
- MACD处于零轴附近，短期方向不明确
- KDJ指标在中位运行，无明显的超买超卖信号
- RSI在50附近，多空力量相对均衡

### 支撑压力位
- 支撑位：近期低点附近
- 压力位：前期高点附近

### 技术评分：52分

### 操作建议
建议观望为主，等待方向明确后再做决策。"""

            elif "基本面" in prompt or "估值" in prompt:
                return """## 基本面分析报告

### 估值分析
当前PE、PB处于合理区间，估值水平适中。

### 投资价值
从基本面角度看，该股票具有一定的投资价值，但需关注业绩增长的可持续性。

### 风险因素
1. 宏观经济波动风险
2. 行业竞争加剧
3. 政策变化风险

### 基本面评分：55分

### 投资建议
建议持有观察，关注业绩变化。"""

            elif "新闻" in prompt:
                return """## 新闻分析报告

### 新闻概述
近期暂无重大新闻事件影响股价。

### 影响分析
市场情绪相对平稳，无明显利好或利空因素。

### 风险评估
需持续关注公司公告和行业动态。

### 新闻面评分：50分

### 投资建议
建议维持现有策略，等待更多信息。"""

            elif "资金" in prompt or "情绪" in prompt:
                return """## 资金面分析报告

### 资金流向分析
主力资金近期表现平稳，无大幅流入流出迹象。

### 量价关系
量价配合一般，成交活跃度中等。

### 市场情绪
当前市场情绪中性，投资者观望情绪较浓。

### 情绪评分：50分

### 操作建议
建议谨慎操作，关注资金流向变化。"""

            else:
                return "分析完成，建议综合多方面因素做出投资决策。"

    return MockLLMClient()


def test_technical_analyst(adapter: EnhancedDataAdapter, llm):
    """测试技术分析师"""
    print("\n" + "="*60)
    print("测试1: 技术分析师")
    print("="*60)

    try:
        analyst = TechnicalAnalyst(
            "TechnicalAnalyst",
            llm,
            adapter
        )

        state = {"stock_code": "000001"}

        result = analyst.execute(state)

        print(f"[OK] 技术分析师执行成功")
        print(f"   智能体名称: {result.agent_name}")
        print(f"   置信度: {result.confidence:.2f}")
        print(f"   评分: {result.metadata.get('score', 0):.0f}")
        print(f"   信号数量: {len(result.metadata.get('signals', []))}")
        print(f"   分析内容预览:")
        print(f"   {result.content[:200]}...")

        return True

    except Exception as e:
        print(f"[FAIL] 技术分析师测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_fundamental_analyst(adapter: EnhancedDataAdapter, llm):
    """测试基本面分析师"""
    print("\n" + "="*60)
    print("测试2: 基本面分析师")
    print("="*60)

    try:
        analyst = FundamentalAnalyst(
            "FundamentalAnalyst",
            llm,
            adapter
        )

        state = {"stock_code": "000001"}

        result = analyst.execute(state)

        print(f"[OK] 基本面分析师执行成功")
        print(f"   智能体名称: {result.agent_name}")
        print(f"   置信度: {result.confidence:.2f}")
        print(f"   评分: {result.metadata.get('score', 0):.0f}")
        print(f"   PE: {result.metadata.get('pe')}")
        print(f"   PB: {result.metadata.get('pb')}")
        print(f"   分析内容预览:")
        print(f"   {result.content[:200]}...")

        return True

    except Exception as e:
        print(f"[FAIL] 基本面分析师测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_news_analyst(adapter: EnhancedDataAdapter, llm):
    """测试新闻分析师"""
    print("\n" + "="*60)
    print("测试3: 新闻分析师")
    print("="*60)

    try:
        analyst = NewsAnalyst(
            "NewsAnalyst",
            llm,
            adapter,
            search_tool=None  # 暂不使用搜索工具
        )

        state = {"stock_code": "000001", "stock_name": "平安银行"}

        result = analyst.execute(state)

        print(f"[OK] 新闻分析师执行成功")
        print(f"   智能体名称: {result.agent_name}")
        print(f"   置信度: {result.confidence:.2f}")
        print(f"   评分: {result.metadata.get('score', 0):.0f}")
        print(f"   分析内容预览:")
        print(f"   {result.content[:200]}...")

        return True

    except Exception as e:
        print(f"[FAIL] 新闻分析师测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_sentiment_analyst(adapter: EnhancedDataAdapter, llm):
    """测试情绪分析师"""
    print("\n" + "="*60)
    print("测试4: 情绪分析师")
    print("="*60)

    try:
        analyst = SentimentAnalyst(
            "SentimentAnalyst",
            llm,
            adapter
        )

        state = {"stock_code": "000001"}

        result = analyst.execute(state)

        print(f"[OK] 情绪分析师执行成功")
        print(f"   智能体名称: {result.agent_name}")
        print(f"   置信度: {result.confidence:.2f}")
        print(f"   评分: {result.metadata.get('score', 0):.0f}")
        print(f"   量价关系: {result.metadata.get('volume_price_relation')}")
        print(f"   分析内容预览:")
        print(f"   {result.content[:200]}...")

        return True

    except Exception as e:
        print(f"[FAIL] 情绪分析师测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_analyst_team(adapter: EnhancedDataAdapter, llm):
    """测试分析师团队"""
    print("\n" + "="*60)
    print("测试5: 分析师团队协调器")
    print("="*60)

    try:
        team = AnalystTeam(llm, adapter)

        # 执行分析
        print("  执行分析师团队分析...")
        results = team.analyze("000001")

        print(f"\n[OK] 分析师团队执行成功")
        print(f"   参与分析师: {list(results.keys())}")

        # 各分析师结果
        for name, result in results.items():
            print(f"\n   [{name}]")
            print(f"     置信度: {result.confidence:.2f}")
            print(f"     内容长度: {len(result.content)} 字符")

        # 计算共识评分
        consensus = team.get_consensus_score(results)
        print(f"\n   共识评分: {consensus.get('consensus_score', 0):.0f}")
        print(f"   投资评级: {consensus.get('rating', 'N/A')}")

        # 生成报告
        print("\n   生成综合报告...")
        report = team.generate_summary_report(results, "000001", "平安银行")
        print(f"   报告长度: {len(report)} 字符")

        # 打印报告摘要
        print("\n   报告摘要:")
        lines = report.split("\n")[:15]
        for line in lines:
            print(f"   {line}")
        print("   ...")

        return True

    except Exception as e:
        import traceback
        print(f"[FAIL] 分析师团队测试失败: {e}")
        traceback.print_exc()
        return False


def test_enhanced_adapter():
    """测试增强版适配器"""
    print("\n" + "="*60)
    print("测试6: 增强版数据适配器")
    print("="*60)

    try:
        from src.data.adapter.enhanced_adapter import EnhancedDataAdapter
        from src.data.collectors.akshare import AkShareCollector

        collector = AkShareCollector()
        adapter = EnhancedDataAdapter(collector)

        print("  测试增强版数据接口...")

        # 测试资金流向
        print("\n  6.1 资金流向数据")
        money_flow = adapter.get_money_flow("000001", days=5)
        if money_flow.get("success"):
            print(f"    [OK] 主力净流入: {money_flow.get('main_net_inflow')}")
            print(f"    趋势状态: {money_flow.get('trend', {}).get('status')}")
        else:
            print(f"    [WARN] {money_flow.get('message', '获取失败')}")

        # 测试北向持股
        print("\n  6.2 北向持股数据")
        north = adapter.get_north_holding("600519")
        if north.get("success"):
            print(f"    [OK] 持股数据已获取")
        else:
            print(f"    [WARN] {north.get('message', '获取失败')}")

        # 测试龙虎榜
        print("\n  6.3 龙虎榜数据")
        lhb = adapter.get_lhb_data("000001")
        if lhb.get("success"):
            print(f"    [OK] 上榜次数: {lhb.get('lhb_count')}")
        else:
            print(f"    [WARN] {lhb.get('message', '近期未上榜')}")

        # 测试增强版股票信息
        print("\n  6.4 增强版股票信息")
        enhanced = adapter.get_enhanced_stock_info("000001")
        print(f"    基本信息: {'[OK]' if enhanced.get('basic') else '[FAIL]'}")
        print(f"    资金流向: {'[OK]' if enhanced.get('money_flow', {}).get('success') else '[WARN]'}")
        print(f"    北向持股: {'[OK]' if enhanced.get('north_holding', {}).get('success') else '[WARN]'}")
        print(f"    龙虎榜: {'[OK]' if enhanced.get('lhb', {}).get('success') else '[WARN]'}")

        return True

    except Exception as e:
        print(f"[FAIL] 增强版适配器测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def run_all_tests():
    """运行所有测试"""
    print("\n" + "#"*60)
    print("# 分析师团队模块测试")
    print("#"*60)
    print(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # 初始化组件
    print("\n初始化组件...")

    try:
        collector = AkShareCollector()
        adapter = EnhancedDataAdapter(collector)
        llm = create_mock_llm()
        print("[OK] 组件初始化成功")
    except Exception as e:
        print(f"[FAIL] 组件初始化失败: {e}")
        return False

    # 测试结果
    results = {}

    # 运行测试
    tests = [
        ("技术分析师", lambda: test_technical_analyst(adapter, llm)),
        ("基本面分析师", lambda: test_fundamental_analyst(adapter, llm)),
        ("新闻分析师", lambda: test_news_analyst(adapter, llm)),
        ("情绪分析师", lambda: test_sentiment_analyst(adapter, llm)),
        ("分析师团队", lambda: test_analyst_team(adapter, llm)),
        ("增强版适配器", test_enhanced_adapter),
    ]

    for name, test_func in tests:
        try:
            results[name] = test_func()
        except Exception as e:
            print(f"\n[FAIL] 测试 [{name}] 发生异常: {e}")
            results[name] = False

    # 汇总结果
    print("\n" + "#"*60)
    print("# 测试结果汇总")
    print("#"*60)

    passed = sum(1 for v in results.values() if v)
    total = len(results)

    for name, result in results.items():
        status = "[OK] 通过" if result else "[FAIL] 失败"
        print(f"  {name}: {status}")

    print(f"\n总计: {passed}/{total} 通过")

    return passed == total


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)