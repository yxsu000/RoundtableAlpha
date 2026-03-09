"""
通义千问客户端
"""

from typing import Any, Dict, List, Optional, Generator
import os

from src.llm.base import BaseLLMClient
from src.utils.logger import get_logger

logger = get_logger(__name__)


class QwenClient(BaseLLMClient):
    """通义千问客户端"""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "qwen-turbo",
        temperature: float = 0.7,
        max_tokens: int = 4000,
        **kwargs
    ):
        """
        初始化通义千问客户端

        Args:
            api_key: API密钥，默认从环境变量读取
            model: 模型名称 (qwen-turbo, qwen-plus, qwen-max)
            temperature: 温度参数
            max_tokens: 最大token数
        """
        api_key = api_key or os.getenv("QWEN_API_KEY", "")
        super().__init__(api_key, model, temperature, max_tokens, **kwargs)

        self._client = None

    def _get_client(self):
        """懒加载通义千问客户端"""
        if self._client is None:
            try:
                import dashscope
                dashscope.api_key = self.api_key
                self._client = dashscope
            except ImportError:
                raise ImportError("请安装dashscope: pip install dashscope")

        return self._client

    def chat(
        self,
        messages: List[Dict[str, str]],
        **kwargs
    ) -> str:
        """发送对话请求"""
        client = self._get_client()

        try:
            from dashscope import Generation

            response = Generation.call(
                model=self.model,
                messages=messages,
                temperature=kwargs.get("temperature", self.temperature),
                max_tokens=kwargs.get("max_tokens", self.max_tokens),
                result_format="message",
            )

            if response.status_code == 200:
                return response.output.choices[0].message.content
            else:
                raise Exception(f"API调用失败: {response.code} - {response.message}")

        except Exception as e:
            logger.error(f"通义千问API调用失败: {e}")
            raise

    def chat_with_system(
        self,
        system_prompt: str,
        user_message: str,
        **kwargs
    ) -> str:
        """带系统提示的对话"""
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]
        return self.chat(messages, **kwargs)