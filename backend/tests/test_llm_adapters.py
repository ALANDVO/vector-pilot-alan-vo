import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, AsyncMock, MagicMock

from backend.app.main import create_app
from backend.app.core.database import Base, get_db, set_test_engine, init_db
from backend.app.models.evaluation import Evaluation, EvaluationRun, EvaluationMetric, EvaluationStatus
from backend.app.models.user import User, Role
from backend.app.core.config import get_settings

from backend.app.llm.adapters import (
    BaseLLMAdapter,
    OpenAIAdapter,
    AnthropicAdapter,
    GeminiAdapter,
    OllamaAdapter,
    get_adapter,
    _ADAPTER_REGISTRY,
)


# Test database
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


def _make_test_engine():
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
    engine = create_async_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    from sqlalchemy.pool import StaticPool
    TestAsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    return engine, TestAsyncSessionLocal


pytest_plugins = ["pytest_asyncio"]


class StaticPool:
    pass


class TestGetAdapter:
    """Tests for the LLM adapter factory function."""

    @pytest.mark.asyncio
    async def test_get_adapter_default_openai(self):
        """Default provider should be openai."""
        adapter = get_adapter()
        assert isinstance(adapter, OpenAIAdapter)

    @pytest.mark.asyncio
    async def test_get_adapter_anthropic(self):
        """Anthropic provider should return AnthropicAdapter."""
        with patch.dict("os.environ", {"LLM_PROVIDER": "anthropic"}):
            adapter = get_adapter()
            assert isinstance(adapter, AnthropicAdapter)

    @pytest.mark.asyncio
    async def test_get_adapter_gemini(self):
        """Gemini provider should return GeminiAdapter."""
        with patch.dict("os.environ", {"LLM_PROVIDER": "gemini"}):
            adapter = get_adapter()
            assert isinstance(adapter, GeminiAdapter)

    @pytest.mark.asyncio
    async def test_get_adapter_ollama(self):
        """Ollama provider should return OllamaAdapter."""
        with patch.dict("os.environ", {"LLM_PROVIDER": "ollama"}):
            adapter = get_adapter()
            assert isinstance(adapter, OllamaAdapter)

    @pytest.mark.asyncio
    async def test_get_adapter_unknown_provider(self):
        """Unknown provider should raise LLMAdapterError."""
        with patch.dict("os.environ", {"LLM_PROVIDER": "unknown_provider"}):
            with pytest.raises(Exception) as excinfo:
                get_adapter()
            assert "Unknown LLM provider" in str(excinfo.value)


class TestAnthropicAdapter:
    """Tests for AnthropicAdapter chat functionality."""

    @pytest.mark.asyncio
    async def test_anthropadapter_generate_with_mocked_client(self):
        """AnthropicAdapter.generate should work with a mocked httpx client."""
        import os
        os.environ["LLM_PROVIDER"] = "anthropic"
        os.environ["LLM_MODEL"] = "claude-3-haiku-20240307"
        os.environ["LLM_BASE_URL"] = "https://api.anthropic.com"
        os.environ["LLM_API_KEY"] = "test-api-key"

        from backend.app.llm.adapters import get_adapter

        adapter = get_adapter()

        # Test that the generate method builds the correct payload
        with patch.object(adapter, "_client") as mock_client:
            mock_response = MagicMock()
            mock_response.raise_for_status.return_value = None
            mock_response.json.return_value = {
                "id": "msg_123",
                "content": [{"type": "text", "text": "Hello!"}],
            }
            mock_client.post = AsyncMock(return_value=mock_response)

            messages = [{"role": "user", "content": "Hello"}]
            result = await adapter.generate(messages=messages, temperature=0.5)

            # Verify the correct endpoint and payload
            mock_client.post.assert_called_once_with("/v1/messages", json={
                "model": "anthropic:claude-3-haiku-20240307",
                "messages": messages,
                "temperature": 0.5,
            })
            assert result == {
                "id": "msg_123",
                "content": [{"type": "text", "text": "Hello!"}],
            }


class TestGeminiAdapter:
    """Tests for GeminiAdapter chat functionality."""

    @pytest.mark.asyncio
    async def test_geminiadapter_generate_with_mocked_client(self):
        """GeminiAdapter.generate should work with a mocked httpx client."""
        import os
        os.environ["LLM_PROVIDER"] = "gemini"
        os.environ["LLM_MODEL"] = "gemini-1.5-flash"
        os.environ["LLM_BASE_URL"] = "https://generativelanguage.googleapis.com"
        os.environ["LLM_API_KEY"] = "test-api-key"

        from backend.app.llm.adapters import get_adapter

        adapter = get_adapter()

        # Test that the generate method builds the correct payload
        with patch.object(adapter, "_client") as mock_client:
            mock_response = MagicMock()
            mock_response.raise_for_status.return_value = None
            mock_response.json.return_value = {
                "candidates": [{"content": {"role": "model", "parts": [{"text": "Hello!"}]}}],
            }
            mock_client.post = AsyncMock(return_value=mock_response)

            messages = [{"role": "user", "content": "Hello"}]
            result = await adapter.generate(messages=messages, temperature=0.7)

            # Verify the correct endpoint and payload
            mock_client.post.assert_called_once_with("/v1/chat", json={
                "model": "gemini-1.5-flash",
                "messages": messages,
                "temperature": 0.7,
            })
            assert result == {
                "candidates": [{"content": {"role": "model", "parts": [{"text": "Hello!"}]}}],
            }


class TestOpenAIAdapter:
    """Tests for OpenAIAdapter chat functionality."""

    @pytest.mark.asyncio
    async def test_openaiadapter_generate_with_mocked_client(self):
        """OpenAIAdapter.generate should work with a mocked httpx client."""
        import os
        os.environ["LLM_PROVIDER"] = "openai"
        os.environ["LLM_MODEL"] = "gpt-4o-mini"
        os.environ["LLM_BASE_URL"] = "https://api.openai.com/v1"
        os.environ["LLM_API_KEY"] = "sk-test-key-12345678901234567890"

        from backend.app.llm.adapters import get_adapter

        adapter = get_adapter()

        # Test that the generate method builds the correct payload
        with patch.object(adapter, "_client") as mock_client:
            mock_response = MagicMock()
            mock_response.raise_for_status.return_value = None
            mock_response.json.return_value = {
                "id": "chatcmpl-123",
                "choices": [{"message": {"role": "assistant", "content": "Hello!"}, "index": 0}],
            }
            mock_client.post = AsyncMock(return_value=mock_response)

            messages = [{"role": "user", "content": "Hello"}]
            result = await adapter.generate(messages=messages, temperature=0.7)

            # Verify the correct endpoint and payload
            mock_client.post.assert_called_once_with("/chat/completions", json={
                "model": "gpt-4o-mini",
                "messages": messages,
                "temperature": 0.7,
            })
            assert result == {
                "id": "chatcmpl-123",
                "choices": [{"message": {"role": "assistant", "content": "Hello!"}, "index": 0}],
            }


class TestOllamaAdapter:
    """Tests for OllamaAdapter chat functionality."""

    @pytest.mark.asyncio
    async def test_ollamaadapter_generate_with_mocked_client(self):
        """OllamaAdapter.generate should work with a mocked httpx client."""
        import os
        os.environ["LLM_PROVIDER"] = "ollama"
        os.environ["LLM_MODEL"] = "llama2"
        os.environ["LLM_BASE_URL"] = "http://localhost:11434"

        from backend.app.llm.adapters import get_adapter

        adapter = get_adapter()

        # Test that the generate method builds the correct payload
        with patch.object(adapter, "_client") as mock_client:
            mock_response = MagicMock()
            mock_response.raise_for_status.return_value = None
            mock_response.json.return_value = {
                "message": {"role": "assistant", "content": "Hello!"},
                "done": True,
            }
            mock_client.post = AsyncMock(return_value=mock_response)

            messages = [{"role": "user", "content": "Hello"}]
            result = await adapter.generate(messages=messages, temperature=0.7)

            # Verify the correct endpoint and payload
            mock_client.post.assert_called_once_with("/api/chat", json={
                "model": "llama2",
                "messages": messages,
                "options": {"temperature": 0.7},
            })
            assert result == {
                "message": {"role": "assistant", "content": "Hello!"},
                "done": True,
            }
