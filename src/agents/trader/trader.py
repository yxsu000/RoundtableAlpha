# src/agents/trader/trader.py
"""
交易员

职责：
1. 制定交易计划
2. 确定仓位和时机
3. 设置止损止盈
4. 利用历史经验优化决策

改进（参考 TradingAgents）：
- 结构化输出：优先使用 Pydantic schema + JSON mode，失败时 fallback 到正则解析
- 防幻觉注入：注入确定性市场数据快照，防止编造价格
"""

from typing import Dict, Any, Optional
from src.agents.base import BaseAgent, AgentResult
from src.agents.schemas import TraderProposal, render_trader_proposal
from src.utils.logger import get_logger

logger = get_logger(__name__)


class Trader(BaseAgent):
    """
    交易员

    任务：基于研究员辩论结果，制定具体交易计划
    """

    SYSTEM_PROMPT = """你是一位专业交易员，负责将投资分析和辩论结果转化为具体交易决策。

**决策要素**：
1. **交易方向**：买入/卖出/持有
2. **仓位大小**：基于风险承受能力（建议范围）
3. **入场时机**：技术信号确认条件
4. **止损止盈**：风险控制位设置

**风险评估**：
- 考虑当前市场环境
- 评估不确定因素
- 设定风险预案

**重要规则**：
- 所有价格引用必须基于"确定性市场数据快照"中的数值
- 如果分析师报告中的价格与快照冲突，以快照为准
- 不得编造未在快照中出现的价格或点位

**输出要求**：
必须在回复末尾明确给出：
```
FINAL TRANSACTION PROPOSAL: **BUY/HOLD/SELL**
```

请基于分析师报告和辩论结果，给出具体可执行的交易决策。用中文输出。"""

    def __init__(self, llm_client, memory=None, adapter=None):
        """
        初始化交易员

        Args:
            llm_client: LLM客户端
            memory: 记忆系统（可选）
            adapter: 数据适配器（可选，用于防幻觉快照）
        """
        super().__init__(name="Trader", llm_client=llm_client, memory=memory, adapter=adapter)

    @property
    def system_prompt(self) -> str:
        return self.SYSTEM_PROMPT

    def execute(self, state: Dict[str, Any]) -> AgentResult:
        """
        执行交易决策

        Args:
            state: 包含分析师报告和辩论结果的状态

        Returns:
            AgentResult: 交易决策和计划
        """
        # 获取股票信息
        stock_code = state.get("stock_code", "未知")
        stock_name = state.get("stock_name", "未知股票")

        # 获取投资计划（来自研究员辩论）
        investment_plan = state.get("investment_plan", "")

        # 获取分析师报告
        reports = self._get_analyst_reports(state)

        # 获取历史经验
        past_lessons = ""
        if self.memory:
            experiences = self.memory.get_similar_experiences(
                self._build_situation(reports, investment_plan),
                n_matches=2
            )
            past_lessons = "\n\n".join([
                f"历史经验{i+1}: {e.get('reflection', '')}"
                for i, e in enumerate(experiences)
                if e.get("reflection")
            ])

        # 构建确定性快照（防幻觉）
        snapshot = ""
        if self.adapter:
            from src.agents.utils.analyst_tools import build_verified_snapshot
            snapshot = build_verified_snapshot(
                self.adapter, stock_code,
                end_date=state.get("analysis_date")
            )

        # 构建prompt
        prompt = self._build_prompt(
            stock_code=stock_code,
            stock_name=stock_name,
            reports=reports,
            investment_plan=investment_plan,
            past_lessons=past_lessons,
            snapshot=snapshot
        )

        # 优先尝试结构化输出（参考 TradingAgents 的 invoke_structured_or_freetext）
        structured_result = self.llm.chat_with_system_structured(
            system_prompt=self.SYSTEM_PROMPT,
            user_message=prompt,
            schema=TraderProposal
        )

        if structured_result is not None:
            # 结构化输出成功
            content = render_trader_proposal(structured_result)
            action_map = {"买入": "buy", "持有": "hold", "卖出": "sell"}
            action = action_map.get(structured_result.action.value, "hold")

            logger.info(f"Trader 结构化输出成功: action={action}, confidence={structured_result.confidence:.2f}")

            return AgentResult(
                agent_name="Trader",
                content=content,
                confidence=structured_result.confidence,
                metadata={
                    "decision": action,
                    "stock_code": stock_code,
                    "structured": True
                },
                structured=structured_result
            )

        # Fallback: 自由文本 + 正则解析（原有逻辑）
        logger.info("Trader 结构化输出失败，fallback 到自由文本模式")
        content = self.llm.chat_with_system(
            system_prompt=self.SYSTEM_PROMPT,
            user_message=prompt
        )

        # 解析交易方向
        decision = self._parse_decision(content)

        return AgentResult(
            agent_name="Trader",
            content=content,
            confidence=decision.get("confidence", 0.7),
            metadata={
                "decision": decision.get("action", "hold"),
                "stock_code": stock_code,
                "structured": False
            }
        )

    def _build_prompt(
        self,
        stock_code: str,
        stock_name: str,
        reports: str,
        investment_plan: str,
        past_lessons: str,
        snapshot: str = ""
    ) -> str:
        """构建交易决策prompt"""
        prompt_parts = [
            f"## 股票信息\n股票代码: {stock_code}\n股票名称: {stock_name}",
        ]

        # 注入确定性快照（防幻觉，放在最前面让 LLM 先看到真实数据）
        if snapshot:
            prompt_parts.append(f"\n{snapshot}")

        prompt_parts.append("\n## 分析师报告摘要\n")
        prompt_parts.append(reports)

        if investment_plan:
            prompt_parts.append("\n## 投资计划（来自研究员辩论）\n")
            prompt_parts.append(investment_plan)

        if past_lessons:
            prompt_parts.append("\n## 历史经验教训\n")
            prompt_parts.append(past_lessons)
            prompt_parts.append("\n请吸取这些教训，优化你的交易决策。")

        prompt_parts.append("""
---

请基于以上分析，制定具体的交易决策：
1. 交易方向（买入/卖出/持有）
2. 建议仓位范围
3. 入场条件（必须引用确定性快照中的具体价格）
4. 止损止盈设置（必须引用确定性快照中的具体价格）
5. 主要风险提示

末尾必须明确给出：FINAL TRANSACTION PROPOSAL: **BUY/HOLD/SELL**
""")

        return "\n".join(prompt_parts)

    def _get_analyst_reports(self, state: Dict) -> str:
        """提取分析师报告"""
        parts = []

        report_keys = [
            ("technical_report", "技术分析"),
            ("fundamental_report", "基本面分析"),
            ("news_report", "新闻分析"),
            ("sentiment_report", "资金面分析"),
        ]

        for key, title in report_keys:
            report = state.get(key)
            if report:
                if isinstance(report, dict):
                    content = report.get("content", str(report))
                elif hasattr(report, "content"):
                    content = report.content
                else:
                    content = str(report)
                parts.append(f"### {title}\n{content}")

        return "\n\n".join(parts) if parts else "暂无分析师报告"

    def _build_situation(self, reports: str, investment_plan: str) -> str:
        """构建情境描述（用于记忆检索）"""
        combined = f"{reports}\n{investment_plan}"
        return combined[:1200]

    def _parse_decision(self, content: str) -> Dict[str, Any]:
        """解析交易决策（fallback 用，保留原有逻辑）"""
        content_lower = content.lower()

        # 检测决策类型
        if "buy" in content_lower or "买入" in content:
            action = "buy"
            confidence = 0.75
        elif "sell" in content_lower or "卖出" in content:
            action = "sell"
            confidence = 0.75
        else:
            action = "hold"
            confidence = 0.6

        # 根据确定性调整置信度
        certainty_keywords = ["明确", "强烈", "确定", "建议"]
        for kw in certainty_keywords:
            if kw in content:
                confidence += 0.03

        uncertainty_keywords = ["可能", "或许", "风险", "不确定"]
        for kw in uncertainty_keywords:
            if kw in content:
                confidence -= 0.02

        return {
            "action": action,
            "confidence": max(0.4, min(0.95, confidence))
        }
