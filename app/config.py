"""Runtime configuration, read from environment variables (12-factor).

The LLM is any OpenAI-compatible endpoint: a local server (Docker Model Runner, Ollama,
llama.cpp, LM Studio) or a hosted one such as Grok (xAI).
"""

import os
from dataclasses import dataclass
from urllib.parse import urlparse

from dotenv import load_dotenv

DEFAULT_LLM_BASE_URL = "https://api.x.ai/v1"
DEFAULT_MODEL = "grok-4"
DEFAULT_LLM_TIMEOUT_SECONDS = 300
LOCAL_HOSTS = {
    "localhost",
    "127.0.0.1",
    "::1",
    "host.docker.internal",
    "model-runner.docker.internal",
}
# Local servers ignore the key, but the OpenAI client insists on a non-empty one.
LOCAL_PLACEHOLDER_KEY = "local-no-key"


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def is_local_url(url: str) -> bool:
    return (urlparse(url).hostname or "") in LOCAL_HOSTS


def resolve_api_key(base_url: str) -> str | None:
    """Pick the API key for `base_url`.

    LLM_API_KEY is always honoured. Hosted-provider keys (XAI_API_KEY / SPACEX_API_KEY)
    are only used for non-local endpoints so they are never sent to a local server.
    """
    explicit = os.getenv("LLM_API_KEY")
    if explicit:
        return explicit
    if is_local_url(base_url):
        return LOCAL_PLACEHOLDER_KEY
    return os.getenv("XAI_API_KEY") or os.getenv("SPACEX_API_KEY") or None


@dataclass(frozen=True)
class Settings:
    llm_api_key: str | None
    llm_base_url: str
    model: str
    router_model: str
    llm_timeout_seconds: int
    database_url: str | None
    max_fix_attempts: int
    sandbox_image: str
    sandbox_timeout_seconds: int
    demo_mode: bool
    cors_origins: tuple[str, ...]

    @property
    def llm_configured(self) -> bool:
        return self.demo_mode or bool(self.llm_api_key)

    @property
    def llm_local(self) -> bool:
        return is_local_url(self.llm_base_url)


def load_settings() -> Settings:
    load_dotenv()
    base_url = os.getenv("LLM_BASE_URL") or os.getenv("XAI_BASE_URL") or DEFAULT_LLM_BASE_URL
    model = os.getenv("LLM_MODEL", DEFAULT_MODEL)
    origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return Settings(
        llm_api_key=resolve_api_key(base_url),
        llm_base_url=base_url,
        model=model,
        router_model=os.getenv("LLM_ROUTER_MODEL", model),
        llm_timeout_seconds=int(os.getenv("LLM_TIMEOUT_SECONDS", str(DEFAULT_LLM_TIMEOUT_SECONDS))),
        database_url=os.getenv("DATABASE_URL") or None,
        max_fix_attempts=int(os.getenv("MAX_FIX_ATTEMPTS", "3")),
        sandbox_image=os.getenv("SANDBOX_IMAGE", "python:3.13-slim"),
        sandbox_timeout_seconds=int(os.getenv("SANDBOX_TIMEOUT_SECONDS", "60")),
        demo_mode=_truthy(os.getenv("MR_AGENT_DEMO")),
        cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip()),
    )
