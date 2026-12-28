import { useCallback, useEffect, useState } from "react";
import { api, brl, CATEGORIA, num, type Sessao } from "./api";
import { BarrasOcupacao } from "./Artefatos";

const ROTULO_METRICA: Record<string, string> = {
  acuracia_intencao: "Entende a intenção",
  acuracia_ferramenta: "Escolhe a ferramenta certa",
  acerto_factual: "Resposta contém o fato esperado",
  hit_at_5: "Fonte certa entre as 5 primeiras",
  mrr: "Posição média da fonte certa (MRR)",
  faithfulness: "Fidelidade às fontes (Ragas)",
  answer_relevancy: "Relevância da resposta (Ragas)",
  context_precision: "Precisão do contexto (Ragas)",
};

const TIPO: Record<string, string> = {
  locacao: "Locação",
  venda_nova: "Venda de novas",
  venda_seminovo: "Venda de seminovas",
  treinamento: "Treinamentos",
};

interface Resumo {
  escopo: string;
  receita_mes_atual: number;
  receita_mes_anterior: number;
  variacao_pct: number | null;
  meta_mes: number;
  atingimento_pct: number | null;
  contratos_ativos: number;
  utilizacao_frota_pct: number;
  unidades_disponiveis: number;
  leads_abertos: number;
  conversao_90d_pct: number;
  handoffs_hoje: number;
  handoffs_sla_estourado: number;
}

function Receita({ serie: bruta, meses = 12 }: { serie: { mes: string; receita: number }[]; meses?: number }) {
  // Completa os meses sem receita com zero, para o eixo não pular meses.
  const hoje = new Date();
  const porMes = new Map(bruta.map((s) => [s.mes.slice(0, 7), Number(s.receita)]));
  const serie = Array.from({ length: meses }, (_, i) => {
    const d = new Date(Date.UTC(hoje.getFullYear(), hoje.getMonth() - (meses - 1 - i), 1));
    const chave = d.toISOString().slice(0, 7);
    return { mes: `${chave}-01`, receita: porMes.get(chave) ?? 0 };
  });
  if (!serie.some((s) => s.receita > 0)) return <p className="nota">Sem receita no período.</p>;
  const max = Math.max(...serie.map((s) => s.receita));
  const w = 100 / serie.length;
  return (
    <svg className="grafico" viewBox="0 0 100 52" preserveAspectRatio="none" role="img" aria-label="Receita mensal">
      {serie.map((s, i) => {
        const h = (s.receita / max) * 44;
        const atual = i === serie.length - 1;
        return (
          <g key={s.mes}>
            <rect x={i * w + w * 0.18} y={46 - h} width={w * 0.64} height={h} className={atual ? "barra atual" : "barra"}>
              <title>
                {new Date(s.mes).toLocaleDateString("pt-BR", { month: "long", year: "numeric", timeZone: "UTC" })}:{" "}
                {brl(s.receita)}
              </title>
            </rect>
            <text x={i * w + w / 2} y={51} className="eixo">
              {new Date(s.mes).toLocaleDateString("pt-BR", { month: "short", timeZone: "UTC" }).replace(".", "")}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

export function Painel({ sessao }: { sessao: Sessao }) {
  const [resumo, setResumo] = useState<Resumo | null>(null);
  const [serie, setSerie] = useState<any[]>([]);
  const [categorias, setCategorias] = useState<any[]>([]);
  const [tipos, setTipos] = useState<any[]>([]);
  const [ocupacao, setOcupacao] = useState<any[]>([]);
  const [ranking, setRanking] = useState<any[]>([]);
  const [fila, setFila] = useState<any[]>([]);
  const [agente, setAgente] = useState<any>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [verTodos, setVerTodos] = useState(false);
  const [equipe, setEquipe] = useState<any>(null);
  const [qualidade, setQualidade] = useState<any>(null);
  const gestor = sessao.papel === "gestor";

  const carregar = useCallback(async () => {
    try {
      setErro(null);
      const [r, s, c, t, o, f, eq] = await Promise.all([
        api.get<Resumo>(sessao, "/api/painel/resumo"),
        api.get<any[]>(sessao, "/api/painel/receita-mensal?meses=12"),
        api.get<any[]>(sessao, "/api/painel/receita-categoria?meses=3"),
        api.get<any[]>(sessao, "/api/painel/receita-tipo?meses=3"),
        api.get<any[]>(sessao, "/api/painel/ocupacao"),
        api.get<any[]>(sessao, "/api/handoffs"),
        api.get<any>(sessao, "/api/fila"),
      ]);
      setResumo(r);
      setSerie(s);
      setCategorias(c);
      setTipos(t);
      setOcupacao(o);
      setFila(f);
      setEquipe(eq);
      if (gestor) {
        const [rk, ag, q] = await Promise.all([
          api.get<any[]>(sessao, "/api/painel/vendedores"),
          api.get<any>(sessao, "/api/painel/agente?dias=30"),
          api.get<any>(sessao, "/api/painel/qualidade"),
        ]);
        setRanking(rk);
        setAgente(ag);
        setQualidade(q);
      }
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível carregar o painel.");
    }
  }, [sessao, gestor]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  async function assumir(id: string) {
    await api.post(sessao, `/api/handoffs/${id}/aceitar`);
    void carregar();
  }

  async function concluir(id: string, resultado: "ganho" | "perdido") {
    const r = await api.post<{ atribuidos_da_fila: any[] }>(sessao, `/api/handoffs/${id}/concluir`, { resultado });
    setAviso(
      r.atribuidos_da_fila.length
        ? `Atendimento finalizado. ${r.atribuidos_da_fila.length} cliente(s) da fila foram atribuídos automaticamente.`
        : "Atendimento finalizado. Você está livre para o próximo cliente da fila.",
    );
    void carregar();
  }

  if (erro) return <p className="erro painel-erro">{erro}</p>;
  if (!resumo) return <p className="nota painel-erro">Carregando painel…</p>;

  const totalCat = categorias.reduce((a, c) => a + c.receita, 0) || 1;

  const totalTipo = tipos.reduce((a, t) => a + t.receita, 0) || 1;

  return (
    <div className="painel">
      <header className="painel-cab">
        <h1>{gestor ? "Operação comercial" : `Painel de ${sessao.nome?.split(" ")[0] ?? "vendas"}`}</h1>
        <button type="button" className="secundario" onClick={carregar}>
          Atualizar
        </button>
      </header>

      {aviso && (
        <p className="aviso" role="status">
          {aviso}
        </p>
      )}

      <section className="kpis" aria-label="Indicadores do mês">
        <div className="kpi kpi-principal">
          <span>Receita do mês</span>
          <strong>{brl(resumo.receita_mes_atual)}</strong>
          <div className="meta-trilho" aria-label={`Atingimento ${num(resumo.atingimento_pct)}%`}>
            <i style={{ width: `${Math.min(100, resumo.atingimento_pct ?? 0)}%` }} />
          </div>
          <small>
            {num(resumo.atingimento_pct)}% da meta de {brl(resumo.meta_mes)}
            {resumo.variacao_pct != null &&
              `, ${resumo.variacao_pct >= 0 ? "+" : ""}${num(resumo.variacao_pct)}% sobre o mês anterior`}
          </small>
        </div>
        <div className="kpi">
          <span>Contratos ativos</span>
          <strong>{resumo.contratos_ativos}</strong>
        </div>
        <div className="kpi">
          <span>Frota locada</span>
          <strong>{num(resumo.utilizacao_frota_pct)}%</strong>
          <small>{resumo.unidades_disponiveis} unidades livres</small>
        </div>
        <div className="kpi">
          <span>Conversão 90 dias</span>
          <strong>{num(resumo.conversao_90d_pct)}%</strong>
          <small>{resumo.leads_abertos} leads em aberto</small>
        </div>
        <div className={resumo.handoffs_sla_estourado ? "kpi kpi-alerta" : "kpi"}>
          <span>Encaminhados hoje</span>
          <strong>{resumo.handoffs_hoje}</strong>
          <small>
            {resumo.handoffs_sla_estourado
              ? `${resumo.handoffs_sla_estourado} com prazo de contato vencido`
              : "nenhum prazo vencido"}
          </small>
        </div>
      </section>

      <div className="painel-grade">
        <section className="bloco bloco-largo">
          <h2>Receita mensal</h2>
          <Receita serie={serie} />
        </section>

        <section className="bloco">
          <h2>Receita por categoria, 3 meses</h2>
          <ul className="cat">
            {categorias.map((c) => (
              <li key={c.categoria}>
                <span>{CATEGORIA[c.categoria] ?? c.categoria}</span>
                <span className="cat-barra">
                  <i style={{ width: `${(c.receita / totalCat) * 100}%` }} />
                </span>
                <span>{brl(c.receita)}</span>
              </li>
            ))}
          </ul>
        </section>

        <section className="bloco">
          <h2>Locação e venda, 3 meses</h2>
          <ul className="cat">
            {tipos.map((t) => (
              <li key={t.tipo}>
                <span>{TIPO[t.tipo] ?? t.tipo}</span>
                <span className="cat-barra">
                  <i style={{ width: `${(t.receita / totalTipo) * 100}%` }} />
                </span>
                <span>{brl(t.receita)}</span>
              </li>
            ))}
          </ul>
        </section>

        <section className="bloco">
          <h2>Ocupação da frota</h2>
          <p className="nota">Abaixo de 45%: ociosa, vale campanha. Acima de 85%: pressionada, priorize contratos longos.</p>
          <BarrasOcupacao itens={ocupacao} />
        </section>

        <section className="bloco bloco-largo">
          <h2>Fila de atendimentos do assistente</h2>
          {fila.length === 0 ? (
            <p className="nota">Nenhum atendimento aguardando. Os clientes encaminhados pelo assistente aparecem aqui com o resumo da conversa.</p>
          ) : (
            <ul className="fila">
              {(verTodos ? fila : fila.slice(0, 8)).map((h) => (
                <li key={h.id} className={`pri-${h.prioridade}${h.sla_estourado ? " estourado" : ""}`}>
                  <div className="fila-cab">
                    <b>{h.empresa ?? "Empresa não informada"}</b>
                    <span className="tag">{h.prioridade}</span>
                    <span>
                      Score {h.score ?? "—"}, {h.uf ?? "UF não informada"}, {h.modelo_sugerido ?? "sem modelo"},{" "}
                      {brl(h.valor_estimado)}
                    </span>
                  </div>
                  <details>
                    <summary>Briefing do assistente</summary>
                    <pre className="briefing">{h.briefing}</pre>
                  </details>
                  <div className="fila-acoes">
                    <span>
                      {h.sla_estourado ? "Prazo vencido em " : "Contatar até "}
                      {new Date(h.sla_primeiro_contato).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}
                    </span>
                    <span className="fila-botoes">
                      {h.status === "aberto" && (
                        <button type="button" onClick={() => assumir(h.id)}>
                          Assumir atendimento
                        </button>
                      )}
                      <button type="button" className="secundario" onClick={() => concluir(h.id, "ganho")}>
                        Finalizar como ganho
                      </button>
                      <button type="button" className="secundario" onClick={() => concluir(h.id, "perdido")}>
                        Finalizar como perdido
                      </button>
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          )}
          {fila.length > 8 && (
            <button type="button" className="secundario ver-todos" onClick={() => setVerTodos((v) => !v)}>
              {verTodos ? "Mostrar só os 8 primeiros" : `Mostrar todos os ${fila.length} atendimentos`}
            </button>
          )}
        </section>

        {equipe && (
          <section className="bloco bloco-largo">
            <h2>Fila de espera e equipe</h2>
            <p className="nota">
              Cada consultor atende alguns clientes ao mesmo tempo. Quando finaliza um, o próximo compatível da fila é
              atribuído a ele automaticamente.
              {equipe.tempo_medio_atendimento_min != null &&
                ` Atendimento médio: ${Math.round(equipe.tempo_medio_atendimento_min)} min.`}
            </p>
            {equipe.espera.length > 0 ? (
              <ol className="espera">
                {equipe.espera.map((e: any) => (
                  <li key={e.id} className={`pri-${e.prioridade}`}>
                    <b>{e.empresa ?? "Empresa não informada"}</b>
                    <span>
                      {e.uf ?? "—"}, {e.modelo_sugerido ?? "sem modelo"}, prioridade {e.prioridade}, esperando há{" "}
                      {e.espera_min} min
                    </span>
                  </li>
                ))}
              </ol>
            ) : (
              <p className="nota">Ninguém esperando agora.</p>
            )}
            <ul className="equipe">
              {equipe.equipe.map((v: any) => (
                <li key={v.vendedor_id} className={v.livre ? "livre" : "ocupado"}>
                  <span className="equipe-nome">{v.nome}</span>
                  <span className="vagas" aria-label={`${v.ativos} de ${v.limite} atendimentos`}>
                    {Array.from({ length: v.limite }, (_, i) => (
                      <i key={i} className={i < v.ativos ? "cheia" : undefined} />
                    ))}
                  </span>
                  <small>{v.filial}</small>
                </li>
              ))}
            </ul>
          </section>
        )}

        {gestor && qualidade && (
          <section className="bloco bloco-largo">
            <h2>Acurácia e assertividade do assistente</h2>
            <div className="qualidade">
              <div>
                <h4>Em produção</h4>
                <dl>
                  <dt>Conversão dos clientes encaminhados</dt>
                  <dd>
                    {qualidade.assertividade.conversao_encaminhados_pct != null
                      ? `${num(qualidade.assertividade.conversao_encaminhados_pct)}%`
                      : "—"}
                    <small>
                      {" "}
                      base CRM {num(qualidade.assertividade.conversao_base_crm_pct)}%, {qualidade.assertividade.atendimentos_concluidos} concluídos
                    </small>
                  </dd>
                  <dt>Prazo de primeiro contato cumprido</dt>
                  <dd>{qualidade.assertividade.sla_cumprido_pct != null ? `${num(qualidade.assertividade.sla_cumprido_pct)}%` : "—"}</dd>
                  <dt>Espera média na fila</dt>
                  <dd>
                    {qualidade.assertividade.espera_media_fila_min != null ? `${qualidade.assertividade.espera_media_fila_min} min` : "—"}
                  </dd>
                  <dt>Avaliações positivas</dt>
                  <dd>
                    {qualidade.assertividade.feedback_positivo_pct != null ? `${num(qualidade.assertividade.feedback_positivo_pct)}%` : "—"}
                    <small> {qualidade.assertividade.feedbacks} avaliações</small>
                  </dd>
                  <dt>Consultas com falha</dt>
                  <dd>
                    {qualidade.assertividade.falha_ferramentas_pct != null ? `${num(qualidade.assertividade.falha_ferramentas_pct)}%` : "—"}
                  </dd>
                </dl>
              </div>
              <div>
                <h4>Avaliação offline (dataset de perguntas)</h4>
                {qualidade.acuracia_offline.length === 0 ? (
                  <p className="nota">Rode python -m evals.run_eval para medir. Os resultados aparecem aqui.</p>
                ) : (
                  <ul className="medidores">
                    {qualidade.acuracia_offline.map((m: any) => (
                      <li key={`${m.suite}-${m.metrica}`}>
                        <span>{ROTULO_METRICA[m.metrica] ?? m.metrica}</span>
                        <span className="medidor">
                          <i style={{ width: `${Math.min(100, m.valor * 100)}%` }} className={m.valor >= 0.85 ? "bom" : m.valor >= 0.7 ? "medio" : "ruim"} />
                        </span>
                        <b>{num(m.valor * 100)}%</b>
                        <small>{m.amostras} perguntas</small>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </section>
        )}

        {gestor && ranking.length > 0 && (
          <section className="bloco bloco-largo art-scroll">
            <h2>Vendedores no mês</h2>
            <table className="ranking">
              <thead>
                <tr>
                  <th>Vendedor</th>
                  <th>Filial</th>
                  <th>Receita</th>
                  <th>Meta</th>
                  <th>Conversão 90d</th>
                  <th>Fila</th>
                </tr>
              </thead>
              <tbody>
                {ranking.map((v) => (
                  <tr key={v.vendedor_id}>
                    <td>
                      {v.nome} <small>{v.nivel.replace("_", " ")}</small>
                    </td>
                    <td>{v.filial_codigo}</td>
                    <td>{brl(v.receita_mes_atual)}</td>
                    <td>
                      <span className="meta-mini">
                        <i style={{ width: `${Math.min(100, v.atingimento_pct ?? 0)}%` }} />
                      </span>
                      {num(v.atingimento_pct)}%
                    </td>
                    <td>{num(v.conversao_90d_pct)}%</td>
                    <td>{v.handoffs_abertos}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        )}

        {gestor && agente && (
          <section className="bloco bloco-largo">
            <h2>Saúde do assistente, 30 dias</h2>
            <div className="saude">
              <div>
                <strong>{agente.geral.respostas}</strong>
                <span>respostas</span>
              </div>
              <div>
                <strong>{num(agente.geral.cache_hit_pct)}%</strong>
                <span>servidas do cache</span>
              </div>
              <div>
                <strong>{num((agente.geral.latencia_p50_ms ?? 0) / 1000)} s</strong>
                <span>tempo mediano</span>
              </div>
              <div>
                <strong>{num((agente.geral.latencia_p95_ms ?? 0) / 1000)} s</strong>
                <span>p95</span>
              </div>
              <div>
                <strong>{agente.feedback.total ? `${num(agente.feedback.positivo_pct)}%` : "—"}</strong>
                <span>avaliações positivas</span>
              </div>
            </div>
            {agente.ferramentas.length > 0 && (
              <ul className="cat">
                {agente.ferramentas.map((f: any) => (
                  <li key={f.ferramenta}>
                    <span>{f.ferramenta.replaceAll("_", " ")}</span>
                    <span className="cat-barra">
                      <i style={{ width: `${(f.chamadas / agente.ferramentas[0].chamadas) * 100}%` }} />
                    </span>
                    <span>
                      {f.chamadas} ({num(f.sucesso_pct)}% ok)
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        )}
      </div>
    </div>
  );
}
