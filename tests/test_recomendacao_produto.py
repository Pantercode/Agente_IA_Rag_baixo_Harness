from domain import produto
from domain.recomendacao import Requisitos, recomendar


def skus(res):
    return [r["sku"] for r in res["recomendados"]]


def test_galpao_piso_epoxi_9m(modelos):
    res = recomendar(modelos, Requisitos(altura_trabalho_m=9, ambiente="interno", terreno="plano", piso_sensivel=True))
    assert skus(res)[0] in {"TE-10", "MV-10P"}
    assert all(r["energia"] != "diesel" for r in res["recomendados"])


def test_interno_nunca_recomenda_diesel(modelos):
    res = recomendar(modelos, Requisitos(altura_trabalho_m=12, ambiente="interno"))
    assert res["recomendados"]
    assert all(r["energia"] in ("eletrica", "hibrida") for r in res["recomendados"])


def test_terreno_irregular_exige_4x4(modelos):
    res = recomendar(modelos, Requisitos(altura_trabalho_m=14, ambiente="externo", terreno="irregular"))
    por_sku = {m["sku"]: m for m in modelos}
    assert all(por_sku[s]["terreno"] == "irregular" for s in skus(res))


def test_carga_vai_para_manipulador(modelos):
    res = recomendar(modelos, Requisitos(tarefa="carga", altura_trabalho_m=6, carga_kg=2000))
    assert skus(res)[0] == "MT-07"


def test_iluminacao(modelos):
    res = recomendar(modelos, Requisitos(tarefa="iluminacao"))
    assert set(skus(res)) <= {"TIS-4", "TIS-6"}


def test_porta_estreita(modelos):
    res = recomendar(modelos, Requisitos(altura_trabalho_m=7, ambiente="interno", largura_max_m=0.80))
    assert res["recomendados"]
    assert all(r["largura_m"] <= 0.80 for r in res["recomendados"])


def test_alcance_horizontal(modelos):
    res = recomendar(modelos, Requisitos(altura_trabalho_m=18, alcance_horizontal_m=15, ambiente="externo"))
    assert skus(res)[0] == "LT-20D"


def test_impossivel_retorna_vazio_e_explica(modelos):
    res = recomendar(modelos, Requisitos(altura_trabalho_m=55))
    assert res["recomendados"] == [] and res["descartados_exemplo"]


def test_alerta_nr35_acima_de_2m(modelos):
    res = recomendar(modelos, Requisitos(altura_trabalho_m=8, ambiente="interno"))
    assert any("NR-35" in a for a in res["recomendados"][0]["alertas"])


def test_informacoes_faltantes(modelos):
    res = recomendar(modelos, Requisitos(altura_trabalho_m=8))
    assert "ambiente (interno/externo)" in res["informacoes_faltantes"]


def test_fatos_porta_e_pessoas(modelos):
    te06 = next(m for m in modelos if m["sku"] == "TE-06")
    f = produto.fatos(te06)
    assert f["passa_porta_80cm"] == "sim"
    assert f["pessoas_na_plataforma"].startswith("até 2")
    td18 = next(m for m in modelos if m["sku"] == "TD-18")
    assert produto.fatos(td18)["uso_em_ambiente_fechado"] == "não recomendado"


def test_gabarito_do_dataset_de_recomendacao_bate_com_o_motor(modelos):
    """As perguntas de recomendação do eval precisam ser coerentes com o motor."""
    casos = [
        (Requisitos(altura_trabalho_m=9, ambiente="interno", terreno="plano", piso_sensivel=True), {"TE-10", "MV-10P"}),
        (Requisitos(tarefa="carga", altura_trabalho_m=6, carga_kg=2000), {"MT-07"}),
        (Requisitos(altura_trabalho_m=7, ambiente="interno", largura_max_m=0.8), {"TE-06", "MV-08"}),
        (Requisitos(altura_trabalho_m=25, ambiente="externo"), {"LA-26D", "LT-28D"}),
    ]
    for req, esperados in casos:
        assert set(skus(recomendar(modelos, req))) & esperados, req
