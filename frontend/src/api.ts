// Cliente HTTP da API. O token de sessão (demo) fica só em memória.

export type Papel = "visitante" | "cliente" | "vendedor" | "gestor";

export interface Sessao {
  token: string | null;
  papel: Papel;
  usuario_id: number | null;
  nome: string | null;
}

export interface Artefato {
  tipo: string;
  dados: any;
}

export interface Fonte {
  tipo: "conhecimento" | "dados";
  ref?: number;
  titulo: string;
  fonte?: string;
  trecho?: string;
}

export interface Resposta {
  conversa_id: string;
  mensagem_id: number | null;
  resposta: string;
  intencao: string | null;
  cache_hit: boolean;
  fontes: Fonte[];
  eventos: any[];
  artefatos: Artefato[];
  ferramentas: { nome: string; ok: boolean; ms: number }[];
  passos: number;
  latencia_ms: number | null;
  tokens: { entrada: number; saida: number };
}

export type EventoStream =
  | { tipo: "inicio"; conversa_id: string }
  | { tipo: "etapa"; no: string; descricao: string; ferramentas?: string[] }
  | ({ tipo: "final" } & Resposta)
  | { tipo: "erro"; mensagem: string };

function headers(s: Sessao): HeadersInit {
  const h: Record<string, string> = { "Content-Type": "application/json" };
  if (s.token) h.Authorization = `Bearer ${s.token}`;
  return h;
}

async function json<T>(r: Response): Promise<T> {
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw new Error(body.detail ?? `Erro ${r.status}`);
  }
  return r.status === 204 ? (undefined as T) : r.json();
}

export const api = {
  demoUsuarios: () => fetch("/api/auth/demo-usuarios").then((r) => json<{ clientes: any[]; vendedores: any[] }>(r)),

  login: (papel: Papel, usuario_id?: number) =>
    fetch("/api/auth/demo", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ papel, usuario_id }),
    }).then((r) => json<Sessao>(r)),

  get: <T,>(s: Sessao, path: string) => fetch(path, { headers: headers(s) }).then((r) => json<T>(r)),

  post: <T,>(s: Sessao, path: string, body?: unknown) =>
    fetch(path, { method: "POST", headers: headers(s), body: body ? JSON.stringify(body) : undefined }).then((r) =>
      json<T>(r),
    ),

  /** Conversa com progresso por Server-Sent Events (POST + leitura do corpo em stream). */
  async chatStream(s: Sessao, pergunta: string, conversa_id: string | null, onEvento: (e: EventoStream) => void) {
    const r = await fetch("/api/chat/stream", {
      method: "POST",
      headers: headers(s),
      body: JSON.stringify({ pergunta, conversa_id }),
    });
    if (!r.ok || !r.body) {
      const body = await r.json().catch(() => ({}));
      throw new Error(body.detail ?? `Erro ${r.status}`);
    }
    const reader = r.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let idx;
      while ((idx = buffer.indexOf("\n\n")) >= 0) {
        const bloco = buffer.slice(0, idx);
        buffer = buffer.slice(idx + 2);
        const data = bloco
          .split("\n")
          .filter((l) => l.startsWith("data: "))
          .map((l) => l.slice(6))
          .join("\n");
        if (data) onEvento(JSON.parse(data));
      }
    }
  },
};

// A API serializa NUMERIC do Postgres como texto ("3280.00"): sempre converter antes de formatar.
const numero = (v: unknown): number | null => {
  if (v == null || v === "") return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
};

export const brl = (v: number | string | null | undefined) => {
  const n = numero(v);
  return n == null ? "—" : n.toLocaleString("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 });
};

export const num = (v: number | string | null | undefined, casas = 1) => {
  const n = numero(v);
  return n == null ? "—" : n.toLocaleString("pt-BR", { maximumFractionDigits: casas });
};

export const CATEGORIA: Record<string, string> = {
  tesoura: "Tesoura",
  lanca_articulada: "Lança articulada",
  lanca_telescopica: "Lança telescópica",
  manipulador_telescopico: "Manipulador",
  mastro_vertical: "Mastro vertical",
  torre_iluminacao: "Torre de iluminação",
  treinamento: "Treinamentos",
};
