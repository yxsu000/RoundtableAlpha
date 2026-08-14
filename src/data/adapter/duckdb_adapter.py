"""
DuckDB 数仓适配器

从本地 DuckDB 仓库读取数据，实现 DataSourceProtocol 核心方法。
作为 UnifiedDataSource 的主路径。
"""

from datetime import date, datetime
from typing import Any, Dict, Optional, Tuple, Union

import pandas as pd

from src.data.warehouse.duckdb_client import DuckDBClient
from src.utils.logger import get_logger

logger = get_logger(__name__)


class DuckDBWarehouseAdapter:
    """DuckDB 数仓读取适配器"""

    def __init__(self, db_path: str = "./data/warehouse/stock.duckdb"):
        self.client = DuckDBClient(db_path)

    @property
    def available(self) -> bool:
        """检查数仓是否可用（文件存在且有数据）"""
        import os
        if not os.path.exists(self.client.db_path):
            return False
        try:
            count = self.client.table_count("dim_stock")
            return count > 0
        except Exception:
            return False

    def get_stock_daily(
        self,
        code: str,
        start_date: Optional[Union[str, date]] = None,
        end_date: Optional[Union[str, date]] = None,
    ) -> pd.DataFrame:
        """从数仓获取个股日K"""
        code = str(code).zfill(6)
        sql = "SELECT * FROM fact_stock_daily WHERE code = ?"
        params = [code]

        if start_date:
            sql += " AND date >= ?"
            params.append(str(start_date))
        if end_date:
            sql += " AND date <= ?"
            params.append(str(end_date))

        sql += " ORDER BY date"
        df = self.client.query_df(sql, params)

        if not df.empty:
            df["date"] = pd.to_datetime(df["date"])
        return df

    def get_index_daily(
        self,
        code: str,
        start_date: Optional[Union[str, date]] = None,
        end_date: Optional[Union[str, date]] = None,
    ) -> pd.DataFrame:
        """从数仓获取指数日K"""
        sql = "SELECT * FROM fact_index_daily WHERE code = ?"
        params = [code]

        if start_date:
            sql += " AND date >= ?"
            params.append(str(start_date))
        if end_date:
            sql += " AND date <= ?"
            params.append(str(end_date))

        sql += " ORDER BY date"
        df = self.client.query_df(sql, params)

        if not df.empty:
            df["date"] = pd.to_datetime(df["date"])
        return df

    def get_stock_info(self, code: str, date_: Any = None) -> Dict[str, Any]:
        """从 dim_stock 获取股票信息"""
        code = str(code).zfill(6)
        df = self.client.query_df(
            "SELECT * FROM dim_stock WHERE code = ?", [code]
        )
        if df.empty:
            return {"code": code}

        row = df.iloc[0]
        info = {
            "code": code,
            "name": row.get("name"),
            "exchange": row.get("exchange"),
            "industry": row.get("industry"),
            "list_date": row.get("list_date"),
            "status": row.get("status"),
            "total_market_cap": row.get("total_market_cap"),
        }

        # 尝试从估值表补充 PE/PB
        val_df = self.client.query_df(
            "SELECT pe, pb FROM fact_stock_valuation WHERE code = ? ORDER BY trade_date DESC LIMIT 1",
            [code],
        )
        if not val_df.empty:
            info["pe"] = val_df.iloc[0].get("pe")
            info["pb"] = val_df.iloc[0].get("pb")
        else:
            info["pe"] = None
            info["pb"] = None

        return info

    def get_latest_trading_date(self) -> Optional[date]:
        """获取数仓中最新交易日"""
        result = self.client.query_scalar(
            "SELECT MAX(date) FROM fact_stock_daily"
        )
        if result:
            if isinstance(result, str):
                return datetime.strptime(result, "%Y-%m-%d").date()
            return result
        return None

    def list_all_stocks(self) -> pd.DataFrame:
        """获取全部股票列表"""
        return self.client.query_df(
            "SELECT code, name, exchange, industry FROM dim_stock ORDER BY code"
        )

    def get_market_daily(self, target_date: Any = None) -> pd.DataFrame:
        """获取某日全市场行情"""
        if target_date is None:
            target_date = self.get_latest_trading_date()
        if target_date is None:
            return pd.DataFrame()

        df = self.client.query_df(
            """
            SELECT d.code, d.name, f.close, f.pct_change, f.volume, f.amount, f.turnover
            FROM fact_stock_daily f
            JOIN dim_stock d ON f.code = d.code
            WHERE f.date = ?
            ORDER BY f.pct_change DESC
            """,
            [str(target_date)],
        )
        return df

    def get_market_statistics(self, target_date: Any = None) -> Dict[str, Any]:
        """获取市场统计"""
        if target_date is None:
            target_date = self.get_latest_trading_date()
        if target_date is None:
            return {}

        df = self.client.query_df(
            """
            SELECT
                COUNT(*) as total_count,
                SUM(CASE WHEN pct_change > 0 THEN 1 ELSE 0 END) as up_count,
                SUM(CASE WHEN pct_change < 0 THEN 1 ELSE 0 END) as down_count,
                SUM(CASE WHEN pct_change = 0 THEN 1 ELSE 0 END) as flat_count,
                SUM(CASE WHEN pct_change >= 9.9 THEN 1 ELSE 0 END) as limit_up,
                SUM(CASE WHEN pct_change <= -9.9 THEN 1 ELSE 0 END) as limit_down,
                AVG(pct_change) as avg_pct_change,
                SUM(amount) as total_amount
            FROM fact_stock_daily
            WHERE date = ?
            """,
            [str(target_date)],
        )

        if df.empty:
            return {}

        row = df.iloc[0]
        total = int(row["total_count"]) if row["total_count"] else 0
        up = int(row["up_count"]) if row["up_count"] else 0
        down = int(row["down_count"]) if row["down_count"] else 0

        return {
            "total_count": total,
            "up_count": up,
            "down_count": down,
            "flat_count": int(row["flat_count"]) if row["flat_count"] else 0,
            "limit_up": int(row["limit_up"]) if row["limit_up"] else 0,
            "limit_down": int(row["limit_down"]) if row["limit_down"] else 0,
            "advance_decline_ratio": round(up / max(down, 1), 2),
            "avg_pct_change": round(float(row["avg_pct_change"]), 2) if row["avg_pct_change"] else 0,
            "total_amount": float(row["total_amount"]) if row["total_amount"] else 0,
            "date": str(target_date),
        }

    def get_date_range(self) -> Tuple[Optional[date], Optional[date]]:
        """获取数据日期范围"""
        result = self.client.query_df(
            "SELECT MIN(date) as min_date, MAX(date) as max_date FROM fact_stock_daily"
        )
        if result.empty:
            return (None, None)
        row = result.iloc[0]
        min_d = row["min_date"]
        max_d = row["max_date"]
        if isinstance(min_d, str):
            min_d = datetime.strptime(min_d, "%Y-%m-%d").date()
        if isinstance(max_d, str):
            max_d = datetime.strptime(max_d, "%Y-%m-%d").date()
        return (min_d, max_d)

    def close(self):
        """关闭连接"""
        self.client.close()
