"""
OpenAI客户端
"""

from typing import Any, Dict, List, Optional, Generator, Type
import os
import json

from src.llm.base import BaseLLMClient
from src.utils.logger import get_logger

logger = get_logger(__name__)


class OpenAIClient(BaseLLMClient):
    """OpenAI客户端"""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gpt-4",
        base_url: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4000,
        **kwargs
    ):
        """
        初始化OpenAI客户端

        Args:
            api_key: API密钥，默认从环境变量读取
            model: 模型名称
            base_url: API基础URL（用于代理）
            temperature: 温度参数
            max_tokens: 最大token数
        """
        api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        super().__init__(api_key, model, temperature, max_tokens, **kwargs)

        self.base_url = base_url or os.getenv("OPENAI_BASE_URL")
        self._client = None

    def _get_client(self):
        """懒加载OpenAI客户端"""
        if self._client is None:
            try:
                from openai import OpenAI

                client_kwargs = {"api_key": self.api_key}
                if self.base_url:
                    client_kwargs["base_url"] = self.base_url

                self._client = OpenAI(**client_kwargs)
            except ImportError:
                raise ImportError("请安装openai: pip install openai")

        return self._client

    def chat(
        self,
        messages: List[Dict[str, str]],
        **kwargs
    ) -> str:
        """发送对话请求"""
        client = self._get_client()

        try:
            response = client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=kwargs.get("temperature", self.temperature),
                max_tokens=kwargs.get("max_tokens", self.max_tokens),
                **{k: v for k, v in kwargs.items() if k not in ["temperature", "max_tokens"]}
            )

            return response.choices[0].message.content

        except Exception as e:
            logger.error(f"OpenAI API调用失败: {e}")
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

    def chat_with_system_structured(
        self,
        system_prompt: str,
        user_message: str,
        schema: Type[Any],
        **kwargs
    ) -> Optional[Any]:
        """
        带结构化输出的对话（参考 TradingAgents 的 structured output 模式）

        使用 OpenAI-compatible API 的 response_format={"type": "json_object"}
        强制 JSON 输出，然后用 Pydantic schema 验证。

        两层 fallback（与 TradingAgents 一致）：
        1. JSON 解析失败 → 返回 None
        2. Pydantic 验证失败 → 返回 None
        调用方收到 None 后应 fallback 到自由文本。

        Args:
            system_prompt: 系统提示
            user_message: 用户消息
            schema: Pydantic BaseModel 子类

        Returns:
            验证通过的 schema 实例，失败返回 None
        """
        from pydantic import BaseModel, ValidationError

        if not (isinstance(schema, type) and issubclass(schema, BaseModel)):
            logger.warning(f"schema 不是 Pydantic BaseModel 子类: {schema}")
            return None

        # 构建带 JSON schema 指令的 prompt
        schema_json = json.dumps(schema.model_json_schema(), ensure_ascii=False, indent=2)
        structured_instruction = (
            f"\n\n【输出格式要求】请严格按以下 JSON Schema 输出，只输出 JSON，不要输出其他内容：\n"
            f"```json\n{schema_json}\n```"
        )
        full_user_message = user_message + structured_instruction

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": full_user_message},
        ]

        client = self._get_client()

        try:
            response = client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=kwargs.get("temperature", min(self.temperature, 0.3)),
                max_tokens=kwargs.get("max_tokens", self.max_tokens),
                response_format={"type": "json_object"},
            )

            content = response.choices[0].message.content
            if not content:
                logger.warning("结构化输出返回空内容")
                return None

            # 尝试提取 JSON（有时 LLM 会在 JSON 前后加 markdown 代码块标记）
            content = content.strip()
            if content.startswith("```"):
                # 去除 markdown 代码块
                lines = content.split("\n")
                content = "\n".join(lines[1:-1]) if len(lines) > 2 else content

            return schema.model_validate_json(content)

        except ValidationError as e:
            logger.warning(f"结构化输出 Pydantic 验证失败: {e}")
            return None
        except Exception as e:
            logger.warning(f"结构化输出调用失败: {e}")
            return None

    def stream_chat(
        self,
        messages: List[Dict[str, str]],
        **kwargs
    ) -> Generator[str, None, None]:
        """流式对话"""
        client = self._get_client()

        try:
            stream = client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=kwargs.get("temperature", self.temperature),
                max_tokens=kwargs.get("max_tokens", self.max_tokens),
                stream=True,
            )

            for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content

        except Exception as e:
            logger.error(f"OpenAI流式API调用失败: {e}")
            raise