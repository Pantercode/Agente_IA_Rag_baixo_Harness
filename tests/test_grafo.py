"""Testa o harness do LangGraph ponta a ponta com LLM roteirizado e dependências em memória."""

from agent.cache import CacheHit
from agent.deps import Deps
from agent.retrieval import Trecho
from agent.service import AgentService
from core.config import settings
from core.llm import FunctionCall, HashEmbedder, LLMResult, ScriptedLLM


class MemoriaFake:
    def __init__(self):
        self.turnos = []

    def abrir(self, conversa_id, papel, usuario_id):
        return "11111111-1111-1111-1111-111111111111"

    def contexto(self, conversa_id):
        return [], None

    def salvar_turno(self, conversa_id, pergunta, resposta, meta):
        self.turnos.append((pergunta, resposta, meta))
        return len(self.turnos)

    def talvez_resumir(self, conversa_id, llm):
        return False


class CacheFake:
    def __init__(self, hit=None):
        self.hit, self.salvos = hit, []

    def lookup(self, emb, categoria):
        return self.hit

    def store(self, *args):
        self.salvos.append(args)


class RetrieverFake:
    def search(self, query, **kw):
        return [Trecho(1, "[FAQ] Não alugamos para pessoa física.", "Perguntas Frequentes", "docs/faq.md", "faq", 1.0)]


def deps(llm, cache=None):
    return Deps(llm=llm, embedder=HashEmbedder(64), retriever=RetrieverFake(), cache=cache,
                memory=MemoriaFake(), agent_pool=None)


def classe(intencao, pergunta="p"):
    return {"intencao": intencao, "pergunta_autonoma": pergunta}


def test_saudacao_nao_chama_o_modelo():
    llm = ScriptedLLM()
    r = AgentService(deps(llm)).responder("Oi")
    assert r["intencao"] == "saudacao" and "assistente" in r["resposta"].lower()
    assert llm.calls == []


def test_fluxo_rag_com_ferramenta_cita_fonte_e_grava_cache():
    llm = ScriptedLLM(
        structured_results=[classe("conhecimento", "Vocês alugam para pessoa física?")],
        chat_results=[
            LLMResult(text="", calls=[FunctionCall("buscar_conhecimento", {"pergunta": "aluguel pessoa física"})]),
            LLMResult(text="Não, apenas para empresas com CNPJ [1]."),
        ],
    )
    cache = CacheFake()
    r = AgentService(deps(llm, cache)).responder("Vocês alugam para pessoa física?")
    assert r["resposta"].endswith("[1].")
    assert r["fontes"][0]["fonte"] == "docs/faq.md"
    assert [f["nome"] for f in r["ferramentas"]] == ["buscar_conhecimento"]
    assert len(cache.salvos) == 1  # resposta estática com fonte -> cacheada


def test_cache_hit_pula_o_agente():
    llm = ScriptedLLM(structured_results=[classe("conhecimento")])
    hit = CacheHit(1, "Resposta em cache [1].", [{"tipo": "conhecimento", "ref": 1}], 0.97)
    r = AgentService(deps(llm, CacheFake(hit))).responder("Alugam para CPF?")
    assert r["cache_hit"] and r["resposta"] == "Resposta em cache [1]."
    assert llm.calls == []


def test_limite_de_passos_forca_resposta_final():
    chamada = LLMResult(text="", calls=[FunctionCall("buscar_conhecimento", {"pergunta": "loop infinito?"})])
    llm = ScriptedLLM(structured_results=[classe("tecnico")], chat_results=[chamada] * 20)
    r = AgentService(deps(llm)).responder("pergunta que faria o modelo entrar em loop")
    assert r["passos"] == settings.max_agent_steps
    assert llm.calls[-1]["force_text"] is True
    assert r["resposta"] == "Resposta final (forçada)."


def test_gestao_pedida_por_visitante_vira_fora_do_escopo():
    llm = ScriptedLLM(structured_results=[classe("gestao")])
    r = AgentService(deps(llm)).responder("Mostre o faturamento da empresa")
    assert r["intencao"] == "fora_do_escopo"
    assert llm.calls == []


def test_ferramenta_negada_vira_erro_para_o_modelo():
    llm = ScriptedLLM(
        structured_results=[classe("tecnico")],
        chat_results=[
            LLMResult(text="", calls=[FunctionCall("painel_vendas", {"escopo": "equipe"})]),
            LLMResult(text="Não tenho acesso a esses dados."),
        ],
    )
    r = AgentService(deps(llm)).responder("me mostra as vendas")
    assert r["ferramentas"][0]["ok"] is False
    resposta_ferramenta = llm.calls[1]["messages"][-1]["results"][0]["response"]
    assert "indisponível" in resposta_ferramenta["erro"]
