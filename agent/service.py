"""Fachada do agente usada pela API, pelos evals e pela CLI."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from agent import tracing
from agent.context import Papel, ToolContext
from agent.deps import Deps, default_deps
from agent.graph import build_graph, estado_inicial

ETAPAS = {
    "classificar": "Entendendo sua pergunta",
    "checar_cache": "Verificando respostas recentes",
    "agente": "Pensando",
    "ferramentas": "Consultando sistemas",
    "responder": "Preparando a resposta",
    "salvar": "Finalizando",
}


class AgentService:
    def __init__(self, deps: Deps | None = None) -> None:
        self.deps = deps or default_deps()
        self.graph = build_graph(self.deps)

    def _preparar(self, pergunta: str, conversa_id: str | None, papel: Papel, usuario_id: int | None) -> dict:
        cid = self.deps.memory.abrir(conversa_id, papel, usuario_id)
        historico, resumo = self.deps.memory.contexto(cid)
        ctx = ToolContext(
            papel=papel, usuario_id=usuario_id, conversa_id=cid,
            transcript=tuple(historico + [{"papel": "user", "conteudo": pergunta}]),
        )
        tracing.update_trace(session_id=cid, user_id=f"{papel}:{usuario_id or 'anon'}", tags=[papel])
        return estado_inicial(pergunta, ctx, historico, resumo)

    @staticmethod
    def _resultado(s: dict) -> dict[str, Any]:
        return {
            "conversa_id": s["ctx"].conversa_id,
            "mensagem_id": s.get("mensagem_id"),
            "resposta": s.get("resposta", ""),
            "intencao": s.get("intencao"),
            "cache_hit": s.get("cache_hit", False),
            "fontes": s.get("fontes", []),
            "eventos": s.get("eventos", []),
            "artefatos": s.get("artefatos", []),
            "ferramentas": s.get("ferramentas", []),
            "passos": s.get("passos", 0),
            "latencia_ms": s.get("latencia_ms"),
            "tokens": {"entrada": s.get("tokens_in", 0), "saida": s.get("tokens_out", 0)},
            "trace_id": s.get("trace_id"),
        }

    @tracing.observe("chat")
    def responder(self, pergunta: str, *, conversa_id: str | None = None,
                  papel: Papel = "visitante", usuario_id: int | None = None) -> dict[str, Any]:
        final = self.graph.invoke(self._preparar(pergunta, conversa_id, papel, usuario_id))
        return self._resultado(final)

    def stream(self, pergunta: str, *, conversa_id: str | None = None,
               papel: Papel = "visitante", usuario_id: int | None = None) -> Iterator[dict[str, Any]]:
        """Eventos de progresso por nó + resultado final (para SSE)."""
        estado = self._preparar(pergunta, conversa_id, papel, usuario_id)
        yield {"tipo": "inicio", "conversa_id": estado["ctx"].conversa_id}
        for update in self.graph.stream(estado, stream_mode="updates"):
            for no, parcial in update.items():
                estado.update(parcial or {})
                evento: dict[str, Any] = {"tipo": "etapa", "no": no, "descricao": ETAPAS.get(no, no)}
                if no == "ferramentas":
                    evento["ferramentas"] = [f["nome"] for f in estado.get("ferramentas", [])]
                yield evento
        yield {"tipo": "final", **self._resultado(estado)}
