"""
报告生成模块
"""

from typing import Dict, List, Optional, Any
from datetime import datetime
from pathlib import Path

from src.utils.logger import get_logger

logger = get_logger(__name__)


class ReportGenerator:
    """报告生成器"""

    def __init__(self, output_dir: str = "./reports"):
        """
        初始化报告生成器

        Args:
            output_dir: 报告输出目录
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_position_report(
        self,
        analysis_result: Dict[str, Any],
        llm_suggestion: Optional[str] = None,
        output_file: Optional[str] = None
    ) -> str:
        """
        生成持仓复盘报告

        Args:
            analysis_result: 分析结果
            llm_suggestion: LLM生成的建议
            output_file: 输出文件名

        Returns:
            报告内容
        """
        period = analysis_result.get("period", ("N/A", "N/A"))
        summary = analysis_result.get("summary", {})
        profit = analysis_result.get("profit_analysis", {})
        risk = analysis_result.get("risk_analysis", {})
        trade = analysis_result.get("trade_analysis", {})

        report = f"""# 持仓复盘报告

## 分析周期
{period[0]} 至 {period[1]}

## 一、持仓概况

### 1.1 整体情况
- 持仓数量：{summary.get('position_count', 0)}只
- 总市值：{summary.get('total_market_value', 0):,.2f}元
- 总成本：{summary.get('total_cost', 0):,.2f}元
- 总盈亏：{summary.get('total_profit', 0):,.2f}元
- 总收益率：{summary.get('total_return', 0):.2%}

### 1.2 持仓集中度
- 前三大持仓占比：{summary.get('top3_concentration', 0):.2%}

### 1.3 持仓明细

| 代码 | 名称 | 持仓股数 | 成本价 | 现价 | 市值 | 盈亏 | 收益率 |
|------|------|----------|--------|------|------|------|--------|
"""

        for p in summary.get("positions", []):
            report += f"| {p.get('code')} | {p.get('name')} | {p.get('shares')} | {p.get('cost'):.2f} | {p.get('current_price', 'N/A')} | {p.get('market_value'):,.0f} | {p.get('profit'):,.0f} | {p.get('profit_pct'):.2%} |\n"

        report += f"""
## 二、收益分析

### 2.1 收益贡献

| 代码 | 名称 | 盈亏金额 | 收益率 | 贡献度 |
|------|------|----------|--------|--------|
"""

        for c in profit.get("profit_contributions", []):
            report += f"| {c.get('code')} | {c.get('name')} | {c.get('profit'):,.0f} | {c.get('profit_pct'):.2%} | {c.get('contribution_ratio'):.2%} |\n"

        winners = profit.get("winners", [])
        losers = profit.get("losers", [])

        report += f"""
### 2.2 盈亏统计
- 盈利股票：{len(winners)}只
- 亏损股票：{len(losers)}只

## 三、风险分析

### 3.1 风险评估
- 持仓集中度风险：{risk.get('concentration_risk', 'N/A')}

## 四、交易统计

- 交易次数：{trade.get('trade_count', 0)}次
- 买入次数：{trade.get('buy_count', 0)}次
- 卖出次数：{trade.get('sell_count', 0)}次
- 买入金额：{trade.get('total_buy_amount', 0):,.2f}元
- 卖出金额：{trade.get('total_sell_amount', 0):,.2f}元
- 交易费用：{trade.get('total_fee', 0):,.2f}元

## 五、AI分析与建议

{llm_suggestion or analysis_result.get('suggestions', '暂无')}

---

*报告生成时间：{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}*
*本报告由系统自动生成，仅供参考，不构成投资建议。*
"""

        if output_file:
            self._save_report(report, output_file)

        return report

    def generate_market_report(
        self,
        analysis_result: Dict[str, Any],
        llm_suggestion: Optional[str] = None,
        output_file: Optional[str] = None
    ) -> str:
        """
        生成市场分析报告

        Args:
            analysis_result: 分析结果
            llm_suggestion: LLM生成的建议
            output_file: 输出文件名

        Returns:
            报告内容
        """
        from src.analysis.market import MarketAnalyzer

        # 使用MarketAnalyzer中的报告生成方法
        if llm_suggestion:
            analysis_result["suggestion"] = llm_suggestion

        analyzer = MarketAnalyzer()
        report = analyzer.generate_market_report(analysis_result)

        if output_file:
            self._save_report(report, output_file)

        return report

    def generate_stock_report(
        self,
        analysis_result: Dict[str, Any],
        llm_suggestion: Optional[str] = None,
        output_file: Optional[str] = None
    ) -> str:
        """
        生成个股分析报告

        Args:
            analysis_result: 分析结果
            llm_suggestion: LLM生成的建议
            output_file: 输出文件名

        Returns:
            报告内容
        """
        from src.analysis.stock import StockAnalyzer

        if llm_suggestion:
            analysis_result["suggestion"] = llm_suggestion

        analyzer = StockAnalyzer()
        report = analyzer.generate_report(analysis_result)

        if output_file:
            self._save_report(report, output_file)

        return report

    def _save_report(self, report: str, filename: str):
        """
        保存报告到文件

        Args:
            report: 报告内容
            filename: 文件名
        """
        file_path = self.output_dir / filename
        file_path.parent.mkdir(parents=True, exist_ok=True)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(report)

        logger.info(f"报告已保存: {file_path}")

    def generate_summary_report(
        self,
        position_result: Optional[Dict[str, Any]] = None,
        market_result: Optional[Dict[str, Any]] = None,
        stock_results: Optional[List[Dict[str, Any]]] = None,
        output_file: Optional[str] = None
    ) -> str:
        """
        生成综合摘要报告

        Args:
            position_result: 持仓分析结果
            market_result: 市场分析结果
            stock_results: 个股分析结果列表
            output_file: 输出文件名

        Returns:
            报告内容
        """
        report = f"""# 投资分析日报

## 日期：{datetime.now().strftime("%Y-%m-%d")}

"""

        # 市场概况
        if market_result:
            report += """## 一、市场概况

"""
            technical = market_result.get("technical", {})
            for code, data in list(technical.items())[:3]:
                report += f"- {data.get('code', code)}：{data.get('close', 'N/A')} ({data.get('change_pct', 0):.2f}%)\n"

            capital = market_result.get("capital_flow", {})
            report += f"\n{capital.get('summary', '')}\n"

        # 持仓概况
        if position_result:
            summary = position_result.get("summary", {})
            report += f"""
## 二、持仓概况

- 总市值：{summary.get('total_market_value', 0):,.0f}元
- 总盈亏：{summary.get('total_profit', 0):,.0f}元
- 总收益率：{summary.get('total_return', 0):.2%}

"""

        # 个股分析
        if stock_results:
            report += """## 三、个股分析

"""
            for stock in stock_results:
                score = stock.get("score", {})
                report += f"- {stock.get('name', stock.get('code'))}：评分{score.get('overall_score', 0):.0f}分，{score.get('rating', 'neutral')}\n"

        report += f"""
---

*报告生成时间：{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}*
*本报告由系统自动生成，仅供参考，不构成投资建议。*
"""

        if output_file:
            self._save_report(report, output_file)

        return report