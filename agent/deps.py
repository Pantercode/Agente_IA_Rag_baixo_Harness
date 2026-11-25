"""Injeção de dependências do agente (facilita testes com fakes)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from agent.cache import SemanticCache
from agent.memory import ConversationStore
from agent.retrieval import HybridRetriever
from core.config import settings
from core.db import agent_pool
from core.llm import LLM, Embedder, get_embedder, get_llm


@dataclass
class Deps:
    llm: LLM
    embedder: Embedder
    retriever: Any
    cache: Any | None
    memory: Any
    agent_pool: Any


def default_deps() -> Deps:
    pool = agent_pool()
    embedder = get_embedder()
    return Deps(
        llm=get_llm(),
        embedder=embedder,
        retriever=HybridRetriever(pool, embedder),
        cache=SemanticCache(pool) if settings.cache_enabled else None,
        memory=ConversationStore(pool),
        agent_pool=pool,
    )
