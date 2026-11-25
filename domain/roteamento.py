"""Roteamento de leads para vendedores, com fila e capacidade.

Atribuição de um lead novo:
1. Carteira: cliente já atendido vai para o próprio vendedor, se ele tiver vaga.
2. Elegibilidade: vendedor ativo, que cobre a UF e tem senioridade compatível com o ticket.
3. Capacidade: só entra quem está abaixo do limite de atendimentos simultâneos.
4. Pontuação: especialidade, segmento, conversão recente e capacidade livre.
Se nenhum elegível tiver vaga, o lead vai para a FILA (Decisao.vendedor = None).

Despacho da fila (quando um vendedor conclui um atendimento):
o vendedor liberado puxa o item mais prioritário e mais antigo que ele pode atender.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime

NIVEIS = ("junior", "pleno", "senior", "key_account")
PRIORIDADE_ORDEM = {"urgente": 0, "alta": 1, "media": 2, "baixa": 3}


@dataclass
class Vendedor:
    id: int
    nome: str
    ufs: list[str]
    segmentos: list[str]
    especialidades: list[str]
    nivel: str
    capacidade_dia: int
    carga_atual: int = 0          # atendimentos ativos agora (aberto + aceito)
    conversao_90d: float = 0.0    # 0..1
    ativo: bool = True
    filial: str | None = None

    @property
    def limite_simultaneo(self) -> int:
        """Atendimentos ativos ao mesmo tempo (≈ 1/3 da capacidade diária, mínimo 1)."""
        return max(1, self.capacidade_dia // 3)

    @property
    def tem_vaga(self) -> bool:
        return self.ativo and self.carga_atual < self.limite_simultaneo


@dataclass
class LeadRoteavel:
    uf: str | None
    segmento: str | None = None
    categoria: str | None = None
    valor_estimado: float | None = None
    vendedor_carteira_id: int | None = None


@dataclass
class Decisao:
    vendedor: Vendedor | None     # None = foi para a fila
    regra: str
    candidatos: list[dict] = field(default_factory=list)


@dataclass
class ItemFila:
    id: str
    lead: LeadRoteavel
    prioridade: str
    criado_em: datetime
    nacional: bool = False  # nenhum vendedor cobria a UF: qualquer UF serve no despacho


def niveis_permitidos(valor: float | None, limite_senior: float, limite_key: float) -> set[str]:
    if valor and valor >= limite_key:
        return {"key_account"}
    if valor and valor >= limite_senior:
        return {"senior", "key_account"}
    return set(NIVEIS)


def pode_atender(v: Vendedor, lead: LeadRoteavel, limite_senior: float, limite_key: float) -> bool:
    return (
        v.ativo
        and (not lead.uf or lead.uf in v.ufs)
        and v.nivel in niveis_permitidos(lead.valor_estimado, limite_senior, limite_key)
    )


def _pontuar(v: Vendedor, lead: LeadRoteavel) -> dict:
    p: dict[str, float] = {}
    p["especialidade"] = 30 if lead.categoria and lead.categoria in v.especialidades else 0
    p["segmento"] = 20 if lead.segmento and lead.segmento in v.segmentos else 0
    p["conversao"] = round(40 * v.conversao_90d, 1)
    livre = max(0.0, 1 - v.carga_atual / v.limite_simultaneo)
    p["capacidade_livre"] = round(25 * livre, 1)
    return p


def rotear(
    lead: LeadRoteavel,
    vendedores: list[Vendedor],
    limite_senior: float = 30000,
    limite_key: float = 120000,
) -> Decisao:
    ativos = [v for v in vendedores if v.ativo]
    if not ativos:
        raise ValueError("nenhum vendedor ativo")

    if lead.vendedor_carteira_id:
        dono = next((v for v in ativos if v.id == lead.vendedor_carteira_id), None)
        if dono and dono.tem_vaga:
            return Decisao(dono, "carteira", [{"vendedor_id": dono.id, "nome": dono.nome, "regra": "carteira"}])

    elegiveis = [v for v in ativos if pode_atender(v, lead, limite_senior, limite_key)]
    regra = "uf+senioridade"
    if not elegiveis:
        # Ninguém cobre a UF com a senioridade exigida: abre para a senioridade em nível nacional.
        permitidos = niveis_permitidos(lead.valor_estimado, limite_senior, limite_key)
        elegiveis = [v for v in ativos if v.nivel in permitidos] or ativos
        regra = "senioridade_nacional"

    com_vaga = [v for v in elegiveis if v.tem_vaga]
    if not com_vaga:
        return Decisao(None, "fila", [
            {"vendedor_id": v.id, "nome": v.nome, "carga": v.carga_atual, "limite": v.limite_simultaneo}
            for v in elegiveis[:5]
        ])

    ranking = []
    for v in com_vaga:
        pts = _pontuar(v, lead)
        ranking.append((sum(pts.values()), -v.carga_atual, -v.id, v, pts))
    ranking.sort(key=lambda t: t[:3], reverse=True)
    return Decisao(
        vendedor=ranking[0][3],
        regra=regra,
        candidatos=[
            {"vendedor_id": v.id, "nome": v.nome, "total": round(total, 1), "pontos": pts}
            for total, _, _, v, pts in ranking[:5]
        ],
    )


def ordenar_fila(itens: list[ItemFila]) -> list[ItemFila]:
    return sorted(itens, key=lambda i: (PRIORIDADE_ORDEM.get(i.prioridade, 9), i.criado_em))


def proximo_da_fila(
    vendedor: Vendedor, fila: list[ItemFila], limite_senior: float = 30000, limite_key: float = 120000
) -> ItemFila | None:
    """Item mais prioritário/antigo que este vendedor pode atender (ou None)."""
    if not vendedor.tem_vaga:
        return None
    for item in ordenar_fila(fila):
        lead = replace(item.lead, uf=None) if item.nacional else item.lead
        if pode_atender(vendedor, lead, limite_senior, limite_key):
            return item
    return None
