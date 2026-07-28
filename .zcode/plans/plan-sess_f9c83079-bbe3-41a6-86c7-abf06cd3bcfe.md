## 问题诊断

**根本原因：级联失败**

当用户输入 "深度分析华胜天成" 时，系统的处理链路如下：

1. ✅ 规则匹配正确识别 "深度分析" 关键词 → 路由到 `multi_agent_analyze`
2. ❌ `_extract_stock_code()` 提取代码失败：
   - 无6位数字 → 跳过
   - "华胜天成" 不在硬编码的 COMMON_STOCKS 映射中（仅~80只股票）→ 跳过
   - 调用 `resolver.resolve("华胜天成")` → 调用 `adapter.list_all_stocks()` → **数据仓返回空或异常** → 返回 None
3. ❌ code=None → `if code:` 失败 → 深度分析分支不返回结果
4. ❌ 最终落入 "unknown" → LLM fallback 返回 `{"code": "华胜天成"}`（原始名称）
5. 💥 原始名称传入 `_normalize_code()` → 抛出 ValueError

**核心设计缺陷：**
- 股票名称解析完全依赖：正则（仅6位数字）→ 硬编码映射（~80只）→ 数据适配器搜索（可能失败）
- LLM 明明已经被调用了（用于"验证"），却没有被用于最核心的任务：名称→代码的转换
- 当所有解析路径失败时，没有验证门控，原始名称直接流入下游工具

---

## 解决方案：LLM 驱动的统一意图解析

**核心思路：** 将 LLM 从"辅助验证"角色提升为"主解析器"，规则匹配降级为快速路径优化。

### 改动 1：在 `StockResolver` 中增加 LLM 解析能力

**文件：** `src/conversation/utils/stock_resolver.py`

- 为 `StockResolver` 注入 LLM 客户端引用
- 在 `resolve()` 方法中，当硬编码映射和适配器搜索都失败时，调用 LLM 询问股票代码
- 添加 prompt："请将以下股票名称转换为6位A股代码，如果不确定请返回 null"
- 对 LLM 返回的结果做 6 位数字校验

### 改动 2：重构 `_parse_intent` 为 LLM-first 架构

**文件：** `src/conversation/agent.py`

新的解析流程：
```
用户输入
  │
  ├─ 快速路径（规则匹配，零延迟）：
  │   ├─ 包含6位数字代码 → 直接路由（无需LLM）
  │   ├─ 精确命中 COMMON_STOCKS → 直接路由
  │   └─ 纯追问/市场概览等无需代码的意图 → 直接路由
  │
  └─ LLM 路径（所有其他情况）：
      └─ 一次 LLM 调用完成：意图识别 + 参数提取 + 股票代码解析
         输出格式：{"intent": "...", "tool": "...", "arguments": {"code": "600410", ...}}
```

关键改动：
- 删除现有的"规则匹配成功后再调 LLM 验证"的冗余逻辑（当前每次分析都调两次 LLM）
- 将 INTENT_PROMPT 增强：明确要求 LLM 输出6位数字代码，不要输出股票名称
- 添加**验证门控**：任何 tool 的 code 参数必须是6位数字，否则报错提示用户

### 改动 3：添加验证门控

**文件：** `src/conversation/agent.py` 的 `_execute_tool_from_intent` 方法

- 在调用任何工具之前，检查 arguments 中的 code 字段
- 如果不是6位数字，尝试通过 `resolver.resolve()` 做最后一次转换
- 如果仍然失败，返回友好错误信息："无法识别股票'XXX'，请提供6位代码或更精确的名称"

### 改动 4：增强 INTENT_PROMPT

- 在 prompt 中明确告知 LLM：code 字段必须是6位数字代码
- 提供示例：`"深度分析华胜天成" → {"intent": "analyze", "tool": "multi_agent_analyze", "arguments": {"code": "600410"}}`
- 告知 LLM 如果无法确定代码，返回 null 而不是名称

---

## 预期效果

| 场景 | 当前行为 | 改后行为 |
|------|---------|---------|
| "深度分析华胜天成" | ❌ ValueError | ✅ LLM 解析出 600410 |
| "分析000001" | ✅ 正常 | ✅ 快速路径，无LLM调用 |
| "看看茅台" | ✅ 硬编码命中 | ✅ 快速路径，无LLM调用 |
| "帮我分析一下那只新能源的股票" | ❌ 失败 | ✅ LLM 结合上下文理解 |
| "对比宁德和比亚迪" | ✅ 硬编码命中 | ✅ 快速路径 |

## 涉及文件

1. `src/conversation/utils/stock_resolver.py` — 增加 LLM 解析 fallback
2. `src/conversation/agent.py` — 重构 `_parse_intent`、增强 INTENT_PROMPT、添加验证门控
3. `src/conversation/agent.py` — 简化 LLM 调用逻辑（从2次减为最多1次）