"""Venda de máquinas novas e seminovas: orçamento de compra e comparação com o aluguel."""

from __future__ import annotations

from domain.tarifas import Tarifa, estimar_frete, melhor_composicao

DESCONTO_A_VISTA_PCT = 5.0
JUROS_MES_PCT = 1.79  # referência para simulação; o banco parceiro define a taxa final
MAX_PARCELAS = {"nova": 48, "seminova": 12}
PRAZO_ENCOMENDA_DIAS = 45
# Premissas do comparativo alugar x comprar.
MANUTENCAO_ANO_PCT = 6.0   # do preço de compra, por ano (no aluguel está inclusa)
DESVALORIZACAO_INICIAL_PCT = 20.0  # a máquina deixa de ser nova assim que é entregue
DESVALORIZACAO_ANO_PCT = 15.0      # por ano, sobre o valor corrente
CAPITAL_ANO_PCT = 12.0             # custo do dinheiro imobilizado, ao ano


def desconto_quantidade_pct(quantidade: int) -> float:
    return 6.0 if quantidade >= 5 else 3.0 if quantidade >= 2 else 0.0


def parcela_price(valor: float, parcelas: int, juros_mes_pct: float = JUROS_MES_PCT) -> float:
    i = juros_mes_pct / 100
    return round(valor * i / (1 - (1 + i) ** -parcelas), 2)


def simular_compra(precos: list[float], peso_kg: float, condicao: str, mesma_uf: bool,
                   parcelas: int | None = None) -> dict:
    """`precos`: um valor por unidade (seminovos têm preço individual). Sem `parcelas`, à vista."""
    if not precos:
        raise ValueError("informe ao menos uma unidade")
    maximo = MAX_PARCELAS[condicao]
    if parcelas is not None and not 2 <= parcelas <= maximo:
        raise ValueError(f"parcelas deve estar entre 2 e {maximo}")
    subtotal = round(sum(precos), 2)
    pct = desconto_quantidade_pct(len(precos)) + (DESCONTO_A_VISTA_PCT if parcelas is None else 0)
    desconto = round(subtotal * pct / 100, 2)
    # A tabela de frete da locação é ida e volta; na venda só existe a entrega.
    frete = round(estimar_frete(peso_kg, mesma_uf) / 2 * len(precos), 2)
    total = round(subtotal - desconto + frete, 2)
    out = {
        "condicao": condicao, "quantidade": len(precos), "subtotal": subtotal,
        "desconto_pct": pct, "desconto": desconto, "frete_entrega": frete,
        "pagamento": "à vista" if parcelas is None else f"{parcelas}x financiado",
        "total_estimado": total,
        "observacao": "Estimativa sem impostos. Preço, frete e crédito confirmados pelo vendedor.",
    }
    if parcelas:
        valor = parcela_price(total, parcelas)
        out |= {"parcelas": parcelas, "valor_parcela": valor, "juros_mes_pct": JUROS_MES_PCT,
                "total_financiado": round(valor * parcelas, 2)}
    return out


def custo_liquido_compra(preco: float, meses: int) -> float:
    """Quanto a compra custou ao fim do período: preço, manutenção e capital, menos a revenda."""
    anos = meses / 12
    revenda = preco * (1 - DESVALORIZACAO_INICIAL_PCT / 100) * (1 - DESVALORIZACAO_ANO_PCT / 100) ** anos
    despesas = preco * (MANUTENCAO_ANO_PCT + CAPITAL_ANO_PCT) / 100 * anos
    return round(preco + despesas - revenda, 2)


def alugar_ou_comprar(tarifa: Tarifa, preco: float, meses: int) -> dict:
    if not 1 <= meses <= 60:
        raise ValueError("meses deve estar entre 1 e 60")

    def aluguel(m: int) -> float:
        dias = m * 30
        total = melhor_composicao(dias, tarifa).total
        return round(total * (0.97 if dias >= 90 else 1.0), 2)  # desconto de contrato longo

    custo_aluguel, custo_compra = aluguel(meses), custo_liquido_compra(preco, meses)
    desembolso_empata = next((m for m in range(1, 61) if aluguel(m) >= preco), None)
    return {
        "meses": meses,
        "preco_compra": round(preco, 2),
        "custo_aluguel": custo_aluguel,
        "custo_compra_liquido": custo_compra,
        "recomendacao": "comprar" if custo_compra < custo_aluguel else "alugar",
        "diferenca": round(abs(custo_aluguel - custo_compra), 2),
        "meses_para_aluguel_igualar_preco": desembolso_empata,
        "premissas": (f"Uso contínuo. Na compra: manutenção de {MANUTENCAO_ANO_PCT:.0f}% e custo de capital de "
                      f"{CAPITAL_ANO_PCT:.0f}% do preço ao ano, desvalorização de {DESVALORIZACAO_INICIAL_PCT:.0f}% na "
                      f"entrega e {DESVALORIZACAO_ANO_PCT:.0f}% ao ano. O aluguel já inclui manutenção."),
    }
