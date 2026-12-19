from collections.abc import AsyncIterator
from typing import Protocol

from ..retrieval import Hit

# A provider returns exactly this (possibly after streaming it) when the sources do not answer.
NOT_IN_KB = "NOT_IN_KB"


class ProviderError(Exception):
    """A drafting failure with a message that is safe to show to the support agent."""


class Provider(Protocol):
    name: str
    label: str
    is_llm: bool

    def draft(self, subject: str, body: str, hits: list[Hit]) -> AsyncIterator[str]: ...
