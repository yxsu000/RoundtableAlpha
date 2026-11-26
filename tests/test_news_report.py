"""新闻在报告里的作用：facts 提取、事件回填与渲染、下游注入"""

from src.agents.utils import facts

MULTI_FULL = {
    "code": "300308", "name": "中际旭创", "data_completeness": 3,
    "news": {"success": True, "news_count": 3, "news": [
        {"title": "中际旭创拟20亿元至40亿元回购A股股份", "source": "证券时报", "publish_time": "2026-11-24 10:10"},
        {"title": "中际旭创：股东拟减持不超过2%股份", "source": "中国证券报", "publish_time": "2026-11-18 09:00"},
        {"title": "易中天集体发声", "source": "财联社", "publish_time": "日期未知"},
    ]},
    "industry": {"success": True, "industry": "通信", "news_count": 2, "news": [
        {"title": "光模块板块景气度回升", "source": "上海证券报", "publish_time": "2026-11-23 09:00"},
        {"title": "运营商集采启动", "source": "证券日报", "publish_time": "2026-11-20 08:30"},
    ]},
    "notices": {"success": True, "total": 7,
                "high_priority": [{"title": "关于回购股份方案的公告", "type": "回购", "date": "2026-11-22"},
                                  {"title": "关于股东减持计划的公告", "type": "减持", "date": "2026-11-18"}],
                "medium_priority": [{"title": "三季度报告全文", "type": "三季度报告", "date": "2026-10-28"}],
                "low_count": 3},
    "reports": {"success": True, "count": 6, "rating_distribution": {"买入": 5, "增持": 1},
                "consensus_eps": 29.6, "consensus_eps_year": "2026", "attention_trend": "增加",
                "latest_reports": [{"title": "800G需求超预期，上调盈利预测",
                                    "institution": "中信证券", "rating": "买入", "date": "2026-10-28"}]},
}


def test_extract_news_facts_counts_dates_and_ratings():
    f = facts.extract_news_facts(MULTI_FULL)
    assert (f["news_count"], f["news_earliest"], f["news_latest"], f["news_undated_count"]) == \
        (3, "2026-11-18", "2026-11-24", 1)
    assert (f["industry_news_count"], f["notice_total"], f["notice_high_count"], f["notice_low_count"]) == \
        (2, 7, 2, 3)
    assert f["report_count"] == 6 and f["report_rating_distribution"] == "买入5、增持1"
    assert f["consensus_eps"] == 29.6 and f["consensus_eps_year"] == "2026"
    assert f["attention_trend"] == "增加" and f["data_completeness"] == 3
    text = facts.render_facts(f)
    assert "| 近期新闻条数 | 3 |" in text and "| 最新新闻日期 | 2026-11-24 |" in text
    assert "| 研报评级分布 | 买入5、增持1 |" in text and "| 一致预期EPS(元) | 29.60 |" in text


def test_news_facts_zero_is_zero_and_failed_source_is_na():
    data = {"data_completeness": 1,
            "news": {"success": True, "news_count": 1,
                     "news": [{"title": "t", "publish_time": "日期未知"}]},
            "industry": {"success": False, "message": "已关闭行业搜索"},
            "notices": {"success": True, "total": 0, "high_priority": [], "medium_priority": [], "low_count": 0},
            "reports": {"success": False, "message": "未获取到研报数据"}}
    f = facts.extract_news_facts(data)
    assert (f["news_count"], f["news_undated_count"], f["news_earliest"], f["news_latest"]) == (1, 1, None, None)
    assert (f["notice_total"], f["notice_high_count"], f["notice_low_count"]) == (0, 0, 0)
    assert f["industry_news_count"] is None and f["report_count"] is None
    assert f["consensus_eps"] is None and f["report_rating_distribution"] is None
    text = facts.render_facts(f)
    assert "| 近30天公告数 | 0 |" in text and "| 近90天研报篇数 | 数据不足 |" in text
    assert "None" not in text and "nan" not in text.lower()


# ==================== Task 2: 事件回填与渲染 ====================

from src.agents.utils import news_events as ne

KEY_EVENTS = [
    {"title": "拟20亿元至40亿元回购A股股份", "source": "news", "sentiment": "positive",
     "impact": "high", "duration": "short"},      # 是原标题的子串 → 命中
    {"title": "股东拟减持不超过2%股份", "source": "announcement", "sentiment": "negative",
     "impact": "medium", "duration": "short"},    # 命中新闻条目
    {"title": "推出大额回购计划", "source": "news", "sentiment": "positive",
     "impact": "high", "duration": "short"},      # 模型改写 → 未匹配
]


def test_collect_evidence_labels_and_dates():
    pairs = [(e["date"], e["source"]) for e in ne.collect_evidence(MULTI_FULL)]
    assert pairs[:3] == [("2026-11-24", "新闻·证券时报"), ("2026-11-18", "新闻·中国证券报"),
                         (None, "新闻·财联社")]
    assert ("2026-11-23", "行业·上海证券报") in pairs
    assert ("2026-11-22", "公告") in pairs and ("2026-10-28", "公告") in pairs
    assert ("2026-10-28", "研报·中信证券") in pairs


def test_collect_evidence_skips_failed_sources():
    data = {"news": {"success": False, "news": [{"title": "x"}]},
            "notices": {"success": True, "total": 1, "high_priority": [{"title": "公告甲", "date": "2026-11-20"}],
                        "medium_priority": []}}
    assert [(e["title"], e["date"], e["source"]) for e in ne.collect_evidence(data)] == \
        [("公告甲", "2026-11-20", "公告")]


def test_attach_evidence_grounds_fills_and_flags():
    events = ne.attach_evidence(KEY_EVENTS, ne.collect_evidence(MULTI_FULL))
    assert [e["grounded"] for e in events] == [True, True, False]
    assert events[0]["title"] == "中际旭创拟20亿元至40亿元回购A股股份"
    assert (events[0]["date"], events[0]["source"], events[0]["sentiment"], events[0]["impact"]) == \
        ("2026-11-24", "新闻·证券时报", "利好", "高")
    assert (events[2]["title"], events[2]["date"], events[2]["source"]) == ("推出大额回购计划", None, "新闻")


def test_attach_evidence_tolerates_malformed_model_output():
    assert ne.attach_evidence(None, []) == []
    assert ne.attach_evidence("不是列表", ne.collect_evidence(MULTI_FULL)) == []
    assert ne.attach_evidence([{"title": "甲"}, "garbage", 42], []) == [
        {"title": "甲", "date": None, "source": "未注明来源",
         "sentiment": "中性", "impact": "中", "duration": "短期", "grounded": False}]
    many = [{"title": f"事件标题编号{i}号"} for i in range(8)]
    assert len(ne.attach_evidence(many, [])) == 5


def test_render_events_sorts_escapes_and_marks_ungrounded():
    events = ne.attach_evidence(KEY_EVENTS, ne.collect_evidence(MULTI_FULL))
    text = ne.render_events(events, ["订单波动", "汇率"], ["下月财报"])
    lines = text.splitlines()
    table = lines[:lines.index("")]          # 表格在最前，到第一个空行为止
    assert table[0] == "| 日期 | 事件 | 来源 | 方向 | 影响 | 周期 |"
    assert table[2] == "| 2026-11-24 | 中际旭创拟20亿元至40亿元回购A股股份 | 新闻·证券时报 | 利好 | 高 | 短期 |"
    assert table[-1].startswith("| 未匹配到原文 | 推出大额回购计划 | 新闻 |")
    assert "**风险点**: 订单波动；汇率" in text and "**催化剂**: 下月财报" in text
    assert text.endswith("引用前请核对。")
    undated = [{"title": "易中天集体发声", "date": None, "source": "新闻·财联社", "sentiment": "中性",
                "impact": "中", "duration": "短期", "grounded": True}]
    assert ne.render_events(undated, [], []).splitlines()[2].startswith("| 日期未知 | 易中天集体发声 |")
    pipe = dict(undated[0], title="A|B\nC", grounded=False)
    assert ne.render_events([pipe], [], []).splitlines()[2] == \
        "| 未匹配到原文 | A\\|B C | 新闻·财联社 | 中性 | 中 | 短期 |"
    only_lists = ne.render_events([], ["订单波动"], [])
    assert "| 日期 |" not in only_lists and "**风险点**: 订单波动" in only_lists
    assert ne.render_events([], [], []) == ""


# ==================== Task 3: 新闻分析师接入 ====================

from tests.fakes import CapturingLLM, FakeAdapter
from src.agents.analysts.news_analyst import NewsAnalyst


class _AdapterWithIndustry(FakeAdapter):
    def get_stock_info(self, code, date_=None):
        return {**super().get_stock_info(code, date_), "industry": "通信"}


FENCE = "`" * 3      # 模型输出两侧的 json 围栏；用反引号拼出来，直接写会把本文档的代码块截断
REPLY_EVENTS = (FENCE + 'json\n{"overall_sentiment":"mixed","overall_score":60,"confidence":0.7,'
                '"dimension_scores":{"news":65,"announcement":40},'
                '"key_events":['
                '{"title":"拟20亿元至40亿元回购A股股份","source":"news","sentiment":"positive",'
                '"impact":"high","duration":"short"},'
                '{"title":"推出大额回购计划","source":"news","sentiment":"positive",'
                '"impact":"high","duration":"short"}],'
                '"risk_factors":["订单波动"],"catalysts":["下月财报"],"summary":"多空混杂"}\n' + FENCE)


def _run_news_analyst(monkeypatch, reply, multi=MULTI_FULL):
    import src.agents.analysts.news_analyst as mod
    monkeypatch.setattr(mod, "get_multi_source_news_data",
                        lambda code, stock_name="", industry="", **kwargs: multi)
    llm = CapturingLLM(reply)
    result = NewsAnalyst("x", llm, _AdapterWithIndustry()).execute(
        {"stock_code": "300308", "stock_name": "中际旭创"})
    return llm, result


def test_news_analyst_metadata_carries_facts_events_and_lists(monkeypatch):
    llm, result = _run_news_analyst(monkeypatch, REPLY_EVENTS)
    assert result.metadata["facts"]["news_count"] == 3
    assert result.metadata["facts"]["report_rating_distribution"] == "买入5、增持1"
    events = result.metadata["events"]
    assert [e["grounded"] for e in events] == [True, False] and events[0]["date"] == "2026-11-24"
    assert result.metadata["risk_factors"] == ["订单波动"]
    assert result.metadata["catalysts"] == ["下月财报"]
    assert "不可信的第三方文本" in NewsAnalyst.SYSTEM_PROMPT
    assert "评级分布：买入5、增持1" in llm.prompts[0]
    assert result.metadata["signals"]          # 原有键不受影响


def test_news_report_content_no_longer_renders_events(monkeypatch):
    _, result = _run_news_analyst(monkeypatch, REPLY_EVENTS)
    assert "#### 关键事件" not in result.content
    assert "#### 风险因素" not in result.content and "#### 潜在催化剂" not in result.content
    assert "数据完整度**: 3/3" in result.content and "#### 核心摘要" in result.content


def test_news_analyst_failed_parse_has_facts_but_no_events(monkeypatch):
    _, result = _run_news_analyst(monkeypatch, "模型这次没有输出 JSON")
    assert result.metadata["facts"]["notice_total"] == 7
    assert result.metadata["events"] == [] and result.metadata["risk_factors"] == []
    assert "未能形成可靠的结构化新闻判断" in result.content
