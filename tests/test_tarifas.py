import pytest

from domain.tarifas import Tarifa, desconto_percentual, estimar_frete, melhor_composicao, simular_orcamento

T = Tarifa(diaria=275.0, semanal=1050.0, mensal=2500.0)


def test_um_dia_e_uma_diaria():
    c = melhor_composicao(1, T)
    assert (c.diaria, c.semanal, c.mensal, c.total) == (1, 0, 0, 275.0)


def test_cinco_dias_compensa_semanal():
    c = melhor_composicao(5, T)  # 5 diárias = 1375 > 1 semana = 1050
    assert c.semanal == 1 and c.total == 1050.0 and c.dias_cobrados == 7


def test_26_dias_compensa_mes():
    c = melhor_composicao(26, T)  # 3 semanas + 5 dias > 1 mês
    assert c.mensal == 1 and c.total == 2500.0


def test_combinacao_mista_e_minima():
    c = melhor_composicao(37, T)
    assert c.total == 2500.0 + 1050.0
    assert c.dias_cobrados >= 37


@pytest.mark.parametrize("dias", [1, 3, 8, 15, 29, 31, 45, 60, 90, 200])
def test_nunca_mais_caro_que_so_diarias(dias):
    assert melhor_composicao(dias, T).total <= dias * T.diaria


def test_descontos_progressivos():
    assert desconto_percentual(1, 10) == 0
    assert desconto_percentual(3, 10) == 5
    assert desconto_percentual(6, 10) == 8
    assert desconto_percentual(6, 90) == 11


def test_frete_outra_uf_mais_caro():
    assert estimar_frete(1500, False) > estimar_frete(1500, True)
    assert estimar_frete(16000, True) > estimar_frete(1500, True)


def test_orcamento_soma_bate():
    r = simular_orcamento(T, 1500, quantidade=3, dias=30, mesma_uf=True)
    assert r["total_estimado"] == round(r["subtotal_locacao"] - r["desconto"] + r["frete_ida_volta"], 2)
    assert r["desconto_pct"] == 5


def test_orcamento_valida_limites():
    with pytest.raises(ValueError):
        simular_orcamento(T, 1500, quantidade=0, dias=10, mesma_uf=True)
