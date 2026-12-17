"""Build the provider selected in Settings."""

from typing import Sequence

from ..config import Settings
from ..exceptions import ConfigurationError
from .api_providers import AnthropicProvider, OpenAIProvider
from .base import LLMProvider
from .mock_provider import MockProvider


def create_provider(settings: Settings, mock_faults: Sequence[str] = ()) -> LLMProvider:
    if settings.llm_provider == "mock":
        return MockProvider(faults=mock_faults)
    if mock_faults:
        raise ConfigurationError("Fault injection is only available with LLM_PROVIDER=mock.")
    if settings.llm_provider == "anthropic":
        return AnthropicProvider(settings.anthropic_api_key, settings.anthropic_model,
                                 timeout=settings.llm_timeout_seconds)
    if settings.llm_provider == "openai":
        return OpenAIProvider(settings.openai_api_key, settings.openai_model,
                              timeout=settings.llm_timeout_seconds)
    raise ConfigurationError(f"Unsupported provider: {settings.llm_provider}")
