"""Fatos derivados das especificações — respostas prontas para perguntas comuns sobre produtos.

Calculados de forma determinística a partir da ficha técnica, então o agente responde
"passa na porta?", "quantas pessoas sobem?", "posso usar no galpão?" sem chutar.
"""

from __future__ import annotations

from domain.recomendacao import PESO_PESSOA_KG

PORTA_PADRAO_M = 0.80
PORTA_DUPLA_M = 1.60
ELEVADOR_CARGA_KG = 1500  # elevador de carga típico de prédio comercial

TREINAMENTO_POR_CATEGORIA = {
    "tesoura": "NR-35 + Operador de PEMT",
    "lanca_articulada": "NR-35 + Operador de PEMT",
    "lanca_telescopica": "NR-35 + Operador de PEMT",
    "mastro_vertical": "NR-35 + Operador de PEMT",
    "manipulador_telescopico": "Operador de Manipulador Telescópico",
    "torre_iluminacao": "orientação de uso na entrega (sem curso obrigatório)",
}


def _br(v: float, casas: int = 1) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _f(m: dict, k: str) -> float:
    return float(m.get(k) or 0)


def fatos(m: dict) -> dict[str, str]:
    cat = m["categoria"]
    larg, peso, cap = _f(m, "largura_m"), _f(m, "peso_kg"), _f(m, "capacidade_kg")
    out: dict[str, str] = {}

    if cat in ("tesoura", "lanca_articulada", "lanca_telescopica", "mastro_vertical"):
        pessoas = int(cap // PESO_PESSOA_KG)
        sobra = cap - pessoas * PESO_PESSOA_KG
        out["pessoas_na_plataforma"] = (
            f"até {pessoas} pessoa(s) de {PESO_PESSOA_KG} kg com EPI, sobrando ~{int(sobra)} kg para ferramentas"
            if pessoas else "capacidade abaixo de uma pessoa com EPI"
        )
        out["altura_alcancada"] = (
            f"plataforma a {_br(_f(m, 'altura_plataforma_m'))} m; o operador alcança ~{_br(_f(m, 'altura_trabalho_m'))} m"
        )
    if cat == "manipulador_telescopico":
        out["carga"] = f"movimenta até {int(cap)} kg (capacidade máxima, varia conforme alcance pela tabela de carga)"
    if cat == "torre_iluminacao":
        out["iluminacao"] = "LED alimentado por painel solar e baterias; sem combustível e sem ruído"

    out["passa_porta_80cm"] = "sim" if larg <= PORTA_PADRAO_M else f"não (largura {_br(larg, 2)} m)"
    out["passa_porta_dupla_1_6m"] = "sim" if larg <= PORTA_DUPLA_M else f"não (largura {_br(larg, 2)} m)"
    out["cabe_elevador_de_carga"] = (
        f"provavelmente sim (peso {int(peso)} kg); confirme dimensões e capacidade do elevador"
        if peso <= ELEVADOR_CARGA_KG and larg <= 1.0 else "não"
    )
    interno = m["uso"] in ("interno", "misto") and m["energia"] in ("eletrica", "hibrida")
    out["uso_em_ambiente_fechado"] = "sim (zero emissão no modo elétrico)" if interno else "não recomendado"
    out["uso_ao_ar_livre"] = (
        "sim" if m["uso"] in ("externo", "misto") else "não (modelo de uso interno, sem projeto para vento)"
    )
    out["terreno"] = "terra, cascalho e rampas (4x4)" if m.get("tracao_4x4") else "piso plano, firme e nivelado"
    out["marca_o_piso"] = "não (pneus não marcantes)" if m.get("nao_marca_piso") else "pode marcar pisos sensíveis"
    out["treinamento_exigido"] = TREINAMENTO_POR_CATEGORIA.get(cat, "consulte")
    out["transporte"] = (
        "caminhão munck/prancha leve" if peso < 3000 else "caminhão prancha" if peso < 13000 else "prancha pesada"
    )
    out["carga_no_piso"] = (
        f"peso total {int(peso)} kg: em lajes/mezaninos, validar com o engenheiro responsável"
        if peso >= 2500 else f"peso total {int(peso)} kg"
    )
    return out
