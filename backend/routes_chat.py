"""Rotas de conversa: /api/chat, /api/chat/stream (SSE) e /api/feedback."""

from __future__ import annotations

import json
import os
from collections.abc import Iterator

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from agent import tracing
from backend.auth import Sessao, sessao_atual
from backend.ratelimit import SlidingWindowLimiter
from backend.schemas import ChatIn, ChatOut, FeedbackIn
from core.config import settings
from core.db import banco
from core.logging import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/api", tags=["chat"])
limiter = SlidingWindowLimiter(settings.rate_limit_per_minute)


def _ip(request: Request) -> str:
    # Na Vercel o cliente direto é o proxy; ela sobrescreve x-real-ip, então o valor é confiável.
    # Fora dela o cabeçalho pode ser forjado e é ignorado.
    if os.getenv("VERCEL") and (ip := request.headers.get("x-real-ip")):
        return ip
    return request.client.host if request.client else "?"


def _limitar(request: Request, s: Sessao) -> None:
    chave = f"{s.papel}:{s.usuario_id}" if s.usuario_id else f"ip:{_ip(request)}"
    ok, retry = limiter.permitir(chave)
    if not ok:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Muitas mensagens. Aguarde um instante.",
                            headers={"Retry-After": str(retry)})


@router.post("/chat", response_model=ChatOut, summary="Pergunta ao agente (resposta completa)")
def chat(body: ChatIn, request: Request, s: Sessao = Depends(sessao_atual)) -> dict:
    _limitar(request, s)
    return request.app.state.agent.responder(
        body.pergunta.strip(), conversa_id=body.conversa_id, papel=s.papel, usuario_id=s.usuario_id
    )


@router.post("/chat/stream", summary="Pergunta ao agente com progresso via Server-Sent Events")
def chat_stream(body: ChatIn, request: Request, s: Sessao = Depends(sessao_atual)) -> StreamingResponse:
    _limitar(request, s)
    agent = request.app.state.agent

    def eventos() -> Iterator[str]:
        try:
            for ev in agent.stream(body.pergunta.strip(), conversa_id=body.conversa_id,
                                   papel=s.papel, usuario_id=s.usuario_id):
                yield f"event: {ev['tipo']}\ndata: {json.dumps(ev, ensure_ascii=False, default=str)}\n\n"
        except Exception:  # noqa: BLE001
            log.exception("stream_falhou")
            erro = {"tipo": "erro", "mensagem": "Tive um problema para responder. Tente novamente."}
            yield f"event: erro\ndata: {json.dumps(erro, ensure_ascii=False)}\n\n"

    return StreamingResponse(eventos(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/feedback", status_code=204, summary="Avaliação 👍/👎 de uma resposta")
def feedback(body: FeedbackIn, s: Sessao = Depends(sessao_atual)) -> None:
    with banco().connection(escrita=True) as conn:
        dono = conn.execute(
            """SELECT c.papel, c.usuario_id, m.trace_id FROM agent.mensagens m
               JOIN agent.conversas c ON c.id = m.conversa_id
               WHERE m.id = ? AND m.papel = 'assistant'""",
            (body.mensagem_id,),
        ).fetchone()
        if not dono or (dono["usuario_id"] != s.usuario_id or dono["papel"] != s.papel):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Mensagem não encontrada")
        conn.execute(
            "INSERT INTO agent.feedback (mensagem_id, nota, comentario) VALUES (?, ?, ?)",
            (body.mensagem_id, body.nota, body.comentario),
        )
    tracing.score("feedback_usuario", body.nota, body.comentario)
