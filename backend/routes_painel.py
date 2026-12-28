"""Painel comercial e operação do agente (equipe interna).

Vendedor vê só os próprios números; gestor vê tudo. Lê apenas marts do dbt e o schema agent.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from agent import fila
from backend.auth import Sessao, exigir_gestor, exigir_interno, sessao_atual
from core.db import banco

router = APIRouter(prefix="/api", tags=["painel"])


def _filtro_vendedor(s: Sessao) -> int | None:
    return None if s.papel == "gestor" else s.usuario_id


@router.get("/painel/resumo", summary="KPIs principais do mês")
def resumo(s: Sessao = Depends(exigir_interno)) -> dict:
    vid = _filtro_vendedor(s)
    with banco().connection() as conn:
        rec = conn.execute(
            """SELECT
                 coalesce(sum(receita) FILTER (WHERE mes = date_trunc('month', current_date)), 0) AS mes_atual,
                 coalesce(sum(receita) FILTER (WHERE mes = date_trunc('month', current_date) - interval '1 month'), 0)
                     AS mes_anterior
               FROM analytics.fct_receita_mensal WHERE $v::int IS NULL OR vendedor_id = $v""",
            {"v": vid},
        ).fetchone()
        meta = conn.execute(
            "SELECT coalesce(sum(meta_mensal), 0) AS meta FROM analytics.dim_vendedor "
            "WHERE ativo AND ($v::int IS NULL OR vendedor_id = $v)",
            {"v": vid},
        ).fetchone()
        contratos = conn.execute(
            "SELECT count(*) AS ativos FROM analytics.fct_contratos WHERE status = 'ativo' "
            "AND ($v::int IS NULL OR vendedor_id = $v)",
            {"v": vid},
        ).fetchone()
        frota = conn.execute(
            """SELECT round(100.0 * sum(locados) / nullif(sum(total_locacao), 0), 1) AS utilizacao,
                      sum(disponiveis) AS disponiveis FROM analytics.fct_disponibilidade"""
        ).fetchone()
        funil = conn.execute(
            """SELECT count(*) FILTER (WHERE em_aberto) AS leads_abertos,
                      round(100.0 * count(*) FILTER (WHERE status = 'ganho')
                            / nullif(count(*) FILTER (WHERE status IN ('ganho','perdido')), 0), 1) AS conversao_90d
               FROM analytics.fct_funil_leads
               WHERE criado_em >= now() - interval '90 days' AND ($v::int IS NULL OR vendedor_id = $v)""",
            {"v": vid},
        ).fetchone()
        handoffs = conn.execute(
            """SELECT count(*) FILTER (WHERE criado_em::date = current_date) AS hoje,
                      count(*) FILTER (WHERE status = 'aberto' AND sla_primeiro_contato < now()) AS sla_estourado
               FROM agent.handoffs WHERE $v::int IS NULL OR vendedor_id = $v""",
            {"v": vid},
        ).fetchone()
    atual, anterior = float(rec["mes_atual"]), float(rec["mes_anterior"])
    return {
        "escopo": "equipe" if vid is None else "vendedor",
        "receita_mes_atual": atual,
        "receita_mes_anterior": anterior,
        "variacao_pct": round(100 * (atual - anterior) / anterior, 1) if anterior else None,
        "meta_mes": float(meta["meta"]),
        "atingimento_pct": round(100 * atual / float(meta["meta"]), 1) if meta["meta"] else None,
        "contratos_ativos": contratos["ativos"],
        "utilizacao_frota_pct": float(frota["utilizacao"] or 0),
        "unidades_disponiveis": frota["disponiveis"],
        "leads_abertos": funil["leads_abertos"],
        "conversao_90d_pct": float(funil["conversao_90d"] or 0),
        "handoffs_hoje": handoffs["hoje"],
        "handoffs_sla_estourado": handoffs["sla_estourado"],
    }


@router.get("/painel/receita-mensal", summary="Série de receita mensal")
def receita_mensal(meses: int = Query(12, ge=1, le=18), s: Sessao = Depends(exigir_interno)) -> list[dict]:
    with banco().connection() as conn:
        return conn.execute(
            """SELECT mes, round(sum(receita)::numeric, 2)::DOUBLE AS receita, sum(contratos)::int AS contratos
               FROM analytics.fct_receita_mensal
               WHERE mes > date_trunc('month', current_date) - to_months($m::INT)
                 AND ($v::int IS NULL OR vendedor_id = $v)
               GROUP BY mes ORDER BY mes""",
            {"m": meses, "v": _filtro_vendedor(s)},
        ).fetchall()


@router.get("/painel/receita-categoria", summary="Receita por categoria de equipamento")
def receita_categoria(meses: int = Query(3, ge=1, le=18), s: Sessao = Depends(exigir_interno)) -> list[dict]:
    with banco().connection() as conn:
        return conn.execute(
            """SELECT categoria, round(sum(receita)::numeric, 2)::DOUBLE AS receita
               FROM analytics.fct_receita_mensal
               WHERE mes > date_trunc('month', current_date) - to_months($m::INT)
                 AND ($v::int IS NULL OR vendedor_id = $v)
               GROUP BY categoria ORDER BY receita DESC""",
            {"m": meses, "v": _filtro_vendedor(s)},
        ).fetchall()


@router.get("/painel/receita-tipo", summary="Receita por tipo de negócio: locação, venda e treinamento")
def receita_tipo(meses: int = Query(3, ge=1, le=18), s: Sessao = Depends(exigir_interno)) -> list[dict]:
    with banco().connection() as conn:
        return conn.execute(
            """SELECT tipo, round(sum(receita), 2) AS receita, sum(contratos)::INT AS contratos
               FROM analytics.fct_receita_mensal
               WHERE mes > date_trunc('month', current_date) - to_months($m::INT)
                 AND ($v::INT IS NULL OR vendedor_id = $v)
               GROUP BY tipo ORDER BY receita DESC""",
            {"m": meses, "v": _filtro_vendedor(s)},
        ).fetchall()


@router.get("/painel/ocupacao", summary="Utilização da frota por categoria")
def ocupacao(filial: str | None = Query(None, pattern=r"^[A-Za-z]{3}$"), _: Sessao = Depends(exigir_interno)) -> list[dict]:
    with banco().connection() as conn:
        return conn.execute(
            """SELECT categoria, sum(total_locacao)::int AS total, sum(locados)::int AS locados,
                      sum(disponiveis)::int AS disponiveis, sum(manutencao)::int AS manutencao,
                      round(100.0 * sum(locados) / nullif(sum(total_locacao), 0), 1)::DOUBLE AS utilizacao_pct
               FROM analytics.fct_disponibilidade
               WHERE $f::VARCHAR IS NULL OR filial_codigo = upper($f)
               GROUP BY categoria ORDER BY utilizacao_pct DESC""",
            {"f": filial},
        ).fetchall()


@router.get("/painel/vendedores", summary="Ranking do mês (gestor)")
def vendedores(_: Sessao = Depends(exigir_gestor)) -> list[dict]:
    with banco().connection() as conn:
        return conn.execute(
            """SELECT v.vendedor_id, v.nome, v.nivel, v.filial_codigo, v.meta_mensal, v.receita_mes_atual,
                      round((100 * v.receita_mes_atual / nullif(v.meta_mensal, 0))::numeric, 1)::DOUBLE AS atingimento_pct,
                      round((100 * v.conversao_90d)::numeric, 1)::DOUBLE AS conversao_90d_pct,
                      v.leads_abertos,
                      (SELECT count(*) FROM agent.handoffs h WHERE h.vendedor_id = v.vendedor_id
                         AND h.status = 'aberto')::int AS handoffs_abertos
               FROM analytics.dim_vendedor v WHERE v.ativo
               ORDER BY atingimento_pct DESC NULLS LAST"""
        ).fetchall()


@router.get("/painel/agente", summary="Métricas de operação do agente (gestor)")
def metricas_agente(dias: int = Query(30, ge=1, le=180), _: Sessao = Depends(exigir_gestor)) -> dict:
    p = {"d": dias}
    with banco().connection() as conn:
        geral = conn.execute(
            """SELECT count(*)::int AS respostas,
                      round(100.0 * avg(cache_hit::int), 1)::DOUBLE AS cache_hit_pct,
                      percentile_cont(0.5) WITHIN GROUP (ORDER BY latencia_ms)::int AS latencia_p50_ms,
                      percentile_cont(0.95) WITHIN GROUP (ORDER BY latencia_ms)::int AS latencia_p95_ms,
                      coalesce(sum(tokens_entrada), 0)::int AS tokens_entrada,
                      coalesce(sum(tokens_saida), 0)::int AS tokens_saida
               FROM agent.mensagens
               WHERE papel = 'assistant' AND criado_em >= now() - to_days($d::INT)""",
            p,
        ).fetchone()
        intencoes = conn.execute(
            """SELECT intencao, count(*)::int AS total FROM agent.mensagens
               WHERE papel = 'assistant' AND criado_em >= now() - to_days($d::INT)
               GROUP BY 1 ORDER BY 2 DESC""",
            p,
        ).fetchall()
        ferramentas = conn.execute(
            """SELECT f->>'nome' AS ferramenta, count(*)::int AS chamadas,
                      round(100.0 * avg(((f->>'ok')::boolean)::int), 1)::DOUBLE AS sucesso_pct
               FROM agent.mensagens m, unnest(from_json(m.ferramentas, '["json"]')) AS t(f)
               WHERE m.criado_em >= now() - to_days($d::INT)
               GROUP BY 1 ORDER BY 2 DESC""",
            p,
        ).fetchall()
        feedback = conn.execute(
            """SELECT count(*)::int AS total, round(100.0 * avg((nota = 1)::int), 1)::DOUBLE AS positivo_pct
               FROM agent.feedback WHERE criado_em >= now() - to_days($d::INT)""",
            p,
        ).fetchone()
        handoffs = conn.execute(
            """SELECT prioridade, count(*)::int AS total FROM agent.handoffs
               WHERE criado_em >= now() - to_days($d::INT) GROUP BY 1""",
            p,
        ).fetchall()
    return {"geral": geral, "intencoes": intencoes, "ferramentas": ferramentas,
            "feedback": feedback, "handoffs_por_prioridade": handoffs}


@router.get("/handoffs", summary="Fila de atendimentos encaminhados")
def listar_handoffs(s: Sessao = Depends(exigir_interno)) -> list[dict]:
    with banco().connection() as conn:
        return conn.execute(
            """SELECT h.id, h.vendedor_id, h.prioridade, h.status, h.sla_primeiro_contato, h.criado_em,
                      h.sla_primeiro_contato < now() AND h.status = 'aberto' AS sla_estourado,
                      h.briefing, h.motivo_roteamento, l.empresa, l.nome_contato, l.telefone, l.email, l.uf,
                      l.modelo_sugerido, l.valor_estimado, l.score, l.temperatura
               FROM agent.handoffs h JOIN agent.leads l ON l.id = h.lead_id
               WHERE h.status IN ('aberto', 'aceito') AND ($v::int IS NULL OR h.vendedor_id = $v)
               ORDER BY h.sla_primeiro_contato LIMIT 50""",
            {"v": _filtro_vendedor(s)},
        ).fetchall()


@router.post("/handoffs/{handoff_id}/aceitar", status_code=204, summary="Vendedor assume o atendimento")
def aceitar_handoff(handoff_id: str, s: Sessao = Depends(exigir_interno)) -> None:
    with banco().connection(escrita=True) as conn:
        r = conn.execute(
            """UPDATE agent.handoffs SET status = 'aceito', aceito_em = now()
               WHERE id::VARCHAR = ? AND status = 'aberto' AND (?::BOOLEAN OR vendedor_id = ?)
               RETURNING lead_id""",
            (handoff_id, s.papel == "gestor", s.usuario_id),
        ).fetchone()
        if not r:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Handoff não encontrado ou já aceito")
        conn.execute("UPDATE agent.leads SET status = 'em_negociacao', atualizado_em = now() WHERE id = ?",
                     (r["lead_id"],))


class ConcluirIn(BaseModel):
    resultado: Literal["ganho", "perdido"]


@router.post("/handoffs/{handoff_id}/concluir", summary="Finaliza o atendimento e libera o vendedor para a fila")
def concluir_handoff(handoff_id: str, body: ConcluirIn, s: Sessao = Depends(exigir_interno)) -> dict:
    with banco().connection(escrita=True) as conn:
        r = fila.concluir(conn, handoff_id, body.resultado, s.usuario_id, s.papel == "gestor")
    if r is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Atendimento não encontrado ou já concluído")
    return r


@router.post("/fila/despachar", summary="Redistribui a fila para quem tiver vaga (gestor)")
def despachar_fila(_: Sessao = Depends(exigir_gestor)) -> dict:
    with banco().connection(escrita=True) as conn:
        return {"atribuidos": fila.despachar(conn)}


@router.get("/fila", summary="Fila de espera e ocupação da equipe")
def ver_fila(_: Sessao = Depends(exigir_interno)) -> dict:
    with banco().connection() as conn:
        espera = conn.execute(
            """SELECT h.id, h.prioridade, h.criado_em, l.empresa, l.uf, l.modelo_sugerido, l.valor_estimado,
                      round(extract(epoch FROM now() - h.criado_em) / 60)::int AS espera_min,
                      row_number() OVER (ORDER BY CASE h.prioridade WHEN 'urgente' THEN 0 WHEN 'alta' THEN 1
                                         WHEN 'media' THEN 2 ELSE 3 END, h.criado_em)::int AS posicao
               FROM agent.handoffs h JOIN agent.leads l ON l.id = h.lead_id
               WHERE h.status = 'na_fila' ORDER BY posicao"""
        ).fetchall()
        vendedores, _info = fila.carregar_vendedores(conn)
        tma = fila.tempo_medio_atendimento_min(conn)
    equipe = [
        {"vendedor_id": v.id, "nome": v.nome, "filial": v.filial, "nivel": v.nivel,
         "ativos": v.carga_atual, "limite": v.limite_simultaneo, "livre": v.tem_vaga}
        for v in sorted(vendedores, key=lambda v: (v.filial or "", v.nome)) if v.ativo
    ]
    return {"espera": espera, "equipe": equipe, "tempo_medio_atendimento_min": tma}


@router.get("/atendimento/{conversa_id}", summary="Status do encaminhamento da conversa (cliente)")
def status_atendimento(conversa_id: str, s: Sessao = Depends(sessao_atual)) -> dict:
    with banco().connection() as conn:
        h = conn.execute(
            """SELECT h.id, h.status, h.prioridade, h.sla_primeiro_contato, v.nome AS vendedor, v.telefone
               FROM agent.conversas c
               JOIN agent.leads l ON l.conversa_id = c.id
               JOIN agent.handoffs h ON h.lead_id = l.id
               LEFT JOIN analytics.dim_vendedor v ON v.vendedor_id = h.vendedor_id
               WHERE c.id::VARCHAR = ? AND c.papel = ? AND c.usuario_id IS NOT DISTINCT FROM ?
               ORDER BY h.criado_em DESC LIMIT 1""",
            (conversa_id, s.papel, s.usuario_id),
        ).fetchone()
        if not h:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Sem encaminhamento nesta conversa")
        pos = fila.posicao_na_fila(conn, h["id"]) if h["status"] == "na_fila" else None
    return {"status": h["status"], "posicao": pos, "vendedor": h["vendedor"], "telefone_vendedor": h["telefone"],
            "contato_ate": h["sla_primeiro_contato"], "prioridade": h["prioridade"]}


@router.get("/painel/qualidade", summary="Acurácia (evals) e assertividade (produção) do assistente")
def qualidade(_: Sessao = Depends(exigir_gestor)) -> dict:
    with banco().connection() as conn:
        evals = conn.execute(
            """SELECT DISTINCT ON (suite, metrica) suite, metrica, valor, amostras, criado_em, execucao_id
               FROM agent.avaliacoes ORDER BY suite, metrica, criado_em DESC"""
        ).fetchall()
        handoff = conn.execute(
            """SELECT count(*) FILTER (WHERE resultado = 'ganho')::int AS ganhos,
                      count(*) FILTER (WHERE resultado = 'perdido')::int AS perdidos,
                      round(100.0 * count(*) FILTER (WHERE aceito_em <= sla_primeiro_contato)
                            / nullif(count(*) FILTER (WHERE aceito_em IS NOT NULL), 0), 1)::DOUBLE AS sla_cumprido_pct,
                      round(avg(extract(epoch FROM atribuido_em - criado_em) / 60)
                            FILTER (WHERE json_exists(motivo_roteamento, '$.despacho')))::int AS espera_media_fila_min,
                      count(*) FILTER (WHERE status = 'na_fila')::int AS na_fila_agora
               FROM agent.handoffs"""
        ).fetchone()
        base = conn.execute(
            """SELECT round(100.0 * count(*) FILTER (WHERE status = 'ganho')
                      / nullif(count(*) FILTER (WHERE status IN ('ganho','perdido')), 0), 1)::DOUBLE AS conversao_pct
               FROM analytics.fct_funil_leads
               WHERE origem_sistema = 'crm' AND criado_em >= now() - interval '90 days'"""
        ).fetchone()
        prod = conn.execute(
            """SELECT round(100.0 * avg((nota = 1)::int), 1)::DOUBLE AS feedback_positivo_pct,
                      count(*)::int AS feedbacks
               FROM agent.feedback WHERE criado_em >= now() - interval '30 days'"""
        ).fetchone()
        falhas = conn.execute(
            """SELECT round(100.0 * avg((NOT (f->>'ok')::boolean)::int), 1)::DOUBLE AS falha_ferramentas_pct
               FROM agent.mensagens m, unnest(from_json(m.ferramentas, '["json"]')) AS t(f)
               WHERE m.criado_em >= now() - interval '30 days'"""
        ).fetchone()
    fechados = handoff["ganhos"] + handoff["perdidos"]
    return {
        "acuracia_offline": evals,
        "assertividade": {
            "conversao_encaminhados_pct": round(100 * handoff["ganhos"] / fechados, 1) if fechados else None,
            "atendimentos_concluidos": fechados,
            "conversao_base_crm_pct": base["conversao_pct"],
            "sla_cumprido_pct": handoff["sla_cumprido_pct"],
            "espera_media_fila_min": handoff["espera_media_fila_min"],
            "na_fila_agora": handoff["na_fila_agora"],
            "feedback_positivo_pct": prod["feedback_positivo_pct"],
            "feedbacks": prod["feedbacks"],
            "falha_ferramentas_pct": falhas["falha_ferramentas_pct"],
        },
    }
