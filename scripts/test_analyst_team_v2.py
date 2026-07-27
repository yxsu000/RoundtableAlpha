# scripts/test_analyst_team_v2.py
"""
分析师团队模块测试脚本 v2

使用 AKShare 实时数据，不依赖整合数据文件
支持交易时段降级运行（使用模拟数据）
"""

import sys
import os
from pathlib import Path

# 设置控制台编码
if sys.platform == 'win32':
    os.system('chcp 65001 > nul')

sys.path.insert(0, str(Path(__file__).parent.parent))

from datetime import datetime
from src.data.collectors.akshare_enhanced import EnhancedAkShareCollector
from src.utils.logger import get_logger

logger = get_logger(__name__)


def create_mock_llm():
    """创建模拟LLM客户端"""
    class MockLLMClient:
        def chat_with_system(self, system_prompt, user_message):
            return self._generate_mock_response(user_message)

        def _generate_mock_response(self, prompt):
            if "技术" in prompt or "趋势" in prompt:
                return """## 技术分析报告

### 趋势判断
当前股票呈现震荡整理态势，短期趋势偏弱，中期趋势中性。

### 关键指标
- MACD处于零轴附近，短期方向不明确
- KDJ指标在中位运行，无明显的超买超卖信号
- RSI在50附近，多空力量相对均衡

### 技术评分：52分

### 操作建议
建议观望为主，等待方向明确后再做决策。"""

            elif "基本面" in prompt or "估值" in prompt:
                return """## 基本面分析报告

### 估值分析
当前PE、PB处于合理区间，估值水平适中。

### 投资价值
该股票具有一定的投资价值，需关注业绩增长的可持续性。

### 基本面评分：55分

### 投资建议
建议持有观察，关注业绩变化。"""

            elif "新闻" in prompt:
                return """## 新闻分析报告

### 新闻概述
近期暂无重大新闻事件影响股价。

### 影响分析
市场情绪相对平稳，无明显利好或利空因素。

### 新闻面评分：50分

### 投资建议
建议维持现有策略。"""

            elif "资金" in prompt or "情绪" in prompt:
                return """## 资金面分析报告

### 资金流向分析
主力资金近期有流出迹象，需关注后续变化。

### 市场情绪
当前市场情绪中性，投资者观望情绪较浓。

### 情绪评分：48分

### 操作建议
建议谨慎操作，关注资金流向变化。"""

            else:
                return "分析完成，建议综合多方面因素做出投资决策。"

    return MockLLMClient()


def test_single_analyst():
    """测试单个分析师（直接使用AKShare数据）"""
    print("\n" + "#"*60)
    print("# 分析师单测（使用AKShare实时数据）")
    print("#"*60)
    print(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # 使用增强版采集器（带重试和缓存）
    collector = EnhancedAkShareCollector(
        max_retries=3,
        base_delay=1.0,
        max_delay=15.0,
        request_interval=(0.5, 1.5),
    )
    llm = create_mock_llm()

    results = {}

    # ===== 测试1: 资金流向数据 =====
    print("\n" + "="*60)
    print("测试1: 资金流向数据获取")
    print("="*60)

    try:
        df = collector.get_individual_money_flow("000001", days=10)
        if not df.empty:
            print(f"[OK] 获取资金流向成功，共 {len(df)} 条记录")
            latest = df.iloc[-1]
            print(f"   主力净流入: {latest.get('main_net_inflow')}")
            print(f"   主力净流入占比: {latest.get('main_net_ratio')}%")
            results["资金流向"] = True
        else:
            print(f"[FAIL] 获取资金流向失败")
            results["资金流向"] = False
    except Exception as e:
        print(f"[FAIL] 资金流向测试异常: {e}")
        results["资金流向"] = False

    # ===== 测试2: 北向持股数据 =====
    print("\n" + "="*60)
    print("测试2: 北向持股数据获取")
    print("="*60)

    try:
        result = collector.get_north_holding_detail("600519")
        if result:
            print(f"[OK] 获取北向持股成功")
            print(f"   持股占比: {result.get('北向持股-占流通股比')}%")
            results["北向持股"] = True
        else:
            print(f"[WARN] 无北向持股数据")
            results["北向持股"] = True  # 空数据不算失败
    except Exception as e:
        print(f"[FAIL] 北向持股测试异常: {e}")
        results["北向持股"] = False

    # ===== 测试3: 龙虎榜数据 =====
    print("\n" + "="*60)
    print("测试3: 龙虎榜数据获取")
    print("="*60)

    try:
        df = collector.get_lhb_detail("000001", days=30)
        if not df.empty:
            print(f"[OK] 获取龙虎榜成功，共 {len(df)} 条记录")
        else:
            print(f"[WARN] 近期未上龙虎榜（正常情况）")
        results["龙虎榜"] = True
    except Exception as e:
        print(f"[FAIL] 龙虎榜测试异常: {e}")
        results["龙虎榜"] = False

    # ===== 测试4: 股票信息 =====
    print("\n" + "="*60)
    print("测试4: 股票信息获取")
    print("="*60)

    try:
        info = collector.get_stock_info("000001")
        if info:
            print(f"[OK] 获取股票信息成功")
            print(f"   名称: {info.get('股票简称')}")
            print(f"   行业: {info.get('行业')}")
            results["股票信息"] = True
        else:
            print(f"[FAIL] 获取股票信息失败")
            results["股票信息"] = False
    except Exception as e:
        print(f"[FAIL] 股票信息测试异常: {e}")
        results["股票信息"] = False

    # ===== 测试5: 日K数据 =====
    print("\n" + "="*60)
    print("测试5: 日K数据获取")
    print("="*60)

    try:
        df = collector.get_stock_daily("000001")
        if not df.empty:
            print(f"[OK] 获取日K数据成功，共 {len(df)} 条记录")
            latest = df.iloc[-1]
            print(f"   最新收盘价: {latest.get('close')}")
            results["日K数据"] = True
        else:
            print(f"[FAIL] 获取日K数据失败")
            results["日K数据"] = False
    except Exception as e:
        print(f"[FAIL] 日K数据测试异常: {e}")
        results["日K数据"] = False

    # ===== 测试6: 分析师团队 =====
    print("\n" + "="*60)
    print("测试6: 分析师团队")
    print("="*60)

    try:
        from src.agents.analysts import AnalystTeam
        import pandas as pd

        # 创建简化的适配器（带模拟数据备份）
        class SimpleAdapter:
            def __init__(self, collector):
                self.collector = collector
                self._use_mock = False

            def get_stock_daily(self, code, start_date=None, end_date=None):
                df = self.collector.get_stock_daily(code)
                if df.empty:
                    # 网络失败时返回模拟数据
                    self._use_mock = True
                    print("   [WARN] 网络异常，使用模拟数据")
                    dates = pd.date_range('2024-01-01', periods=100, freq='D')
                    return pd.DataFrame({
                        'date': dates,
                        'open': [10.0 + i*0.01 for i in range(100)],
                        'close': [10.1 + i*0.01 for i in range(100)],
                        'high': [10.2 + i*0.01 for i in range(100)],
                        'low': [9.9 + i*0.01 for i in range(100)],
                        'volume': [1000000] * 100,
                        'code': code
                    })
                return df

            def get_stock_info(self, code, date=None):
                info = self.collector.get_stock_info(code)
                if not info:
                    return {'name': f'股票{code}', '行业': '银行', 'PE': 6.5, 'PB': 0.8}
                return info

            def get_money_flow(self, code, days=30):
                df = self.collector.get_individual_money_flow(code, days)
                if df.empty:
                    return {"success": False, "message": "无数据"}
                latest = df.iloc[-1]
                return {
                    "success": True,
                    "main_net_inflow": latest.get("main_net_inflow"),
                    "main_net_ratio": latest.get("main_net_ratio"),
                }

        adapter = SimpleAdapter(collector)
        team = AnalystTeam(llm, adapter)

        print("  执行分析师团队分析...")
        analysis_results = team.analyze("000001")

        print(f"[OK] 分析师团队执行成功")
        print(f"   参与分析师: {list(analysis_results.keys())}")

        # 各分析师结果
        for name, result in analysis_results.items():
            print(f"   [{name}] 置信度: {result.confidence:.2f}")

        # 共识评分
        consensus = team.get_consensus_score(analysis_results)
        print(f"   共识评分: {consensus.get('consensus_score', 0):.0f}")
        print(f"   投资评级: {consensus.get('rating', 'N/A')}")

        results["分析师团队"] = True

    except Exception as e:
        import traceback
        print(f"[FAIL] 分析师团队测试异常: {e}")
        traceback.print_exc()
        results["分析师团队"] = False

    # ===== 汇总结果 =====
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
    success = test_single_analyst()
    sys.exit(0 if success else 1)