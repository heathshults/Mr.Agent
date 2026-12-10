"""LLM factory for any OpenAI-compatible endpoint (local server or hosted, e.g. Grok)."""

import logging
from collections.abc import Callable
from typing import Any

from langchain_openai import ChatOpenAI

from app.config import Settings

logger = logging.getLogger("uvicorn.error.mr_agent")

LLMFactory = Callable[[str], Any]

ROUTER_ROLE = "router"
CODER_ROLE = "coder"


class MissingApiKeyError(RuntimeError):
    """Raised when a hosted model is requested but no API key is configured."""


def structured(llm: Any, schema: type) -> Any:
    """Return a runnable that yields `schema` instances.

    function_calling is the most widely supported structured-output method
    across OpenAI-compatible providers.
    """
    return llm.with_structured_output(schema, method="function_calling")


def build_llm_factory(settings: Settings) -> LLMFactory:
    if settings.demo_mode:
        from app.demo_llm import DemoLLM

        logger.warning("MR_AGENT_DEMO is on: using scripted demo responses, not a real model.")
        return lambda role: DemoLLM(role)

    def factory(role: str) -> ChatOpenAI:
        if not settings.llm_api_key:
            raise MissingApiKeyError(
                "No LLM API key is set. Set LLM_API_KEY (or XAI_API_KEY), point LLM_BASE_URL at "
                "a local model server, or set MR_AGENT_DEMO=1 for demo mode."
            )
        model = settings.router_model if role == ROUTER_ROLE else settings.model
        temperature = 0.0 if role in (ROUTER_ROLE, CODER_ROLE) else 0.2
        logger.info("Creating LLM client: role=%s model=%s", role, model)
        return ChatOpenAI(
            model=model,
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
            temperature=temperature,
            timeout=settings.llm_timeout_seconds,
            max_retries=2,
        )

    return factory
