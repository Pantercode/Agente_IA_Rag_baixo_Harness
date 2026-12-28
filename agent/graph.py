"""Grafo do agente (LangGraph) — harness mínimo e explícito.

    START -> classificar --(saudação/fora do escopo)----------------> responder
                         --(conhecimento, usuário externo)-> checar_cache --hit--> salvar
                         --(demais)----------------------------------miss-> agente
    agente --(pediu ferramentas e há passos)--> ferramentas --> agente (ou responder se estourou o limite)
    agente --(resposta pronta)--> responder --> salvar --> END

Regras do harness:
- No máximo `settings.max_agent_steps` chamadas ao modelo com ferramentas por pergunta.
- Ferramentas filtradas por papel (RBAC) e executadas com identidade vinda da sessão.
- Cache semântico só para intenções estáticas e respostas com fonte da base de conhecimento.
"""

from __future__ import annotations

import time
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from agent import tools as tool_registry
from agent import tracing
from agent.classifier import ESTATICAS, classificar
from agent.context import ToolContext
from agent.deps import Deps
from agent.prompts import FORA_DO_ESCOPO, SAUDACAO_CLIENTE, SAUDACAO_INTERNO, system_prompt
from core.config import settings
from core.llm import Msg
from core.logging import get_logger

log = get_logger(__name__)

# Resultados de ferramentas que o front renderiza como componentes (UI gerada por ferramentas).
ARTEFATOS_VISUAIS = frozenset({
    "recomendar_equipamento", "simular_orcamento", "consultar_disponibilidade",
    "comparar_equipamentos", "detalhar_equipamento", "encaminhar_para_vendedor",
    "simular_compra", "alugar_ou_comprar", "listar_seminovos", "ocupacao_frota", "painel_vendas", "buscar_equipamentos",
})


class AgentState(TypedDict, total=False):
    # entrada
    pergunta: str
    ctx: ToolContext
    historico: list[dict]
    resumo: str | None
    inicio: float
    # classificação
    intencao: str
    pergunta_autonoma: str
    embedding: list[float] | None
    cache_hit: bool
    # loop do agente
    messages: list[Msg]
    passos: int
    fontes: list[dict]
    ferramentas: list[dict]
    eventos: list[dict]
    artefatos: list[dict]
    tokens_in: int
    tokens_out: int
    # saída
    resposta: str
    mensagem_id: int
    latencia_ms: int
    trace_id: str | None


def _cacheavel(s: AgentState) -> bool:
    return (
        s.get("intencao") in ESTATICAS
        and not s["ctx"].interno
        and s["ctx"].papel != "cliente"  # cliente logado pode receber resposta personalizada
    )


def build_graph(deps: Deps):
    # ------------------------------------------------------------------ nós
    @tracing.observe("classificar")
    def n_classificar(s: AgentState) -> dict:
        c = classificar(deps.llm, s["pergunta"], s.get("historico", []))
        intencao = c.intencao
        if intencao == "gestao" and not s["ctx"].interno:
            intencao = "fora_do_escopo"  # dados internos nunca para o público
        return {"intencao": intencao, "pergunta_autonoma": c.pergunta_autonoma}

    @tracing.observe("checar_cache")
    def n_checar_cache(s: AgentState) -> dict:
        emb = deps.embedder.embed([s["pergunta_autonoma"]], task="RETRIEVAL_QUERY")[0]
        hit = deps.cache.lookup(emb, s["intencao"]) if deps.cache else None
        if hit:
            tracing.score("cache_hit", 1, f"sim={hit.similaridade:.3f}")
            return {"embedding": emb, "cache_hit": True, "resposta": hit.resposta, "fontes": hit.fontes}
        return {"embedding": emb, "cache_hit": False}

    @tracing.observe("agente", as_type="generation")
    def n_agente(s: AgentState) -> dict:
        messages = list(s.get("messages") or [])
        if not messages:
            for m in s.get("historico", []):
                messages.append({"role": "user" if m["papel"] == "user" else "model", "text": m["conteudo"]})
            messages.append({"role": "user", "text": s["pergunta"]})
        res = deps.llm.chat(
            messages,
            system=system_prompt(s["ctx"], s.get("resumo")),
            tools=tool_registry.specs_para(s["ctx"].papel),
        )
        tracing.update_generation(res.model, res.input_tokens, res.output_tokens)
        messages.append(res.as_message())
        return {
            "messages": messages,
            "passos": s.get("passos", 0) + 1,
            "tokens_in": s.get("tokens_in", 0) + res.input_tokens,
            "tokens_out": s.get("tokens_out", 0) + res.output_tokens,
        }

    @tracing.observe("ferramentas")
    def n_ferramentas(s: AgentState) -> dict:
        ultima = s["messages"][-1]
        fontes = list(s.get("fontes") or [])
        log_ferr = list(s.get("ferramentas") or [])
        eventos = list(s.get("eventos") or [])
        artefatos = list(s.get("artefatos") or [])
        resultados = []
        for call in ultima.get("calls", []):
            t0 = time.perf_counter()
            out = tool_registry.executar(call["name"], call.get("args") or {}, s["ctx"], deps)
            # Renumera refs da base de conhecimento para não colidir entre chamadas.
            offset = sum(1 for f in fontes if f.get("tipo") == "conhecimento")
            if offset and isinstance(out.data, dict):
                for t in out.data.get("trechos", []):
                    t["ref"] += offset
                for f in out.fontes:
                    if f.get("tipo") == "conhecimento":
                        f["ref"] += offset
            for f in out.fontes:
                if f not in fontes:
                    fontes.append(f)
            eventos.extend(out.eventos)
            ok = not (isinstance(out.data, dict) and "erro" in out.data)
            if ok and call["name"] in ARTEFATOS_VISUAIS:
                artefatos.append({"tipo": call["name"], "dados": out.data})
            log_ferr.append({"nome": call["name"], "args": call.get("args"), "ok": ok,
                             "ms": round((time.perf_counter() - t0) * 1000)})
            resultados.append({"name": call["name"], "response": out.data})
        messages = [*s["messages"], {"role": "tool", "results": resultados}]
        return {"messages": messages, "fontes": fontes, "ferramentas": log_ferr, "eventos": eventos,
                "artefatos": artefatos}

    @tracing.observe("responder")
    def n_responder(s: AgentState) -> dict:
        intencao = s.get("intencao")
        if intencao == "fora_do_escopo":
            return {"resposta": FORA_DO_ESCOPO}
        if intencao == "saudacao":
            modelo = SAUDACAO_INTERNO if s["ctx"].interno else SAUDACAO_CLIENTE
            return {"resposta": modelo.format(marca=settings.brand_name)}
        ultima = s["messages"][-1] if s.get("messages") else {}
        if ultima.get("role") == "model" and not ultima.get("calls") and ultima.get("text"):
            return {"resposta": ultima["text"]}
        # Limite de passos atingido: força resposta final sem novas ferramentas.
        res = deps.llm.chat(
            s["messages"],
            system=system_prompt(s["ctx"], s.get("resumo"))
            + "\nLimite de consultas atingido: responda agora com o que já foi obtido.",
            tools=tool_registry.specs_para(s["ctx"].papel),
            force_text=True,
        )
        return {
            "resposta": res.text or "Não consegui concluir agora. Posso encaminhar você a um consultor?",
            "tokens_in": s.get("tokens_in", 0) + res.input_tokens,
            "tokens_out": s.get("tokens_out", 0) + res.output_tokens,
        }

    @tracing.observe("salvar")
    def n_salvar(s: AgentState) -> dict:
        latencia = round((time.perf_counter() - s["inicio"]) * 1000)
        trace = tracing.trace_id()
        fontes = s.get("fontes") or []
        meta = {
            "intencao": s.get("intencao"), "cache_hit": s.get("cache_hit", False), "fontes": fontes,
            "ferramentas": s.get("ferramentas", []), "passos": s.get("passos", 0), "latencia_ms": latencia,
            "tokens_in": s.get("tokens_in", 0), "tokens_out": s.get("tokens_out", 0), "trace_id": trace,
        }
        ctx = s["ctx"]
        mensagem_id = deps.memory.salvar_turno(ctx.conversa_id, s["pergunta"], s["resposta"], meta)

        usou_conhecimento = any(f.get("tipo") == "conhecimento" for f in fontes)
        falhou = any(not f["ok"] for f in s.get("ferramentas", []))
        if (deps.cache and _cacheavel(s) and not s.get("cache_hit") and usou_conhecimento
                and not falhou and not s.get("eventos") and s.get("embedding")):
            deps.cache.store(s["pergunta_autonoma"], s["embedding"], s["resposta"], fontes, s["intencao"])
        try:
            deps.memory.talvez_resumir(ctx.conversa_id, deps.llm)
        except Exception:  # noqa: BLE001 - resumo é best-effort
            log.exception("resumo_falhou")
        return {"mensagem_id": mensagem_id, "latencia_ms": latencia, "trace_id": trace}

    # ------------------------------------------------------------------ rotas
    def r_classificar(s: AgentState) -> str:
        if s["intencao"] in ("saudacao", "fora_do_escopo"):
            return "responder"
        if _cacheavel(s) and deps.cache is not None:
            return "checar_cache"
        return "agente"

    def r_agente(s: AgentState) -> str:
        return "ferramentas" if s["messages"][-1].get("calls") else "responder"

    def r_ferramentas(s: AgentState) -> str:
        return "responder" if s.get("passos", 0) >= settings.max_agent_steps else "agente"

    g = StateGraph(AgentState)
    g.add_node("classificar", n_classificar)
    g.add_node("checar_cache", n_checar_cache)
    g.add_node("agente", n_agente)
    g.add_node("ferramentas", n_ferramentas)
    g.add_node("responder", n_responder)
    g.add_node("salvar", n_salvar)
    g.add_edge(START, "classificar")
    g.add_conditional_edges("classificar", r_classificar, ["responder", "checar_cache", "agente"])
    g.add_conditional_edges("checar_cache", lambda s: "salvar" if s.get("cache_hit") else "agente",
                            ["salvar", "agente"])
    g.add_conditional_edges("agente", r_agente, ["ferramentas", "responder"])
    g.add_conditional_edges("ferramentas", r_ferramentas, ["agente", "responder"])
    g.add_edge("responder", "salvar")
    g.add_edge("salvar", END)
    return g.compile()


def estado_inicial(pergunta: str, ctx: ToolContext, historico: list[dict], resumo: str | None) -> dict[str, Any]:
    return {
        "pergunta": pergunta, "ctx": ctx, "historico": historico, "resumo": resumo,
        "inicio": time.perf_counter(), "passos": 0, "fontes": [], "ferramentas": [], "eventos": [], "artefatos": [],
        "tokens_in": 0, "tokens_out": 0, "cache_hit": False, "messages": [],
    }
