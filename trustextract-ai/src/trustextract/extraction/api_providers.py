"""Real LLM providers (Anthropic, OpenAI). SDKs are imported lazily.

Both accept an injected `client` so they can be tested without network access.
We deliberately do not set `temperature`: some current models reject it, and the
verification layer does not depend on determinism.
NOTE: these adapters are covered by tests with fake clients only. They have not
been run against the live APIs by the project author.
"""

from typing import Any, Optional

from ..exceptions import ConfigurationError, ExtractionError
from ..logging_setup import get_logger
from .base import LLMProvider

logger = get_logger(__name__)

DEFAULT_MAX_OUTPUT_TOKENS = 4096


def _safe_error(exc: Exception, secret: str) -> str:
    msg = str(exc)
    if secret:
        msg = msg.replace(secret, "***")
    return f"{type(exc).__name__}: {msg[:300]}"


class AnthropicProvider(LLMProvider):
    name = "anthropic"

    def __init__(self, api_key: str, model: str, timeout: float = 60.0,
                 max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS,
                 client: Optional[Any] = None):
        self.model = model
        self._api_key = api_key
        self._max_tokens = max_output_tokens
        if client is not None:
            self._client = client
            return
        try:
            import anthropic
        except ImportError as exc:
            raise ConfigurationError(
                "The 'anthropic' package is not installed. Run: pip install -r requirements-llm.txt"
            ) from exc
        self._client = anthropic.Anthropic(api_key=api_key, timeout=timeout)

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        try:
            response = self._client.messages.create(
                model=self.model,
                max_tokens=self._max_tokens,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )
        except Exception as exc:
            logger.error("Anthropic request failed: %s", type(exc).__name__)
            raise ExtractionError(f"Anthropic request failed: {_safe_error(exc, self._api_key)}") from exc
        blocks = getattr(response, "content", None) or []
        text = "".join(getattr(b, "text", "") for b in blocks if getattr(b, "type", None) == "text")
        if not text.strip():
            raise ExtractionError("Anthropic returned an empty response.")
        return text


class OpenAIProvider(LLMProvider):
    name = "openai"

    def __init__(self, api_key: str, model: str, timeout: float = 60.0,
                 client: Optional[Any] = None):
        self.model = model
        self._api_key = api_key
        if client is not None:
            self._client = client
            return
        try:
            import openai
        except ImportError as exc:
            raise ConfigurationError(
                "The 'openai' package is not installed. Run: pip install -r requirements-llm.txt"
            ) from exc
        self._client = openai.OpenAI(api_key=api_key, timeout=timeout)

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        try:
            response = self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
            )
        except Exception as exc:
            logger.error("OpenAI request failed: %s", type(exc).__name__)
            raise ExtractionError(f"OpenAI request failed: {_safe_error(exc, self._api_key)}") from exc
        try:
            text = response.choices[0].message.content or ""
        except (AttributeError, IndexError, TypeError) as exc:
            raise ExtractionError("OpenAI returned an unexpected response shape.") from exc
        if not text.strip():
            raise ExtractionError("OpenAI returned an empty response.")
        return text
