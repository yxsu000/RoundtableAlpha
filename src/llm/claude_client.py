"""
Claude客户端
"""

from typing import Any, Dict, List, Optional, Generator
import os

from src.llm.base import BaseLLMClient
from src.utils.logger import get_logger

logger = get_logger(__name__)


class ClaudeClient(BaseLLMClient):
    """Claude客户端"""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "claude-3-sonnet-20240229",
        temperature: float = 0.7,
        max_tokens: int = 4000,
        **kwargs
    ):
        """
        初始化Claude客户端

        Args:
            api_key: API密钥，默认从环境变量读取
            model: 模型名称
            temperature: 温度参数
            max_tokens: 最大token数
        """
        api_key = api_key or os.getenv("ANTHROPIC_API_KEY", "")
        super().__init__(api_key, model, temperature, max_tokens, **kwargs)

        self._client = None

    def _get_client(self):
        """懒加载Claude客户端"""
        if self._client is None:
            try:
                import anthropic
                self._client = anthropic.Anthropic(api_key=self.api_key)
            except ImportError:
                raise ImportError("请安装anthropic: pip install anthropic")

        return self._client

    def chat(
        self,
        messages: List[Dict[str, str]],
        **kwargs
    ) -> str:
        """发送对话请求"""
        client = self._get_client()

        # 分离系统消息
        system_prompt = ""
        chat_messages = []

        for msg in messages:
            if msg["role"] == "system":
                system_prompt = msg["content"]
            else:
                chat_messages.append(msg)

        try:
            response = client.messages.create(
                model=self.model,
                max_tokens=kwargs.get("max_tokens", self.max_tokens),
                system=system_prompt if system_prompt else None,
                messages=chat_messages,
            )

            return response.content[0].text

        except Exception as e:
            logger.error(f"Claude API调用失败: {e}")
            raise

    def chat_with_system(
        self,
        system_prompt: str,
        user_message: str,
        **kwargs
    ) -> str:
        """带系统提示的对话"""
        messages = [
            {"role": "user", "content": user_message},
        ]
        client = self._get_client()

        try:
            response = client.messages.create(
                model=self.model,
                max_tokens=kwargs.get("max_tokens", self.max_tokens),
                system=system_prompt,
                messages=messages,
            )

            return response.content[0].text

        except Exception as e:
            logger.error(f"Claude API调用失败: {e}")
            raise

    def stream_chat(
        self,
        messages: List[Dict[str, str]],
        **kwargs
    ) -> Generator[str, None, None]:
        """流式对话"""
        client = self._get_client()

        # 分离系统消息
        system_prompt = ""
        chat_messages = []

        for msg in messages:
            if msg["role"] == "system":
                system_prompt = msg["content"]
            else:
                chat_messages.append(msg)

        try:
            with client.messages.stream(
                model=self.model,
                max_tokens=kwargs.get("max_tokens", self.max_tokens),
                system=system_prompt if system_prompt else None,
                messages=chat_messages,
            ) as stream:
                for text in stream.text_stream:
                    yield text

        except Exception as e:
            logger.error(f"Claude流式API调用失败: {e}")
            raise