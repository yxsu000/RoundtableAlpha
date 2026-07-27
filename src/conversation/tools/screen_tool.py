# -*- coding: utf-8 -*-
"""
选股筛选工具

根据策略或条件筛选股票
"""

from typing import Dict, Any, Optional, List
from datetime import datetime
import pandas as pd

from src.conversation.tools.base import BaseTool, ToolResult
from src.analysis.strategies.base import BaseStrategy
from src.analysis.strategies.value_strategy import ValueStrategy, LowPEStrategy, LowPBStrategy
from src.analysis.strategies.trend_strategy import TrendStrategy, MAStrategy, MACDStrategy
from src.analysis.strategies.growth_strategy import GrowthStrategy
from src.analysis.strategies.screener import StockScreener, CombinedStrategy
from src.utils.logger import get_logger

logger = get_logger(__name__)


class ScreenStocksTool(BaseTool):
    """
    选股筛选工具

    支持多种选股策略：
    - 价值策略：低PE、低PB、高股息
    - 趋势策略：均线多头、MACD金叉
    - 综合策略：多维度综合评分
    """

    # 策略映射
    STRATEGY_MAP = {
        "value": ("价值策略", ValueStrategy),
        "low_pe": ("低PE策略", LowPEStrategy),
        "low_pb": ("低PB策略", LowPBStrategy),
        "trend": ("趋势策略", TrendStrategy),
        "ma": ("均线策略", MAStrategy),
        "macd": ("MACD策略", MACDStrategy),
        "growth": ("成长策略", GrowthStrategy),
        "combined": ("综合策略", CombinedStrategy),
    }

    def __init__(self, adapter: Any, llm_client=None):
        """
        初始化工具

        Args:
            adapter: 数据适配器
            llm_client: LLM客户端（用于板块筛选）
        """
        self.adapter = adapter
        self.screener = StockScreener(adapter)
        self.llm = llm_client

    @property
    def name(self) -> str:
        return "screen_stocks"

    @property
    def description(self) -> str:
        return """根据策略或条件筛选股票。
支持策略：
- value: 价值策略（低PE、低PB）
- trend: 趋势策略（均线多头、MACD金叉）
- combined: 综合策略（多维度评分）

也可以指定自定义筛选条件如PE范围、PB范围等。"""

    @property
    def parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "strategy": {
                    "type": "string",
                    "enum": list(self.STRATEGY_MAP.keys()),
                    "default": "combined",
                    "description": "选股策略类型"
                },
                "sector": {
                    "type": "string",
                    "description": "板块名称，如银行、电力、医药、白酒等"
                },
                "pe_max": {
                    "type": "number",
                    "description": "PE上限"
                },
                "pb_max": {
                    "type": "number",
                    "description": "PB上限"
                },
                "top_n": {
                    "type": "integer",
                    "default": 10,
                    "description": "返回股票数量"
                }
            }
        }

    @property
    def triggers(self) -> list:
        return ["选股", "筛选", "找股票", "低估值", "强势股", "帮我找", "推荐股票", "哪些股票"]

    def execute(
        self,
        strategy: str = "combined",
        sector: Optional[str] = None,
        pe_max: Optional[float] = None,
        pb_max: Optional[float] = None,
        top_n: int = 10
    ) -> ToolResult:
        """
        执行选股筛选

        Args:
            strategy: 策略类型
            sector: 板块名称（如银行、电力等）
            pe_max: PE上限
            pb_max: PB上限
            top_n: 返回数量

        Returns:
            筛选结果
        """
        try:
            logger.info(f"开始选股筛选: 策略={strategy}, 板块={sector}, PE<={pe_max}, PB<={pb_max}")

            # 获取市场数据
            market_data = self._get_market_data()
            if market_data.empty:
                return ToolResult(success=False, message="无法获取市场数据")

            # 创建策略实例
            strategy_instance = self._create_strategy(strategy, pe_max, pb_max)

            # 执行筛选
            result = self.screener.screen(strategy_instance, market_data)

            if result.empty:
                return ToolResult(
                    success=True,
                    display_text="未找到符合条件的股票，建议放宽筛选条件。"
                )

            # 如果指定了板块，使用LLM过滤
            if sector and self.llm:
                result = self._filter_by_sector(result, sector)
                if result.empty:
                    return ToolResult(
                        success=True,
                        display_text=f"在【{sector}板块】中未找到符合条件的股票。"
                    )

            # 格式化输出
            result = result.head(top_n)
            display_text = self._format_result(result, strategy, sector)

            # 上下文更新
            stocks_list = self._extract_stocks_list(result)
            context_update = {
                "screen_result": {
                    "strategy": strategy,
                    "sector": sector,
                    "conditions": {"pe_max": pe_max, "pb_max": pb_max},
                    "stocks": stocks_list,
                    "timestamp": datetime.now().isoformat()
                }
            }

            return ToolResult(
                success=True,
                data=result,
                display_text=display_text,
                context_update=context_update
            )

        except Exception as e:
            logger.error(f"选股失败: {e}")
            return ToolResult(success=False, message=f"选股过程中出错: {str(e)}")

    def _get_market_data(self) -> pd.DataFrame:
        """获取市场数据"""
        try:
            # 获取最新交易日的数据
            latest_date = self.adapter.get_latest_trading_date()
            market_data = self.adapter.get_market_daily(date=latest_date)
            return market_data
        except Exception as e:
            logger.error(f"获取市场数据失败: {e}")
            return pd.DataFrame()

    def _create_strategy(
        self,
        strategy: str,
        pe_max: Optional[float],
        pb_max: Optional[float]
    ) -> BaseStrategy:
        """创建策略实例"""
        strategy_name, strategy_class = self.STRATEGY_MAP.get(
            strategy, ("综合策略", CombinedStrategy)
        )

        # 根据策略类型和条件创建实例
        if strategy == "value" and (pe_max or pb_max):
            return ValueStrategy(
                pe_max=pe_max or 20,
                pb_max=pb_max or 2.0
            )
        elif strategy == "low_pe" and pe_max:
            return LowPEStrategy(pe_max=pe_max)
        elif strategy == "low_pb" and pb_max:
            return LowPBStrategy(pb_max=pb_max)
        else:
            return strategy_class()

    def _format_result(self, result: "pd.DataFrame", strategy: str, sector: str = None) -> str:
        """格式化筛选结果"""
        lines = []

        strategy_name = self.STRATEGY_MAP.get(strategy, ("综合策略",))[0]

        if sector:
            lines.append(f"[SCREEN] {sector}板块 {strategy_name}筛选结果")
        else:
            lines.append(f"[SCREEN] {strategy_name}筛选结果")
        lines.append("=" * 60)
        lines.append(f"共筛选出 {len(result)} 只股票\n")

        for i, (idx, row) in enumerate(result.iterrows(), 1):
            name = row.get("name", "")
            code = row.get("symbol", idx)
            score = row.get("strategy_score", row.get("combined_score", 0))

            # 基本信息
            close = row.get("close", 0)
            pe = row.get("pe", "N/A")
            pb = row.get("pb", "N/A")
            pct_change = row.get("pct_change", 0)

            # 格式化输出
            pe_str = f"{pe:.1f}" if isinstance(pe, (int, float)) else str(pe)
            pb_str = f"{pb:.2f}" if isinstance(pb, (int, float)) else str(pb)

            lines.append(f"{i}. {name}({code})")
            lines.append(f"   价格: {close:.2f}元 | 涨跌: {pct_change*100:+.2f}%")
            lines.append(f"   PE: {pe_str} | PB: {pb_str}")
            if score:
                lines.append(f"   评分: {score:.1f}分")
            lines.append("")

        lines.append("-" * 60)
        lines.append("提示: 输入序号可查看详细分析，如 '详细分析第1只'")

        return "\n".join(lines)

    def _extract_stocks_list(self, result: "pd.DataFrame") -> List[Dict]:
        """提取股票列表"""
        stocks = []
        for idx, row in result.iterrows():
            stocks.append({
                "code": row.get("symbol", idx),
                "name": row.get("name", ""),
                "score": row.get("strategy_score", row.get("combined_score", 0))
            })
        return stocks

    # 本地板块映射（作为LLM失败的备用方案）
    SECTOR_STOCKS = {
        "银行": ["平安银行", "招商银行", "兴业银行", "浦发银行", "民生银行", "工商银行",
                 "建设银行", "农业银行", "中国银行", "交通银行", "华夏银行", "北京银行",
                 "南京银行", "宁波银行", "中信银行", "光大银行", "浦发银行", "贵阳银行"],
        "电力": ["长江电力", "华能国际", "国电电力", "大唐发电", "华电国际", "浙能电力",
                 "申能股份", "粤电力A", "广州发展", "川投能源", "国投电力", "桂冠电力",
                 "湖北能源", "甘肃能源", "内蒙华电", "京能电力", "建投能源"],
        "医药": ["恒瑞医药", "云南白药", "片仔癀", "药明康德", "康美药业", "复星医药",
                 "华东医药", "同仁堂", "白云山", "华北制药", "天士力", "以岭药业"],
        "白酒": ["贵州茅台", "五粮液", "泸州老窖", "洋河股份", "山西汾酒", "古井贡酒",
                 "今世缘", "迎驾贡酒", "口子窖", "水井坊", "舍得酒业", "酒鬼酒"],
        "新能源": ["宁德时代", "比亚迪", "隆基绿能", "通威股份", "阳光电源", "天合光能",
                   "晶澳科技", "晶科能源", "锦浪科技", "固德威", "德业股份", "禾迈股份"],
        "半导体": ["中芯国际", "北方华创", "韦尔股份", "兆易创新", "紫光国微", "澜起科技",
                   "寒武纪", "海光信息", "龙芯中科", "复旦微电", "中微公司", "拓荆科技"],
        "地产": ["万科A", "保利发展", "招商蛇口", "金地集团", "新城控股", "龙湖集团",
                 "华润置地", "中国海外发展", "碧桂园", "融创中国"],
        "保险": ["中国平安", "中国人寿", "中国太保", "新华保险", "中国人保", "中国太平"],
        "证券": ["中信证券", "海通证券", "国泰君安", "华泰证券", "招商证券", "东方证券",
                 "广发证券", "中金公司", "中国银河", "申万宏源", "光大证券", "兴业证券"],
        "汽车": ["比亚迪", "长城汽车", "上汽集团", "广汽集团", "长安汽车", "吉利汽车",
                 "理想汽车", "蔚来", "小鹏汽车", "赛力斯", "江淮汽车", "一汽解放"],
        "煤炭": ["中国神华", "陕西煤业", "兖矿能源", "中煤能源", "潞安环能", "山西焦煤",
                 "淮北矿业", "平煤股份", "冀中能源", "兰花科创"],
        "石油": ["中国石油", "中国石化", "中海油", "荣盛石化", "恒力石化", "东方盛虹"],
        "钢铁": ["宝钢股份", "河钢股份", "鞍钢股份", "马钢股份", "太钢不锈", "华菱钢铁",
                 "首钢股份", "山东钢铁", "包钢股份", "新钢股份"],
        "有色": ["紫金矿业", "中国铝业", "江西铜业", "铜陵有色", "云南铜业", "洛阳钼业",
                 "华友钴业", "天齐锂业", "赣锋锂业", "北方稀土", "盛和资源"],
    }

    def _filter_by_sector(self, result: "pd.DataFrame", sector: str) -> "pd.DataFrame":
        """
        使用LLM过滤指定板块的股票

        Args:
            result: 筛选结果DataFrame
            sector: 板块名称

        Returns:
            过滤后的DataFrame
        """
        if result.empty or not sector:
            return result

        # 首先尝试使用本地映射进行过滤
        local_result = self._filter_by_local_mapping(result, sector)

        # 如果本地映射找到结果，直接返回
        if not local_result.empty:
            return local_result

        # 如果本地映射没有结果，且LLM可用，尝试LLM过滤
        if self.llm:
            try:
                return self._filter_by_llm(result, sector)
            except Exception as e:
                logger.error(f"LLM板块筛选失败: {e}")

        # 都失败时返回空结果（而不是未过滤的结果）
        logger.warning(f"板块筛选失败，未找到【{sector}板块】的股票")
        return result.iloc[0:0]

    def _filter_by_local_mapping(self, result: "pd.DataFrame", sector: str) -> "pd.DataFrame":
        """使用本地映射过滤板块股票"""
        if sector not in self.SECTOR_STOCKS:
            return result.iloc[0:0]  # 返回空DataFrame

        sector_names = self.SECTOR_STOCKS[sector]
        filtered = result[result["name"].isin(sector_names)]

        if not filtered.empty:
            logger.info(f"本地映射板块筛选: {sector} -> 从 {len(result)} 只中筛选出 {len(filtered)} 只")

        return filtered

    def _filter_by_llm(self, result: "pd.DataFrame", sector: str) -> "pd.DataFrame":
        """使用LLM过滤板块股票"""
        # 获取更多候选股票（扩大到100只，避免遗漏）
        candidate_count = min(len(result), 100)
        candidates = result.head(candidate_count)

        # 构建股票列表
        stocks_info = []
        for _, row in candidates.iterrows():
            name = row.get("name", "")
            code = row.get("symbol", "")
            stocks_info.append(f"{name}({code})")

        # 调用LLM识别板块
        prompt = f"""请从以下股票中筛选出属于【{sector}板块】的股票。

股票列表：
{chr(10).join(stocks_info)}

要求：
1. 只输出属于该板块的股票名称（不含代码）
2. 每行一个股票名称
3. 不要输出任何解释或其他内容
4. 如果没有匹配的股票，输出"无"
"""

        response = self.llm.chat(prompt)
        logger.debug(f"LLM板块筛选响应: {response}")

        # 解析LLM响应
        sector_stocks = []
        for line in response.strip().split('\n'):
            line = line.strip()
            if line and line != "无":
                sector_stocks.append(line)

        if not sector_stocks or sector_stocks == ["无"]:
            logger.info(f"LLM未找到属于【{sector}板块】的股票")
            return result.iloc[0:0]

        # 过滤DataFrame
        filtered = candidates[candidates["name"].isin(sector_stocks)]
        logger.info(f"LLM板块筛选: {sector} -> 从 {len(candidates)} 只中筛选出 {len(filtered)} 只")

        return filtered