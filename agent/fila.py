"""Fila de atendimento humano (persistida em agent.handoffs).

Quem muda a ocupação dos vendedores precisa de uma transação de escrita
(`banco().connection(escrita=True)`). Elas rodam uma por vez no processo: duas requisições
simultâneas nunca atribuem o mesmo cliente a dois vendedores nem estouram o limite de um deles.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta

from core.config import settings
from core.db import Conexao
from core.logging import get_logger
from domain import roteamento

log = get_logger(__name__)

SLA_POR_PRIORIDADE = {
    "urgente": timedelta(minutes=15),
    "alta": timedelta(minutes=30),
    "media": timedelta(hours=2),
    "baixa": timedelta(hours=24),
}


def carregar_vendedores(conn: Conexao) -> tuple[list[roteamento.Vendedor], dict[int, dict]]:
    rows = conn.execute(
        """SELECT v.vendedor_id, v.nome, v.ufs, v.segmentos, v.especialidades, v.nivel, v.capacidade_dia,
                  v.conversao_90d, v.ativo, v.filial_codigo, v.telefone, v.email,
                  coalesce(h.ativos, 0) AS carga
           FROM analytics.dim_vendedor v
           LEFT JOIN (SELECT vendedor_id, count(*) AS ativos FROM agent.handoffs
                      WHERE status IN ('aberto', 'aceito') GROUP BY 1) h USING (vendedor_id)"""
    ).fetchall()
    vendedores = [
        roteamento.Vendedor(
            id=r["vendedor_id"], nome=r["nome"], ufs=list(r["ufs"]), segmentos=list(r["segmentos"]),
            especialidades=list(r["especialidades"]), nivel=r["nivel"], capacidade_dia=r["capacidade_dia"],
            carga_atual=int(r["carga"]), conversao_90d=float(r["conversao_90d"] or 0), ativo=r["ativo"],
            filial=r["filial_codigo"],
        )
        for r in rows
    ]
    return vendedores, {r["vendedor_id"]: r for r in rows}


def _lead_de_requisitos(req: dict) -> roteamento.LeadRoteavel:
    return roteamento.LeadRoteavel(
        uf=req.get("uf"), segmento=req.get("segmento"), categoria=req.get("categoria"),
        valor_estimado=req.get("valor_estimado"),
    )


def posicao_na_fila(conn: Conexao, handoff_id: str) -> int | None:
    r = conn.execute(
        """SELECT pos FROM (
               SELECT id, row_number() OVER (
                   ORDER BY CASE prioridade WHEN 'urgente' THEN 0 WHEN 'alta' THEN 1 WHEN 'media' THEN 2 ELSE 3 END,
                            criado_em) AS pos
               FROM agent.handoffs WHERE status = 'na_fila') f
           WHERE id::VARCHAR = ?""",
        (str(handoff_id),),
    ).fetchone()
    return int(r["pos"]) if r else None


def tempo_medio_atendimento_min(conn: Conexao) -> float | None:
    r = conn.execute(
        """SELECT percentile_cont(0.5) WITHIN GROUP (
                  ORDER BY extract(epoch FROM concluido_em - atribuido_em) / 60) AS m
           FROM agent.handoffs WHERE status = 'concluido' AND concluido_em > now() - interval '30 days'"""
    ).fetchone()
    return round(float(r["m"]), 1) if r and r["m"] is not None else None


def despachar(conn: Conexao) -> list[dict]:
    """Atribui itens da fila a vendedores com vaga. Exige transação de escrita."""
    vendedores, info = carregar_vendedores(conn)
    fila_rows = conn.execute(
        "SELECT id, requisitos, prioridade, criado_em, motivo_roteamento FROM agent.handoffs WHERE status = 'na_fila'"
    ).fetchall()
    fila = [
        roteamento.ItemFila(
            id=str(r["id"]), lead=_lead_de_requisitos(r["requisitos"]), prioridade=r["prioridade"],
            criado_em=r["criado_em"], nacional=bool(r["requisitos"].get("nacional")),
        )
        for r in fila_rows
    ]
    atribuidos: list[dict] = []
    # Vendedores com mais folga e melhor conversão puxam primeiro.
    for v in sorted(vendedores, key=lambda v: (v.carga_atual - v.limite_simultaneo, -v.conversao_90d)):
        while fila and (item := roteamento.proximo_da_fila(v, fila, settings.lead_valor_senior,
                                                           settings.lead_valor_key_account)):
            agora = datetime.now().astimezone()
            conn.execute(
                """UPDATE agent.handoffs
                   SET status = 'aberto', vendedor_id = ?, atribuido_em = ?,
                       sla_primeiro_contato = ?,
                       motivo_roteamento = json_merge_patch(motivo_roteamento, ?::JSON)
                   WHERE id::VARCHAR = ? AND status = 'na_fila'""",
                (v.id, agora, agora + SLA_POR_PRIORIDADE[item.prioridade],
                 json.dumps({"despacho": "fila", "vendedor_liberado": v.id}), item.id),
            )
            conn.execute(
                """UPDATE agent.leads SET status = 'encaminhado', atualizado_em = now()
                   WHERE id = (SELECT lead_id FROM agent.handoffs WHERE id::VARCHAR = ?)""",
                (item.id,),
            )
            fila.remove(item)
            v.carga_atual += 1
            atribuidos.append({"handoff_id": item.id, "vendedor_id": v.id, "vendedor": info[v.id]["nome"]})
            log.info("fila_despachada", handoff_id=item.id, vendedor_id=v.id)
    return atribuidos


def concluir(conn: Conexao, handoff_id: str, resultado: str,
             vendedor_id: int | None, gestor: bool) -> dict | None:
    """Encerra um atendimento (ganho/perdido), libera o vendedor e despacha a fila.

    Exige transação de escrita."""
    r = conn.execute(
        """UPDATE agent.handoffs
           SET status = 'concluido', resultado = ?, concluido_em = now(),
               aceito_em = coalesce(aceito_em, now())
           WHERE id::VARCHAR = ? AND status IN ('aberto', 'aceito') AND (? OR vendedor_id = ?)
           RETURNING lead_id, vendedor_id""",
        (resultado, handoff_id, gestor, vendedor_id),
    ).fetchone()
    if not r:
        return None
    conn.execute("UPDATE agent.leads SET status = ?, atualizado_em = now() WHERE id = ?",
                 (resultado, r["lead_id"]))
    return {"liberado": r["vendedor_id"], "atribuidos_da_fila": despachar(conn)}
