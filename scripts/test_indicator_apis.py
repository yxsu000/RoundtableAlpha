# -*- coding: utf-8 -*-
"""快速测试 AKShare 可用的 PE/PB 接口"""
import sys
import os
import time

if sys.platform == 'win32':
    os.system('chcp 65001 > nul')

import akshare as ak

print(f"akshare version: {ak.__version__}")
print()

# Test 1: stock_zh_valuation_baidu (individual stock PE/PB)
print("=== Test: stock_zh_valuation_baidu ===")
try:
    start = time.time()
    df = ak.stock_zh_valuation_baidu(symbol="000001", indicator="\u5e02\u76c8\u7387(TTM)", period="\u8fd1\u4e00\u5e74")
    elapsed = time.time() - start
    print(f"OK: {len(df)} rows, {elapsed:.2f}s")
    print(f"Columns: {list(df.columns)}")
    print(df.tail(3).to_string())
except Exception as e:
    print(f"FAIL: {type(e).__name__}: {e}")

print()

# Test 2: stock_a_ttm_lyr (all A-share PE at once)
print("=== Test: stock_a_ttm_lyr (batch PE) ===")
try:
    start = time.time()
    df2 = ak.stock_a_ttm_lyr()
    elapsed2 = time.time() - start
    print(f"OK: {len(df2)} rows, {elapsed2:.2f}s")
    print(f"Columns: {list(df2.columns)}")
    print(df2.head(3).to_string())
except Exception as e:
    print(f"FAIL: {type(e).__name__}: {e}")

print()

# Test 3: stock_a_all_pb (all A-share PB at once)
print("=== Test: stock_a_all_pb (batch PB) ===")
try:
    start = time.time()
    df3 = ak.stock_a_all_pb()
    elapsed3 = time.time() - start
    print(f"OK: {len(df3)} rows, {elapsed3:.2f}s")
    print(f"Columns: {list(df3.columns)}")
    print(df3.head(3).to_string())
except Exception as e:
    print(f"FAIL: {type(e).__name__}: {e}")
