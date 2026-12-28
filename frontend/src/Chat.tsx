import { type FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { api, type Artefato, type Fonte, type Resposta, type Sessao } from "./api";
import { Artefatos, PerguntarCtx } from "./Artefatos";
import { Markdown } from "./Markdown";
import { Altimetro, AtendimentoCard, FrotaCard, ProdutoCard } from "./Paineis";
import { type Maquina, Regua } from "./Regua";

interface Msg {
  id: string;
  papel: "user" | "assistant";
  texto: string;
  fontes?: Fonte[];
  artefatos?: Artefato[];
  meta?: Pick<Resposta, "mensagem_id" | "cache_hit" | "latencia_ms" | "passos" | "ferramentas">;
  voto?: 1 | -1;
}

const SUGESTOES: Record<string, string[]> = {
  externo: [
    "Preciso trocar luminárias a 9 m num galpão com piso epóxi em Campinas",
    "Quais equipamentos vocês têm?",
    "Quanto fica alugar 2 TD-15 por 45 dias em Goiânia?",
    "Quero comprar uma TE-08 nova em 24 vezes, em Campinas",
    "Vale mais alugar ou comprar a TE-10 por 18 meses?",
    "Tem máquina seminova à venda?",
  ],
  interno: [
    "Como estou em relação à meta este mês?",
    "Quais contratos da minha carteira vencem nas próximas semanas?",
    "Onde a frota está ociosa?",
    "Mostre minha fila de atendimentos",
  ],
};

function produtoDe(artefatos: Artefato[]): any | null {
  for (const a of [...artefatos].reverse()) {
    if (a.tipo === "detalhar_equipamento" && a.dados.modelo) return a.dados.modelo;
    if (a.tipo === "recomendar_equipamento" && a.dados.recomendados?.length) return a.dados.recomendados[0];
    if (a.tipo === "comparar_equipamentos" && a.dados.comparativo?.length) return a.dados.comparativo[0];
    if (a.tipo === "buscar_equipamentos" && a.dados.equipamentos?.length) return a.dados.equipamentos[0];
  }
  return null;
}

export function Chat({ sessao }: { sessao: Sessao }) {
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [conversa, setConversa] = useState<string | null>(null);
  const [texto, setTexto] = useState("");
  const [etapa, setEtapa] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [lead, setLead] = useState<any>(null);
  const [handoff, setHandoff] = useState<any>(null);
  const [frota, setFrota] = useState<any>(null);
  const fim = useRef<HTMLDivElement>(null);
  const interno = sessao.papel === "vendedor" || sessao.papel === "gestor";

  useEffect(() => {
    setMsgs([]);
    setConversa(null);
    setLead(null);
    setHandoff(null);
    setErro(null);
  }, [sessao.token, sessao.papel]);

  useEffect(() => {
    api.get<any>(sessao, "/api/frota/resumo").then(setFrota).catch(() => undefined);
  }, [sessao, msgs.length]);

  // Chaves obrigatórias: no Chrome recente scrollIntoView() retorna uma Promise, e o React
  // trataria esse retorno como função de limpeza do efeito (tela em branco).
  useEffect(() => {
    fim.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [msgs, etapa]);

  // Na fila: acompanha a posição até um consultor assumir.
  useEffect(() => {
    if (!handoff?.na_fila || !conversa) return;
    const t = setInterval(async () => {
      try {
        const st = await api.get<any>(sessao, `/api/atendimento/${conversa}`);
        if (st.status === "na_fila") setHandoff((h: any) => ({ ...h, posicao: st.posicao }));
        else setHandoff({ ...st, na_fila: false });
      } catch {
        /* tenta de novo no próximo ciclo */
      }
    }, 10000);
    return () => clearInterval(t);
  }, [handoff?.na_fila, conversa, sessao]);

  const todosArtefatos = useMemo(() => msgs.flatMap((m) => m.artefatos ?? []), [msgs]);
  const produto = useMemo(() => produtoDe(todosArtefatos), [todosArtefatos]);
  const regua = useMemo(() => {
    let alvo: number | null = null;
    let maquinas: Maquina[] = [];
    for (const a of todosArtefatos) {
      if (a.tipo === "recomendar_equipamento") {
        alvo = a.dados.requisitos?.altura_trabalho_m ?? alvo;
        maquinas = a.dados.recomendados ?? maquinas;
      } else if (a.tipo === "comparar_equipamentos") maquinas = a.dados.comparativo ?? maquinas;
      else if (a.tipo === "detalhar_equipamento" && a.dados.modelo) maquinas = [a.dados.modelo];
    }
    return { alvo, maquinas };
  }, [todosArtefatos]);

  async function enviar(pergunta: string) {
    if (!pergunta.trim() || etapa) return;
    setErro(null);
    setTexto("");
    setMsgs((m) => [...m, { id: crypto.randomUUID(), papel: "user", texto: pergunta }]);
    setEtapa("Entendendo sua pergunta");
    try {
      await api.chatStream(sessao, pergunta, conversa, (ev) => {
        if (ev.tipo === "inicio") setConversa(ev.conversa_id);
        if (ev.tipo === "etapa") setEtapa(ev.descricao);
        if (ev.tipo === "erro") setErro(ev.mensagem);
        if (ev.tipo === "final") {
          setMsgs((m) => [
            ...m,
            { id: crypto.randomUUID(), papel: "assistant", texto: ev.resposta, fontes: ev.fontes, artefatos: ev.artefatos, meta: ev },
          ]);
          for (const e of ev.eventos) {
            if (e.tipo === "lead_atualizado") setLead(e);
            if (e.tipo === "handoff") setHandoff(e);
          }
        }
      });
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível enviar a mensagem.");
    } finally {
      setEtapa(null);
    }
  }

  async function votar(m: Msg, nota: 1 | -1) {
    if (!m.meta?.mensagem_id || m.voto) return;
    await api.post(sessao, "/api/feedback", { mensagem_id: m.meta.mensagem_id, nota }).catch(() => undefined);
    setMsgs((all) => all.map((x) => (x.id === m.id ? { ...x, voto: nota } : x)));
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    void enviar(texto);
  }

  return (
    <div className="atendimento">
      <aside className="col-esq">
        <Altimetro alvo={regua.alvo} maquina={produto?.altura_trabalho_m ?? null} />
        <section className="vidro regua-card">
          <Regua alvo={regua.alvo} maquinas={regua.maquinas} />
        </section>
        <FrotaCard frota={frota} />
      </aside>

      <section className="vidro conversa" aria-live="polite">
        <div className="mensagens">
          {msgs.length === 0 && (
            <div className="boas-vindas">
              <h1>{interno ? "Seu copiloto comercial" : "Qual altura você precisa alcançar?"}</h1>
              <p>
                {interno
                  ? "Metas, carteira, frota e fila de atendimentos em uma conversa."
                  : "Descreva o trabalho. O assistente indica a máquina, confere a frota da sua região, simula o aluguel ou a compra e chama um consultor quando você quiser."}
              </p>
            </div>
          )}

          {msgs.map((m) =>
            m.papel === "user" ? (
              <div key={m.id} className="msg msg-user">
                {m.texto}
              </div>
            ) : (
              <article key={m.id} className="msg msg-bot">
                <Markdown texto={m.texto} fontes={m.fontes} />
                {m.artefatos && (
                  <PerguntarCtx.Provider value={etapa ? null : (q) => void enviar(q)}>
                    <Artefatos itens={m.artefatos} />
                  </PerguntarCtx.Provider>
                )}
                {m.fontes && m.fontes.some((f) => f.tipo === "conhecimento") && (
                  <details className="fontes">
                    <summary>Fontes consultadas</summary>
                    <ol>
                      {m.fontes
                        .filter((f) => f.tipo === "conhecimento")
                        .map((f) => (
                          <li key={`${f.ref}-${f.fonte}`} value={f.ref}>
                            <b>{f.titulo}</b> {f.trecho}
                          </li>
                        ))}
                    </ol>
                  </details>
                )}
                <footer className="msg-meta">
                  {m.meta?.cache_hit && <span className="tag">resposta em cache</span>}
                  {m.meta?.latencia_ms != null && <span>{(m.meta.latencia_ms / 1000).toFixed(1)} s</span>}
                  {m.meta?.ferramentas?.length ? <span>{m.meta.ferramentas.length} consulta(s) aos sistemas</span> : null}
                  <span className="votos">
                    <button type="button" aria-label="Resposta útil" aria-pressed={m.voto === 1} disabled={!!m.voto} onClick={() => votar(m, 1)}>
                      👍
                    </button>
                    <button type="button" aria-label="Resposta não ajudou" aria-pressed={m.voto === -1} disabled={!!m.voto} onClick={() => votar(m, -1)}>
                      👎
                    </button>
                  </span>
                </footer>
              </article>
            ),
          )}

          {etapa && (
            <div className="progresso" role="status">
              <span className="pulso" /> {etapa}
            </div>
          )}
          {erro && (
            <p className="erro" role="alert">
              {erro}
            </p>
          )}
          <div ref={fim} />
        </div>

        {msgs.length < 2 && (
          <div className="sugestoes">
            {SUGESTOES[interno ? "interno" : "externo"].map((s) => (
              <button key={s} type="button" onClick={() => enviar(s)} disabled={!!etapa}>
                {s}
              </button>
            ))}
          </div>
        )}

        <form className="compositor" onSubmit={onSubmit}>
          <label htmlFor="pergunta" className="sr-only">
            Mensagem
          </label>
          <textarea
            id="pergunta"
            rows={1}
            maxLength={1500}
            value={texto}
            placeholder={interno ? "Pergunte sobre metas, frota, clientes…" : "Ex.: pintura de fachada a 14 m, terreno de terra, em Recife"}
            onChange={(e) => setTexto(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                void enviar(texto);
              }
            }}
          />
          <button type="submit" aria-label="Enviar" disabled={!texto.trim() || !!etapa}>
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M5 12h12M12 6l6 6-6 6" />
            </svg>
          </button>
        </form>
      </section>

      <aside className="col-dir">
        <ProdutoCard m={produto} alvo={regua.alvo} />
        {!interno && (
          <AtendimentoCard handoff={handoff} lead={lead} onPedir={() => enviar("Quero falar com um consultor")} />
        )}
      </aside>
    </div>
  );
}
