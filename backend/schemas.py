"""Contratos de entrada/saída da API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from core.config import settings


class ChatIn(BaseModel):
    pergunta: str = Field(min_length=1, max_length=settings.max_question_chars,
                          examples=["Preciso trocar luminárias a 9 m num galpão com piso epóxi em Campinas"])
    conversa_id: str | None = Field(None, description="Envie o id retornado para manter o contexto")


class ChatOut(BaseModel):
    conversa_id: str
    mensagem_id: int | None
    resposta: str
    intencao: str | None
    cache_hit: bool
    fontes: list[dict[str, Any]]
    eventos: list[dict[str, Any]]
    artefatos: list[dict[str, Any]]
    ferramentas: list[dict[str, Any]]
    passos: int
    latencia_ms: int | None
    tokens: dict[str, int]
    trace_id: str | None


class FeedbackIn(BaseModel):
    mensagem_id: int
    nota: Literal[-1, 1]
    comentario: str | None = Field(None, max_length=500)


class LoginDemoIn(BaseModel):
    papel: Literal["visitante", "cliente", "vendedor", "gestor"]
    usuario_id: int | None = None


class TokenOut(BaseModel):
    token: str
    papel: str
    usuario_id: int | None
    nome: str | None = None
