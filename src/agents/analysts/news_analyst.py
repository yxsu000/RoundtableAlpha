# src/agents/analysts/news_analyst.py
"""
新闻分析师（多源数据增强版）

职责：
1. 多源新闻数据聚合（AKShare + Tavily）
2. 结构化情绪分析
3. 规则评分 + LLM修正
4. 事件提取与信号生成
"""

import json
import re
from typing import Dict, Any, Optional, List

from src.agents.base import BaseAgent, AgentResult
from src.agents.utils.analyst_tools import (
    get_multi_source_news_data,
    build_stock_context,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)


def render_news_report(structured: Dict[str, Any], multi_data: Dict[str, Any], final_score: float) -> str:
    """
    将新闻分析师的结构化 JSON 渲染为中文可读报告

    LLM 仍按 JSON 输出，便于机器解析和评分；但最终报告展示使用此函数
    渲染为 Markdown，避免用户看到原始 JSON。
    """
    if not structured:
        completeness = multi_data.get("data_completeness", 0)
        return "\n".join([
            "### 新闻情绪分析",
            "",
            f"当前多源新闻数据完整度较低（{completeness}/4），未能形成可靠的结构化新闻判断。",
            "系统已将该维度按中性处理，建议结合技术面、基本面和资金面综合判断。",
        ])

    sentiment_map = {
        "positive": "偏正面",
        "negative": "偏负面",
        "neutral": "中性",
        "mixed": "多空混杂",
    }
    sentiment = structured.get("overall_sentiment", "neutral")
    sentiment_cn = sentiment_map.get(sentiment, sentiment)
    confidence = structured.get("confidence", 0)

    lines = [
        "### 新闻情绪分析报告",
        "",
        f"**总体情绪**: {sentiment_cn}",
        f"**综合评分**: {final_score:.0f}/100",
        f"**置信度**: {float(confidence):.0%}" if isinstance(confidence, (int, float)) else f"**置信度**: {confidence}",
        f"**数据完整度**: {multi_data.get('data_completeness', 0)}/4",
        "",
    ]

    summary = structured.get("summary")
    if summary:
        lines.extend(["#### 核心摘要", summary, ""])

    dimension_scores = structured.get("dimension_scores", {})
    if dimension_scores:
        name_map = {
            "news": "新闻面",
            "announcement": "公告面",
            "institutional": "机构观点",
            "social": "社交情绪",
        }
        lines.extend(["#### 分项评分", "", "| 维度 | 分数 |", "|------|-----:|"])
        for key, value in dimension_scores.items():
            lines.append(f"| {name_map.get(key, key)} | {value} |")
        lines.append("")

    key_events = structured.get("key_events", [])
    if key_events:
        source_map = {
            "news": "新闻",
            "announcement": "公告",
            "report": "研报",
            "social": "社交媒体",
        }
        impact_map = {"high": "高", "medium": "中", "low": "低"}
        duration_map = {"short": "短期", "medium": "中期", "long": "长期"}
        sentiment_event_map = {"positive": "利好", "negative": "利空", "neutral": "中性"}
        lines.extend(["#### 关键事件", ""])
        for event in key_events[:5]:
            title = event.get("title", "未命名事件")
            source = source_map.get(event.get("source", ""), event.get("source", ""))
            event_sentiment = sentiment_event_map.get(event.get("sentiment", "neutral"), event.get("sentiment", "neutral"))
            impact = impact_map.get(event.get("impact", "medium"), event.get("impact", "medium"))
            duration = duration_map.get(event.get("duration", "short"), event.get("duration", "short"))
            lines.append(f"- **{title}**（{source}｜{event_sentiment}｜影响{impact}｜{duration}）")
        lines.append("")

    risk_factors = structured.get("risk_factors", [])
    if risk_factors:
        lines.extend(["#### 风险因素", ""])
        for item in risk_factors[:5]:
            lines.append(f"- {item}")
        lines.append("")

    catalysts = structured.get("catalysts", [])
    if catalysts:
        lines.extend(["#### 潜在催化剂", ""])
        for item in catalysts[:5]:
            lines.append(f"- {item}")
        lines.append("")

    return "\n".join(lines).strip()


class NewsAnalyst(BaseAgent):
    """
    新闻分析师（多源数据增强版）

    数据源：
    - AKShare stock_news_em（个股新闻）
    - AKShare stock_individual_notice_report（公告）
    - AKShare stock_research_report_em（研报）
    - AKShare stock_js_weibo_report（微博情绪）
    - Tavily（条件补充）

    评分机制：规则基础分 + LLM修正（±15分）
    """

    SYSTEM_PROMPT = """你是一位资深A股新闻情绪分析师，负责从多维度信息中判断股票的情绪面。

你的分析维度：
1. **新闻面**：公司新闻、行业动态、政策影响
2. **公告面**：业绩预告、股权变动、重大合同等
3. **机构观点**：研报评级、盈利预测、关注度变化
4. **社交情绪**：微博等社交媒体舆情

分析原则：
- 区分短期影响（1-5天）和长期影响（1月+）
- 评估事件的影响幅度（high/medium/low）
- 识别矛盾信号（如机构看好但社交情绪差）
- 数据不足时降低confidence，不要强行判断

输出要求：严格按JSON格式输出，不要添加额外文字。"""

    # 结构化输出指令
    OUTPUT_INSTRUCTION = """
请严格以JSON格式输出分析结果（用```json包裹）：
{
  "overall_sentiment": "positive|negative|neutral|mixed",
  "overall_score": 65,
  "confidence": 0.75,
  "dimension_scores": {
    "news": 70,
    "announcement": 60,
    "institutional": 80,
    "social": 35
  },
  "key_events": [
    {
      "title": "事件标题",
      "source": "news|announcement|report|social",
      "sentiment": "positive|negative|neutral",
      "impact": "high|medium|low",
      "duration": "short|medium|long"
    }
  ],
  "risk_factors": ["风险1"],
  "catalysts": ["催化剂1"],
  "summary": "一段话总结（50字内）"
}

注意：
- overall_score: 0-100，50为中性，越高越利好
- confidence: 0.0-1.0，数据越充分越高
- 如果某维度无数据，该维度分数设为50（中性）
- key_events最多5个，按重要性排序"""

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
            search_tool: 搜索工具（Tavily，用于补充搜索）
            memory: 记忆系统（可选）
        """
        super().__init__(name, llm_client, memory)
        self.adapter = adapter
        self.search_tool = search_tool

    def execute(self, state: Dict[str, Any]) -> AgentResult:
        """
        执行多源新闻情绪分析

        Args:
            state: 工作流状态，包含 stock_code 等信息

        Returns:
            AgentResult: 新闻分析结果（含结构化metadata）
        """
        stock_code = state.get("stock_code", "")
        if not stock_code:
            return AgentResult(
                agent_name="NewsAnalyst",
                content="错误：未提供股票代码",
                confidence=0.0
            )

        try:
            stock_name = state.get("stock_name", "")
            industry = ""
            if self.adapter:
                # 即使 state 已带名称也要取 stock_info：行业名用于行业动态查询
                stock_info = self.adapter.get_stock_info(stock_code) or {}
                stock_name = stock_name or stock_info.get("name", "")
                industry = stock_info.get("industry", "") or ""

            # 1. 获取多源数据（新闻/行业走 DeepSeek Search，公告/研报走 AKShare）
            multi_data = get_multi_source_news_data(
                code=stock_code,
                stock_name=stock_name,
                industry=industry,
            )

            # 2. 构建分析prompt
            prompt = self._build_analysis_prompt(stock_code, stock_name, multi_data)

            # 3. 获取历史经验
            past_lessons = ""
            if self.memory:
                situation = self._build_situation(multi_data)
                past_lessons = self.get_past_experiences(situation, n=2)

            if past_lessons:
                prompt += f"\n\n## 历史经验参考\n{past_lessons}"

            # 4. 调用LLM分析
            analysis_content = self.llm.chat_with_system(
                system_prompt=self.SYSTEM_PROMPT,
                user_message=prompt
            )

            # 5. 解析结构化输出
            structured = self._parse_structured_output(analysis_content)

            # 6. 计算最终评分（规则基础分 + LLM修正）
            rule_score = self._calculate_rule_base_score(multi_data)
            final_score = self._apply_llm_correction(rule_score, structured)

            # 7. 提取信号
            signals = self._extract_signals_from_structured(structured, multi_data)

            # 8. 构建confidence
            confidence = self._calculate_confidence(multi_data, structured)

            # 9. 渲染为中文可读报告（原始JSON仅用于解析，不直接展示给用户）
            rendered_content = render_news_report(structured, multi_data, final_score)

            return AgentResult(
                agent_name="NewsAnalyst",
                content=rendered_content,
                confidence=confidence,
                metadata={
                    "stock_code": stock_code,
                    "stock_name": stock_name,
                    "score": final_score,
                    "rule_base_score": rule_score,
                    "sentiment": structured.get("overall_sentiment", "neutral"),
                    "dimension_scores": structured.get("dimension_scores", {}),
                    "key_events": structured.get("key_events", []),
                    "risk_factors": structured.get("risk_factors", []),
                    "catalysts": structured.get("catalysts", []),
                    "signals": signals,
                    "data_completeness": multi_data.get("data_completeness", 0),
                    "news_count": multi_data.get("news", {}).get("news_count", 0),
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
        multi_data: Dict
    ) -> str:
        """构建多源分析prompt"""
        prompt = f"""请分析 {name}({code}) 的新闻情绪面。以下是多维度信息：

"""
        # === 新闻部分 ===
        news_data = multi_data.get("news", {})
        if news_data.get("success") and news_data.get("news"):
            news_list = news_data["news"]
            prompt += f"## 📰 近期新闻（{len(news_list)}条，已按相关性排序）\n\n"
            for n in news_list:
                relevance_tag = {"strong": "强相关", "medium": "中相关", "weak": "弱相关"}.get(
                    n.get("relevance", ""), ""
                )
                prompt += f"[{relevance_tag}] {n.get('publish_time', '')} | {n.get('source', '')}\n"
                prompt += f"  标题：{n.get('title', '')}\n"
                if n.get("content"):
                    prompt += f"  摘要：{n['content'][:200]}\n"
                prompt += "\n"
        else:
            prompt += "## 📰 近期新闻\n\n暂无有效新闻数据。\n\n"

        # === Tavily补充 ===
        tavily = multi_data.get("tavily_supplement")
        if tavily and tavily.get("success"):
            tavily_results = tavily.get("results", [])
            if tavily_results:
                prompt += "### 补充搜索（行业/宏观）\n\n"
                for r in tavily_results[:3]:
                    prompt += f"- {r.get('title', '')}: {str(r.get('content', ''))[:150]}\n"
                prompt += "\n"

        # === 公告部分 ===
        notices = multi_data.get("notices", {})
        if notices.get("success") and notices.get("total", 0) > 0:
            prompt += f"## 📋 近期公告（近30天共{notices['total']}条）\n\n"

            high = notices.get("high_priority", [])
            if high:
                prompt += "重要公告：\n"
                for n in high:
                    prompt += f"- [{n.get('date', '')}] {n.get('title', '')}（{n.get('type', '')}）\n"

            medium = notices.get("medium_priority", [])
            if medium:
                prompt += "其他关注：\n"
                for n in medium:
                    prompt += f"- [{n.get('date', '')}] {n.get('title', '')}（{n.get('type', '')}）\n"

            if notices.get("low_count", 0) > 0:
                prompt += f"常规公告：{notices['low_count']}条\n"
            prompt += "\n"
        else:
            prompt += "## 📋 近期公告\n\n暂无近期公告数据。\n\n"

        # === 研报部分 ===
        reports = multi_data.get("reports", {})
        if reports.get("success") and reports.get("count", 0) > 0:
            prompt += f"## 📊 机构研报（近3月{reports['count']}篇）\n\n"

            # 评级分布
            rating_dist = reports.get("rating_distribution", {})
            if rating_dist:
                dist_str = " | ".join(f"{k}{v}" for k, v in rating_dist.items())
                prompt += f"评级分布：{dist_str}\n"

            # 一致预期
            eps = reports.get("consensus_eps")
            if eps:
                prompt += f"一致预期EPS：{eps}元\n"

            # 关注度
            trend = reports.get("attention_trend", "")
            if trend:
                prompt += f"关注度趋势：{trend}\n"

            # 最新研报
            latest = reports.get("latest_reports", [])
            if latest:
                prompt += "最新研报：\n"
                for r in latest:
                    prompt += f"- [{r.get('institution', '')}/{r.get('rating', '')}] {r.get('title', '')}\n"
            prompt += "\n"
        else:
            prompt += "## 📊 机构研报\n\n暂无近期研报数据。\n\n"

        # === 微博情绪 ===
        weibo = multi_data.get("weibo", {})
        if weibo.get("success"):
            score = weibo.get("score", 0)
            interp = weibo.get("interpretation", "")
            prompt += f"## 💬 社交媒体情绪\n\n"
            prompt += f"微博舆情分：{score:.2f}（{interp}，范围-1到+1）\n\n"
        else:
            prompt += "## 💬 社交媒体情绪\n\n暂无微博舆情数据（非热门股）。\n\n"

        # === 输出要求 ===
        prompt += "---\n\n"
        prompt += self.OUTPUT_INSTRUCTION

        return prompt

    def _parse_structured_output(self, content: str) -> Dict[str, Any]:
        """
        解析LLM的JSON结构化输出

        支持：
        - ```json ... ``` 包裹
        - 直接JSON文本
        - 解析失败返回空字典（降级处理）
        """
        if not content:
            return {}

        # 尝试提取 ```json ... ``` 块
        json_match = re.search(r'```json\s*(.*?)\s*```', content, re.DOTALL)
        if json_match:
            json_str = json_match.group(1)
        else:
            # 尝试找到第一个 { 和最后一个 }
            start = content.find('{')
            end = content.rfind('}')
            if start != -1 and end != -1 and end > start:
                json_str = content[start:end + 1]
            else:
                return {}

        try:
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.warning(f"JSON解析失败: {e}")
            return {}

    def _calculate_rule_base_score(self, multi_data: Dict) -> float:
        """
        计算规则基础分（可解释、稳定）

        基于研报评级、微博情绪、公告事件等客观数据
        """
        base = 50.0

        # 1. 研报评级贡献（权重最大，最客观）
        reports = multi_data.get("reports", {})
        if reports.get("success"):
            rating_dist = reports.get("rating_distribution", {})
            total = max(sum(rating_dist.values()), 1)
            buy_count = rating_dist.get("买入", 0) + rating_dist.get("增持", 0)
            sell_count = rating_dist.get("减持", 0) + rating_dist.get("卖出", 0)
            buy_ratio = buy_count / total
            base += (buy_ratio - 0.5) * 30  # 全买入→+15，全减持→-15

        # 2. 微博情绪贡献
        weibo = multi_data.get("weibo", {})
        if weibo.get("success"):
            weibo_score = weibo.get("score", 0)
            base += weibo_score * 10  # -1→-10, +1→+10

        # 3. 公告事件贡献
        notices = multi_data.get("notices", {})
        if notices.get("success"):
            high_notices = notices.get("high_priority", [])
            for n in high_notices:
                notice_type = n.get("type", "")
                if "业绩预告" in notice_type or "业绩快报" in notice_type:
                    base += 5
                elif "股权变动" in notice_type:
                    base -= 3
                elif "诉讼仲裁" in notice_type or "处罚" in notice_type:
                    base -= 5
                elif "分配方案" in notice_type:
                    base += 3
                elif "重大资产重组" in notice_type:
                    base += 4

        return max(0, min(100, base))

    def _apply_llm_correction(self, base_score: float, structured: Dict) -> float:
        """
        应用LLM修正（±15分范围内）

        LLM捕捉规则无法覆盖的情况（如新闻事件的深层影响）
        """
        if not structured:
            return base_score

        llm_score = structured.get("overall_score")
        if llm_score is None:
            return base_score

        try:
            llm_score = float(llm_score)
            adjustment = max(-15, min(15, llm_score - base_score))
            return max(0, min(100, base_score + adjustment))
        except (ValueError, TypeError):
            return base_score

    def _calculate_confidence(self, multi_data: Dict, structured: Dict) -> float:
        """
        计算置信度

        基于数据完整度和LLM自评confidence
        """
        # 数据完整度贡献（0-4个数据源）
        completeness = multi_data.get("data_completeness", 0)
        data_confidence = min(completeness / 4, 1.0) * 0.6  # 最高0.6

        # LLM自评confidence贡献
        llm_confidence = 0.4  # 默认
        if structured and structured.get("confidence") is not None:
            try:
                llm_confidence = float(structured["confidence"]) * 0.4
            except (ValueError, TypeError):
                pass

        return min(1.0, data_confidence + llm_confidence)

    def _extract_signals_from_structured(
        self,
        structured: Dict,
        multi_data: Dict
    ) -> List[Dict]:
        """从结构化输出和数据中提取信号"""
        signals = []

        # 从LLM结构化输出提取
        if structured:
            key_events = structured.get("key_events", [])
            for event in key_events[:3]:
                sentiment = event.get("sentiment", "neutral")
                direction = "buy" if sentiment == "positive" else \
                           "sell" if sentiment == "negative" else "neutral"
                signals.append({
                    "type": f"事件:{event.get('title', '')}",
                    "direction": direction,
                    "strength": event.get("impact", "medium"),
                    "source": event.get("source", "news"),
                })

        # 从研报评级提取
        reports = multi_data.get("reports", {})
        if reports.get("success"):
            rating_dist = reports.get("rating_distribution", {})
            total = max(sum(rating_dist.values()), 1)
            buy_ratio = (rating_dist.get("买入", 0) + rating_dist.get("增持", 0)) / total
            if buy_ratio > 0.8:
                signals.append({"type": "机构一致看多", "direction": "buy", "strength": "strong"})
            elif buy_ratio < 0.3:
                signals.append({"type": "机构评级偏空", "direction": "sell", "strength": "medium"})

        # 从微博情绪提取
        weibo = multi_data.get("weibo", {})
        if weibo.get("success"):
            score = weibo.get("score", 0)
            if score > 0.5:
                signals.append({"type": "社交情绪积极", "direction": "buy", "strength": "weak"})
            elif score < -0.5:
                signals.append({"type": "社交情绪消极", "direction": "sell", "strength": "weak"})

        return signals[:5]

    def _build_situation(self, multi_data: Dict) -> str:
        """构建情境描述（用于经验检索）"""
        parts = []

        news_data = multi_data.get("news", {})
        if news_data.get("success") and news_data.get("news"):
            titles = [n.get("title", "")[:20] for n in news_data["news"][:2]]
            parts.append(f"新闻: {'; '.join(titles)}")

        reports = multi_data.get("reports", {})
        if reports.get("success"):
            dist = reports.get("rating_distribution", {})
            if dist:
                parts.append(f"研报评级: {dist}")

        return ", ".join(parts) if parts else "无多源数据"
