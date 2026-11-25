// Renderizador mínimo e seguro de markdown (sem innerHTML): parágrafos, listas,
// **negrito** e citações [n] ligadas às fontes da resposta.
import { Fragment, type ReactNode } from "react";
import type { Fonte } from "./api";

function inline(texto: string, fontes: Fonte[], chave: string): ReactNode[] {
  const partes = texto.split(/(\*\*[^*]+\*\*|\[\d+\])/g);
  return partes.map((p, i) => {
    const k = `${chave}-${i}`;
    if (p.startsWith("**") && p.endsWith("**")) return <strong key={k}>{p.slice(2, -2)}</strong>;
    const cit = p.match(/^\[(\d+)\]$/);
    if (cit) {
      const f = fontes.find((x) => x.tipo === "conhecimento" && x.ref === Number(cit[1]));
      return (
        <sup key={k} className="cite" title={f ? `${f.titulo}: ${f.trecho ?? ""}` : undefined}>
          {cit[1]}
        </sup>
      );
    }
    return <Fragment key={k}>{p}</Fragment>;
  });
}

export function Markdown({ texto, fontes = [] }: { texto: string; fontes?: Fonte[] }) {
  const blocos = texto.trim().split(/\n\s*\n/);
  return (
    <div className="md">
      {blocos.map((b, i) => {
        const linhas = b.split("\n");
        if (linhas.every((l) => /^\s*([-*]|\d+\.)\s+/.test(l))) {
          const ordenada = /^\s*\d+\./.test(linhas[0]);
          const itens = linhas.map((l, j) => (
            <li key={j}>{inline(l.replace(/^\s*([-*]|\d+\.)\s+/, ""), fontes, `${i}-${j}`)}</li>
          ));
          return ordenada ? <ol key={i}>{itens}</ol> : <ul key={i}>{itens}</ul>;
        }
        if (/^#{1,4}\s/.test(b)) return <h4 key={i}>{b.replace(/^#{1,4}\s/, "")}</h4>;
        return (
          <p key={i}>
            {linhas.map((l, j) => (
              <Fragment key={j}>
                {j > 0 && <br />}
                {inline(l, fontes, `${i}-${j}`)}
              </Fragment>
            ))}
          </p>
        );
      })}
    </div>
  );
}
