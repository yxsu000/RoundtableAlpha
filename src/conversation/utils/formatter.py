# -*- coding: utf-8 -*-
"""
结果格式化器

格式化工具执行结果
"""

from typing import Dict, Any, List, Optional
import pandas as pd


class ResultFormatter:
    """结果格式化器"""

    @staticmethod
    def format_table(
        data: pd.DataFrame,
        columns: Optional[List[str]] = None,
        max_rows: int = 20
    ) -> str:
        """
        格式化为表格

        Args:
            data: 数据
            columns: 要显示的列
            max_rows: 最大行数

        Returns:
            格式化后的表格文本
        """
        if data.empty:
            return "无数据"

        # 限制行数
        if len(data) > max_rows:
            data = data.head(max_rows)

        # 选择列
        if columns:
            available = [c for c in columns if c in data.columns]
            if available:
                data = data[available]

        # 格式化
        lines = []
        headers = data.columns.tolist()

        # 计算列宽
        widths = [len(str(h)) for h in headers]
        for col in headers:
            max_len = data[col].astype(str).str.len().max()
            widths[headers.index(col)] = max(widths[headers.index(col)], max_len)

        # 表头
        header_line = "| " + " | ".join(
            str(h).ljust(w) for h, w in zip(headers, widths)
        ) + " |"
        lines.append(header_line)
        lines.append("|" + "|".join("-" * (w + 2) for w in widths) + "|")

        # 数据行
        for _, row in data.iterrows():
            row_line = "| " + " | ".join(
                str(row[h])[:w].ljust(w) for h, w in zip(headers, widths)
            ) + " |"
            lines.append(row_line)

        return "\n".join(lines)

    @staticmethod
    def format_score(score: float) -> str:
        """格式化评分"""
        if score >= 80:
            return f"{score:.0f}分 (优秀) ⭐⭐⭐⭐⭐"
        elif score >= 60:
            return f"{score:.0f}分 (良好) ⭐⭐⭐⭐"
        elif score >= 40:
            return f"{score:.0f}分 (中等) ⭐⭐⭐"
        elif score >= 20:
            return f"{score:.0f}分 (较弱) ⭐⭐"
        else:
            return f"{score:.0f}分 (较差) ⭐"

    @staticmethod
    def format_change(pct_change: float) -> str:
        """格式化涨跌幅"""
        pct = pct_change * 100
        if pct > 0:
            return f"+{pct:.2f}% [UP]"
        elif pct < 0:
            return f"{pct:.2f}% [DOWN]"
        else:
            return f"{pct:.2f}%"

    @staticmethod
    def format_trend(trend: str) -> str:
        """格式化趋势"""
        trend_map = {
            "上涨": "[UP] 上涨",
            "下跌": "[DOWN] 下跌",
            "震荡": "[FLAT] 震荡",
            "强势上涨": "[UP] 强势上涨",
            "弱势下跌": "[DOWN] 弱势下跌",
        }
        return trend_map.get(trend, trend)

    @staticmethod
    def format_list(items: List[str], bullet: str = "•") -> str:
        """格式化列表"""
        return "\n".join(f"  {bullet} {item}" for item in items)

    @staticmethod
    def format_section(title: str, content: str, width: int = 50) -> str:
        """格式化章节"""
        lines = []
        lines.append(f"\n【{title}】")
        lines.append("-" * width)
        lines.append(content)
        return "\n".join(lines)