"""新闻获取：DeepSeek Search API 客户端

用**独立的 Search 接口**（`POST /v1/tools/search`），不是 `deepseek_web_search`
服务端工具——后者面向 Chatbot：是否搜索由模型决定（不能强制），只回引用与
模型回答，拿不到结构化的新闻列表。

官方文档：https://api-docs.deepseek.com/zh-cn/guides/search/
计费：5 元 / 1000 次成功请求（无结果、失败不计费）。
"""

from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional

import requests

from src.config import config
from src.utils.logger import get_logger

logger = get_logger(__name__)

DEFAULT_BASE_URL = "https://api.deepseek.com"
_MAX_QUERY_CHARS = 128
_RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}


class NewsSearchError(Exception):
    """搜索失败：配置缺失、鉴权、限流、网络或返回异常"""


def _cfg(key: str, default: Any = None) -> Any:
    """唯一读取配置的入口（测试通过替换它隔离真实配置）"""
    return config.get(key, default)


class DeepSeekSearchClient:
    """DeepSeek Search API 的薄封装"""

    def __init__(
        self,
        api_key: str,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 15.0,
        session=None,
        retry_wait: float = 1.0,
    ):
        self.api_key = api_key
        self.base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")
        self.timeout = float(timeout)
        self.retry_wait = float(retry_wait)
        self._session = session if session is not None else requests.Session()

    @classmethod
    def from_config(cls) -> Optional["DeepSeekSearchClient"]:
        """按配置构造客户端；未开启或没有 key 时返回 None"""
        provider = (_cfg("news.search.provider", "deepseek") or "off")
        if str(provider).strip().lower() != "deepseek":
            return None

        api_key = (
            _cfg("news.search.api_key")
            or os.getenv("DEEPSEEK_API_KEY")
            or os.getenv("LLM_API_KEY")
            or ""
        ).strip()
        if not api_key:
            logger.info("未配置 DeepSeek 搜索密钥，新闻搜索不可用")
            return None

        return cls(
            api_key=api_key,
            base_url=_cfg("news.search.base_url", DEFAULT_BASE_URL),
            timeout=_cfg("news.search.timeout", 15),
        )

    def search(
        self,
        query: str,
        count: int = 10,
        ori_question: Optional[str] = None,
        need_content: bool = False,
    ) -> List[Dict[str, Any]]:
        """执行搜索，返回原始结果列表（字段见官方文档）"""
        query = (query or "").strip()
        if not query:
            raise NewsSearchError("搜索词为空")
        if len(query) > _MAX_QUERY_CHARS:
            raise NewsSearchError(f"搜索词超过 {_MAX_QUERY_CHARS} 字符")

        body: Dict[str, Any] = {
            "query": query,
            "count": max(1, min(50, int(count))),
            "need_content": bool(need_content),
        }
        if ori_question:
            body["ori_question"] = ori_question

        payload = self._post(body)
        results = payload.get("results") or []
        return results if isinstance(results, list) else []

    def _post(self, body: Dict[str, Any]) -> Dict[str, Any]:
        url = f"{self.base_url}/v1/tools/search"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        for attempt in (1, 2):
            try:
                response = self._session.post(url, headers=headers, json=body, timeout=self.timeout)
            except requests.RequestException as exc:
                raise NewsSearchError(f"搜索请求失败: {exc}") from exc

            if response.status_code == 200:
                try:
                    return response.json() or {}
                except ValueError as exc:
                    raise NewsSearchError(f"搜索返回非 JSON: {exc}") from exc

            if response.status_code in _RETRYABLE_STATUS and attempt == 1:
                logger.warning(
                    f"搜索返回 {response.status_code}，{self.retry_wait}s 后重试一次"
                )
                time.sleep(self.retry_wait)
                continue

            raise NewsSearchError(
                f"搜索失败 HTTP {response.status_code}: {str(response.text)[:120]}"
            )

        raise NewsSearchError("搜索失败：重试后仍未成功")
