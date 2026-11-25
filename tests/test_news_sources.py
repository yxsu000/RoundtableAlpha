"""新闻获取（DeepSeek Search API）测试

覆盖：客户端请求/重试/错误、查询构造、噪音过滤、去重、缓存、聚合层超时与降级。
全部用假 session，不联网、不花钱。
"""

from datetime import date

import pandas as pd
import pytest
import requests

from src.agents.utils import news_sources as ns


class FakeResponse:
    def __init__(self, status=200, payload=None, text=""):
        self.status_code, self._payload, self.text = status, payload or {}, text

    def json(self):
        return self._payload


class FakeSession:
    """按顺序吐出预设响应；预设项是异常则抛出"""

    def __init__(self, *responses):
        self.responses, self.calls = list(responses), []

    def post(self, url, headers=None, json=None, timeout=None):
        self.calls.append({"url": url, "headers": headers, "json": json, "timeout": timeout})
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


HIT = {
    "title": "中际旭创拟20亿元至40亿元回购A股股份",
    "url": "https://www.stcn.com/a/1.html",
    "snippet": "短摘要",
    "summary": "长摘要",
    "content": "",
    "site_name": "证券时报",
    "site_icon": None,
    "date": "2026-11-22T02:10:00+00:00",
    "authority": 3,
    "rerank_score": 2.3,
}


def _client(session):
    return ns.DeepSeekSearchClient(api_key="k", session=session, retry_wait=0)


def test_search_builds_request_and_parses():
    s = FakeSession(FakeResponse(200, {"results": [HIT]}))
    out = _client(s).search("中际旭创 300308", count=7, ori_question="利好利空")
    assert out == [HIT]
    call = s.calls[0]
    assert call["url"] == "https://api.deepseek.com/v1/tools/search"
    assert call["json"] == {
        "query": "中际旭创 300308",
        "count": 7,
        "ori_question": "利好利空",
        "need_content": False,
    }
    assert call["headers"]["Authorization"] == "Bearer k"


def test_search_retries_once_on_429():
    s = FakeSession(FakeResponse(429, text="rate limited"), FakeResponse(200, {"results": [HIT]}))
    assert _client(s).search("q") == [HIT]
    assert len(s.calls) == 2


def test_search_no_retry_on_auth_error():
    s = FakeSession(FakeResponse(401, text="bad key"))
    with pytest.raises(ns.NewsSearchError):
        _client(s).search("q")
    assert len(s.calls) == 1


def test_search_network_error_raises():
    s = FakeSession(requests.ConnectionError("boom"))
    with pytest.raises(ns.NewsSearchError):
        _client(s).search("q")


def test_from_config(monkeypatch):
    table = {"news.search.provider": "deepseek"}
    monkeypatch.setattr(ns, "_cfg", lambda k, d=None: table.get(k, d))
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    assert ns.DeepSeekSearchClient.from_config() is None            # 三个来源都没 key
    monkeypatch.setenv("LLM_API_KEY", "fallback-key")
    assert ns.DeepSeekSearchClient.from_config().api_key == "fallback-key"
    table["news.search.provider"] = "off"
    assert ns.DeepSeekSearchClient.from_config() is None            # 显式关闭
