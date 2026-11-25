// Painéis laterais da tela de atendimento.
import { useEffect, useState } from "react";
import { brl, CATEGORIA, num } from "./api";
import { imagemProduto } from "./Artefatos";

/** Número grande em matriz de pontos (o efeito vem do CSS .pontos). */
export function Altimetro({ alvo, maquina }: { alvo: number | null; maquina: number | null }) {
  const valor = alvo ?? maquina;
  const texto = valor == null ? "--,-" : valor.toFixed(1).replace(".", ",").padStart(4, "0");
  return (
    <section className="altimetro" aria-label="Altura de trabalho">
      <p className="rotulo">{alvo != null ? "Altura pedida" : maquina != null ? "Alcance do modelo" : "Altura de trabalho"}</p>
      <p className="pontos">
        {texto}
        <span>m</span>
      </p>
      {alvo != null && maquina != null && (
        <p className="chip-vidro">
          modelo alcança {num(maquina)} m, folga de {num(maquina - alvo)} m
        </p>
      )}
    </section>
  );
}

/** Medidor circular com marcas, como um mostrador de instrumento. */
export function Medidor({ pct, legenda }: { pct: number; legenda: string }) {
  const p = Math.max(0, Math.min(100, pct));
  const marcas = Array.from({ length: 48 }, (_, i) => i);
  return (
    <figure className="medidor-circ" aria-label={`${Math.round(p)}% ${legenda}`}>
      <svg viewBox="0 0 120 120">
        {marcas.map((i) => {
          const a = (i / 48) * Math.PI * 2 - Math.PI / 2;
          const ativo = i / 48 <= p / 100;
          const r1 = i % 6 === 0 ? 44 : 47;
          return (
            <line
              key={i}
              x1={60 + Math.cos(a) * r1}
              y1={60 + Math.sin(a) * r1}
              x2={60 + Math.cos(a) * 53}
              y2={60 + Math.sin(a) * 53}
              className={ativo ? "on" : "off"}
            />
          );
        })}
      </svg>
      <div>
        <strong>
          {Math.round(p)}
          <small>%</small>
        </strong>
        <span>{legenda}</span>
      </div>
    </figure>
  );
}

function useAgora(intervalo = 1000) {
  const [agora, setAgora] = useState(() => Date.now());
  useEffect(() => {
    const t = setInterval(() => setAgora(Date.now()), intervalo);
    return () => clearInterval(t);
  }, [intervalo]);
  return agora;
}

export function Relogio() {
  const agora = useAgora(15000);
  return (
    <span className="relogio">
      Brasília {new Date(agora).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", timeZone: "America/Sao_Paulo" })}
    </span>
  );
}

function Contagem({ ate }: { ate: string }) {
  const agora = useAgora();
  const ms = Math.max(0, new Date(ate).getTime() - agora);
  const h = Math.floor(ms / 3.6e6);
  const m = Math.floor((ms % 3.6e6) / 6e4);
  const s = Math.floor((ms % 6e4) / 1000);
  const f = (n: number) => String(n).padStart(2, "0");
  return <strong className="contagem">{`${f(h)}:${f(m)}:${f(s)}`}</strong>;
}

export function ProdutoCard({ m, alvo }: { m: any | null; alvo: number | null }) {
  if (!m)
    return (
      <section className="vidro produto vazio">
        <p className="rotulo">Equipamento</p>
        <p className="nota">Pergunte por um modelo ou descreva o trabalho. A ficha aparece aqui.</p>
      </section>
    );
  const usoAlcance = alvo != null && m.altura_trabalho_m ? (alvo / m.altura_trabalho_m) * 100 : null;
  const disp = m.unidades_locacao ? (m.unidades_disponiveis / m.unidades_locacao) * 100 : null;
  return (
    <section className="vidro produto">
      <header>
        <div>
          <h2>{m.sku}</h2>
          <p>
            {CATEGORIA[m.categoria] ?? m.categoria}, {m.energia}
          </p>
        </div>
        <span className="chip-sinal">{m.unidades_disponiveis != null ? `${m.unidades_disponiveis} livres` : "no catálogo"}</span>
      </header>
      <img className="produto-img" src={imagemProduto(m)} alt={m.nome ?? m.sku} />
      {usoAlcance != null ? (
        <Medidor pct={usoAlcance} legenda="do alcance usado" />
      ) : disp != null ? (
        <Medidor pct={disp} legenda="da frota livre" />
      ) : null}
      <dl className="specs">
        <div>
          <dt>Altura de trabalho</dt>
          <dd>{num(m.altura_trabalho_m)} m</dd>
        </div>
        <div>
          <dt>Alcance lateral</dt>
          <dd>{num(m.alcance_horizontal_m ?? 0)} m</dd>
        </div>
        <div>
          <dt>Capacidade</dt>
          <dd>{m.categoria === "torre_iluminacao" ? "—" : `${m.capacidade_kg} kg`}</dd>
        </div>
        <div>
          <dt>Largura</dt>
          <dd>{num(m.largura_m, 2)} m</dd>
        </div>
        <div>
          <dt>Mensal</dt>
          <dd>{brl(m.mensal)}</dd>
        </div>
        <div>
          <dt>Diária</dt>
          <dd>{m.diaria != null ? brl(m.diaria) : "—"}</dd>
        </div>
      </dl>
    </section>
  );
}

export function AtendimentoCard({ handoff, lead, onPedir }: { handoff: any; lead: any; onPedir: () => void }) {
  if (handoff?.na_fila)
    return (
      <section className="quente">
        <p className="rotulo">Fila de atendimento</p>
        <strong className="contagem">{handoff.posicao ?? "—"}º</strong>
        <p>Todos os consultores da região estão ocupados. O primeiro que ficar livre assume, já com o resumo da conversa.</p>
      </section>
    );
  if (handoff?.vendedor)
    return (
      <section className="quente">
        <p className="rotulo">
          Consultor <b>{handoff.vendedor}</b>
        </p>
        <p className="quente-sub">liga em</p>
        <Contagem ate={handoff.contato_ate} />
        <div className="quente-rodape">
          <span>Prioridade {handoff.prioridade}</span>
          {handoff.telefone_vendedor && <span>{handoff.telefone_vendedor}</span>}
        </div>
      </section>
    );
  return (
    <section className="quente frio">
      <p className="rotulo">Falar com um consultor</p>
      {lead ? (
        <>
          <strong className="contagem">{lead.score}</strong>
          <p className="quente-sub">score do lead, {lead.temperatura} (visível só na demo)</p>
        </>
      ) : (
        <p>O assistente passa sua conversa para o especialista da sua região.</p>
      )}
      <button type="button" className="botao-quente" onClick={onPedir}>
        Quero falar com um consultor
      </button>
    </section>
  );
}

export function FrotaCard({ frota }: { frota: { disponiveis: number; total: number; categorias: any[] } | null }) {
  if (!frota) return null;
  return (
    <section className="vidro frota">
      <p className="rotulo">Frota disponível agora</p>
      <p className="frota-num">
        <strong>{frota.disponiveis}</strong>
        <span>/{frota.total}</span>
      </p>
      <ul>
        {frota.categorias.map((c) => (
          <li key={c.categoria}>
            <span>{CATEGORIA[c.categoria]}</span>
            <i style={{ width: `${(c.disponiveis / Math.max(1, c.total)) * 100}%` }} />
            <b>{c.disponiveis}</b>
          </li>
        ))}
      </ul>
    </section>
  );
}
