"""Integração com Postgres real (pgvector). Pré-requisitos (o CI faz isso):

    python -m db.migrate && python -m ingestion seed && (cd dbt && dbt build)
    EMBEDDINGS_PROVIDER=fake python -m ingestion index
    pytest -m integration
"""

import json

import pytest

from agent import fila, tools
from agent.cache import SemanticCache
from agent.context import ToolContext
from agent.deps import Deps
from agent.memory import ConversationStore
from agent.retrieval import HybridRetriever
from core.db import agent_pool, owner_pool
from core.llm import HashEmbedder, ScriptedLLM

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def deps():
    pool = agent_pool()
    emb = HashEmbedder()
    return Deps(llm=ScriptedLLM(), embedder=emb, retriever=HybridRetriever(pool, emb), cache=SemanticCache(pool),
                memory=ConversationStore(pool), agent_pool=pool)


def test_agente_nao_le_schema_app(deps):
    with deps.agent_pool.connection() as conn, pytest.raises(Exception, match="permission denied"):
        conn.execute("SELECT * FROM app.clientes LIMIT 1")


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
    with deps.agent_pool.connection() as conn:
        antes = conn.execute("SELECT count(*) AS n, max(hits) AS h FROM agent.cache_semantico "
                             "WHERE categoria = 'dup'").fetchone()
    deps.cache.lookup(emb, "dup")
    with deps.agent_pool.connection() as conn:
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
    with owner_pool().connection() as conn:  # o papel do agente não tem DELETE: limpeza com o dono
        conn.execute("DELETE FROM agent.handoffs")

    def novo_lead():
        cid = deps.memory.abrir(None, "visitante", None)
        ctx = ToolContext("visitante", None, cid)
        tools.executar("registrar_lead", {"empresa": "ACME", "telefone": "11 90000-0000", "uf": "SP",
                                          "sku_interesse": "TE-10", "dias": 10}, ctx, deps)
        return tools.executar("encaminhar_para_vendedor", {"motivo": "quer fechar"}, ctx, deps).data

    with deps.agent_pool.connection() as conn:
        vendedores, _ = fila.carregar_vendedores(conn)
    vagas_sp = sum(max(0, v.limite_simultaneo - v.carga_atual) for v in vendedores if "SP" in v.ufs and v.ativo)

    resultados = [novo_lead() for _ in range(vagas_sp + 1)]
    assert all(not r["na_fila"] for r in resultados[:-1])
    assert resultados[-1]["na_fila"] and resultados[-1]["posicao"] >= 1

    atendido = resultados[0]
    with deps.agent_pool.connection() as conn:
        vid = conn.execute("SELECT vendedor_id FROM agent.handoffs WHERE id::text = %s",
                           (atendido["handoff_id"],)).fetchone()["vendedor_id"]
        r = fila.concluir(conn, atendido["handoff_id"], "ganho", vid, gestor=False)
    assert r["liberado"] == vid
    assert any(a["handoff_id"] == resultados[-1]["handoff_id"] for a in r["atribuidos_da_fila"])

    with deps.agent_pool.connection() as conn:
        st = conn.execute("SELECT status, motivo_roteamento FROM agent.handoffs WHERE id::text = %s",
                          (resultados[-1]["handoff_id"],)).fetchone()
    assert st["status"] == "aberto"
    assert json.loads(json.dumps(st["motivo_roteamento"]))["despacho"] == "fila"
