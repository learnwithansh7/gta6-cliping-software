"""Base interfaces and unified router for Web-Cloud AI models."""

from __future__ import annotations

import abc
import logging
from typing import Dict, Type

logger = logging.getLogger("ppt-bot")


class BaseAIProvider(abc.ABC):
    """Abstract base class for all free Web-Cloud AI providers."""

    @property
    @abc.abstractmethod
    def name(self) -> str:
        """Internal model identifier (e.g. 'chatgpt', 'duck', 'gemini')."""

    @property
    @abc.abstractmethod
    def display_name(self) -> str:
        """User-friendly name shown in Telegram UI."""

    @property
    @abc.abstractmethod
    def description(self) -> str:
        """Short description of model capabilities and engine."""

    @abc.abstractmethod
    async def ask(self, prompt: str) -> str:
        """Submits prompt to cloud backend and returns answer."""


class ChatGPTProvider(BaseAIProvider):
    """Free ChatGPT provider powered by persistent browser profile."""

    @property
    def name(self) -> str:
        return "chatgpt"

    @property
    def display_name(self) -> str:
        return "🤖 ChatGPT Free Web"

    @property
    def description(self) -> str:
        return "GPT-4o mini, general reasoning, math, and code generation."

    async def ask(self, prompt: str) -> str:
        from llm.chatgpt_session import ask_chatgpt
        return await ask_chatgpt(prompt)


class ModelRouter:
    """Registry and dispatcher for multi-model AI providers."""

    def __init__(self) -> None:
        self._providers: Dict[str, BaseAIProvider] = {}
        # Register default ChatGPT provider
        self.register(ChatGPTProvider())
        try:
            from llm.engine.duck_provider import DuckCloudProvider
            self.register(DuckCloudProvider())
        except Exception as exc:
            logger.warning("Could not auto-register DuckCloudProvider: %s", exc)

        try:
            from llm.engine.gemini_provider import GeminiCloudProvider
            self.register(GeminiCloudProvider())
        except Exception as exc:
            logger.warning("Could not auto-register GeminiCloudProvider: %s", exc)

        try:
            from llm.engine.claude_provider import ClaudeCloudProvider
            self.register(ClaudeCloudProvider())
        except Exception as exc:
            logger.warning("Could not auto-register ClaudeCloudProvider: %s", exc)

    def register(self, provider: BaseAIProvider) -> None:
        """Registers a new AI model provider."""
        self._providers[provider.name.lower()] = provider
        logger.info("Registered AI provider: %s (%s)", provider.name, provider.display_name)

    def get_provider(self, name: str) -> BaseAIProvider:
        """Retrieves a provider by name, falling back to 'chatgpt' if unknown."""
        key = name.lower()
        if key in self._providers:
            return self._providers[key]
        logger.warning("Provider %r not found; falling back to default 'chatgpt'", name)
        return self._providers["chatgpt"]

    def list_providers(self) -> list[BaseAIProvider]:
        """Returns all registered providers in display order."""
        return list(self._providers.values())


# Global singleton router instance
_global_router: ModelRouter | None = None


def get_model_router() -> ModelRouter:
    """Returns or initializes the global ModelRouter singleton."""
    global _global_router
    if _global_router is None:
        _global_router = ModelRouter()
    return _global_router
