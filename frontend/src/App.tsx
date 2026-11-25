import { useEffect, useState } from "react";
import { api, type Papel, type Sessao } from "./api";
import { Chat } from "./Chat";
import { Painel } from "./Painel";
import { Relogio } from "./Paineis";

const ANONIMO: Sessao = { token: null, papel: "visitante", usuario_id: null, nome: null };

export default function App() {
  const [sessao, setSessao] = useState<Sessao>(ANONIMO);
  const [aba, setAba] = useState<"atendimento" | "painel">("atendimento");
  const [usuarios, setUsuarios] = useState<{ clientes: any[]; vendedores: any[] }>({ clientes: [], vendedores: [] });
  const [persona, setPersona] = useState("visitante");
  const interno = sessao.papel === "vendedor" || sessao.papel === "gestor";

  useEffect(() => {
    api.demoUsuarios().then(setUsuarios).catch(() => undefined);
  }, []);

  async function trocarPersona(valor: string) {
    setPersona(valor);
    const [papel, id] = valor.split(":") as [Papel, string | undefined];
    if (papel === "visitante") {
      setSessao(ANONIMO);
      setAba("atendimento");
      return;
    }
    const s = await api.login(papel, id ? Number(id) : undefined);
    setSessao(s);
    if (papel === "cliente") setAba("atendimento");
  }

  return (
    <div className="app">
      <header className="topo">
        <div className="marca-logo">
          <span className="marca-icone" aria-hidden="true">
            <svg viewBox="0 0 32 32">
              <path d="M6 27h20M9 27V17h14v10M11 17l5-11 5 11M12.5 12.5h7" />
            </svg>
          </span>
          <span>Altivo</span>
        </div>
        <nav aria-label="Seções" className="abas">
          <button type="button" aria-current={aba === "atendimento"} onClick={() => setAba("atendimento")}>
            Atendimento
          </button>
          {interno && (
            <button type="button" aria-current={aba === "painel"} onClick={() => setAba("painel")}>
              Painel comercial
            </button>
          )}
        </nav>
        <div className="topo-dir">
          <Relogio />
          <label className="persona">
            <span className="sr-only">Ver como</span>
            <select value={persona} onChange={(e) => void trocarPersona(e.target.value)} aria-label="Ver como">
              <option value="visitante">Visitante do site</option>
              {usuarios.clientes.length > 0 && (
                <optgroup label="Clientes">
                  {usuarios.clientes.map((c) => (
                    <option key={c.id} value={`cliente:${c.id}`}>
                      {c.nome} ({c.uf})
                    </option>
                  ))}
                </optgroup>
              )}
              {usuarios.vendedores.length > 0 && (
                <optgroup label="Equipe comercial">
                  <option value="gestor">Gestor comercial</option>
                  {usuarios.vendedores.map((v) => (
                    <option key={v.id} value={`vendedor:${v.id}`}>
                      {v.nome}, {v.filial_codigo}
                    </option>
                  ))}
                </optgroup>
              )}
            </select>
          </label>
        </div>
      </header>

      <main>{aba === "painel" && interno ? <Painel sessao={sessao} /> : <Chat sessao={sessao} />}</main>

      <footer className="rodape">Projeto de portfólio. A Altivo Locações é fictícia e todos os dados são sintéticos.</footer>
    </div>
  );
}
