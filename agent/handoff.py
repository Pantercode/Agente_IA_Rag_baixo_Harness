"""Passagem de bastão para o vendedor humano.

Fluxo: valida o lead -> gera o briefing -> abre transação de escrita -> roteia (domain.roteamento)
considerando quem tem vaga -> se ninguém tem vaga, entra na fila com posição -> grava -> notifica.
O briefing chama o modelo, por isso fica fora da transação.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

import httpx

from agent import fila
from agent.context import ToolContext
from core.config import settings
from core.db import Conexao
from core.llm import to_jsonable
from core.logging import get_logger
from domain import roteamento, scoring

log = get_logger(__name__)


def _briefing_padrao(lead: dict, motivo: str) -> str:
    nec = lead.get("necessidade") or {}
    return (
        f"**Cliente:** {lead.get('empresa') or 'não informado'} ({lead.get('uf') or '?'}), "
        f"contato {lead.get('nome_contato') or '-'} {lead.get('telefone') or ''} {lead.get('email') or ''}\n"
        f"**Interesse:** {'compra' if lead.get('modalidade') == 'compra' else 'locação'}\n"
        f"**Necessidade:** {nec.get('resumo_necessidade') or '-'}\n"
        f"**Recomendação técnica:** {lead.get('modelo_sugerido') or '-'}\n"
        f"**Orçamento simulado:** {lead.get('valor_estimado') or '-'}\n"
        f"**Próximo passo sugerido:** {motivo}"
    )


def _gerar_briefing(deps: Any, ctx: ToolContext, lead: dict, motivo: str, prompt: str) -> str:
    conversa = "\n".join(f"{m['papel']}: {m['conteudo'][:400]}" for m in ctx.transcript[-8:])
    try:
        res = deps.llm.chat(
            [{"role": "user", "text": prompt.format(lead=json.dumps(to_jsonable(lead), ensure_ascii=False),
                                                     conversa=conversa or "(sem histórico)")}],
            system="Você prepara briefings objetivos para equipes comerciais B2B.",
            model=settings.llm_fast_model,
        )
        return res.text or _briefing_padrao(lead, motivo)
    except Exception:  # noqa: BLE001 - briefing nunca bloqueia o handoff
        log.exception("briefing_falhou")
        return _briefing_padrao(lead, motivo)


def _notificar(payload: dict) -> None:
    if not settings.handoff_webhook_url:
        return
    try:
        httpx.post(settings.handoff_webhook_url, json=payload, timeout=5)
    except httpx.HTTPError:
        log.warning("webhook_handoff_falhou")


def _ja_encaminhado(conn: Conexao, lead_id: Any) -> dict | None:
    existente = conn.execute(
        """SELECT h.id, h.status, h.prioridade, h.sla_primeiro_contato, v.nome
           FROM agent.handoffs h LEFT JOIN analytics.dim_vendedor v ON v.vendedor_id = h.vendedor_id
           WHERE h.lead_id = ? AND h.status IN ('na_fila', 'aberto', 'aceito')""",
        (lead_id,),
    ).fetchone()
    if existente:
        if existente["status"] == "na_fila":
            return {"ja_encaminhado": True, "na_fila": True,
                               "posicao": fila.posicao_na_fila(conn, existente["id"])}
        return {"ja_encaminhado": True, "vendedor": existente["nome"],
                           "prioridade": existente["prioridade"],
                           "contato_ate": existente["sla_primeiro_contato"]}
    return None


def executar_handoff(motivo: str, ctx: ToolContext, deps: Any, prompt_briefing: str):
    from agent.tools import ToolOutput

    with deps.banco.connection() as conn:
        lead = conn.execute("SELECT * FROM agent.leads WHERE conversa_id = ?", (ctx.conversa_id,)).fetchone()
        if not lead:
            return ToolOutput({"erro": "lead_inexistente",
                               "acao": "Use registrar_lead com empresa, UF e telefone ou e-mail antes de encaminhar."})
        if not (lead["telefone"] or lead["email"]) and ctx.papel != "cliente":
            return ToolOutput({"erro": "contato_faltando",
                               "acao": "Peça telefone ou e-mail ao cliente e registre com registrar_lead."})

        if existente := _ja_encaminhado(conn, lead["id"]):
            return ToolOutput(existente)

        carteira = None
        if lead["cliente_id"]:
            r = conn.execute("SELECT vendedor_id FROM analytics.dim_cliente WHERE cliente_id = ?",
                             (lead["cliente_id"],)).fetchone()
            carteira = r and r["vendedor_id"]

        valor = float(lead["valor_estimado"]) if lead["valor_estimado"] else None
        lead_rot = roteamento.LeadRoteavel(uf=lead["uf"], segmento=lead["segmento"], categoria=lead["categoria"],
                                           valor_estimado=valor, vendedor_carteira_id=carteira)
        prioridade, sla = scoring.prioridade_e_sla(lead["temperatura"] or "frio", valor,
                                                   settings.lead_valor_key_account)

    briefing = _gerar_briefing(deps, ctx, dict(lead), motivo, prompt_briefing)

    with deps.banco.connection(escrita=True) as conn:  # ninguém mais mexe na ocupação até o commit
        if existente := _ja_encaminhado(conn, lead["id"]):  # pedido repetido enquanto o briefing era escrito
            return ToolOutput(existente)
        vendedores, info = fila.carregar_vendedores(conn)
        decisao = roteamento.rotear(lead_rot, vendedores, settings.lead_valor_senior, settings.lead_valor_key_account)
        requisitos = {"uf": lead["uf"], "segmento": lead["segmento"], "categoria": lead["categoria"],
                      "valor_estimado": valor, "nacional": decisao.regra == "senioridade_nacional"}
        motivo_json = {"regra": decisao.regra, "motivo_cliente": motivo, "candidatos": decisao.candidatos}
        v = decisao.vendedor
        h = conn.execute(
            """INSERT INTO agent.handoffs (lead_id, vendedor_id, requisitos, motivo_roteamento, briefing,
                                           prioridade, sla_primeiro_contato, status, atribuido_em)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING id""",
            (lead["id"], v.id if v else None, json.dumps(requisitos), json.dumps(motivo_json, ensure_ascii=False),
             briefing, prioridade, sla, "aberto" if v else "na_fila", datetime.now().astimezone() if v else None),
        ).fetchone()
        conn.execute("UPDATE agent.leads SET status = 'encaminhado', atualizado_em = now() WHERE id = ?",
                     (lead["id"],))

        if v is None:
            resultado = {
                "handoff_id": str(h["id"]),
                "na_fila": True,
                "posicao": fila.posicao_na_fila(conn, h["id"]),
                "prioridade": prioridade,
                "tempo_medio_atendimento_min": fila.tempo_medio_atendimento_min(conn),
                "mensagem": "Todos os consultores da região estão em atendimento; o próximo a ficar livre assume.",
            }
        else:
            contato = info[v.id]
            resultado = {
                "handoff_id": str(h["id"]),
                "na_fila": False,
                "vendedor": v.nome,
                "filial": v.filial,
                "telefone_vendedor": contato["telefone"],
                "email_vendedor": contato["email"],
                "prioridade": prioridade,
                "contato_ate": sla.isoformat(),
                "criterio": decisao.regra,
            }

    _notificar({"evento": "handoff_criado", **to_jsonable(resultado), "briefing": briefing})
    log.info("handoff_criado", vendedor_id=v.id if v else None, regra=decisao.regra, prioridade=prioridade)
    return ToolOutput(resultado, eventos=[{"tipo": "handoff", **to_jsonable(resultado)}])
