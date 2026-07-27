# -*- coding: utf-8 -*-
"""快速测试 BaoStock 连接"""
import sys
import os
import time

if sys.platform == 'win32':
    os.system('chcp 65001 > nul')

print("=== BaoStock 连接测试 ===")
try:
    import baostock as bs

    # 登录
    print("正在登录...")
    start = time.time()
    lg = bs.login()
    elapsed = time.time() - start
    print(f"登录耗时: {elapsed:.2f}s")
    print(f"error_code: {lg.error_code}")
    print(f"error_msg: {lg.error_msg}")

    if lg.error_code == '0':
        print("登录成功!")

        # 测试查询
        print("\n查询 000001 日K数据...")
        start = time.time()
        rs = bs.query_history_k_data_plus(
            "sz.000001",
            "date,open,high,low,close,volume,amount,turnoverRatio",
            start_date="2026-07-01",
            end_date="2026-07-15",
            frequency="daily",
            adjustflag="3"
        )
        elapsed = time.time() - start
        print(f"查询耗时: {elapsed:.2f}s")
        print(f"error_code: {rs.error_code}")
        print(f"error_msg: {rs.error_msg}")

        data_list = []
        while rs.error_code == '0' and rs.next():
            data_list.append(rs.get_row_data())

        print(f"获取记录数: {len(data_list)}")
        if data_list:
            print(f"首行: {data_list[0]}")
            print(f"末行: {data_list[-1]}")
    else:
        print(f"登录失败: {lg.error_msg}")

    # 登出
    bs.logout()
    print("\n已登出")

except ImportError:
    print("baostock 未安装")
except Exception as e:
    print(f"异常: {type(e).__name__}: {e}")
