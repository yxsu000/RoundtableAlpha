# src/agents/analysts/news_analyst.py
"""
新闻分析师

职责：
1. 公司新闻分析
2. 行业动态追踪
3. 政策影响评估
4. 市场事件解读
"""

from typing import Dict, Any, Optional
from datetime import datetime

from src.agents.base import BaseAgent, AgentResult
from src.agents.utils.analyst_tools import (
    get_news_data,
    build_stock_context,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)


class NewsAnalyst(BaseAgent):
    """
    新闻分析师

    负责从新闻面角度分析股票，包括：
    - 公司新闻解读
    - 行业动态追踪
    - 政策影响评估
    - 市场事件分析
    """

    SYSTEM_PROMPT = """你是一位新闻分析师，负责：

1. **公司新闻**：
   - 重大公告解读
   - 业绩预告分析
   - 资本运作事件
   - 管理层变动

2. **行业动态**：
   - 行业政策变化
   - 竞争格局演变
   - 技术发展趋势
   - 供需关系变化

3. **宏观环境**：
   - 经济政策影响
   - 货币政策变化
   - 国际形势影响
   - 地缘政治风险

4. **市场情绪**：
   - 市场热点追踪
   - 投资者情绪
   - 资金流向变化

请分析新闻对股价的潜在影响，给出利好/利空判断。

分析要点：
- 评估新闻的重要性和影响力
- 判断新闻对股价的短期和长期影响
- 识别潜在风险和机会
- 给出综合判断和投资建议"""

    @property
    def system_prompt(self) -> str:
        return self.SYSTEM_PROMPT

    def __init__(
        self,
        name: str,
        llm_client,
        adapter=None,
        search_tool=None,
        memory=None
    ):
        """
        初始化新闻分析师

        Args:
            name: 智能体名称
            llm_client: LLM客户端
            adapter: 数据适配器（可选）
            search_tool: 搜索工具（用于获取新闻）
            memory: 记忆系统（可选）
        """
        super().__init__(name, llm_client, memory)
        self.adapter = adapter
        self.search_tool = search_tool

    def execute(self, state: Dict[str, Any]) -> AgentResult:
        """
        执行新闻分析

        Args:
            state: 工作流状态，包含 stock_code 等信息

        Returns:
            AgentResult: 新闻分析结果
        """
        stock_code = state.get("stock_code", "")
        if not stock_code:
            return AgentResult(
                agent_name="NewsAnalyst",
                content="错误：未提供股票代码",
                confidence=0.0
            )

        try:
            # 获取股票名称
            stock_name = state.get("stock_name", "")
            if not stock_name and self.adapter:
                stock_info = self.adapter.get_stock_info(stock_code)
                stock_name = stock_info.get("name", "")

            # 1. 获取新闻数据
            news_data = get_news_data(
                search_tool=self.search_tool,
                stock_name=stock_name,
                code=stock_code,
                days=7
            )

            # 2. 构建分析prompt
            prompt = self._build_analysis_prompt(stock_code, stock_name, news_data)

            # 3. 获取历史经验
            past_lessons = ""
            if self.memory:
                situation = self._build_situation(news_data)
                past_lessons = self.get_past_experiences(situation, n=2)

            if past_lessons:
                prompt += f"\n\n## 历史经验参考\n{past_lessons}"

            # 4. 调用LLM分析
            analysis_content = self.llm.chat_with_system(
                system_prompt=self.SYSTEM_PROMPT,
                user_message=prompt
            )

            # 5. 计算新闻评分
            score = self._calculate_score(news_data, analysis_content)

            # 6. 提取关键信号
            signals = self._extract_signals(news_data, analysis_content)

            return AgentResult(
                agent_name="NewsAnalyst",
                content=analysis_content,
                confidence=score / 100,
                metadata={
                    "stock_code": stock_code,
                    "stock_name": stock_name,
                    "score": score,
                    "signals": signals,
                    "news_count": news_data.get("news_count", 0),
                }
            )

        except Exception as e:
            logger.error(f"新闻分析执行失败: {e}")
            return AgentResult(
                agent_name="NewsAnalyst",
                content=f"新闻分析执行失败: {str(e)}",
                confidence=0.0,
                metadata={"stock_code": stock_code, "error": str(e)}
            )

    def _build_analysis_prompt(
        self,
        code: str,
        name: str,
        news_data: Dict
    ) -> str:
        """构建分析prompt"""
        prompt = f"""请分析以下股票的新闻面：

## 股票信息
- 代码：{code}
- 名称：{name}

"""

        # 添加新闻内容
        if news_data.get("success") and news_data.get("news"):
            prompt += "## 相关新闻\n\n"
            for i, news in enumerate(news_data.get("news", []), 1):
                prompt += f"### 新闻{i}\n"
                prompt += f"- 标题：{news.get('title', '无标题')}\n"
                if news.get("content"):
                    prompt += f"- 内容摘要：{news.get('content')[:200]}...\n"
                if news.get("source"):
                    prompt += f"- 来源：{news.get('source')}\n"
                prompt += "\n"
        else:
            prompt += "## 相关新闻\n\n"
            prompt += news_data.get("message", "暂未获取到相关新闻数据")
            prompt += "\n\n请基于一般市场情况进行分析。\n"

        prompt += """---

请给出：
1. **新闻概述**：近期主要新闻事件总结
2. **影响分析**：新闻对股价的潜在影响（利好/利空/中性）
3. **风险评估**：需要关注的主要风险点
4. **新闻面评分**：0-100分（50为中性，越高越利好）
5. **投资建议**：基于新闻面的投资建议

注意：
- 如果没有获取到新闻数据，请说明数据限制
- 分析时考虑新闻的时效性和重要性
- 区分短期影响和长期影响"""

        return prompt

    def _build_situation(self, news_data: Dict) -> str:
        """构建情境描述"""
        if not news_data.get("success") or not news_data.get("news"):
            return "无新闻数据"

        # 提取新闻标题关键词
        titles = [n.get("title", "")[:30] for n in news_data.get("news", [])[:3]]
        return f"相关新闻: {'; '.join(titles)}"

    def _calculate_score(self, news_data: Dict, analysis_content: str) -> float:
        """计算新闻评分"""
        score = 50  # 基础分

        # 如果没有新闻数据，返回中性评分
        if not news_data.get("success") or not news_data.get("news"):
            return score

        # 基于分析内容判断
        content_lower = analysis_content.lower()

        # 利好消息关键词
        positive_keywords = ["利好", "增长", "突破", "创新高", "盈利", "扩张", "合作", "中标", "业绩", "向好"]
        for kw in positive_keywords:
            if kw in analysis_content:
                score += 3

        # 利空消息关键词
        negative_keywords = ["利空", "下降", "亏损", "下滑", "风险", "减持", "处罚", "诉讼", "质疑"]
        for kw in negative_keywords:
            if kw in analysis_content:
                score -= 3

        return max(0, min(100, score))

    def _extract_signals(self, news_data: Dict, analysis_content: str) -> list:
        """提取关键信号"""
        signals = []

        if not news_data.get("success") or not news_data.get("news"):
            return signals

        # 基于分析内容提取信号
        if "利好" in analysis_content:
            signals.append({"type": "新闻利好", "direction": "buy", "strength": "medium"})
        elif "利空" in analysis_content:
            signals.append({"type": "新闻利空", "direction": "sell", "strength": "medium"})

        # 检查重要事件
        important_events = ["业绩", "重组", "中标", "合作", "突破"]
        for event in important_events:
            if event in analysis_content:
                signals.append({"type": f"重要事件:{event}", "direction": "neutral", "strength": "weak"})

        return signals[:5]  # 最多返回5个信号