"""
AKShare Parquet 持久化存储

将 AKShare 拉取的数据以 Parquet 格式持久化到本地，
作为 DuckDB 之外的轻量级文件缓存。
"""

from pathlib import Path
from typing import Optional

import pandas as pd

from src.utils.logger import get_logger

logger = get_logger(__name__)


class AkShareStorage:
    """AKShare 数据 Parquet 持久化"""

    def __init__(self, base_dir: str = "./data/akshare"):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def save_daily(self, code: str, df: pd.DataFrame) -> None:
        """保存个股日K数据"""
        if df.empty:
            return
        path = self.base_dir / "daily" / f"{code}.parquet"
        path.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(path, index=False)

    def load_daily(self, code: str) -> Optional[pd.DataFrame]:
        """加载个股日K数据"""
        path = self.base_dir / "daily" / f"{code}.parquet"
        if not path.exists():
            return None
        try:
            return pd.read_parquet(path)
        except Exception as e:
            logger.warning(f"读取 {path} 失败: {e}")
            return None

    def save_stock_list(self, df: pd.DataFrame) -> None:
        """保存股票列表"""
        if df.empty:
            return
        path = self.base_dir / "stock_list.parquet"
        df.to_parquet(path, index=False)

    def load_stock_list(self) -> Optional[pd.DataFrame]:
        """加载股票列表"""
        path = self.base_dir / "stock_list.parquet"
        if not path.exists():
            return None
        try:
            return pd.read_parquet(path)
        except Exception:
            return None

    def list_cached_codes(self) -> list:
        """列出已缓存的股票代码"""
        daily_dir = self.base_dir / "daily"
        if not daily_dir.exists():
            return []
        return [f.stem for f in daily_dir.glob("*.parquet")]
