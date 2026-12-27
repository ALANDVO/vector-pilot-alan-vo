from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import httpx

from backend.app.core.config import get_settings

settings = get_settings()


class LLMAdapterError(RuntimeError):
    """Base error for LLM adapter failures."""


class LLMRedactionError(LLMAdapterError):
    """Error raised when sensitive data is detected in response."""


def _redact_sensitive(text: str) -> str:
    """Redact potential API keys or secrets from error text."""
    import re

    # Remove patterns that look like API keys in error text
    text = re.sub(r"sk-[A-Za-z0-9]{20,}", "[REDACTED_API_KEY]", text)
    # Pattern: base64-ish secrets in URLs/errors
    text = re.sub(r"[a-zA-Z0-9+/]{40,}={0,2}", "[REDACTED_SECRET]", text)
    return text


class BaseLLMAdapter:
    """Base adapter for OpenAI-compatible LLM providers.

    Configurable via environment variables:
    - LLM_PROVIDER: provider name (e.g. "openai", "anthropic", "gemini", "ollama")
    - LLM_MODEL: model name/identifier
    - LLM_BASE_URL: endpoint base URL (e.g. https://api.openai.com/v1)
    - LLM_API_KEY: server-side only, never logged
    """

    def __init__(self) -> None:
        self.provider: str = os.getenv("LLM_PROVIDER", settings.llm_provider or "openai")
        self.model: str = os.getenv("LLM_MODEL", settings.llm_model or "gpt-4o-mini")
        self.base_url: str = os.getenv(
            "LLM_BASE_URL", settings.llm_base_url or "https://api.openai.com/v1"
        )
        self.api_key: str = os.getenv("LLM_API_KEY", settings.llm_api_key or "")
        self._client: Optional[httpx.AsyncClient] = None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=httpx.Timeout(
                    connect=5.0,
                    read=30.0,
                    write=10.0,
                    pool=15.0,
                ),
                headers=self._default_headers(),
            )
        return self._client

    def _default_headers(self) -> Dict[str, str]:
        headers: Dict[str, str] = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Generate a completion. Must be implemented by subclasses."""
        raise NotImplementedError

    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Chat completion via OpenAI-compatible API.

        Calls POST /chat/completions on OpenAI-compatible endpoints.
        Redacts sensitive data from error output.
        """
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        try:
            response = await self.client.post("/chat/completions", json=payload)
            response.raise_for_status()
            return response.json()
        except httpx.TimeoutException as e:
            raise LLMAdapterError(
                f"Request timed out after {self.client.timeout}"
            ) from e
        except httpx.HTTPStatusError as e:
            # Redact sensitive data from response text
            redacted = _redact_sensitive(e.response.text if e.response else "unknown error")
            raise LLMAdapterError(
                f"HTTP {e.response.status_code}: {redacted}"
            ) from e
        except httpx.ConnectError as e:
            raise LLMAdapterError(
                f"Could not connect to {self.base_url}: {e}"
            ) from e
        except httpx.NetworkError as e:
            raise LLMAdapterError(
                f"Network error contacting {self.base_url}: {e}"
            ) from e

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None


class OpenAIAdapter(BaseLLMAdapter):
    """OpenAI-compatible adapter (default provider)."""

    async def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        return await self.chat(messages, temperature=temperature, max_tokens=max_tokens)


class AnthropicAdapter(BaseLLMAdapter):
    """Anthropic adapter, OpenAI-compatible wrapper."""

    async def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        # Anthropic's OpenAI-compatible endpoint uses /v1/messages with model prefix
        payload = {
            "model": f"anthropic:{self.model}",
            "messages": messages,
            "temperature": temperature,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        # Anthropic OpenAI-compatible uses /v1/messages
        response = await self.client.post("/v1/messages", json=payload)
        response.raise_for_status()
        return response.json()


class GeminiAdapter(BaseLLMAdapter):
    """Gemini adapter, OpenAI-compatible wrapper."""

    async def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        # Gemini Flash via OpenAI-compatible endpoint
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        # Gemini OpenAI-compatible uses /v1/chat
        response = await self.client.post("/v1/chat", json=payload)
        response.raise_for_status()
        return response.json()


class OllamaAdapter(BaseLLMAdapter):
    """Ollama adapter, local model server."""

    async def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        # Ollama uses /api/chat endpoint
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "options": {
                "temperature": temperature,
            },
        }
        if max_tokens is not None:
            payload["options"]["num_predict"] = max_tokens

        try:
            response = await self.client.post("/api/chat", json=payload)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            redacted = _redact_sensitive(e.response.text if e.response else "unknown error")
            raise LLMAdapterError(
                f"Ollama HTTP {e.response.status_code}: {redacted}"
            ) from e


# Registry: maps provider name to adapter class
_ADAPTER_REGISTRY: Dict[str, type] = {
    "openai": OpenAIAdapter,
    "anthropic": AnthropicAdapter,
    "gemini": GeminiAdapter,
    "ollama": OllamaAdapter,
}


def get_adapter() -> BaseLLMAdapter:
    """Factory: return the adapter matching the configured provider."""
    provider = os.getenv("LLM_PROVIDER", settings.llm_provider or "openai").lower()
    adapter_class = _ADAPTER_REGISTRY.get(provider)
    if adapter_class is None:
        raise LLMAdapterError(
            f"Unknown LLM provider: {provider}. "
            f"Choose from: {', '.join(_ADAPTER_REGISTRY.keys())}"
        )
    return adapter_class()


__all__ = [
    "BaseLLMAdapter",
    "OpenAIAdapter",
    "AnthropicAdapter",
    "GeminiAdapter",
    "OllamaAdapter",
    "LLMAdapterError",
    "LLMRedactionError",
    "get_adapter",
]
