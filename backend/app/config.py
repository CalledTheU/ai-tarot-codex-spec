# Author: WangLei
# Email: WangLei1578@outlook.com
# Date: 2026-10-29

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    database_url: str = field(
        default_factory=lambda: os.getenv(
            "DATABASE_URL", "postgresql+psycopg://tarot:change_me@127.0.0.1:5432/ai_tarot"
        ),
        repr=False,
    )
    app_env: str = field(default_factory=lambda: os.getenv("APP_ENV", "development"))
    llm_provider: str = field(
        default_factory=lambda: os.getenv("LLM_PROVIDER", "openai_compatible")
    )
    llm_base_url: str = field(default_factory=lambda: os.getenv("LLM_BASE_URL", ""))
    llm_api_key: str = field(default_factory=lambda: os.getenv("LLM_API_KEY", ""), repr=False)
    llm_model: str = field(default_factory=lambda: os.getenv("LLM_MODEL", ""))
    llm_timeout_seconds: int = field(
        default_factory=lambda: int(os.getenv("LLM_TIMEOUT_SECONDS", "60"))
    )
    llm_max_output_tokens: int = field(
        default_factory=lambda: int(os.getenv("LLM_MAX_OUTPUT_TOKENS", "3000"))
    )

    visitor_session_minutes: int = field(
        default_factory=lambda: int(os.getenv("VISITOR_SESSION_MINUTES", "1440"))
    )
    visitor_sessions_per_minute: int = field(
        default_factory=lambda: int(os.getenv("VISITOR_SESSIONS_PER_MINUTE", "20"))
    )
    readings_per_minute: int = field(
        default_factory=lambda: int(os.getenv("READINGS_PER_MINUTE", "10"))
    )
    model_requests_per_minute: int = field(
        default_factory=lambda: int(os.getenv("MODEL_REQUESTS_PER_MINUTE", "5"))
    )
    model_max_concurrency: int = field(
        default_factory=lambda: int(os.getenv("MODEL_MAX_CONCURRENCY", "2"))
    )
    rag_enabled: bool = field(
        default_factory=lambda: os.getenv("RAG_ENABLED", "false").lower() == "true"
    )
    rag_top_k: int = field(default_factory=lambda: int(os.getenv("RAG_TOP_K", "5")))
    embedding_provider: str = field(default_factory=lambda: os.getenv("EMBEDDING_PROVIDER", ""))
    embedding_base_url: str = field(default_factory=lambda: os.getenv("EMBEDDING_BASE_URL", ""))
    embedding_api_key: str = field(
        default_factory=lambda: os.getenv("EMBEDDING_API_KEY", ""), repr=False
    )
    embedding_model: str = field(default_factory=lambda: os.getenv("EMBEDDING_MODEL", ""))
    embedding_dimensions: int = field(
        default_factory=lambda: int(os.getenv("EMBEDDING_DIMENSIONS") or "0")
    )
    embedding_timeout_seconds: int = field(
        default_factory=lambda: int(os.getenv("EMBEDDING_TIMEOUT_SECONDS", "15"))
    )

    @property
    def embedding_configured(self):
        return bool(self.embedding_provider)

    def __post_init__(self):
        if os.getenv("RAG_ENABLED", "false").lower() not in {"true", "false"}:
            raise ValueError("RAG_ENABLED must be true or false")
        if not 1 <= self.rag_top_k <= 20 or self.embedding_timeout_seconds <= 0:
            raise ValueError("Invalid retrieval limits")
        if self.embedding_provider:
            from urllib.parse import urlsplit

            url = urlsplit(self.embedding_base_url)
            if (
                self.embedding_provider != "openai_compatible"
                or not self.embedding_model
                or not 1 <= self.embedding_dimensions <= 2000
                or url.scheme not in {"http", "https"}
                or not url.hostname
                or url.username
                or url.password
                or url.query
                or url.fragment
            ):
                raise ValueError("Incomplete or invalid embedding configuration")
        elif (
            self.embedding_model
            or self.embedding_base_url
            or self.embedding_dimensions
            or self.embedding_api_key
        ):
            raise ValueError("EMBEDDING_PROVIDER is required for embedding configuration")
        if self.visitor_session_minutes <= 0 or self.visitor_sessions_per_minute <= 0:
            raise ValueError("Visitor session limits must be positive")
        if (
            min(
                self.readings_per_minute, self.model_requests_per_minute, self.model_max_concurrency
            )
            <= 0
        ):
            raise ValueError("Request and concurrency limits must be positive")
        if self.llm_timeout_seconds <= 0 or self.llm_max_output_tokens <= 0:
            raise ValueError("LLM_TIMEOUT_SECONDS and LLM_MAX_OUTPUT_TOKENS must be positive")


settings = Settings()
