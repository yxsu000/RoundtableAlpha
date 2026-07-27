# src/agents/analysts/sentiment_analyst.py
"""
情绪分析师（A股市场特色）

职责：
1. 资金流向分析
2. 量价关系分析
3. 市场情绪判断
4. 换手率分析
"""

from typing import Dict, Any, Optional
from datetime import datetime

from src.agents.base import BaseAgent, AgentResult
from src.agents.utils.analyst_tools import (
    get_money_flow_data,
    build_stock_context,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)


class SentimentAnalyst(BaseAgent):
    """
    情绪分析师（A股市场特色）

    负责从资金面和情绪面角度分析股票，包括：
    - 资金流向分析
    - 量价关系判断
    - 换手率分析
    - 市场情绪评估
    """

    SYSTEM_PROMPT = """你是一位A股市场情绪分析师，专注于：

1. **资金面分析**：
   - 主力资金流向：大单净流入、资金博弈
   - 成交量变化：量增/量缩、量价配合
   - 换手率分析：活跃度、筹码换手
   - OBV趋势：资金进出趋势

2. **量价关系**：
   - 量增价涨：健康上涨，资金积极
   - 量缩价涨：缩量上涨，需警惕
   - 量增价跌：放量下跌，恐慌或洗盘
   - 量缩价跌：缩量下跌，卖盘枯竭

3. **市场情绪**：
   - 成交活跃度：换手率水平
   - 资金态度：主力资金动向
   - 筹码集中度：换手率变化

4. **情绪判断**：
   - 贪婪：追涨情绪浓厚，需警惕
   - 恐惧：恐慌性抛售，可能见底
   - 中性：情绪稳定，观望为主

请判断市场情绪状态和对个股的影响。

分析要点：
- 先分析资金流向和量价关系
- 判断主力资金态度
- 评估市场情绪状态
- 给出资金面评分和操作建议"""

    @property
    def system_prompt(self) -> str:
        return self.SYSTEM_PROMPT

    def __init__(
        self,
        name: str,
        llm_client,
        adapter,
        memory=None
    ):
        """
        初始化情绪分析师

        Args:
            name: 智能体名称
            llm_client: LLM客户端
            adapter: 数据适配器
            memory: 记忆系统（可选）
        """
        super().__init__(name, llm_client, memory)
        self.adapter = adapter

    def execute(self, state: Dict[str, Any]) -> AgentResult:
        """
        执行情绪分析

        Args:
            state: 工作流状态，包含 stock_code 等信息

        Returns:
            AgentResult: 情绪分析结果
        """
        stock_code = state.get("stock_code", "")
        if not stock_code:
            return AgentResult(
                agent_name="SentimentAnalyst",
                content="错误：未提供股票代码",
                confidence=0.0
            )

        try:
            # 1. 获取资金流向数据
            money_flow_data = get_money_flow_data(
                adapter=self.adapter,
                code=stock_code,
                end_date=state.get("analysis_date"),
                look_back_days=30
            )

            if not money_flow_data.get("success"):
                return AgentResult(
                    agent_name="SentimentAnalyst",
                    content=f"资金数据获取失败: {money_flow_data.get('message', '未知错误')}",
                    confidence=0.0,
                    metadata={"stock_code": stock_code}
                )

            # 2. 获取市场统计（用于情绪判断）
            market_stats = self._get_market_stats(state.get("analysis_date"))

            # 3. 构建分析prompt
            prompt = self._build_analysis_prompt(money_flow_data, market_stats)

            # 4. 获取历史经验
            past_lessons = ""
            if self.memory:
                situation = self._build_situation(money_flow_data)
                past_lessons = self.get_past_experiences(situation, n=2)

            if past_lessons:
                prompt += f"\n\n## 历史经验参考\n{past_lessons}"

            # 5. 调用LLM分析
            analysis_content = self.llm.chat_with_system(
                system_prompt=self.SYSTEM_PROMPT,
                user_message=prompt
            )

            # 6. 计算情绪评分
            score = self._calculate_score(money_flow_data, market_stats)

            # 7. 提取关键信号
            signals = self._extract_signals(money_flow_data)

            return AgentResult(
                agent_name="SentimentAnalyst",
                content=analysis_content,
                confidence=score / 100,
                metadata={
                    "stock_code": stock_code,
                    "score": score,
                    "signals": signals,
                    "volume_trend": money_flow_data.get("volume_trend"),
                    "obv_trend": money_flow_data.get("obv_trend"),
                    "volume_price_relation": money_flow_data.get("volume_price_relation"),
                }
            )

        except Exception as e:
            logger.error(f"情绪分析执行失败: {e}")
            return AgentResult(
                agent_name="SentimentAnalyst",
                content=f"情绪分析执行失败: {str(e)}",
                confidence=0.0,
                metadata={"stock_code": stock_code, "error": str(e)}
            )

    def _get_market_stats(self, end_date: Optional[str] = None) -> Dict[str, Any]:
        """获取市场统计数据"""
        try:
            stats = self.adapter.get_market_statistics(end_date)
            return stats if stats else {}
        except Exception as e:
            logger.warning(f"获取市场统计失败: {e}")
            return {}

    def _build_analysis_prompt(
        self,
        money_flow_data: Dict,
        market_stats: Dict
    ) -> str:
        """构建分析prompt"""
        code = money_flow_data.get("code", "")

        prompt = f"""请分析以下股票的资金面和情绪面：

## 股票代码
{code}

## 资金流向数据

### 成交量分析
- 成交量趋势：{money_flow_data.get('volume_trend', 'unknown')}
- 量比（与均量比）：{money_flow_data.get('volume_ma_ratio', 'N/A')}
- 最新成交量：{money_flow_data.get('latest_volume', 'N/A')}
- 最新成交额：{money_flow_data.get('latest_amount', 'N/A')}

### OBV分析
- OBV趋势：{money_flow_data.get('obv_trend', 'unknown')}

### VWAP分析
- VWAP价格：{money_flow_data.get('vwap', 'N/A')}
- 当前价格相对VWAP：{money_flow_data.get('vwap_position', 'N/A')}

### 量价关系
- 量价关系：{money_flow_data.get('volume_price_relation', 'unknown')}

### 换手率分析
"""

        turnover = money_flow_data.get("turnover", {})
        if turnover:
            prompt += f"- 最新换手率：{turnover.get('latest_turnover', 'N/A')}%\n"
            prompt += f"- 换手率评估：{turnover.get('turnover_level', 'N/A')}\n"

        money_flow = money_flow_data.get("money_flow", {})
        if money_flow:
            prompt += f"""
### 资金流向
- 资金状态：{money_flow.get('status', 'unknown')}
- 资金描述：{money_flow.get('description', '')}
- 资金流量比率：{money_flow.get('money_ratio', 'N/A')}
"""

        # 量价信号
        signals = money_flow_data.get("signals", [])
        if signals:
            prompt += "\n### 量价信号\n"
            for s in signals[:5]:
                prompt += f"- {s.get('type', '')}：{s.get('description', '')}\n"

        # 市场统计
        if market_stats:
            prompt += f"""
## 市场整体情况
- 日期：{market_stats.get('date', '')}
- 上涨家数：{market_stats.get('up_count', 0)}
- 下跌家数：{market_stats.get('down_count', 0)}
- 涨停数：{market_stats.get('limit_up', 0)}
- 跌停数：{market_stats.get('limit_down', 0)}
- 平均涨跌幅：{market_stats.get('avg_pct_change', 0):.2f}%
"""

        prompt += """

---

请给出：
1. **资金面分析**：主力资金态度和动向
2. **量价关系解读**：量价配合情况判断
3. **市场情绪判断**：当前情绪状态（贪婪/恐惧/中性）
4. **情绪评分**：0-100分（50为中性，越高越积极）
5. **操作建议**：基于资金面和情绪面的建议"""

        return prompt

    def _build_situation(self, money_flow_data: Dict) -> str:
        """构建情境描述"""
        parts = []

        # 量价关系
        vp_relation = money_flow_data.get("volume_price_relation", "")
        if vp_relation:
            parts.append(f"量价: {vp_relation}")

        # OBV趋势
        obv_trend = money_flow_data.get("obv_trend", "")
        if obv_trend:
            parts.append(f"OBV: {obv_trend}")

        # 资金流向
        money_flow = money_flow_data.get("money_flow", {})
        if money_flow.get("status"):
            parts.append(f"资金: {money_flow.get('status')}")

        return ", ".join(parts)

    def _calculate_score(self, money_flow_data: Dict, market_stats: Dict) -> float:
        """计算情绪评分"""
        score = 50  # 基础分

        # OBV趋势
        obv_trend = money_flow_data.get("obv_trend", "")
        if obv_trend == "up":
            score += 10
        elif obv_trend == "down":
            score -= 10

        # 量价关系
        vp_relation = money_flow_data.get("volume_price_relation", "")
        if vp_relation == "量增价涨":
            score += 15
        elif vp_relation == "量缩价涨":
            score += 5
        elif vp_relation == "量增价跌":
            score -= 15
        elif vp_relation == "量缩价跌":
            score -= 5

        # 资金流向
        money_flow = money_flow_data.get("money_flow", {})
        money_status = money_flow.get("status", "")
        if money_status == "inflow":
            score += 10
        elif money_status == "outflow":
            score -= 10

        # 市场情绪
        if market_stats:
            up_count = market_stats.get("up_count", 0)
            down_count = market_stats.get("down_count", 0)
            if up_count + down_count > 0:
                market_ratio = up_count / (up_count + down_count)
                if market_ratio > 0.6:
                    score += 5
                elif market_ratio < 0.4:
                    score -= 5

        # 量价信号
        signals = money_flow_data.get("signals", [])
        for s in signals:
            direction = s.get("direction", "")
            if direction == "buy":
                score += 3
            elif direction == "sell":
                score -= 3

        return max(0, min(100, score))

    def _extract_signals(self, money_flow_data: Dict) -> list:
        """提取关键信号"""
        signals = []

        # OBV信号
        obv_trend = money_flow_data.get("obv_trend", "")
        if obv_trend == "up":
            signals.append({"type": "OBV上升", "direction": "buy", "strength": "medium"})
        elif obv_trend == "down":
            signals.append({"type": "OBV下降", "direction": "sell", "strength": "medium"})

        # 量价信号
        vp_relation = money_flow_data.get("volume_price_relation", "")
        if vp_relation == "量增价涨":
            signals.append({"type": "量增价涨", "direction": "buy", "strength": "strong"})
        elif vp_relation == "量增价跌":
            signals.append({"type": "量增价跌", "direction": "sell", "strength": "strong"})
        elif vp_relation == "量缩价涨":
            signals.append({"type": "量缩价涨", "direction": "buy", "strength": "weak"})
        elif vp_relation == "量缩价跌":
            signals.append({"type": "量缩价跌", "direction": "sell", "strength": "weak"})

        # 资金流向信号
        money_flow = money_flow_data.get("money_flow", {})
        money_status = money_flow.get("status", "")
        if money_status == "inflow":
            signals.append({"type": "资金流入", "direction": "buy", "strength": "medium"})
        elif money_status == "outflow":
            signals.append({"type": "资金流出", "direction": "sell", "strength": "medium"})

        return signals