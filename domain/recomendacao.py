"""Motor de recomendação técnica de equipamentos.

Restrições "duras" eliminam modelos inadequados (segurança primeiro);
critérios "suaves" ordenam os que sobram. Toda decisão vem com justificativa.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

PESO_PESSOA_KG = 90  # pessoa + EPI + ferramentas de mão

Tarefa = Literal["pessoas", "carga", "iluminacao"]


@dataclass
class Requisitos:
    tarefa: Tarefa = "pessoas"
    altura_trabalho_m: float | None = None
    alcance_horizontal_m: float | None = None
    ambiente: Literal["interno", "externo", "misto"] | None = None
    terreno: Literal["plano", "irregular"] | None = None
    pessoas: int | None = None
    carga_kg: float | None = None
    largura_max_m: float | None = None  # porta/corredor de acesso
    piso_sensivel: bool | None = None
    energia_preferida: Literal["eletrica", "diesel", "hibrida", "solar"] | None = None


@dataclass
class Recomendacao:
    modelo: dict[str, Any]
    pontuacao: float
    motivos: list[str] = field(default_factory=list)
    alertas: list[str] = field(default_factory=list)


CATEGORIAS_POR_TAREFA = {
    "pessoas": {"tesoura", "lanca_articulada", "lanca_telescopica", "mastro_vertical"},
    "carga": {"manipulador_telescopico"},
    "iluminacao": {"torre_iluminacao"},
}


def _f(m: dict, k: str) -> float:
    return float(m.get(k) or 0)


def _br(v: float) -> str:
    """Decimal no formato brasileiro: 9.9 -> '9,9'."""
    return f"{v:.1f}".replace(".", ",")


def _carga_necessaria(req: Requisitos) -> float:
    return (req.pessoas or 1) * PESO_PESSOA_KG + (req.carga_kg or 0)


def avaliar(m: dict, req: Requisitos) -> tuple[bool, list[str]]:
    """Retorna (apto, motivos_de_exclusao)."""
    motivos: list[str] = []
    if m["categoria"] not in CATEGORIAS_POR_TAREFA[req.tarefa]:
        motivos.append("categoria não atende a tarefa")
    if req.altura_trabalho_m and _f(m, "altura_trabalho_m") < req.altura_trabalho_m:
        motivos.append("altura de trabalho insuficiente")
    if req.alcance_horizontal_m and _f(m, "alcance_horizontal_m") < req.alcance_horizontal_m:
        motivos.append("alcance horizontal insuficiente")
    if req.tarefa == "pessoas" and _f(m, "capacidade_kg") < _carga_necessaria(req):
        motivos.append("capacidade de carga insuficiente")
    if req.tarefa == "carga" and req.carga_kg and _f(m, "capacidade_kg") < req.carga_kg:
        motivos.append("capacidade de carga insuficiente")
    if req.largura_max_m and _f(m, "largura_m") > req.largura_max_m:
        motivos.append("não passa na largura de acesso")
    if req.terreno == "irregular" and m["terreno"] != "irregular":
        motivos.append("exige piso plano e firme")
    if req.ambiente == "interno" and m["energia"] == "diesel":
        motivos.append("motor a diesel não é indicado em ambiente fechado")
    if req.ambiente == "interno" and req.piso_sensivel and not m.get("nao_marca_piso"):
        motivos.append("pneus podem marcar piso sensível")
    return (not motivos, motivos)


def recomendar(modelos: list[dict], req: Requisitos, limite: int = 3) -> dict[str, Any]:
    aptos: list[Recomendacao] = []
    descartes: dict[str, list[str]] = {}
    for m in modelos:
        ok, motivos = avaliar(m, req)
        if not ok:
            descartes[m["sku"]] = motivos
            continue
        score = 100.0
        prs: list[str] = []
        alertas: list[str] = []
        if req.altura_trabalho_m:
            sobra = _f(m, "altura_trabalho_m") - req.altura_trabalho_m
            score -= sobra * 3  # menor máquina que resolve = mais barata e compacta
            prs.append(
                f"alcança {_br(_f(m, 'altura_trabalho_m'))} m de altura de trabalho "
                f"(margem de {_br(sobra)} m)"
            )
        if req.alcance_horizontal_m:
            prs.append(f"alcance horizontal de {_br(_f(m, 'alcance_horizontal_m'))} m")
        if req.energia_preferida and m["energia"] == req.energia_preferida:
            score += 8
            prs.append(f"energia {m['energia']}, como solicitado")
        if req.ambiente == "interno" and m["energia"] in ("eletrica", "hibrida"):
            score += 5
            prs.append("zero emissão no local de trabalho")
        if req.ambiente == "externo" and m.get("tracao_4x4"):
            score += 4
            prs.append("tração 4x4 para canteiro")
        score -= _f(m, "mensal") / 2000  # custo pesa pouco, mas desempata
        if m["categoria"] in ("lanca_articulada", "lanca_telescopica"):
            alertas.append("Operação exige operador capacitado (NR-18) e cinto paraquedista preso ao ponto de ancoragem da cesta.")
        if req.tarefa == "pessoas" and (req.altura_trabalho_m or 0) > 2:
            alertas.append("Trabalho acima de 2 m: equipe com treinamento NR-35 válido.")
        if req.tarefa == "carga":
            alertas.append("Manipulador não transporta pessoas sem cesto homologado; operador habilitado obrigatório.")
        if m["energia"] == "diesel" and req.ambiente in (None, "misto"):
            alertas.append("Modelo a diesel: usar apenas em áreas ventiladas.")
        aptos.append(Recomendacao(modelo=m, pontuacao=round(score, 1), motivos=prs, alertas=alertas))

    aptos.sort(key=lambda r: (-r.pontuacao, _f(r.modelo, "mensal")))
    faltando = [
        nome
        for nome, valor in (
            ("altura de trabalho", req.altura_trabalho_m if req.tarefa == "pessoas" else 1),
            ("ambiente (interno/externo)", req.ambiente),
            ("tipo de piso", req.terreno),
        )
        if valor is None
    ]
    return {
        "recomendados": [
            {
                "sku": r.modelo["sku"],
                "nome": r.modelo["nome"],
                "categoria": r.modelo["categoria"],
                "energia": r.modelo["energia"],
                "altura_trabalho_m": _f(r.modelo, "altura_trabalho_m"),
                "alcance_horizontal_m": _f(r.modelo, "alcance_horizontal_m"),
                "capacidade_kg": int(_f(r.modelo, "capacidade_kg")),
                "largura_m": _f(r.modelo, "largura_m"),
                "mensal": _f(r.modelo, "mensal"),
                "preco_novo": _f(r.modelo, "preco_novo"),
                "imagem_url": r.modelo.get("imagem_url"),
                "pontuacao": r.pontuacao,
                "motivos": r.motivos,
                "alertas": r.alertas,
            }
            for r in aptos[:limite]
        ],
        "total_aptos": len(aptos),
        "informacoes_faltantes": faltando,
        "descartados_exemplo": dict(list(descartes.items())[:5]),
    }
