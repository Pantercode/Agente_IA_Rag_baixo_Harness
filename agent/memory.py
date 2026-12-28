"""Memória de conversa: janela curta das últimas N mensagens + resumo progressivo."""

from __future__ import annotations

import json
import uuid
from typing import Any

from core.config import settings
from core.db import Banco
from core.llm import LLM

PROMPT_RESUMO = """Resuma a conversa abaixo entre um cliente/vendedor e o assistente da {marca}.
Preserve fatos úteis para continuar o atendimento: empresa, cidade/UF, necessidade técnica
(altura, ambiente, piso, prazo), equipamentos recomendados, valores simulados e próximos passos.
Máximo de 120 palavras, em português.

Resumo anterior: {resumo}

Mensagens:
{mensagens}"""


class ConversationStore:
    def __init__(self, db: Banco) -> None:
        self.db = db

    def abrir(self, conversa_id: str | None, papel: str, usuario_id: int | None) -> str:
        """Reabre a conversa só se ela pertencer ao mesmo usuário/papel; senão cria outra."""
        with self.db.connection(escrita=True) as conn:
            if conversa_id:
                try:
                    uuid.UUID(conversa_id)
                except ValueError:
                    conversa_id = None
            if conversa_id:
                row = conn.execute(
                    "SELECT papel, usuario_id FROM agent.conversas WHERE id = ?", (conversa_id,)
                ).fetchone()
                if row and row["papel"] == papel and row["usuario_id"] == usuario_id:
                    return conversa_id
            row = conn.execute(
                "INSERT INTO agent.conversas (papel, usuario_id) VALUES (?, ?) RETURNING id",
                (papel, usuario_id),
            ).fetchone()
            return str(row["id"])

    def contexto(self, conversa_id: str) -> tuple[list[dict], str | None]:
        with self.db.connection() as conn:
            msgs = conn.execute(
                """SELECT papel, conteudo FROM (
                       SELECT id, papel, conteudo FROM agent.mensagens
                       WHERE conversa_id = ? ORDER BY id DESC LIMIT ?) t
                   ORDER BY id""",
                (conversa_id, settings.memory_window),
            ).fetchall()
            resumo = conn.execute(
                "SELECT resumo FROM agent.conversas WHERE id = ?", (conversa_id,)
            ).fetchone()
        return [dict(m) for m in msgs], (resumo or {}).get("resumo")

    def salvar_turno(self, conversa_id: str, pergunta: str, resposta: str, meta: dict[str, Any]) -> int:
        with self.db.connection(escrita=True) as conn:
            conn.execute(
                "INSERT INTO agent.mensagens (conversa_id, papel, conteudo, intencao) VALUES (?, 'user', ?, ?)",
                (conversa_id, pergunta, meta.get("intencao")),
            )
            row = conn.execute(
                """INSERT INTO agent.mensagens
                       (conversa_id, papel, conteudo, intencao, cache_hit, fontes, ferramentas, passos,
                        latencia_ms, tokens_entrada, tokens_saida, trace_id)
                   VALUES (?, 'assistant', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING id""",
                (
                    conversa_id, resposta, meta.get("intencao"), meta.get("cache_hit", False),
                    json.dumps(meta.get("fontes", []), ensure_ascii=False, default=str),
                    json.dumps(meta.get("ferramentas", []), ensure_ascii=False, default=str),
                    meta.get("passos"), meta.get("latencia_ms"), meta.get("tokens_in"),
                    meta.get("tokens_out"), meta.get("trace_id"),
                ),
            ).fetchone()
            conn.execute("UPDATE agent.conversas SET atualizado_em = now() WHERE id = ?", (conversa_id,))
        return int(row["id"])

    def talvez_resumir(self, conversa_id: str, llm: LLM) -> bool:
        """Quando há mais mensagens fora da janela do que o gatilho, resume as antigas."""
        with self.db.connection() as conn:
            conv = conn.execute(
                "SELECT resumo, resumo_ate_mensagem_id FROM agent.conversas WHERE id = ?", (conversa_id,)
            ).fetchone()
            ate = conv["resumo_ate_mensagem_id"] or 0
            antigas = conn.execute(
                """SELECT id, papel, conteudo FROM agent.mensagens
                   WHERE conversa_id = ? AND id > ?
                   ORDER BY id DESC OFFSET ?""",
                (conversa_id, ate, settings.memory_window),
            ).fetchall()
        if len(antigas) < settings.summary_trigger:
            return False
        antigas = list(reversed(antigas))
        texto = "\n".join(f"{m['papel']}: {m['conteudo'][:600]}" for m in antigas)
        res = llm.chat(
            [{"role": "user", "text": PROMPT_RESUMO.format(
                marca=settings.brand_name, resumo=conv["resumo"] or "(nenhum)", mensagens=texto)}],
            system="Você resume conversas de atendimento comercial de forma factual.",
            model=settings.llm_fast_model,
        )
        with self.db.connection(escrita=True) as conn:
            conn.execute(
                "UPDATE agent.conversas SET resumo = ?, resumo_ate_mensagem_id = ? WHERE id = ?",
                (res.text, antigas[-1]["id"], conversa_id),
            )
        return True
