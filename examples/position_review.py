"""
持仓复盘分析示例
"""

from datetime import date
from src.analysis.position import PositionAnalyzer
from src.report import ReportGenerator


def main():
    """持仓复盘主函数"""

    # 定义持仓数据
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
        {
            "code": "000333",
            "name": "美的集团",
            "shares": 500,
            "cost": 55.0,
            "current_price": 58.0,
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
        {
            "code": "000333",
            "name": "美的集团",
            "action": "buy",
            "shares": 500,
            "price": 55.0,
            "date": date(2024, 2, 15),
            "fee": 3.0,
        },
        {
            "code": "000858",
            "name": "五粮液",
            "action": "sell",
            "shares": 100,
            "price": 155.0,
            "date": date(2024, 3, 1),
            "fee": 3.0,
        },
    ]

    # 分析周期
    period = (date(2024, 1, 1), date(2024, 3, 31))

    # 创建分析器
    analyzer = PositionAnalyzer()

    # 执行分析
    print("正在执行持仓分析...")
    result = analyzer.analyze(
        positions=positions,
        trades=trades,
        period=period
    )

    # 打印摘要
    summary = result["summary"]
    print(f"\n{'='*50}")
    print("持仓复盘分析结果")
    print(f"{'='*50}")
    print(f"持仓数量: {summary['position_count']}只")
    print(f"总市值: {summary['total_market_value']:,.0f}元")
    print(f"总成本: {summary['total_cost']:,.0f}元")
    print(f"总盈亏: {summary['total_profit']:,.0f}元")
    print(f"总收益率: {summary['total_return']:.2%}")

    # 盈亏分析
    profit = result["profit_analysis"]
    print(f"\n盈利股票: {len(profit['winners'])}只")
    print(f"亏损股票: {len(profit['losers'])}只")

    # 交易统计
    trade = result["trade_analysis"]
    print(f"\n交易次数: {trade['trade_count']}次")
    print(f"买入金额: {trade['total_buy_amount']:,.0f}元")
    print(f"卖出金额: {trade['total_sell_amount']:,.0f}元")
    print(f"交易费用: {trade['total_fee']:,.0f}元")

    # 生成报告
    generator = ReportGenerator()
    report = generator.generate_position_report(
        analysis_result=result,
        output_file="position_review_report.md"
    )

    print(f"\n报告已保存到: position_review_report.md")
    print(f"\n{'='*50}")
    print("完整报告")
    print(f"{'='*50}")
    print(report)


if __name__ == "__main__":
    main()