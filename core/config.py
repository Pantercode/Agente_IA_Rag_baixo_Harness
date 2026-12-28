"""Configuração central, lida de variáveis de ambiente / arquivo .env."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

SEGREDO_PADRAO = "troque-este-segredo"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    brand_name: str = "Altivo Locações"

    # --- Banco ---------------------------------------------------------------
    # Arquivo DuckDB, relativo à raiz do projeto. Gerado por `python -m db.preparar`.
    duckdb_path: str = "data/altivo.duckdb"

    # --- Provedores de IA ----------------------------------------------------
    # gemini: produção | demo: regras, sem chave, usa as ferramentas de verdade | fake: testes
    # Vazio = gemini se houver GEMINI_API_KEY; senão demo (e embeddings fake).
    llm_provider: Literal["gemini", "demo", "fake", ""] = ""
    embeddings_provider: Literal["gemini", "fake", ""] = ""
    gemini_api_key: str | None = None
    llm_model: str = "gemini-2.5-flash"
    llm_fast_model: str = "gemini-2.5-flash-lite"
    embedding_model: str = "gemini-embedding-001"
    embedding_dim: int = 768  # precisa bater com FLOAT[768] nas migrations

    # --- Recuperação ---------------------------------------------------------
    retrieval_candidates: int = 20
    retrieval_top_k: int = 5
    rrf_k: int = 60
    reranker_model: str | None = None  # ex.: "BAAI/bge-reranker-v2-m3"

    # --- Cache semântico -----------------------------------------------------
    cache_enabled: bool = True
    cache_threshold: float = 0.92
    cache_ttl_hours: int = 72

    # --- Harness do agente ---------------------------------------------------
    max_agent_steps: int = 5
    memory_window: int = 10
    summary_trigger: int = 20
    max_question_chars: int = 1500

    # --- Regras comerciais ---------------------------------------------------
    lead_valor_senior: float = 30000.0  # acima disso, só vendedor sênior/key account
    lead_valor_key_account: float = 120000.0

    # --- API -----------------------------------------------------------------
    session_secret: str = SEGREDO_PADRAO
    session_ttl_hours: int = 12
    demo_mode: bool = True
    rate_limit_per_minute: int = 20
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://localhost:8080"]
    )
    handoff_webhook_url: str | None = None  # ex.: Slack/Teams/n8n

    # --- Observabilidade -----------------------------------------------------
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_host: str | None = None
    log_level: str = "INFO"

    @model_validator(mode="after")
    def _padroes(self) -> Settings:
        self.llm_provider = self.llm_provider or ("gemini" if self.gemini_api_key else "demo")
        self.embeddings_provider = self.embeddings_provider or ("gemini" if self.gemini_api_key else "fake")
        if not self.demo_mode and self.session_secret == SEGREDO_PADRAO:
            raise ValueError("Com DEMO_MODE=false, defina SESSION_SECRET: o valor padrão é público.")
        return self

    @property
    def langfuse_enabled(self) -> bool:
        return bool(self.langfuse_public_key and self.langfuse_secret_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
