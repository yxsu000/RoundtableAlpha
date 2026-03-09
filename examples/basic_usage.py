"""
示例代码
"""

from datetime import date

# 示例1：基本使用
def basic_usage():
    """基本使用示例"""
    from src.data.collectors.akshare import AkShareCollector
    from src.analysis.stock import StockAnalyzer

    # 创建数据采集器
    collector = AkShareCollector()

    # 获取股票日K数据
    df = collector.get_stock_daily(
        code="600519",
        start_date=date(2024, 1, 1),
        end_date=date(2024, 3, 31)
    )

    print(f"获取到 {len(df)} 条数据")

    # 获取股票信息
    info = collector.get_stock_info("600519")
    print(f"股票信息: {info}")

    # 分析股票
    analyzer = StockAnalyzer()
    result = analyzer.analyze(
        code="600519",
        daily_data=df,
        stock_info=info
    )

    print(f"综合评分: {result['score']['overall_score']}")


# 示例2：持仓复盘
def position_review():
    """持仓复盘示例"""
    from src.analysis.position import PositionAnalyzer
    from src.report import ReportGenerator

    # 定义持仓
    positions = [
        {
            "code": "600519",
            "name": "贵州茅台",
            "shares": 100,
            "cost": 1800.0,
            "current_price": 1900.0,
        },
        {
            "code": "000858",
            "name": "五粮液",
            "shares": 200,
            "cost": 150.0,
            "current_price": 160.0,
        },
    ]

    # 定义交易记录
    trades = [
        {
            "code": "600519",
            "name": "贵州茅台",
            "action": "buy",
            "shares": 100,
            "price": 1800.0,
            "date": date(2024, 1, 15),
            "fee": 10.0,
        },
        {
            "code": "000858",
            "name": "五粮液",
            "action": "buy",
            "shares": 200,
            "price": 150.0,
            "date": date(2024, 2, 1),
            "fee": 5.0,
        },
    ]

    # 执行分析
    analyzer = PositionAnalyzer()
    result = analyzer.analyze(
        positions=positions,
        trades=trades,
        period=(date(2024, 1, 1), date(2024, 3, 31))
    )

    # 生成报告
    generator = ReportGenerator()
    report = generator.generate_position_report(result)

    print(report)


# 示例3：大盘分析
def market_analysis():
    """大盘分析示例"""
    from src.data.collectors.akshare import AkShareCollector
    from src.analysis.market import MarketAnalyzer

    collector = AkShareCollector()
    analyzer = MarketAnalyzer()

    # 获取主要指数数据
    index_data = {}
    for index in ["000001", "399001", "399006"]:
        df = collector.get_index_daily(
            code=index,
            start_date=date(2024, 1, 1)
        )
        index_data[index] = df

    # 获取北向资金数据
    north_flow = collector.get_north_flow()

    # 执行分析
    result = analyzer.analyze(
        index_data=index_data,
        north_flow=north_flow
    )

    print(f"分析日期: {result['date']}")
    for code, data in result['technical'].items():
        print(f"{code}: 趋势={data['trend']}, 信号={data['signal']}")


# 示例4：使用LLM进行分析
def llm_analysis():
    """LLM分析示例"""
    from src.llm import PromptManager, OpenAIClient
    from src.config import config

    # 创建Prompt管理器
    pm = PromptManager()

    # 渲染持仓复盘Prompt
    prompt = pm.render(
        "position_review",
        position_summary="""
        - 贵州茅台(600519): 100股, 成本1800, 现价1900
        - 五粮液(000858): 200股, 成本150, 现价160
        """,
        trade_records="2024-01-15 买入贵州茅台 100股 @1800",
        market_environment="2024年Q1市场震荡上行，沪深300涨幅3.2%"
    )

    # 创建LLM客户端（需要配置API Key）
    llm_config = config.get("llm.openai", {})

    if llm_config.get("api_key"):
        client = OpenAIClient(
            api_key=llm_config["api_key"],
            model=llm_config.get("model", "gpt-4")
        )

        # 调用LLM
        response = client.chat_with_system(
            system_prompt="你是一位专业的A股投资顾问。",
            user_message=prompt
        )

        print(response)
    else:
        print("请先配置OpenAI API Key")


if __name__ == "__main__":
    print("=" * 50)
    print("示例1：基本使用")
    print("=" * 50)
    # basic_usage()  # 需要网络连接

    print("\n" + "=" * 50)
    print("示例2：持仓复盘")
    print("=" * 50)
    position_review()

    print("\n" + "=" * 50)
    print("示例3：大盘分析")
    print("=" * 50)
    # market_analysis()  # 需要网络连接

    print("\n" + "=" * 50)
    print("示例4：LLM分析")
    print("=" * 50)
    # llm_analysis()  # 需要配置API Key