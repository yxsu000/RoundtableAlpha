"""
数据处理脚本

将 CSMAR 原始 Excel 数据：
1. 合并同一数据表的多个文件
2. 按年度分割（2024, 2025, 2026 YTD）
3. 保存为 Parquet 格式到 processed/
4. 生成合并文件到 merged/
"""

import pandas as pd
import os
import glob
from pathlib import Path
from datetime import datetime

# 目录配置
RAW_DIR = Path("data/raw")
PROCESSED_DIR = Path("data/processed")
MERGED_DIR = Path("data/merged")

# 确保输出目录存在
for year_dir in [PROCESSED_DIR / "2024", PROCESSED_DIR / "2025", PROCESSED_DIR / "2026"]:
    year_dir.mkdir(parents=True, exist_ok=True)
MERGED_DIR.mkdir(parents=True, exist_ok=True)


def load_and_combine_xlsx(pattern: str, date_col: str = None) -> pd.DataFrame:
    """
    加载并合并匹配模式的所有 Excel 文件

    Args:
        pattern: 文件匹配模式
        date_col: 日期列名（用于排序）

    Returns:
        合并后的 DataFrame
    """
    files = glob.glob(str(RAW_DIR / "**" / pattern), recursive=True)
    dfs = []

    for f in files:
        # 跳过描述文件和版权声明
        if f.endswith('[DES][xlsx].txt') or '版权声明' in f or f.startswith('~'):
            continue

        try:
            df = pd.read_excel(f)
            # 清理列名（去除空格）
            df.columns = [col.strip() if isinstance(col, str) else col for col in df.columns]
            dfs.append(df)
            print(f"  读取：{os.path.basename(f)} - {len(df):,} 行")
        except Exception as e:
            print(f"  跳过：{f} - {e}")

    if not dfs:
        return pd.DataFrame()

    # 合并所有数据
    combined = pd.concat(dfs, ignore_index=True)
    print(f"  合并后：{len(combined):,} 行")

    # 转换日期列
    if date_col and date_col in combined.columns:
        combined[date_col] = pd.to_datetime(combined[date_col], errors='coerce')
        combined = combined.dropna(subset=[date_col])
        combined = combined.sort_values(date_col).reset_index(drop=True)

    return combined


def save_by_year(df: pd.DataFrame, date_col: str, base_name: str, output_dir: Path):
    """
    按年度保存数据

    Args:
        df: 数据 DataFrame
        date_col: 日期列名
        base_name: 输出文件名前缀
        output_dir: 输出目录
    """
    if df.empty:
        print(f"  数据为空，跳过 {base_name}")
        return

    # 按年度分割
    df['year'] = df[date_col].dt.year

    for year in sorted(df['year'].unique()):
        year_df = df[df['year'] == year].copy()
        year_df = year_df.drop(columns=['year'])

        output_path = output_dir / f"{base_name}_{year}.parquet"
        year_df.to_parquet(output_path, index=False)
        print(f"  保存：{base_name}_{year}.parquet - {len(year_df):,} 行")

    # 清理临时列
    if 'year' in df.columns:
        df.drop(columns=['year'], inplace=True)

    return df


def create_merged_data(stock_df: pd.DataFrame, pe_pb_df: pd.DataFrame) -> pd.DataFrame:
    """
    创建整合数据（合并行情和估值数据）

    Args:
        stock_df: 行情数据
        pe_pb_df: PE/PB 估值数据

    Returns:
        整合后的 DataFrame
    """
    print("\n合并行情和估值数据...")

    # 标准化列名
    stock_df = stock_df.copy()
    pe_pb_df = pe_pb_df.copy()

    # 确保日期列名称一致
    if 'TradingDate' in stock_df.columns:
        stock_df = stock_df.rename(columns={'TradingDate': 'trade_date'})
    if 'Trddt' in stock_df.columns:
        stock_df = stock_df.rename(columns={'Trddt': 'trade_date'})

    if 'TradingDate' in pe_pb_df.columns:
        pe_pb_df = pe_pb_df.rename(columns={'TradingDate': 'trade_date'})

    # 标准化股票代码列
    if 'Symbol' in stock_df.columns:
        stock_df = stock_df.rename(columns={'Symbol': 'symbol'})
    if 'Stkcd' in stock_df.columns:
        stock_df = stock_df.rename(columns={'Stkcd': 'symbol'})
    if 'Symbol' in pe_pb_df.columns:
        pe_pb_df = pe_pb_df.rename(columns={'Symbol': 'symbol'})

    # 标准化其他列名
    column_mapping = {
        'ShortName': 'name',
        'OpenPrice': 'open',
        'ClosePrice': 'close',
        'HighPrice': 'high',
        'LowPrice': 'low',
        'Volume': 'volume',
        'Amount': 'amount',
        'ChangeRatio': 'pct_change',
        'CirculatedShare': 'circ_share',
        'TurnoverRate1': 'turnover_rate',
        'PE': 'pe',
        'PB': 'pb',
    }

    stock_df = stock_df.rename(columns={k: v for k, v in column_mapping.items() if k in stock_df.columns})
    pe_pb_df = pe_pb_df.rename(columns={k: v for k, v in column_mapping.items() if k in pe_pb_df.columns})

    # 选择需要的列
    stock_cols = ['trade_date', 'symbol', 'name', 'open', 'close', 'high', 'low',
                  'volume', 'amount', 'pct_change', 'circ_share', 'turnover_rate']
    pe_pb_cols = ['trade_date', 'symbol', 'pe', 'pb']

    stock_subset = stock_df[[c for c in stock_cols if c in stock_df.columns]].copy()
    pe_pb_subset = pe_pb_df[[c for c in pe_pb_cols if c in pe_pb_df.columns]].copy()

    # 合并数据
    merged = pd.merge(
        stock_subset,
        pe_pb_subset,
        on=['trade_date', 'symbol'],
        how='left'
    )

    print(f"  合并后记录数：{len(merged):,} 行")
    print(f"  股票数量：{merged['symbol'].nunique():,} 只")
    print(f"  PE 数据覆盖率：{merged['pe'].notna().sum() / len(merged) * 100:.1f}%")
    print(f"  PB 数据覆盖率：{merged['pb'].notna().sum() / len(merged) * 100:.1f}%")

    return merged


def main():
    print("=" * 60)
    print("CSMAR 数据处理脚本")
    print("=" * 60)
    print(f"开始时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

    # 1. 加载股票历史行情数据（前复权）
    print("1. 加载股票历史行情数据 (TRD_FwardQuotation)...")
    stock_df = load_and_combine_xlsx("TRD_FwardQuotation*.xlsx", "TradingDate")
    print(f"   总记录数：{len(stock_df):,} 行\n")

    # 2. 加载个股日交易衍生指标（PE/PB）
    print("2. 加载个股日交易衍生指标 (STK_MKT_DALYR)...")
    pe_pb_df = load_and_combine_xlsx("STK_MKT_DALYR*.xlsx", "TradingDate")
    print(f"   总记录数：{len(pe_pb_df):,} 行\n")

    # 3. 加载日个股回报率数据
    print("3. 加载日个股回报率数据 (TRD_Dalyr)...")
    returns_df = load_and_combine_xlsx("TRD_Dalyr*.xlsx", "Trddt")
    print(f"   总记录数：{len(returns_df):,} 行\n")

    # 4. 加载国际指数日行情数据
    print("4. 加载国际指数日行情数据 (IDX_Gidxtrd)...")
    index_df = load_and_combine_xlsx("IDX_Gidxtrd*.xlsx", "Trddt")
    print(f"   总记录数：{len(index_df):,} 行\n")

    # 5. 按年度保存数据
    print("\n" + "=" * 60)
    print("按年度保存数据")
    print("=" * 60)

    print("\n5.1 保存股票行情数据...")
    save_by_year(stock_df, "TradingDate", "stock_daily", PROCESSED_DIR)

    print("\n5.2 保存 PE/PB 估值数据...")
    save_by_year(pe_pb_df, "TradingDate", "valuation_daily", PROCESSED_DIR)

    print("\n5.3 保存日回报率数据...")
    save_by_year(returns_df, "Trddt", "returns_daily", PROCESSED_DIR)

    print("\n5.4 保存指数数据...")
    save_by_year(index_df, "Trddt", "index_daily", PROCESSED_DIR)

    # 6. 创建合并数据
    print("\n" + "=" * 60)
    print("生成合并数据")
    print("=" * 60)

    merged_df = create_merged_data(stock_df, pe_pb_df)

    # 保存全量合并数据
    merged_path = MERGED_DIR / "stock_daily_integrated.parquet"
    merged_df.to_parquet(merged_path, index=False)
    print(f"\n保存：{merged_path} - {len(merged_df):,} 行")

    # 保存近期数据（最近一年）
    if 'trade_date' in merged_df.columns:
        recent_cutoff = merged_df['trade_date'].max() - pd.Timedelta(days=365)
        recent_df = merged_df[merged_df['trade_date'] >= recent_cutoff].copy()
        recent_path = MERGED_DIR / "stock_recent.parquet"
        recent_df.to_parquet(recent_path, index=False)
        print(f"保存：{recent_path} - {len(recent_df):,} 行")

    # 7. 输出统计信息
    print("\n" + "=" * 60)
    print("数据处理完成统计")
    print("=" * 60)
    print(f"完成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"\n输出文件:")
    for f in sorted(PROCESSED_DIR.rglob("*.parquet")):
        print(f"  - {f.relative_to(PROCESSED_DIR.parent)}")
    for f in sorted(MERGED_DIR.rglob("*.parquet")):
        print(f"  - {f.relative_to(PROCESSED_DIR.parent)}")

    print("\n" + "=" * 60)
    print("数据处理完成!")
    print("=" * 60)


if __name__ == "__main__":
    main()
