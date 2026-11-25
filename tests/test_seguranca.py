import time

from agent import tools
from agent.context import ToolContext
from backend.auth import emitir_token, verificar_token
from backend.ratelimit import SlidingWindowLimiter


def ctx(papel="visitante", uid=None):
    return ToolContext(papel=papel, usuario_id=uid, conversa_id="00000000-0000-0000-0000-000000000000")


# ---------------------------------------------------------------- sessão
def test_token_valido():
    s = verificar_token(emitir_token("vendedor", 7))
    assert s and s.papel == "vendedor" and s.usuario_id == 7


def test_token_adulterado_rejeitado():
    tok = emitir_token("cliente", 1)
    payload, assinatura = tok.split(".")
    forjado = emitir_token("gestor", None).split(".")[0] + "." + assinatura
    assert verificar_token(forjado) is None
    assert verificar_token(tok[:-2] + "xx") is None
    assert verificar_token("lixo") is None


def test_token_expirado():
    tok = emitir_token("cliente", 1, ttl_s=-1)
    assert verificar_token(tok) is None


# ---------------------------------------------------------------- RBAC das ferramentas
def nomes(papel):
    return {s.name for s in tools.specs_para(papel)}


def test_visitante_nao_ve_ferramentas_internas():
    assert not nomes("visitante") & {"painel_vendas", "ocupacao_frota", "minha_fila", "oportunidades"}
    assert "meus_contratos" not in nomes("visitante")


def test_vendedor_nao_registra_lead_de_cliente():
    assert "painel_vendas" in nomes("vendedor") and "encaminhar_para_vendedor" not in nomes("vendedor")


def test_executor_recusa_ferramenta_fora_do_papel_mesmo_se_o_modelo_pedir():
    out = tools.executar("painel_vendas", {"escopo": "equipe"}, ctx("visitante"), deps=None)
    assert "erro" in out.data


def test_identidade_nunca_e_argumento_de_ferramenta():
    """cliente_id/vendedor_id vêm da sessão: nenhum schema pode aceitá-los do modelo."""
    proibidos = {"cliente_id", "vendedor_id", "usuario_id", "papel"}
    for papel in ("visitante", "cliente", "vendedor", "gestor"):
        for spec in tools.specs_para(papel):
            assert not proibidos & set(spec.parameters.get("properties", {})), spec.name


def test_argumentos_invalidos_viram_erro_e_nao_excecao():
    out = tools.executar("simular_orcamento", {"sku": "TE-08", "dias": 99999, "uf": "SP"}, ctx(), deps=None)
    assert out.data["erro"] == "argumentos_invalidos"


def test_meus_contratos_exige_login():
    out = tools.executar("meus_contratos", {}, ctx("cliente", None), deps=None)
    assert out.data == {"erro": "login_necessario"}


# ---------------------------------------------------------------- rate limit
def test_rate_limit():
    lim = SlidingWindowLimiter(2, janela_s=0.2)
    assert lim.permitir("a")[0] and lim.permitir("a")[0]
    assert not lim.permitir("a")[0]
    assert lim.permitir("b")[0]
    time.sleep(0.25)
    assert lim.permitir("a")[0]
