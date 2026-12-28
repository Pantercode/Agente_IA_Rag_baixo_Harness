from agent.classifier import classificar
from core.demo_llm import DemoLLM

TODAS = {"buscar_conhecimento", "simular_compra", "alugar_ou_comprar", "simular_orcamento", "registrar_lead",
         "buscar_equipamentos", "detalhar_equipamento", "listar_seminovos"}


def decidir(texto, historico=""):
    c = DemoLLM()._decidir(texto, TODAS, historico)
    return c.name, c.args


def test_compra_aluguel_e_comparativo_escolhem_ferramentas_diferentes():
    assert decidir("Quero comprar uma TE-08 em 24 vezes em Campinas") == (
        "simular_compra", {"sku": "TE-08", "uf": "SP", "quantidade": 1, "condicao": "nova", "parcelas": 24})
    assert decidir("Vale mais alugar ou comprar a TE-10 por 18 meses?") == (
        "alugar_ou_comprar", {"sku": "TE-10", "meses": 18})
    assert decidir("Quanto fica alugar 2 TD-15 por 45 dias em Goiânia?")[0] == "simular_orcamento"


def test_pergunta_de_politica_de_venda_vai_para_a_base():
    assert decidir("Qual a garantia de uma máquina nova?")[0] == "buscar_conhecimento"
    assert classificar(DemoLLM(), "Qual a garantia de uma máquina nova?", []).intencao == "conhecimento"


def test_lead_herda_compra_e_quantidade_da_conversa():
    nome, args = decidir("Sou da Construtora X, me liga (11) 98888-1234", "Quero comprar 2 TE-08 novas em SP")
    assert nome == "registrar_lead"
    assert (args["modalidade"], args["quantidade"], args["sku_interesse"]) == ("compra", 2, "TE-08")
