from datetime import datetime, timedelta

from domain.roteamento import ItemFila, LeadRoteavel, Vendedor, proximo_da_fila, rotear
from domain.scoring import SinaisLead, pontuar, prioridade_e_sla


def v(id, ufs=("SP",), nivel="pleno", carga=0, cap=9, esp=(), seg=(), conv=0.2, ativo=True):
    return Vendedor(id=id, nome=f"V{id}", ufs=list(ufs), segmentos=list(seg), especialidades=list(esp),
                    nivel=nivel, capacidade_dia=cap, carga_atual=carga, conversao_90d=conv, ativo=ativo)


def test_limite_simultaneo():
    assert v(1, cap=9).limite_simultaneo == 3
    assert v(1, cap=4).limite_simultaneo == 1
    assert v(1, cap=2).limite_simultaneo == 1


def test_carteira_tem_preferencia_quando_ha_vaga():
    d = rotear(LeadRoteavel(uf="SP", vendedor_carteira_id=2), [v(1, conv=0.9), v(2)])
    assert d.vendedor.id == 2 and d.regra == "carteira"


def test_carteira_cheia_vai_para_outro():
    d = rotear(LeadRoteavel(uf="SP", vendedor_carteira_id=2), [v(1), v(2, carga=3)])
    assert d.vendedor.id == 1


def test_respeita_uf():
    d = rotear(LeadRoteavel(uf="RJ"), [v(1, ufs=["SP"], conv=0.9), v(2, ufs=["RJ"])])
    assert d.vendedor.id == 2


def test_ticket_alto_exige_senioridade():
    d = rotear(LeadRoteavel(uf="SP", valor_estimado=50000), [v(1, nivel="junior", conv=0.9), v(2, nivel="senior")])
    assert d.vendedor.id == 2


def test_especialidade_pesa():
    d = rotear(LeadRoteavel(uf="SP", categoria="lanca_articulada"), [v(1), v(2, esp=["lanca_articulada"])])
    assert d.vendedor.id == 2


def test_todos_ocupados_vai_para_fila():
    d = rotear(LeadRoteavel(uf="SP"), [v(1, carga=3), v(2, carga=3)])
    assert d.vendedor is None and d.regra == "fila"


def test_inativo_nunca_recebe():
    d = rotear(LeadRoteavel(uf="SP"), [v(1, ativo=False), v(2)])
    assert d.vendedor.id == 2


def test_fila_prioridade_e_antiguidade():
    agora = datetime.now()
    fila = [
        ItemFila("a", LeadRoteavel(uf="SP"), "baixa", agora - timedelta(hours=3)),
        ItemFila("b", LeadRoteavel(uf="SP"), "alta", agora - timedelta(minutes=5)),
        ItemFila("c", LeadRoteavel(uf="SP"), "alta", agora - timedelta(minutes=30)),
    ]
    assert proximo_da_fila(v(1), fila).id == "c"


def test_vendedor_liberado_so_puxa_o_que_pode_atender():
    agora = datetime.now()
    fila = [
        ItemFila("rj", LeadRoteavel(uf="RJ"), "urgente", agora),
        ItemFila("sp", LeadRoteavel(uf="SP"), "baixa", agora),
    ]
    assert proximo_da_fila(v(1, ufs=["SP"]), fila).id == "sp"


def test_vendedor_sem_vaga_nao_puxa():
    fila = [ItemFila("x", LeadRoteavel(uf="SP"), "alta", datetime.now())]
    assert proximo_da_fila(v(1, carga=3), fila) is None


def test_item_nacional_ignora_uf():
    fila = [ItemFila("n", LeadRoteavel(uf="AC"), "media", datetime.now(), nacional=True)]
    assert proximo_da_fila(v(1, ufs=["SP"]), fila).id == "n"


def test_score_lead():
    quente = pontuar(SinaisLead(True, True, True, True, prazo_inicio_dias=3, valor_estimado=50000))
    frio = pontuar(SinaisLead())
    assert quente["temperatura"] == "quente" and quente["score"] >= 70
    assert frio["temperatura"] == "frio" and frio["score"] == 0


def test_prioridade_sla():
    p, sla = prioridade_e_sla("frio", 200000, 120000)
    assert p == "urgente"
    p, _ = prioridade_e_sla("morno", 1000, 120000)
    assert p == "media"
