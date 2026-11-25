# 深度分析实测问题清单（2026-11-24）

> 来源：模型切换到 DeepSeek `deepseek-flash` 后，对**中际旭创（300308）**跑两轮深度分析
> （多智能体全流程）暴露出的问题。
> 本文档供后续对话接手修改使用。
> 相关日志：`/tmp/deep_300308.log`（第一轮）、`/tmp/deep_300308_v2.log`（第二轮，均已清理或可能失效，复现方式见文末）

---

## 一、两轮结果对比（问题有多严重）

| | 第一轮 | 第二轮（修了窗口后） | 真实值 |
|---|---|---|---|
| 耗时 | 240.8s | 206.8s | — |
| 最终评级 | **减持**（仓位 10%） | **持有**（仓位 30%） | — |
| MACD 论述 | "DIF -44.64 < DEA -40.04，空头，柱 -9.21" | "零轴下金叉，柱 +8.86" | DIF **-71.99** > DEA **-76.42**，柱 **+8.86**（金叉） |
| MA60 | prompt 里是 `nan` | 693.60 | 693.60 |
| VWAP 论述 | — | "价格 417.00 **跌破** VWAP **482.56**" | VWAP **372.92**，价格在**上方** |
| 隐含 ROE | — | "约 27%" | **23.57**（2026-09-30 报告期） |

**第一轮的"减持"结论建立在一个被读反的 MACD 上**，方向与实际相反。
第二轮修正后评级从"减持"翻转为"持有"——同一只股票、同一天数据，只因指标窗口不同。

---

## 二、已修复（本轮已改，供核对）

### ✅ 1. 技术分析师取数窗口过短（根因）

**文件**：`src/agents/analysts/technical_analyst.py:118-124`、`src/agents/utils/analyst_tools.py:417`

**问题**：`get_technical_indicators(..., look_back_days=60)`，该参数是**自然日**，
60 自然日 ≈ 41 根 K 线。

后果：
- `MA60` 需要 60 根 → 直接是 `NaN`
- `MACD` 的 EMA(12/26/9) 远未收敛 → DIF 算成 **-66.88**，真实 **-71.99**

**已改**：两处调用 `60 → 250`（≈170 根 K 线，与趋势策略回溯窗口一致）；
`get_technical_indicators` 的默认值也改为 250，并在 docstring 里写明"是自然日不是交易日"。

**验证**：
```bash
python -c "
from src.data.unified_data_source import UnifiedDataSource
from src.agents.analysts.technical_analyst import TechnicalAnalyst
class C:
    model='x'
    def chat_with_system(self, system_prompt='', user_message='', **k):
        self.prompt=user_message; return '占位'
    def chat(self,*a,**k): return '占位'
ds=UnifiedDataSource(); c=C()
TechnicalAnalyst('技术分析师', c, ds).execute({'stock_code':'300308'})
print(c.prompt[c.prompt.find('MA60'):][:200])
"
# 期望：MA60：693.604  /  DIF：-71.99  /  信号：多头运行
```

### ✅ 2. SYSTEM_PROMPT 缺少数值引用约束

**文件**：`src/agents/analysts/technical_analyst.py:60-66`

**问题**：第一轮 prompt 里明确给了 `DIF -66.88 / DEA -69.26 / 信号：多头运行`，
模型却写成 `-44.64 / -40.04 / 空头`，把金叉读成死叉。

**已改**：在 `TECHNICAL_ANALYST.SYSTEM_PROMPT` 增加【数值引用规则】——
原样引用、禁止自行计算或改写、MACD 必须按 DIF 与 DEA 大小关系判断金叉死叉、
缺失值写"数据不足"不许推测填充。

**效果**：第二轮 MACD/均线/布林/KDJ/PE 全部与数据库一致。但**不能根治**（见 3.1）。

---

## 三、未修复

### 🔴 3.1 模型会改写乃至编造指标数值（最高优先级）

**现象**（两轮各出现一次，同一类问题）：

| 指标 | prompt 提供的值 | 报告里写的值 | 性质 |
|---|---|---|---|
| MACD DIF/DEA | -66.88 / -69.26 | -44.64 / -40.04 | 改写 |
| VWAP | 372.92，位置 "above" | 482.56，"跌破" | **编造 + 方向反了** |
| ROE | 23.57 | "约 27%" | 自行推算 |

**为什么危险**：这些数字不是装饰，是决策依据。第一轮正是因为 MACD 被读反，
最终评级从"持有"降为"减持"。

**涉及位置**：
- 技术分析师：`src/agents/analysts/technical_analyst.py`（数值来自 `_format_indicators`）
- 多空辩论 / 研究经理 / 交易员 / 组合经理：`src/agents/researchers/*`、`src/agents/trader/trader.py`、`src/agents/portfolio/portfolio_manager.py`
  —— 都在转述前面 agent 的数字，误差会被逐层放大

**建议方案**（按成本递增）：
1. **输出校验（推荐）**：分析完成后，把 prompt 里的关键指标（MA5/10/20/60、DIF、DEA、MACD柱、K/D/J、RSI、VWAP、PE、PB）与报告文本比对，命中不一致则：
   - 记 warning 并在报告末尾标注"存在数值偏差"
   - 或触发一次重试（temperature 更低）
2. **强制结构化**：让技术分析师先用 `chat_with_system_structured` 输出
   `{trend, macd_signal, key_levels, ...}`，数值字段由程序回填而非模型生成，
   模型只负责解读方向。
3. **提示层收敛**：在最终决策的 prompt 里再次强调"只允许引用给定快照中的数值"。

> 注：`src/conversation/tools/multi_agent_analyze_tool.py` 的多智能体路径与
> `src/analysis/llm/`（死代码）各有一份 context 实现，改的时候别改错副本。

### 🟡 3.2 K 线形态识别窗口仅 30 自然日

**文件**：`src/agents/analysts/technical_analyst.py:191`

```python
start_date = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
```

30 自然日 ≈ 20 根 K 线。形态识别（早晨之星、吞没、头肩等）通常需要更多历史来确认，
且"黄昏之星"这类组合形态在 20 根里可识别范围很窄。

**建议**：改为 90~120 自然日；或与指标窗口统一走同一个取数函数，避免两套窗口。

### 🟡 3.3 微博舆情接口报错

**文件**：`src/agents/utils/analyst_tools.py:1199`（`get_weibo_sentiment` 的 except 分支）

日志原文：
```
ERROR | src.agents.utils.analyst_tools:get_weibo_sentiment:1199 - 获取微博舆情失败: ('Lengths must match to compare', (50,), (4,))
```

`(50,)` 与 `(4,)` 是 pandas/numpy 的比较长度不匹配——某处拿 50 行的序列和 4 个元素的
阈值/列表做比较。属于该函数内部实现问题，报错被 catch 掉，导致情绪分析缺少微博维度。

**建议**：定位到具体比较语句（大概率是 `df['score'] > [阈值列表]` 或日期切片错位），
修好后情绪分析师能拿到更完整的输入。

### 🟡 3.4 东方财富接口代理失败

日志原文：
```
WARNING | 获取 300308 信息失败: HTTPSConnectionPool(host='push2.eastmoney.com', port=443):
Max retries exceeded ... (Caused by ProxyError('Unable to connect to proxy', RemoteDisconnected(...)))
```

不影响主流程（DuckDB 有数据），但说明环境的 HTTP 代理配置对 eastmoney 不通。
**建议**：确认 `.env` / 系统代理设置，或给 akshare 调用加 `trust_env=False`。

### 🟡 3.5 `look_back_days` 语义容易踩坑

**文件**：`src/agents/utils/analyst_tools.py` 内多个函数（22、77、309、386 行附近）
都以"自然日"为单位，但名字看起来像"K 线根数"。

本次 bug 就是因此产生。虽然已把默认值调到 250，但只要有人再传小值就会重现。

**建议**：改名为 `look_back_calendar_days`，或改成按**交易日条数**取数
（`LIMIT n` 而非 `date >= now - n days`），从接口层面消除歧义。

### 🟢 3.6 VWAP 的计算窗口语义

**文件**：`src/analysis/volume_price.py:197`（`VolumePriceAnalyzer.vwap`）

当前用**全量历史**（700 根，约 2 年 10 个月）算成交量加权均价，得 372.92。
VWAP 通常指日内或某一段持仓周期的均价，用它判断"当前价在上方/下方"意义偏弱，
且报告转述时不会说明窗口，读者无从判断。

**建议**：明确口径（如近 20/60 日），并在指标名或文案里体现窗口。

---

## 四、本轮已完成的其他改动（背景，非问题）

- 模型切到 DeepSeek `deepseek-flash`：`config/config.yaml`、`.env`
- 修复"DeepSeek 思考模式默认开启"导致 quick 层实际仍在思考的问题
  （`src/llm/openai_client.py:_thinking_kwargs`，三态 None/True/False）
- `max_tokens` 按官方默认调整：quick 8192、deep 65536
- `create_llm_pair` 透传 temperature/max_tokens/timeout/thinking；去掉 `"gpt-4"` 硬编码兜底
- 新增 `src/utils/llm_error.py` 统一 401/402/403/429/网络的分类与文案

---

## 五、复现方式

```bash
# 单只股票的深度分析（约 3.5 分钟，10+ 次 LLM 调用）
python -c "
from src.data.unified_data_source import UnifiedDataSource
from src.conversation.agent import StockAnalysisAgent
from src.llm import create_llm_pair
q, d = create_llm_pair()
agent = StockAnalysisAgent(llm_client=q, adapter=UnifiedDataSource(), deep_llm=d)
print(agent.chat('深度分析 300308'))
"

# 只看技术分析师拿到的指标（不花钱，秒级）
python -c "
from src.data.unified_data_source import UnifiedDataSource
from src.agents.analysts.technical_analyst import TechnicalAnalyst
class C:
    model='x'
    def chat_with_system(self, system_prompt='', user_message='', **k):
        self.prompt=user_message; return '占位'
    def chat(self,*a,**k): return '占位'
ds=UnifiedDataSource(); c=C()
TechnicalAnalyst('技术分析师', c, ds).execute({'stock_code':'300308'})
print(c.prompt)
"
```

**参照基准**（2026-11-24 收盘，300308）：

```
收盘 417.00  涨跌 -0.05%  成交额 285.83亿
MA5 406.42  MA10 435.12  MA20 477.52  MA60 693.60
DIF -71.99  DEA -76.42  MACD 8.86（金叉，DIF>DEA）
K 17.16  D 17.00  J 17.48   RSI 34.81
BOLL 上 618.89 / 中 477.52 / 下 336.16
VWAP 372.92（价格在上方）
PE 18.97  PB 5.21   ROE 23.57（2026-09-30）
```

---

## 六、验证与回归基线

改动后请跑：

```bash
python scripts/verify_units.py        # 期望 14 通过 / 0 失败
python scripts/verify_contracts.py    # 期望  8 通过 / 0 失败
python scripts/verify_trend.py        # 期望  7 通过 / 0 失败
python scripts/verify_data.py         # 期望  8 通过 / 0 失败
python scripts/verify_offline.py      # 期望 14 通过 / 0 失败
python scripts/verify_review_fixes.py # 期望  8 通过 / 0 失败

python -m pytest tests/ -q --no-header \
  --ignore=tests/test_debate_live.py --ignore=tests/test_workflow.py
# 期望：14 failed / 89 passed / 12 errors（已知基线，不要因修复而增加失败数）
```

> pytest 的 14 个失败与 12 个 error 是**既有问题**（如 `MockLLMClient` 缺
> `chat_with_system_structured`、collectors 的网络用例），与本次改动无关。
