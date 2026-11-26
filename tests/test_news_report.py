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
