"""Avaliação do agente: acurácia offline sobre o banco de perguntas.

Suítes (combine à vontade):
    intencao   - classificador acerta a intenção?                      (LLM rápido; barato)
    retrieval  - a fonte esperada aparece no top-k? hit@k e MRR       (embeddings + Postgres)
    agente     - ponta a ponta: chamou a ferramenta certa? a resposta  (LLM completo; mais caro)
                 contém o fato esperado?
    ragas      - faithfulness, answer relevancy, context precision     (LLM-juiz; o mais caro)

Exemplos:
    python -m evals.run_eval --suites intencao retrieval
    python -m evals.run_eval --suites agente --limite 40 --tema produto
    python -m evals.run_eval --suites ragas --limite 20

Resultados: tabela no terminal, JSON em evals/resultados/ e tabela agent.avaliacoes (painel).
"""

from __future__ import annotations

import argparse
import json
import random
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from agent.classifier import classificar
from agent.deps import default_deps
from agent.service import AgentService
from core.config import settings
from core.db import agent_pool
from core.logging import setup_logging
from core.text import normalize
from evals.perguntas import todas

RESULTADOS = Path(__file__).parent / "resultados"


def contem(resposta: str, termos: list[str]) -> bool:
    r = normalize(resposta)
    return any(normalize(t) in r for t in termos)


def suite_intencao(itens, deps) -> dict:
    acertos, erros = 0, []
    for it in itens:
        c = classificar(deps.llm, it["pergunta"], [])
        ok = c.intencao == it["intencao"]
        acertos += ok
        if not ok:
            erros.append({"id": it["id"], "pergunta": it["pergunta"], "esperado": it["intencao"], "obtido": c.intencao})
    return {"acuracia_intencao": (acertos / len(itens), len(itens), {"erros": erros[:30]})}


def suite_retrieval(itens, deps, k: int = 5) -> dict:
    alvo = [it for it in itens if it.get("fonte")]
    if not alvo:
        return {}
    hits, rr, falhas = 0, 0.0, []
    for it in alvo:
        trechos = deps.retriever.search(it["pergunta"], k=k)
        fontes = [t.fonte for t in trechos]
        pos = next((i for i, f in enumerate(fontes, 1) if f == it["fonte"]), None)
        if pos:
            hits += 1
            rr += 1 / pos
        else:
            falhas.append({"id": it["id"], "pergunta": it["pergunta"], "esperada": it["fonte"], "obtidas": fontes})
    n = len(alvo)
    return {"hit_at_5": (hits / n, n, {"falhas": falhas[:30]}), "mrr": (rr / n, n, {})}


def _usuario_demo(papel: str) -> int | None:
    with agent_pool().connection() as conn:
        if papel == "cliente":
            r = conn.execute("SELECT cliente_id AS id FROM analytics.fct_contratos WHERE status = 'ativo' "
                             "ORDER BY cliente_id LIMIT 1").fetchone()
        elif papel == "vendedor":
            r = conn.execute("SELECT vendedor_id AS id FROM analytics.dim_vendedor WHERE ativo "
                             "ORDER BY vendedor_id LIMIT 1").fetchone()
        else:
            return None
    return r["id"] if r else None


def suite_agente(itens, deps) -> tuple[dict, list[dict]]:
    servico = AgentService(deps)
    ferr_ok = ferr_n = fato_ok = fato_n = 0
    detalhes, execucoes = [], []
    usuarios = {p: _usuario_demo(p) for p in ("cliente", "vendedor")}
    for it in itens:
        papel = it["persona"]
        t0 = time.perf_counter()
        r = servico.responder(it["pergunta"], papel=papel, usuario_id=usuarios.get(papel))
        chamadas = [f["nome"] for f in r["ferramentas"]]
        linha = {"id": it["id"], "pergunta": it["pergunta"], "resposta": r["resposta"], "ferramentas": chamadas,
                 "ms": round((time.perf_counter() - t0) * 1000)}
        if it["ferramentas"]:
            ferr_n += 1
            ok = any(c in it["ferramentas"] for c in chamadas)
            ferr_ok += ok
            linha["ferramenta_ok"] = ok
        if it["deve_conter"]:
            fato_n += 1
            ok = contem(r["resposta"], it["deve_conter"])
            fato_ok += ok
            linha["fato_ok"] = ok
        detalhes.append(linha)
        execucoes.append({**it, "resposta": r["resposta"], "fontes": r["fontes"]})
    erros = [d for d in detalhes if d.get("ferramenta_ok") is False or d.get("fato_ok") is False]
    res = {}
    if ferr_n:
        res["acuracia_ferramenta"] = (ferr_ok / ferr_n, ferr_n, {"erros": erros[:30]})
    if fato_n:
        res["acerto_factual"] = (fato_ok / fato_n, fato_n, {})
    return res, execucoes


def suite_ragas(itens, deps) -> dict:  # pragma: no cover - depende de API externa
    from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
    from ragas import EvaluationDataset, evaluate
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from ragas.llms import LangchainLLMWrapper
    from ragas.metrics import Faithfulness, LLMContextPrecisionWithReference, ResponseRelevancy

    alvo = [it for it in itens if it.get("referencia")]
    servico = AgentService(deps)
    linhas = []
    for it in alvo:
        r = servico.responder(it["pergunta"], papel="visitante")
        contextos = [t.texto for t in deps.retriever.search(it["pergunta"])]
        linhas.append({"user_input": it["pergunta"], "response": r["resposta"],
                       "retrieved_contexts": contextos, "reference": it["referencia"]})
    juiz = LangchainLLMWrapper(ChatGoogleGenerativeAI(model=settings.llm_model, google_api_key=settings.gemini_api_key))
    emb = LangchainEmbeddingsWrapper(GoogleGenerativeAIEmbeddings(
        model=f"models/{settings.embedding_model}", google_api_key=settings.gemini_api_key))
    resultado = evaluate(EvaluationDataset.from_list(linhas),
                         metrics=[Faithfulness(), ResponseRelevancy(), LLMContextPrecisionWithReference()],
                         llm=juiz, embeddings=emb)
    df = resultado.to_pandas()
    mapa = {"faithfulness": "faithfulness", "answer_relevancy": "answer_relevancy",
            "llm_context_precision_with_reference": "context_precision"}
    return {nome: (float(df[col].mean()), len(df), {}) for col, nome in mapa.items() if col in df}


def salvar(execucao_id: str, suite: str, metricas: dict) -> None:
    with agent_pool().connection() as conn:
        for nome, (valor, n, det) in metricas.items():
            conn.execute(
                """INSERT INTO agent.avaliacoes (execucao_id, suite, metrica, valor, amostras, detalhes)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (execucao_id, suite, nome, valor, n, json.dumps(det, ensure_ascii=False, default=str)),
            )


def main() -> None:
    setup_logging()
    ap = argparse.ArgumentParser(prog="python -m evals.run_eval")
    ap.add_argument("--suites", nargs="+", default=["intencao", "retrieval"],
                    choices=["intencao", "retrieval", "agente", "ragas"])
    ap.add_argument("--limite", type=int, default=None, help="amostra aleatória de N perguntas")
    ap.add_argument("--tema", default=None, help="filtra por tema (ex.: produto, politica, recomendacao)")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--com-cache", action="store_true", help="mantém o cache semântico ligado")
    args = ap.parse_args()

    itens = [it for it in todas() if not args.tema or it["tema"] == args.tema]
    if args.limite and args.limite < len(itens):
        itens = random.Random(args.seed).sample(itens, args.limite)

    deps = default_deps()
    if not args.com_cache:
        deps.cache = None  # mede o pipeline real, não respostas memorizadas
    execucao_id = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    relatorio: dict[str, Any] = {"execucao_id": execucao_id, "modelo": settings.llm_model, "suites": {}}

    for suite in args.suites:
        t0 = time.perf_counter()
        if suite == "intencao":
            m = suite_intencao(itens, deps)
        elif suite == "retrieval":
            m = suite_retrieval(itens, deps)
        elif suite == "agente":
            m, execucoes = suite_agente(itens, deps)
            relatorio["execucoes_agente"] = execucoes
        else:
            m = suite_ragas(itens, deps)
        salvar(execucao_id, suite, m)
        relatorio["suites"][suite] = {k: {"valor": v, "amostras": n, **d} for k, (v, n, d) in m.items()}
        print(f"\n## {suite}  ({time.perf_counter() - t0:.0f}s)")
        print("| métrica | valor | amostras |\n|---|---:|---:|")
        for k, (v, n, _) in m.items():
            print(f"| {k} | {v * 100:.1f}% | {n} |")

    RESULTADOS.mkdir(exist_ok=True)
    caminho = RESULTADOS / f"{execucao_id}.json"
    caminho.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"\nRelatório completo: {caminho}")


if __name__ == "__main__":
    main()
