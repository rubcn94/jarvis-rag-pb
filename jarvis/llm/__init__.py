"""JARVIS LLM abstraction layer — Phase 4.

Usage::

    from jarvis.llm import LLMRouter, Message, LLMConfig
    router = LLMRouter.from_env()
    response = await router.generate([Message("user", "hola")])
    print(response.content)
"""
from jarvis.llm.base import LLMConfig, LLMProvider, LLMResponse, Message
from jarvis.llm.router import LLMRouter

__all__ = ["LLMRouter", "LLMProvider", "LLMConfig", "LLMResponse", "Message"]
