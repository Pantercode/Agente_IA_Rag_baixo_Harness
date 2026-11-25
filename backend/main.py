"""API FastAPI: chat do agente, painel comercial e login de demonstração.

Documentação interativa em /docs (Swagger) e /redoc.
"""

from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

import structlog
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from agent import tracing
from agent.service import AgentService
from backend import routes_chat, routes_painel
from backend.auth import Sessao, emitir_token, sessao_atual
from backend.schemas import LoginDemoIn, TokenOut
from core.config import settings
from core.db import agent_pool, close_pools
from core.logging import get_logger, setup_logging

log = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    app.state.agent = AgentService()
    log.info("api_pronta", llm=settings.llm_model, provider=settings.llm_provider)
    yield
    tracing.flush()
    close_pools()


app = FastAPI(
    title=f"{settings.brand_name} — Agente de Atendimento e Vendas",
    version="1.0.0",
    description="Agente RAG com LangGraph + Gemini: consultoria técnica, orçamento, "
                "qualificação de leads, roteamento para vendedores e copiloto comercial.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    structlog.contextvars.bind_contextvars(request_id=rid)
    t0 = time.perf_counter()
    response = await call_next(request)
    response.headers["x-request-id"] = rid
    log.info("http", metodo=request.method, rota=request.url.path, status=response.status_code,
             ms=round((time.perf_counter() - t0) * 1000))
    structlog.contextvars.clear_contextvars()
    return response


app.include_router(routes_chat.router)
app.include_router(routes_painel.router)


@app.get("/api/health", tags=["infra"])
def health() -> dict:
    with agent_pool().connection() as conn:
        conn.execute("SELECT 1")
        chunks = conn.execute("SELECT count(*) AS n FROM knowledge.chunks").fetchone()["n"]
    modelo = settings.llm_model if settings.llm_provider == "gemini" else settings.llm_provider
    return {"status": "ok", "chunks_indexados": chunks, "provedor": settings.llm_provider, "modelo": modelo}


@app.get("/api/frota/resumo", tags=["catalogo"], summary="Unidades disponíveis por categoria (público)")
def frota_resumo() -> dict:
    with agent_pool().connection() as conn:
        cats = conn.execute(
            """SELECT categoria, sum(disponiveis)::int AS disponiveis, sum(total_locacao)::int AS total
               FROM analytics.fct_disponibilidade GROUP BY categoria ORDER BY total DESC"""
        ).fetchall()
    return {
        "disponiveis": sum(c["disponiveis"] for c in cats),
        "total": sum(c["total"] for c in cats),
        "categorias": cats,
    }


@app.get("/api/me", tags=["auth"])
def me(s: Sessao = Depends(sessao_atual)) -> dict:
    return {"papel": s.papel, "usuario_id": s.usuario_id}


# ------------------------------------------------------------------ demo
@app.get("/api/auth/demo-usuarios", tags=["auth"], summary="Usuários de exemplo (somente DEMO_MODE)")
def demo_usuarios() -> dict:
    if not settings.demo_mode:
        raise HTTPException(404)
    with agent_pool().connection() as conn:
        clientes = conn.execute(
            "SELECT cliente_id AS id, razao_social AS nome, uf, segmento FROM analytics.dim_cliente "
            "WHERE cliente_id IN (SELECT cliente_id FROM analytics.fct_contratos WHERE status = 'ativo') "
            "ORDER BY cliente_id LIMIT 8"
        ).fetchall()
        vendedores = conn.execute(
            "SELECT vendedor_id AS id, nome, nivel, filial_codigo FROM analytics.dim_vendedor "
            "WHERE ativo ORDER BY vendedor_id"
        ).fetchall()
    return {"clientes": clientes, "vendedores": vendedores}


@app.post("/api/auth/demo", response_model=TokenOut, tags=["auth"], summary="Login de demonstração")
def demo_login(body: LoginDemoIn) -> TokenOut:
    if not settings.demo_mode:
        raise HTTPException(404)
    nome = None
    if body.papel in ("cliente", "vendedor"):
        if not body.usuario_id:
            raise HTTPException(422, "usuario_id obrigatório para este papel")
        tabela, col = (("analytics.dim_cliente", "razao_social") if body.papel == "cliente"
                       else ("analytics.dim_vendedor", "nome"))
        idcol = "cliente_id" if body.papel == "cliente" else "vendedor_id"
        with agent_pool().connection() as conn:
            r = conn.execute(f"SELECT {col} AS nome FROM {tabela} WHERE {idcol} = %s", (body.usuario_id,)).fetchone()
        if not r:
            raise HTTPException(404, "Usuário não encontrado")
        nome = r["nome"]
    uid = body.usuario_id if body.papel in ("cliente", "vendedor") else None
    return TokenOut(token=emitir_token(body.papel, uid), papel=body.papel, usuario_id=uid, nome=nome)


# ------------------------------------------------------------------ frontend
# Em produção (imagem Docker) o React compilado fica em frontend/dist e é servido aqui,
# no mesmo domínio da API. Montado por último para não sombrear as rotas /api.
FRONT_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if FRONT_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONT_DIST, html=True), name="frontend")
