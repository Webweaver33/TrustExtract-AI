"""Provider interface: one method, so mock and real APIs are interchangeable."""

from abc import ABC, abstractmethod


class LLMProvider(ABC):
    name: str = "base"
    model: str = ""

    @abstractmethod
    def complete(self, system_prompt: str, user_prompt: str) -> str:
        """Return the raw text of the model's reply. Raise ExtractionError on failure."""
