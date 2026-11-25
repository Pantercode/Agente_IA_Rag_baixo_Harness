"""Tarifação de locação: menor custo combinando mensal (30d), semanal (7d) e diária."""

from __future__ import annotations

from dataclasses import dataclass

PERIODOS = (("mensal", 30), ("semanal", 7), ("diaria", 1))


@dataclass(frozen=True)
class Tarifa:
    diaria: float
    semanal: float
    mensal: float

    def preco(self, periodo: str) -> float:
        return float(getattr(self, periodo))


@dataclass(frozen=True)
class Composicao:
    dias_cobrados: int
    mensal: int
    semanal: int
    diaria: int
    total: float

    def descricao(self) -> str:
        partes = []
        for nome, qtd in (("mês", self.mensal), ("semana", self.semanal), ("diária", self.diaria)):
            if qtd:
                plural = {"mês": "meses", "semana": "semanas", "diária": "diárias"}[nome]
                partes.append(f"{qtd} {nome if qtd == 1 else plural}")
        return " + ".join(partes)


def melhor_composicao(dias: int, tarifa: Tarifa) -> Composicao:
    """Programação dinâmica: menor custo para cobrir PELO MENOS `dias` dias.

    Permite "sobra" (ex.: 26 dias pode sair mais barato como 1 mês).
    """
    if dias < 1:
        raise ValueError("dias deve ser >= 1")
    limite = dias + 30
    inf = float("inf")
    custo = [0.0] + [inf] * limite
    escolha: list[tuple[str, int] | None] = [None] * (limite + 1)
    for d in range(1, limite + 1):
        for nome, n in PERIODOS:
            anterior = max(0, d - n)
            c = custo[anterior] + tarifa.preco(nome)
            if c < custo[d] - 1e-9:
                custo[d] = c
                escolha[d] = (nome, anterior)
    melhor_d = min(range(dias, limite + 1), key=lambda d: (round(custo[d], 2), d))
    contagem = {"mensal": 0, "semanal": 0, "diaria": 0}
    d = melhor_d
    while d > 0:
        nome, anterior = escolha[d]  # type: ignore[misc]
        contagem[nome] += 1
        d = anterior
    cobertos = 30 * contagem["mensal"] + 7 * contagem["semanal"] + contagem["diaria"]
    return Composicao(dias_cobrados=cobertos, total=round(custo[melhor_d], 2), **contagem)


def estimar_frete(peso_kg: float, mesma_uf: bool) -> float:
    """Frete ida e volta por faixa de peso (prancha/munck). Estimativa."""
    if peso_kg < 2000:
        base = 380.0
    elif peso_kg < 7000:
        base = 900.0
    elif peso_kg < 13000:
        base = 1600.0
    else:
        base = 2400.0
    return round(base * (1.0 if mesma_uf else 2.2), 2)


def desconto_percentual(quantidade: int, dias: int) -> float:
    pct = 0.0
    if quantidade >= 6:
        pct += 8.0
    elif quantidade >= 3:
        pct += 5.0
    if dias >= 90:
        pct += 3.0
    return pct


def simular_orcamento(
    tarifa: Tarifa, peso_kg: float, quantidade: int, dias: int, mesma_uf: bool
) -> dict:
    if not 1 <= quantidade <= 50:
        raise ValueError("quantidade deve estar entre 1 e 50")
    if not 1 <= dias <= 730:
        raise ValueError("dias deve estar entre 1 e 730")
    comp = melhor_composicao(dias, tarifa)
    subtotal = round(comp.total * quantidade, 2)
    pct = desconto_percentual(quantidade, dias)
    desconto = round(subtotal * pct / 100, 2)
    frete = round(estimar_frete(peso_kg, mesma_uf) * quantidade, 2)
    return {
        "dias_solicitados": dias,
        "dias_cobrados": comp.dias_cobrados,
        "composicao": comp.descricao(),
        "valor_por_unidade": comp.total,
        "quantidade": quantidade,
        "subtotal_locacao": subtotal,
        "desconto_pct": pct,
        "desconto": desconto,
        "frete_ida_volta": frete,
        "total_estimado": round(subtotal - desconto + frete, 2),
        "observacao": "Estimativa sem impostos. Valor final confirmado pelo vendedor após vistoria do local.",
    }
