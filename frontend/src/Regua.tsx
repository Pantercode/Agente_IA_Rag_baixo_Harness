// Régua de altura: o elemento-assinatura da interface.
// Mostra a altura pedida pelo cliente e até onde cada máquina sugerida alcança.
import { CATEGORIA } from "./api";

export interface Maquina {
  sku: string;
  nome: string;
  categoria: string;
  altura_trabalho_m: number;
}

const MAX = 42;

export function Regua({ alvo, maquinas }: { alvo: number | null; maquinas: Maquina[] }) {
  const escala = Math.max(MAX, ...maquinas.map((m) => m.altura_trabalho_m + 2), (alvo ?? 0) + 4);
  const y = (m: number) => 100 - (m / escala) * 100;
  const marcas = Array.from({ length: Math.floor(escala / 2) + 1 }, (_, i) => i * 2);

  return (
    <figure className="regua" aria-label="Régua de altura de trabalho">
      <figcaption>Altura de trabalho</figcaption>
      <div className="regua-corpo">
        <div className="regua-escala">
          {marcas.map((m) => (
            <span key={m} className={m % 10 === 0 ? "tick forte" : "tick"} style={{ top: `${y(m)}%` }}>
              {m % 10 === 0 && <em>{m} m</em>}
            </span>
          ))}
        </div>
        {alvo != null && (
          <div className="regua-alvo" style={{ top: `${y(alvo)}%` }}>
            <span>{alvo.toLocaleString("pt-BR")} m pedidos</span>
          </div>
        )}
        <div className="regua-maquinas">
          {maquinas.slice(0, 4).map((m, i) => (
            <div
              key={m.sku}
              className="regua-barra"
              style={{ height: `${100 - y(m.altura_trabalho_m)}%`, animationDelay: `${i * 90}ms` }}
              title={`${m.nome}: ${m.altura_trabalho_m} m`}
            >
              <b>{m.sku}</b>
            </div>
          ))}
        </div>
      </div>
      {maquinas.length > 0 ? (
        <ul className="regua-legenda">
          {maquinas.slice(0, 4).map((m) => (
            <li key={m.sku}>
              <b>{m.sku}</b> {CATEGORIA[m.categoria] ?? m.categoria}, {m.altura_trabalho_m.toLocaleString("pt-BR")} m
            </li>
          ))}
        </ul>
      ) : (
        <p className="regua-vazia">Conte a altura do trabalho e a régua mostra quais máquinas chegam lá.</p>
      )}
    </figure>
  );
}
