"""Injeção de dependências do agente (facilita testes com fakes)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from agent.cache import SemanticCache
from agent.memory import ConversationStore
from agent.retrieval import HybridRetriever
from core.config import settings
from core.db import banco
from core.llm import LLM, Embedder, get_embedder, get_llm


@dataclass
class Deps:
    llm: LLM
    embedder: Embedder
    retriever: Any
    cache: Any | None
    memory: Any
    banco: Any


def default_deps() -> Deps:
    db = banco()
    embedder = get_embedder()
    return Deps(
        llm=get_llm(),
        embedder=embedder,
        retriever=HybridRetriever(db, embedder),
        cache=SemanticCache(db) if settings.cache_enabled else None,
        memory=ConversationStore(db),
        banco=db,
    )
