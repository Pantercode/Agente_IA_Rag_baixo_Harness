import pytest

from domain.tarifas import Tarifa
from domain.vendas import alugar_ou_comprar, parcela_price, simular_compra
from ingestion.catalogo import preco_novo, tarifas


def test_a_vista_soma_desconto_de_quantidade_e_frete_so_de_ida():
    r = simular_compra([70000.0, 70000.0], 1500, "nova", mesma_uf=True)
    assert r["desconto_pct"] == 8  # 3% por 2 unidades + 5% à vista
    assert r["frete_entrega"] == 380.0  # metade do ida e volta (380) x 2 unidades
    assert r["total_estimado"] == 140000 - 11200 + 380
    assert "parcelas" not in r


def test_financiado_nao_tem_desconto_a_vista_e_cobra_juros():
    r = simular_compra([70000.0], 1500, "nova", mesma_uf=True, parcelas=24)
    assert r["desconto_pct"] == 0
    assert r["valor_parcela"] == parcela_price(r["total_estimado"], 24)
    assert r["total_financiado"] > r["total_estimado"]


def test_parcela_price_confere_com_valor_presente():
    p, i = parcela_price(10000, 12, 2.0), 0.02
    assert sum(p / (1 + i) ** k for k in range(1, 13)) == pytest.approx(10000, abs=0.1)


def test_seminova_parcela_em_ate_12():
    with pytest.raises(ValueError):
        simular_compra([20000.0], 1500, "seminova", mesma_uf=True, parcelas=13)


@pytest.mark.parametrize("mensal", [1600, 2900, 13500, 34000])
def test_uso_curto_aluga_e_uso_longo_compra(mensal):
    t, preco = Tarifa(*tarifas(mensal)), preco_novo(mensal)
    assert alugar_ou_comprar(t, preco, 6)["recomendacao"] == "alugar"
    assert alugar_ou_comprar(t, preco, 36)["recomendacao"] == "comprar"
