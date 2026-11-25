"""Contexto de execução vindo da SESSÃO (nunca do texto do usuário)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Papel = Literal["visitante", "cliente", "vendedor", "gestor"]


@dataclass(frozen=True)
class ToolContext:
    papel: Papel
    usuario_id: int | None  # cliente_id (papel cliente) ou vendedor_id (vendedor/gestor)
    conversa_id: str
    transcript: tuple[dict, ...] = field(default_factory=tuple)  # para o briefing do handoff

    @property
    def interno(self) -> bool:
        return self.papel in ("vendedor", "gestor")
