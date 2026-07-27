"""
股票分析对话引擎

支持用户与AI进行交互式股票分析对话
"""

from typing import Dict, Any, Optional, List
import json

from src.analysis.context import AnalysisContext
from src.llm.base import BaseLLMClient
from src.utils.logger import get_logger

logger = get_logger(__name__)


class StockChatEngine:
    """
    股票分析对话引擎

    功能：
    1. 基于分析上下文的问答
    2. 技术指标解释
    3. 股票对比
    4. 投资建议追问
    """

    # 系统提示
    SYSTEM_PROMPT = """你是一位专业的股票分析师AI助手，正在与投资者进行一对一对话。

你当前正在分析股票：{stock_name}({stock_code})

以下是该股票的分析数据：
{analysis_summary}

你的角色：
1. 回答用户关于这只股票的问题
2. 解释技术指标和概念
3. 提供投资建议
4. 提示风险

回答原则：
- 简洁明了，直击要点
- 基于数据分析，不做无根据推测
- 始终提示风险
- 如果用户问题与当前股票无关，礼貌引导回主题"""

    # 常见问题模板
    FAQ_TEMPLATES = {
        "explain_indicator": """请解释{indicator}指标的含义：

当前{stock_name}的{indicator}值为{value}，请说明：
1. 这个指标的计算原理
2. 如何判断买卖信号
3. 当前值的含义""",

        "why_rating": """当前{stock_name}的评级是{rating}，综合评分{score}分。

请解释：
1. 为什么给出这个评级？
2. 主要影响因素是什么？
3. 需要关注哪些风险点？""",

        "entry_point": """用户询问{stock_name}的买入时机。

请基于以下数据给出建议：
- 当前价格：{price}
- 支撑位：{support}
- 压力位：{resistance}
- 趋势：{trend}

请给出：
1. 理想买入价位
2. 分批建仓建议
3. 确认信号""",

        "stop_loss": """用户询问{stock_name}的止损策略。

当前价格：{price}
支撑位：{support}
ATR：{atr}

请给出止损建议。"""
    }

    def __init__(self, llm_client: BaseLLMClient):
        """
        初始化对话引擎

        Args:
            llm_client: LLM客户端
        """
        self.llm = llm_client
        self.context: Optional[AnalysisContext] = None
        self.history: List[Dict[str, str]] = []
        self.max_history = 10

    def set_context(self, context: AnalysisContext):
        """
        设置分析上下文

        Args:
            context: 分析上下文
        """
        self.context = context
        self.history = []  # 重置对话历史
        logger.info(f"设置分析上下文: {context.name}({context.code})")

    def chat(self, user_question: str) -> str:
        """
        响应用户问题

        Args:
            user_question: 用户问题

        Returns:
            AI回复
        """
        if self.context is None:
            return "请先设置要分析的股票。"

        # 检查是否是预设问题
        preset_response = self._check_preset_questions(user_question)
        if preset_response:
            return preset_response

        # 构建对话Prompt
        system_prompt = self._build_system_prompt()
        user_prompt = self._build_user_prompt(user_question)

        # 添加历史对话
        messages = self._build_messages(system_prompt, user_prompt)

        try:
            response = self.llm.chat(messages)

            # 保存到历史
            self.history.append({"role": "user", "content": user_question})
            self.history.append({"role": "assistant", "content": response})

            # 限制历史长度
            if len(self.history) > self.max_history * 2:
                self.history = self.history[-self.max_history * 2:]

            return response

        except Exception as e:
            logger.error(f"LLM调用失败: {e}")
            return f"抱歉，分析服务暂时不可用: {str(e)}"

    def _check_preset_questions(self, question: str) -> Optional[str]:
        """检查预设问题"""
        question_lower = question.lower()

        # 指标解释
        indicators = ["macd", "kdj", "rsi", "ma", "均线", "布林带", "boll", "obv", "vwap", "atr"]
        for ind in indicators:
            if ind in question_lower and ("什么" in question or "解释" in question or "含义" in question):
                return self.explain_indicator(ind)

        # 买入时机
        if any(kw in question_lower for kw in ["买入", "建仓", "什么时候买", "入场"]):
            return self._get_entry_advice()

        # 卖出时机
        if any(kw in question_lower for kw in ["卖出", "减仓", "什么时候卖", "出场"]):
            return self._get_exit_advice()

        # 止损
        if "止损" in question_lower:
            return self._get_stop_loss_advice()

        # 风险
        if "风险" in question_lower:
            return self._get_risk_analysis()

        return None

    def explain_indicator(self, indicator: str) -> str:
        """
        解释技术指标

        Args:
            indicator: 指标名称

        Returns:
            指标解释
        """
        if self.context is None:
            return "请先设置要分析的股票。"

        # 获取指标值
        indicator_value = self._get_indicator_value(indicator)

        user_prompt = self.FAQ_TEMPLATES["explain_indicator"].format(
            indicator=indicator.upper(),
            stock_name=self.context.name,
            value=indicator_value
        )

        try:
            response = self.llm.chat_with_system(
                system_prompt="你是一位专业的技术分析讲师，擅长用通俗易懂的语言解释技术指标。",
                user_message=user_prompt
            )
            return response
        except Exception as e:
            logger.error(f"LLM调用失败: {e}")
            return f"指标解释生成失败: {str(e)}"

    def compare_stocks(self, other_context: AnalysisContext) -> str:
        """
        对比当前股票与另一只股票

        Args:
            other_context: 另一只股票的分析上下文

        Returns:
            对比分析
        """
        if self.context is None:
            return "请先设置要分析的股票。"

        comparison_data = f"""
### {self.context.name}({self.context.code})
{self.context.to_summary()}

### {other_context.name}({other_context.code})
{other_context.to_summary()}
"""

        user_prompt = f"""请对比分析以下两只股票：

{comparison_data}

请从以下维度对比：
1. 技术面对比（趋势、指标）
2. 估值对比
3. 综合评分对比
4. 投资价值判断

最后给出推荐选择和理由。"""

        try:
            response = self.llm.chat_with_system(
                system_prompt="你是一位专业的股票分析师，擅长对比分析不同股票。",
                user_message=user_prompt
            )
            return response
        except Exception as e:
            logger.error(f"LLM调用失败: {e}")
            return f"对比分析生成失败: {str(e)}"

    def deep_dive(self, topic: str) -> str:
        """
        深入探讨某个主题

        Args:
            topic: 探讨主题

        Returns:
            深入分析
        """
        if self.context is None:
            return "请先设置要分析的股票。"

        user_prompt = f"""关于{self.context.name}({self.context.code})，用户想深入了解：{topic}

分析数据：
{self.context.to_detailed_text()}

请针对"{topic}"进行深入分析，给出专业见解。"""

        try:
            response = self.llm.chat_with_system(
                system_prompt="你是一位资深的股票分析师，擅长深入分析投资问题。",
                user_message=user_prompt
            )
            return response
        except Exception as e:
            logger.error(f"LLM调用失败: {e}")
            return f"深入分析生成失败: {str(e)}"

    def _build_system_prompt(self) -> str:
        """构建系统提示"""
        return self.SYSTEM_PROMPT.format(
            stock_name=self.context.name,
            stock_code=self.context.code,
            analysis_summary=self.context.to_summary()
        )

    def _build_user_prompt(self, question: str) -> str:
        """构建用户提示"""
        # 添加对话历史上下文
        if self.history:
            history_context = "\n".join([
                f"{'用户' if h['role']=='user' else 'AI'}: {h['content']}"
                for h in self.history[-4:]  # 最近2轮对话
            ])
            return f"对话历史：\n{history_context}\n\n用户问题：{question}"
        return question

    def _build_messages(self, system_prompt: str, user_prompt: str) -> List[Dict]:
        """构建消息列表"""
        messages = [{"role": "system", "content": system_prompt}]

        # 添加历史
        for h in self.history[-6:]:  # 最近3轮
            messages.append(h)

        # 添加当前问题
        messages.append({"role": "user", "content": user_prompt})

        return messages

    def _get_indicator_value(self, indicator: str) -> str:
        """获取指标值"""
        indicator_lower = indicator.lower()

        tech = self.context.technical

        if indicator_lower in ["macd"]:
            macd = tech.get("macd", {})
            return f"DIF={macd.get('dif', 'N/A')}, DEA={macd.get('dea', 'N/A')}, MACD={macd.get('macd', 'N/A')}"
        elif indicator_lower in ["kdj"]:
            kdj = tech.get("kdj", {})
            return f"K={kdj.get('k', 'N/A')}, D={kdj.get('d', 'N/A')}, J={kdj.get('j', 'N/A')}"
        elif indicator_lower in ["rsi"]:
            return str(tech.get("rsi", "N/A"))
        elif indicator_lower in ["ma", "均线"]:
            ma = tech.get("ma", {})
            return f"MA5={ma.get('ma5', 'N/A')}, MA10={ma.get('ma10', 'N/A')}, MA20={ma.get('ma20', 'N/A')}"
        elif indicator_lower in ["布林带", "boll"]:
            boll = tech.get("boll", {})
            return f"上轨={boll.get('upper', 'N/A')}, 中轨={boll.get('mid', 'N/A')}, 下轨={boll.get('lower', 'N/A')}"
        elif indicator_lower in ["obv"]:
            return self.context.volume_price.get("obv_trend", "N/A")
        elif indicator_lower in ["vwap"]:
            return str(self.context.volume_price.get("vwap", "N/A"))
        elif indicator_lower in ["atr"]:
            return str(tech.get("atr", "N/A"))
        else:
            return "N/A"

    def _get_entry_advice(self) -> str:
        """获取买入建议"""
        price = self.context.technical.get("price", 0)
        support = self.context.technical.get("support", 0)
        trend = self.context.enhanced_trend.get("description", "")
        score = self.context.scores.get("overall_score", 0)

        user_prompt = self.FAQ_TEMPLATES["entry_point"].format(
            stock_name=self.context.name,
            price=f"{price:.2f}" if price else "N/A",
            support=f"{support:.2f}" if support else "N/A",
            resistance=f"{self.context.technical.get('resistance', 0):.2f}" if self.context.technical.get("resistance") else "N/A",
            trend=trend
        )

        try:
            return self.llm.chat_with_system(
                system_prompt="你是一位专业的股票分析师。",
                user_message=user_prompt
            )
        except Exception as e:
            return f"买入建议生成失败: {str(e)}"

    def _get_exit_advice(self) -> str:
        """获取卖出建议"""
        price = self.context.technical.get("price", 0)
        resistance = self.context.technical.get("resistance", 0)
        boll_upper = self.context.technical.get("boll", {}).get("upper", 0)

        user_prompt = f"""用户询问{self.context.name}的卖出时机。

当前价格：{price:.2f}元
压力位：{resistance:.2f}元
布林上轨：{boll_upper:.2f}元

综合评分：{self.context.scores.get('overall_score', 0)}分
评级：{self.context.scores.get('rating', '')}

请给出卖出建议。"""

        try:
            return self.llm.chat_with_system(
                system_prompt="你是一位专业的股票分析师。",
                user_message=user_prompt
            )
        except Exception as e:
            return f"卖出建议生成失败: {str(e)}"

    def _get_stop_loss_advice(self) -> str:
        """获取止损建议"""
        price = self.context.technical.get("price", 0)
        support = self.context.technical.get("support", 0)
        atr = self.context.technical.get("atr", 0)

        user_prompt = self.FAQ_TEMPLATES["stop_loss"].format(
            stock_name=self.context.name,
            price=f"{price:.2f}" if price else "N/A",
            support=f"{support:.2f}" if support else "N/A",
            atr=f"{atr:.4f}" if atr else "N/A"
        )

        try:
            return self.llm.chat_with_system(
                system_prompt="你是一位专业的股票分析师，擅长风险管理。",
                user_message=user_prompt
            )
        except Exception as e:
            return f"止损建议生成失败: {str(e)}"

    def _get_risk_analysis(self) -> str:
        """获取风险分析"""
        user_prompt = f"""请分析{self.context.name}({self.context.code})的投资风险。

分析数据：
{self.context.to_summary()}

请指出：
1. 技术面风险
2. 基本面风险
3. 市场风险
4. 风险等级评估
5. 风险应对建议"""

        try:
            return self.llm.chat_with_system(
                system_prompt="你是一位专业的风险分析师。",
                user_message=user_prompt
            )
        except Exception as e:
            return f"风险分析生成失败: {str(e)}"

    def clear_history(self):
        """清除对话历史"""
        self.history = []

    def get_conversation_summary(self) -> str:
        """获取对话摘要"""
        if not self.history:
            return "暂无对话记录"

        lines = []
        for i, h in enumerate(self.history, 1):
            role = "用户" if h["role"] == "user" else "AI"
            content = h["content"][:100] + "..." if len(h["content"]) > 100 else h["content"]
            lines.append(f"{i}. {role}: {content}")

        return "\n".join(lines)
