// Componentes gerados a partir dos resultados das ferramentas do agente.
import { createContext, useContext } from "react";
import { type Artefato, brl, CATEGORIA, num } from "./api";

/** Função que envia uma pergunta ao chat. O Chat fornece; as imagens usam para "clicar e detalhar". */
export const PerguntarCtx = createContext<((pergunta: string) => void) | null>(null);

export const perguntaDetalhe = (sku: string) => `Me fale sobre o ${sku}`;

/** Foto real (imagem_url do catálogo) ou ilustração da categoria em /produtos. */
export function imagemProduto(m: { imagem_url?: string | null; categoria: string }) {
  return m.imagem_url || `/produtos/${m.categoria}.svg`;
}

/** Carga, exceto para torre de iluminação (não transporta carga). */
const carga = (m: any) => (m.categoria === "torre_iluminacao" ? null : `${m.capacidade_kg} kg`);

function Foto({ m, grande = false, clicavel = true }: { m: any; grande?: boolean; clicavel?: boolean }) {
  const perguntar = useContext(PerguntarCtx);
  const img = (
    <img
      className={grande ? "foto foto-grande" : "foto"}
      src={imagemProduto(m)}
      alt={`${CATEGORIA[m.categoria] ?? m.categoria} ${m.sku ?? ""}`}
      loading="lazy"
    />
  );
  if (!clicavel || !perguntar || !m.sku) return img;
  return (
    <button
      type="button"
      className="foto-botao"
      onClick={() => perguntar(perguntaDetalhe(m.sku))}
      aria-label={`Ver detalhes do ${m.sku}`}
      title={`Ver detalhes do ${m.sku}`}
    >
      {img}
    </button>
  );
}

function Catalogo({ d }: { d: any }) {
  const perguntar = useContext(PerguntarCtx);
  return (
    <div className="art">
      <h5>{d.total} modelos. Clique em um para ver os detalhes.</h5>
      <ul className="vitrine">
        {d.equipamentos.map((e: any) => (
          <li key={e.sku}>
            <button
              type="button"
              className="vitrine-card"
              disabled={!perguntar}
              onClick={() => perguntar?.(perguntaDetalhe(e.sku))}
              aria-label={`Ver detalhes do ${e.sku}, ${e.nome}`}
            >
              <Foto m={e} clicavel={false} />
              <b>{e.sku}</b>
              <span>{e.nome.replace(` ${e.sku}`, "")}</span>
              <small>{[`${num(e.altura_trabalho_m)} m`, carga(e), e.energia].filter(Boolean).join(", ")}</small>
              <small className="vitrine-preco">Alugar: {brl(e.mensal)}/mês</small>
              <small className="vitrine-preco">Comprar: {brl(e.preco_novo)}</small>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Recomendacao({ d }: { d: any }) {
  if (!d.recomendados?.length)
    return <div className="art art-vazio">Nenhum modelo atende a todos os requisitos informados.</div>;
  return (
    <div className="art">
      <h5>Máquinas que resolvem</h5>
      <ol className="rec">
        {d.recomendados.map((r: any, i: number) => (
          <li key={r.sku} className={i === 0 ? "rec-top" : undefined}>
            <Foto m={r} />
            <div className="rec-corpo">
            <div className="rec-cab">
              <b>{r.nome}</b>
              <span>{brl(r.mensal)}/mês</span>
            </div>
            <div className="rec-specs">
              <span>{num(r.altura_trabalho_m)} m de trabalho</span>
              {r.alcance_horizontal_m > 0 && <span>{num(r.alcance_horizontal_m)} m de alcance</span>}
              {carga(r) && <span>{carga(r)}</span>}
              <span>{num(r.largura_m, 2)} m de largura</span>
              <span>{r.energia}</span>
            </div>
            {r.motivos?.length > 0 && <p className="rec-motivo">{r.motivos.join("; ")}</p>}
            {r.alertas?.map((a: string) => (
              <p key={a} className="alerta">
                {a}
              </p>
            ))}
            </div>
          </li>
        ))}
      </ol>
      {d.informacoes_faltantes?.length > 0 && (
        <p className="nota">Para refinar: {d.informacoes_faltantes.join(", ")}.</p>
      )}
    </div>
  );
}

function Orcamento({ d }: { d: any }) {
  return (
    <div className="art orc">
      <h5>Orçamento estimado: {d.modelo}</h5>
      <dl>
        <dt>Período</dt>
        <dd>
          {d.dias_solicitados} dias, cobrado como {d.composicao}
        </dd>
        <dt>Locação</dt>
        <dd>
          {d.quantidade} × {brl(d.valor_por_unidade)} = {brl(d.subtotal_locacao)}
        </dd>
        {d.desconto > 0 && (
          <>
            <dt>Desconto ({d.desconto_pct}%)</dt>
            <dd>−{brl(d.desconto)}</dd>
          </>
        )}
        <dt>Frete ida e volta</dt>
        <dd>{brl(d.frete_ida_volta)}</dd>
      </dl>
      <div className="orc-total">
        <span>Total estimado</span>
        <strong>{brl(d.total_estimado)}</strong>
      </div>
      <p className="nota">{d.observacao}</p>
    </div>
  );
}

function Compra({ d }: { d: any }) {
  return (
    <div className="art orc">
      <h5>
        Compra estimada: {d.modelo}, {d.condicao}
      </h5>
      <dl>
        <dt>{d.quantidade > 1 ? `${d.quantidade} máquinas` : "Máquina"}</dt>
        <dd>{brl(d.subtotal)}</dd>
        {d.desconto > 0 && (
          <>
            <dt>Desconto ({num(d.desconto_pct)}%)</dt>
            <dd>−{brl(d.desconto)}</dd>
          </>
        )}
        <dt>Frete de entrega</dt>
        <dd>{brl(d.frete_entrega)}</dd>
        {d.prazo && (
          <>
            <dt>Prazo</dt>
            <dd>{d.prazo}</dd>
          </>
        )}
        {d.unidades?.map((u: any, i: number) => (
          <div key={i} className="orc-linha">
            <dt>
              {u.ano}, {u.horimetro} h
            </dt>
            <dd>
              {u.filial_cidade}, {brl(u.preco_venda)}
            </dd>
          </div>
        ))}
        {d.parcelas && (
          <>
            <dt>Financiado</dt>
            <dd>
              {d.parcelas} × {brl(d.valor_parcela)} ({num(d.juros_mes_pct, 2)}% ao mês)
            </dd>
          </>
        )}
      </dl>
      <div className="orc-total">
        <span>{d.parcelas ? "Valor a financiar" : "Total à vista"}</span>
        <strong>{brl(d.total_estimado)}</strong>
      </div>
      <p className="nota">{d.observacao}</p>
    </div>
  );
}

function AlugarOuComprar({ d }: { d: any }) {
  return (
    <div className="art orc">
      <h5>
        {d.modelo} por {d.meses} {d.meses === 1 ? "mês" : "meses"}
      </h5>
      <dl>
        <dt>Alugar</dt>
        <dd>{brl(d.custo_aluguel)}</dd>
        <dt>Comprar, já descontada a revenda</dt>
        <dd>{brl(d.custo_compra_liquido)}</dd>
        <dt>Preço da máquina nova</dt>
        <dd>{brl(d.preco_compra)}</dd>
      </dl>
      <div className="orc-total">
        <span>Compensa {d.recomendacao}, economia de</span>
        <strong>{brl(d.diferenca)}</strong>
      </div>
      <p className="nota">{d.premissas}</p>
    </div>
  );
}

function Disponibilidade({ d }: { d: any }) {
  const max = Math.max(1, ...d.filiais.map((f: any) => f.disponiveis));
  return (
    <div className="art">
      <h5>
        {d.sku} disponível para {d.uf}
      </h5>
      <ul className="disp">
        {d.filiais.map((f: any) => (
          <li key={f.filial_codigo}>
            <span className="disp-nome">{f.filial_nome}</span>
            <span className="disp-barra">
              <i style={{ width: `${(f.disponiveis / max) * 100}%` }} />
            </span>
            <span className="disp-n">
              {f.disponiveis > 0
                ? `${f.disponiveis} un.`
                : f.proxima_liberacao
                  ? `libera ${new Date(f.proxima_liberacao).toLocaleDateString("pt-BR")}`
                  : "sem unidades"}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Comparativo({ d }: { d: any }) {
  const linhas: [string, (m: any) => string][] = [
    ["Altura de trabalho", (m) => `${num(m.altura_trabalho_m)} m`],
    ["Alcance horizontal", (m) => `${num(m.alcance_horizontal_m)} m`],
    ["Capacidade", (m) => `${m.capacidade_kg} kg`],
    ["Largura", (m) => `${num(m.largura_m, 2)} m`],
    ["Energia", (m) => m.energia],
    ["Terreno", (m) => m.respostas_rapidas?.terreno ?? m.terreno],
    ["Aluguel mensal", (m) => brl(m.mensal)],
    ["Compra, nova", (m) => brl(m.preco_novo)],
  ];
  return (
    <div className="art art-scroll">
      <h5>Comparativo</h5>
      <table className="comp">
        <thead>
          <tr>
            <th />
            {d.comparativo.map((m: any) => (
              <th key={m.sku}>
                <Foto m={m} />
                {m.sku}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {linhas.map(([rot, f]) => (
            <tr key={rot}>
              <th>{rot}</th>
              {d.comparativo.map((m: any) => (
                <td key={m.sku}>{f(m)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Detalhe({ d }: { d: any }) {
  const m = d.modelo;
  const rr = d.respostas_rapidas ?? {};
  return (
    <div className="art">
      <div className="detalhe-cab">
        <Foto m={m} grande clicavel={false} />
        <div>
          <h5>
            {m.nome}, {CATEGORIA[m.categoria]}
          </h5>
          <p className="nota">{m.descricao}</p>
          <p className="detalhe-precos">
            Aluguel: diária {brl(m.diaria)}, semanal {brl(m.semanal)}, mensal {brl(m.mensal)}
            <br />
            Compra: nova {brl(m.preco_novo)}
            {m.novas_em_estoque > 0 ? `, ${m.novas_em_estoque} em estoque` : ", sob encomenda"}
            {m.seminovas_a_venda > 0 && `; ${m.seminovas_a_venda} seminova(s) à venda`}
          </p>
        </div>
      </div>
      <dl className="fatos">
        {Object.entries(rr).map(([k, v]) => (
          <div key={k}>
            <dt>{k.replaceAll("_", " ")}</dt>
            <dd>{String(v)}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function Handoff({ d }: { d: any }) {
  if (d.na_fila)
    return (
      <div className="art handoff">
        <h5>Você está na fila de atendimento</h5>
        <p className="handoff-nome">{d.posicao}º da fila</p>
        <p>Todos os consultores da sua região estão em atendimento. O primeiro que ficar livre assume a sua conversa, já com o resumo.</p>
        {d.tempo_medio_atendimento_min && <p className="nota">Atendimento médio: {Math.round(d.tempo_medio_atendimento_min)} min</p>}
      </div>
    );
  return (
    <div className="art handoff">
      <h5>Seu consultor</h5>
      <p className="handoff-nome">{d.vendedor}</p>
      <p>
        Filial {d.filial}, prioridade {d.prioridade}
      </p>
      <p>Contato até {new Date(d.contato_ate).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}</p>
      {d.telefone_vendedor && <p>{d.telefone_vendedor}</p>}
    </div>
  );
}

function Seminovos({ d }: { d: any }) {
  return (
    <div className="art art-scroll">
      <h5>Seminovos à venda</h5>
      <table className="comp">
        <tbody>
          {d.seminovos.map((s: any, i: number) => (
            <tr key={i}>
              <td>
                <Foto m={s} />
              </td>
              <th>{s.modelo_nome}</th>
              <td>{s.ano}</td>
              <td>{s.horimetro} h</td>
              <td>{s.filial_cidade}</td>
              <td>{brl(s.preco_venda)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Ocupacao({ d }: { d: any }) {
  return (
    <div className="art">
      <h5>Ocupação da frota: {d.filial}</h5>
      <BarrasOcupacao itens={d.categorias} />
    </div>
  );
}

export function BarrasOcupacao({ itens }: { itens: any[] }) {
  return (
    <ul className="ocup">
      {itens.map((c) => {
        const u = Number(c.utilizacao_pct ?? 0);
        const classe = u >= 85 ? "alta" : u < 45 ? "baixa" : "ok";
        return (
          <li key={c.categoria}>
            <span>{CATEGORIA[c.categoria] ?? c.categoria}</span>
            <span className="ocup-trilho" aria-label={`${u}%`}>
              <i className={classe} style={{ width: `${u}%` }} />
              <b className="corte" style={{ left: "45%" }} />
              <b className="corte" style={{ left: "85%" }} />
            </span>
            <span className="ocup-n">{num(u)}%</span>
          </li>
        );
      })}
    </ul>
  );
}

export function Artefatos({ itens }: { itens: Artefato[] }) {
  return (
    <>
      {itens.map((a, i) => {
        const d = a.dados;
        switch (a.tipo) {
          case "buscar_equipamentos":
            return d.equipamentos?.length ? <Catalogo key={i} d={d} /> : null;
          case "recomendar_equipamento":
            return <Recomendacao key={i} d={d} />;
          case "simular_orcamento":
            return <Orcamento key={i} d={d} />;
          case "simular_compra":
            return <Compra key={i} d={d} />;
          case "alugar_ou_comprar":
            return <AlugarOuComprar key={i} d={d} />;
          case "consultar_disponibilidade":
            return d.filiais?.length ? <Disponibilidade key={i} d={d} /> : null;
          case "comparar_equipamentos":
            return d.comparativo?.length ? <Comparativo key={i} d={d} /> : null;
          case "detalhar_equipamento":
            return d.modelo ? <Detalhe key={i} d={d} /> : null;
          case "encaminhar_para_vendedor":
            return d.vendedor || d.na_fila ? <Handoff key={i} d={d} /> : null;
          case "listar_seminovos":
            return d.seminovos?.length ? <Seminovos key={i} d={d} /> : null;
          case "ocupacao_frota":
            return <Ocupacao key={i} d={d} />;
          default:
            return null;
        }
      })}
    </>
  );
}
