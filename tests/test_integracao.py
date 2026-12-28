"""Integração com o banco de verdade (DuckDB). Cada execução usa uma cópia, então nada é alterado.

    python -m db.preparar
    pytest -m integration
"""

import json
import shutil
from concurrent.futures import ThreadPoolExecutor

import pytest

from agent import fila, tools
from agent.cache import SemanticCache
from agent.context import ToolContext
from agent.deps import Deps
from agent.memory import ConversationStore
from agent.retrieval import HybridRetriever
from core.db import Banco, caminho_do_arquivo
from core.llm import HashEmbedder, ScriptedLLM

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def deps(tmp_path_factory):
    copia = tmp_path_factory.mktemp("banco") / "teste.duckdb"
    shutil.copyfile(caminho_do_arquivo(), copia)
    db = Banco(copia)
    emb = HashEmbedder()
    yield Deps(llm=ScriptedLLM(), embedder=emb, retriever=HybridRetriever(db, emb), cache=SemanticCache(db),
                memory=ConversationStore(db), banco=db)
    db.close()


def test_busca_hibrida_encontra_faq(deps):
    trechos = deps.retriever.search("vocês alugam para pessoa física com CPF?")
    assert trechos
    assert any(t.fonte == "docs/faq.md" for t in trechos)


def test_busca_filtra_por_tipo(deps):
    trechos = deps.retriever.search("altura de trabalho", tipos=["ficha_tecnica"])
    assert trechos and all(t.tipo == "ficha_tecnica" for t in trechos)


def test_cache_semantico_ida_e_volta(deps):
    emb = deps.embedder.embed(["pergunta de teste do cache"])[0]
    deps.cache.store("pergunta de teste do cache", emb, "resposta", [], "teste")
    hit = deps.cache.lookup(emb, "teste")
    assert hit and hit.resposta == "resposta" and hit.similaridade > 0.99
    assert deps.cache.lookup(emb, "outra_categoria") is None


def test_pergunta_repetida_nao_duplica_o_cache(deps):
    """A mesma pergunta (ou uma equivalente) não gera segunda entrada; só soma hits."""
    texto = "vocês alugam plataforma para pessoa física"
    emb = deps.embedder.embed([texto])[0]
    deps.cache.store(texto, emb, "Não, só CNPJ.", [], "dup")
    gravou_de_novo = deps.cache.store(texto + "?", deps.embedder.embed([texto + "?"])[0], "outra", [], "dup")
    assert gravou_de_novo is False
    with deps.banco.connection() as conn:
        antes = conn.execute("SELECT count(*) AS n, max(hits) AS h FROM agent.cache_semantico "
                             "WHERE categoria = 'dup'").fetchone()
    deps.cache.lookup(emb, "dup")
    with deps.banco.connection() as conn:
        depois = conn.execute("SELECT count(*) AS n, max(hits) AS h FROM agent.cache_semantico "
                              "WHERE categoria = 'dup'").fetchone()
    assert antes["n"] == depois["n"] == 1
    assert depois["h"] == antes["h"] + 1


def test_memoria_isola_usuarios(deps):
    cid = deps.memory.abrir(None, "cliente", 1)
    assert deps.memory.abrir(cid, "cliente", 1) == cid
    assert deps.memory.abrir(cid, "cliente", 2) != cid  # outro usuário não herda a conversa


def test_ferramentas_de_catalogo(deps):
    ctx = ToolContext("visitante", None, deps.memory.abrir(None, "visitante", None))
    det = tools.executar("detalhar_equipamento", {"sku": "te-06"}, ctx, deps)
    assert det.data["respostas_rapidas"]["passa_porta_80cm"] == "sim"
    orc = tools.executar("simular_orcamento", {"sku": "TE-08", "quantidade": 2, "dias": 10, "uf": "SP"}, ctx, deps)
    assert orc.data["total_estimado"] > 0
    disp = tools.executar("consultar_disponibilidade", {"sku": "TE-10", "uf": "SP"}, ctx, deps)
    assert "filiais" in disp.data


def test_lead_handoff_e_fila(deps):
    """Lota a equipe de SP, verifica que o próximo lead vai para a fila e que concluir libera a vaga."""
    deps.llm = ScriptedLLM()  # briefing usa o fake
    with deps.banco.connection(escrita=True) as conn:
        conn.execute("DELETE FROM agent.handoffs")

    def novo_lead():
        cid = deps.memory.abrir(None, "visitante", None)
        ctx = ToolContext("visitante", None, cid)
        tools.executar("registrar_lead", {"empresa": "ACME", "telefone": "11 90000-0000", "uf": "SP",
                                          "sku_interesse": "TE-10", "dias": 10}, ctx, deps)
        return tools.executar("encaminhar_para_vendedor", {"motivo": "quer fechar"}, ctx, deps).data

    with deps.banco.connection() as conn:
        vendedores, _ = fila.carregar_vendedores(conn)
    vagas_sp = sum(max(0, v.limite_simultaneo - v.carga_atual) for v in vendedores if "SP" in v.ufs and v.ativo)

    resultados = [novo_lead() for _ in range(vagas_sp + 1)]
    assert all(not r["na_fila"] for r in resultados[:-1])
    assert resultados[-1]["na_fila"] and resultados[-1]["posicao"] >= 1

    atendido = resultados[0]
    with deps.banco.connection(escrita=True) as conn:
        vid = conn.execute("SELECT vendedor_id FROM agent.handoffs WHERE id::VARCHAR = ?",
                           (atendido["handoff_id"],)).fetchone()["vendedor_id"]
        r = fila.concluir(conn, atendido["handoff_id"], "ganho", vid, gestor=False)
    assert r["liberado"] == vid
    assert any(a["handoff_id"] == resultados[-1]["handoff_id"] for a in r["atribuidos_da_fila"])

    with deps.banco.connection() as conn:
        st = conn.execute("SELECT status, motivo_roteamento FROM agent.handoffs WHERE id::VARCHAR = ?",
                          (resultados[-1]["handoff_id"],)).fetchone()
    assert st["status"] == "aberto"
    assert json.loads(json.dumps(st["motivo_roteamento"]))["despacho"] == "fila"


def test_fila_simultanea_nao_estoura_a_vaga(deps):
    """Muitos pedidos ao mesmo tempo: ninguém passa do limite de atendimentos."""
    deps.llm = ScriptedLLM()
    with deps.banco.connection(escrita=True) as conn:
        conn.execute("DELETE FROM agent.handoffs")

    def pedir(_):
        ctx = ToolContext("visitante", None, deps.memory.abrir(None, "visitante", None))
        tools.executar("registrar_lead", {"empresa": "ACME", "telefone": "11 90000-0000", "uf": "SP"}, ctx, deps)
        return tools.executar("encaminhar_para_vendedor", {"motivo": "quer fechar"}, ctx, deps).data

    with ThreadPoolExecutor(8) as ex:
        resultados = list(ex.map(pedir, range(24)))
    assert not [r for r in resultados if "erro" in r]
    with deps.banco.connection() as conn:
        vendedores, _ = fila.carregar_vendedores(conn)
    assert all(v.carga_atual <= v.limite_simultaneo for v in vendedores)


def test_compra_nova_seminova_e_comparativo(deps):
    ctx = ToolContext("visitante", None, deps.memory.abrir(None, "visitante", None))
    nova = tools.executar("simular_compra", {"sku": "te-08", "uf": "SP", "parcelas": 24}, ctx, deps).data
    assert nova["valor_parcela"] > 0 and nova["prazo"]
    semi = tools.executar("listar_seminovos", {}, ctx, deps).data["seminovos"][0]
    usada = tools.executar("simular_compra", {"sku": semi["sku"], "uf": "SP", "condicao": "seminova"}, ctx, deps).data
    assert usada["total_estimado"] > 0 and len(usada["unidades"]) == 1
    acima = tools.executar("simular_compra", {"sku": "TE-08", "uf": "SP", "condicao": "seminova", "parcelas": 24}, ctx, deps)
    assert acima.data["erro"] == "parcelas_acima_do_limite"
    assert tools.executar("alugar_ou_comprar", {"sku": "TE-10", "meses": 6}, ctx, deps).data["recomendacao"] == "alugar"


def test_lead_de_compra_usa_preco_de_venda(deps):
    ctx = ToolContext("visitante", None, deps.memory.abrir(None, "visitante", None))
    r = tools.executar("registrar_lead", {"modalidade": "compra", "sku_interesse": "TE-08", "quantidade": 2,
                                          "dias": 10}, ctx, deps).data
    assert r["modalidade"] == "compra" and float(r["valor_estimado"]) == 140000


@pytest.mark.parametrize("papel,uid", [("vendedor", 1), ("gestor", None)])
def test_ferramentas_internas_respondem(deps, papel, uid):
    ctx = ToolContext(papel, uid, deps.memory.abrir(None, papel, uid))
    chamadas = [("painel_vendas", {"escopo": "equipe"}), ("ocupacao_frota", {}), ("minha_fila", {}),
                *[("oportunidades", {"tipo": t}) for t in ("renovacoes", "frota_ociosa", "leads_sem_contato")]]
    for nome, args in chamadas:
        assert "erro" not in tools.executar(nome, args, ctx, deps).data, nome
