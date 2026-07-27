"""
CSMAR数据整合脚本
将多个数据源整合为一个完整的数据集

数据源说明：
- TRD_FwardQuotation: 开盘价、收盘价、成交量、成交额、换手率、流通股本
- TRD_Dalyr: 最高价、最低价、涨跌幅
- TRD_Dalyr1: 最高价、最低价、涨跌幅（同TRD_Dalyr，可能时间段不同）
- STK_MKT_DALYR: PE、PB估值数据
"""

import pandas as pd
import numpy as np
from pathlib import Path
import os
from datetime import datetime
import warnings

warnings.filterwarnings('ignore')


class CSMARDataIntegrator:
    """CSMAR数据整合器"""

    # 日期过滤：只保留此日期之后的数据
    FILTER_DATE = "2024-03-20"

    def __init__(self, data_dir: str = "./data"):
        self.data_dir = Path(data_dir)
        self.raw_dir = self.data_dir / "raw"
        self.output_dir = self.data_dir / "integrated"
        self.output_dir.mkdir(exist_ok=True)

    def find_folder_by_keyword(self, keyword: str) -> Path:
        """
        在raw目录中查找包含关键词的文件夹
        支持带编号的文件夹名称，如：日个股回报率文件181222984(仅供西南财经大学使用)
        """
        if not self.raw_dir.exists():
            return None

        # 按修改时间排序，优先返回最新的文件夹
        matching_folders = []
        for folder in self.raw_dir.iterdir():
            if folder.is_dir() and keyword in folder.name:
                matching_folders.append(folder)

        if not matching_folders:
            return None

        # 按文件夹编号排序（编号越大越新）
        matching_folders.sort(key=lambda x: self._extract_folder_number(x), reverse=True)
        return matching_folders

    def _extract_folder_number(self, folder: Path) -> int:
        """从文件夹名称中提取编号"""
        import re
        match = re.search(r'(\d{9})', folder.name)
        if match:
            return int(match.group(1))
        return 0

    def load_excel_files(self, folder_name: str) -> pd.DataFrame:
        """
        加载文件夹下的所有Excel文件并合并
        现在支持带编号的文件夹名匹配
        """
        # 先尝试直接路径（兼容旧格式）
        folder_path = self.data_dir / folder_name
        if folder_path.exists():
            return self._load_from_folder(folder_path)

        # 再尝试在raw目录中按关键词查找
        keyword_map = {
            'TRD_FwardQuotation': '股票历史日行情',
            'TRD_Dalyr': '日个股回报率',
            'TRD_Dalyr1': '日个股回报率',
            'STK_MKT_DALYR': '个股日交易衍生指标',
        }

        keyword = keyword_map.get(folder_name, folder_name)
        matching_folders = self.find_folder_by_keyword(keyword)

        if matching_folders:
            # 加载所有匹配的文件夹（合并新旧数据）
            all_dfs = []
            for folder in matching_folders:
                df = self._load_from_folder(folder)
                if not df.empty:
                    all_dfs.append(df)

            if all_dfs:
                combined = pd.concat(all_dfs, ignore_index=True)
                print(f"  从{len(matching_folders)}个文件夹合并数据，总行数: {len(combined)}")
                return combined

        print(f"文件夹不存在: {folder_name}")
        return pd.DataFrame()

    def _load_from_folder(self, folder_path: Path) -> pd.DataFrame:
        """从指定文件夹加载Excel文件"""
        if not folder_path.exists():
            print(f"文件夹不存在: {folder_path}")
            return pd.DataFrame()

        # 获取所有xlsx文件
        xlsx_files = list(folder_path.glob("*.xlsx"))
        xlsx_files = [f for f in xlsx_files if not f.name.startswith('~')]

        if not xlsx_files:
            print(f"未找到Excel文件: {folder_path}")
            return pd.DataFrame()

        print(f"\n加载 {folder_path.name}...")
        print(f"  文件数量: {len(xlsx_files)}")

        dfs = []
        for file in xlsx_files:
            try:
                df = pd.read_excel(file)
                # 跳过可能的描述行（第一行是中文描述）
                if df.iloc[0].astype(str).str.contains('证券代码|交易日期').any():
                    df = df.iloc[1:].reset_index(drop=True)

                dfs.append(df)
                print(f"  已加载: {file.name} ({len(df)} 行)")
            except Exception as e:
                print(f"  加载失败 {file.name}: {e}")

        if not dfs:
            return pd.DataFrame()

        # 合并所有数据
        combined = pd.concat(dfs, ignore_index=True)
        print(f"  合并后总行数: {len(combined)}")

        return combined

    def process_trd_fwardquotation(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        处理 TRD_FwardQuotation 数据（主力数据源）
        包含：开盘价、收盘价、成交量、成交额、换手率、流通股本
        """
        df = df.copy()

        # 重命名列
        df.columns = df.columns.str.lower()
        rename_map = {
            'tradingdate': 'trade_date',
            'symbol': 'symbol',
            'shortname': 'name',
            'openprice': 'open',
            'closeprice': 'close',
            'volume': 'volume',
            'amount': 'amount',
            'changeratio': 'pct_change',
            'circulatedshare': 'circ_share',
            'turnoverrate1': 'turnover_rate',
        }
        df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})

        # 标准化
        df = self._standardize(df)

        return df

    def process_trd_dalyr(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        处理 TRD_Dalyr / TRD_Dalyr1 数据
        包含：最高价、最低价、涨跌幅
        """
        df = df.copy()

        # 重命名列
        df.columns = df.columns.str.lower()
        rename_map = {
            'trddt': 'trade_date',
            'stkcd': 'symbol',
            'hiprc': 'high',
            'loprc': 'low',
            'changeratio': 'pct_change',
        }
        df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})

        # 标准化
        df = self._standardize(df)

        return df

    def process_stk_mkt_dalyr(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        处理 STK_MKT_DALYR 数据
        包含：PE、PB估值数据
        """
        df = df.copy()

        # 重命名列
        df.columns = df.columns.str.lower()
        rename_map = {
            'tradingdate': 'trade_date',
            'symbol': 'symbol',
            'shortname': 'name',
            'pe': 'pe',
            'pb': 'pb',
        }
        df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})

        # 标准化
        df = self._standardize(df)

        return df

    def _standardize(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        标准化数据
        """
        # 转换日期格式
        if 'trade_date' in df.columns:
            df['trade_date'] = pd.to_datetime(df['trade_date'], errors='coerce')

        # 转换股票代码为字符串（补零到6位）
        if 'symbol' in df.columns:
            df['symbol'] = df['symbol'].astype(str).str.zfill(6)

        # 删除日期为空的行
        df = df.dropna(subset=['trade_date'])

        # 过滤日期
        if self.FILTER_DATE:
            filter_dt = pd.Timestamp(self.FILTER_DATE)
            df = df[df['trade_date'] >= filter_dt]

        # 删除重复行
        df = df.drop_duplicates(subset=['trade_date', 'symbol'], keep='last')

        # 按日期和代码排序
        df = df.sort_values(['symbol', 'trade_date']).reset_index(drop=True)

        return df

    def integrate_data(self):
        """
        整合所有数据源
        """
        print("=" * 60)
        print("CSMAR数据整合开始")
        print(f"日期过滤: >= {self.FILTER_DATE}")
        print("=" * 60)

        # 1. 加载主力数据（开收量额换手）
        print("\n[1/3] 加载行情数据 (TRD_FwardQuotation)...")
        df_main = self.load_excel_files("TRD_FwardQuotation")
        if df_main.empty:
            print("错误：主数据源为空")
            return None
        df_main = self.process_trd_fwardquotation(df_main)
        print(f"  处理后行数: {len(df_main):,}")

        # 2. 加载高低价数据
        print("\n[2/3] 加载高低价数据 (TRD_Dalyr + TRD_Dalyr1)...")
        df_highlow_1 = self.load_excel_files("TRD_Dalyr")
        df_highlow_2 = self.load_excel_files("TRD_Dalyr1")

        df_highlow = pd.DataFrame()
        if not df_highlow_1.empty:
            df_highlow_1 = self.process_trd_dalyr(df_highlow_1)
            df_highlow = df_highlow_1
        if not df_highlow_2.empty:
            df_highlow_2 = self.process_trd_dalyr(df_highlow_2)
            if df_highlow.empty:
                df_highlow = df_highlow_2
            else:
                df_highlow = pd.concat([df_highlow, df_highlow_2], ignore_index=True)
                df_highlow = df_highlow.drop_duplicates(subset=['trade_date', 'symbol'], keep='last')

        print(f"  高低价数据处理后行数: {len(df_highlow):,}")

        # 3. 加载PE/PB数据
        print("\n[3/3] 加载估值数据 (STK_MKT_DALYR)...")
        df_pepb = self.load_excel_files("STK_MKT_DALYR")
        if not df_pepb.empty:
            df_pepb = self.process_stk_mkt_dalyr(df_pepb)
            print(f"  PE/PB数据处理后行数: {len(df_pepb):,}")

        # 开始合并数据
        print("\n" + "=" * 60)
        print("开始合并数据...")
        print("=" * 60)

        # 以 df_main 为主表
        cols_to_keep = ['trade_date', 'symbol', 'name', 'open', 'close',
                        'volume', 'amount', 'pct_change', 'circ_share', 'turnover_rate']
        main_df = df_main[[c for c in cols_to_keep if c in df_main.columns]].copy()

        # 合并高低价
        if not df_highlow.empty:
            highlow_cols = ['trade_date', 'symbol', 'high', 'low']
            df_highlow_subset = df_highlow[[c for c in highlow_cols if c in df_highlow.columns]].copy()
            df_highlow_subset = df_highlow_subset.drop_duplicates(subset=['trade_date', 'symbol'])
            main_df = main_df.merge(df_highlow_subset, on=['trade_date', 'symbol'], how='left')
            print(f"  合并高低价后: {len(main_df):,} 行")

        # 合并PE/PB
        if not df_pepb.empty:
            pepb_cols = ['trade_date', 'symbol', 'pe', 'pb']
            df_pepb_subset = df_pepb[[c for c in pepb_cols if c in df_pepb.columns]].copy()
            df_pepb_subset = df_pepb_subset.drop_duplicates(subset=['trade_date', 'symbol'])
            main_df = main_df.merge(df_pepb_subset, on=['trade_date', 'symbol'], how='left')
            print(f"  合并PE/PB后: {len(main_df):,} 行")

        # 清理最终数据
        print("\n清理最终数据...")

        # 转换数值列
        numeric_cols = ['open', 'high', 'low', 'close', 'volume', 'amount',
                        'pct_change', 'circ_share', 'turnover_rate', 'pe', 'pb']
        for col in numeric_cols:
            if col in main_df.columns:
                main_df[col] = pd.to_numeric(main_df[col], errors='coerce')

        # 删除重复行
        main_df = main_df.drop_duplicates(subset=['trade_date', 'symbol'], keep='last')
        main_df = main_df.sort_values(['symbol', 'trade_date']).reset_index(drop=True)

        # 保存数据
        print("\n保存整合后的数据...")

        # 保存为Parquet格式（更高效）
        output_parquet = self.output_dir / "stock_daily_integrated.parquet"
        main_df.to_parquet(output_parquet, index=False)
        print(f"  已保存: {output_parquet}")

        # 同时保存为CSV格式（便于查看）
        output_csv = self.output_dir / "stock_daily_integrated.csv"
        main_df.to_csv(output_csv, index=False, encoding='utf-8-sig')
        print(f"  已保存: {output_csv}")

        # 输出统计信息
        print("\n" + "=" * 60)
        print("整合完成！数据统计")
        print("=" * 60)
        print(f"总记录数: {len(main_df):,}")
        print(f"股票数量: {main_df['symbol'].nunique():,}")
        print(f"日期范围: {main_df['trade_date'].min()} 至 {main_df['trade_date'].max()}")
        print(f"\n列名: {list(main_df.columns)}")

        # 显示缺失值统计
        print("\n各列缺失值统计:")
        for col in main_df.columns:
            missing = main_df[col].isna().sum()
            pct = missing / len(main_df) * 100
            print(f"  {col}: {missing:,} ({pct:.2f}%)")

        # 显示数据样例
        print("\n数据样例（前5行）:")
        print(main_df.head().to_string())

        # 保存数据概览
        self._save_summary(main_df)

        return main_df

    def _save_summary(self, df: pd.DataFrame):
        """
        保存数据概览报告
        """
        summary_path = self.output_dir / "data_summary.txt"

        with open(summary_path, 'w', encoding='utf-8') as f:
            f.write("=" * 60 + "\n")
            f.write("CSMAR整合数据概览\n")
            f.write(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 60 + "\n\n")

            f.write(f"总记录数: {len(df):,}\n")
            f.write(f"股票数量: {df['symbol'].nunique():,}\n")
            f.write(f"日期范围: {df['trade_date'].min()} 至 {df['trade_date'].max()}\n\n")

            f.write("字段说明:\n")
            f.write("-" * 40 + "\n")
            field_desc = {
                'trade_date': '交易日期',
                'symbol': '股票代码',
                'name': '股票名称',
                'open': '开盘价',
                'high': '最高价',
                'low': '最低价',
                'close': '收盘价',
                'volume': '成交量（股）',
                'amount': '成交额（元）',
                'pct_change': '涨跌幅',
                'circ_share': '流通股本',
                'turnover_rate': '换手率',
                'pe': '市盈率',
                'pb': '市净率',
            }
            for col in df.columns:
                desc = field_desc.get(col, col)
                non_null = len(df) - df[col].isna().sum()
                f.write(f"  {col}: {desc} ({non_null:,} 非空值)\n")

            f.write("\n" + "=" * 60 + "\n")
            f.write("数据样例（前10行）:\n")
            f.write(df.head(10).to_string())

        print(f"  已保存数据概览: {summary_path}")


def main():
    """主函数"""
    integrator = CSMARDataIntegrator(data_dir="./data")
    df = integrator.integrate_data()

    if df is not None:
        print("\n" + "=" * 60)
        print("数据整合成功完成！")
        print("=" * 60)


if __name__ == "__main__":
    main()