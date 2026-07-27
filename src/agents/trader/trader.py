# src/agents/trader/trader.py
"""
交易员

职责：
1. 制定交易计划
2. 确定仓位和时机
3. 设置止损止盈
4. 利用历史经验优化决策
"""

from typing import Dict, Any, Optional
from src.agents.base import BaseAgent, AgentResult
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

**输出要求**：
必须在回复末尾明确给出：
```
FINAL TRANSACTION PROPOSAL: **BUY/HOLD/SELL**
```

请基于分析师报告和辩论结果，给出具体可执行的交易决策。用中文输出。"""

    def __init__(self, llm_client, memory=None):
        """
        初始化交易员

        Args:
            llm_client: LLM客户端
            memory: 记忆系统（可选）
        """
        super().__init__(name="Trader", llm_client=llm_client, memory=memory)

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

        # 构建prompt
        prompt = self._build_prompt(
            stock_code=stock_code,
            stock_name=stock_name,
            reports=reports,
            investment_plan=investment_plan,
            past_lessons=past_lessons
        )

        # 调用LLM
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
                "stock_code": stock_code
            }
        )

    def _build_prompt(
        self,
        stock_code: str,
        stock_name: str,
        reports: str,
        investment_plan: str,
        past_lessons: str
    ) -> str:
        """构建交易决策prompt"""
        prompt_parts = [
            f"## 股票信息\n股票代码: {stock_code}\n股票名称: {stock_name}",
            "\n## 分析师报告摘要\n",
            reports,
        ]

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
3. 入场条件
4. 止损止盈设置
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
        """解析交易决策"""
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