"""Score de lead explicável (0-100) e prioridade/SLA do handoff."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass
class SinaisLead:
    tem_empresa: bool = False
    tem_email: bool = False
    tem_telefone: bool = False
    necessidade_definida: bool = False   # equipamento recomendado/escolhido
    prazo_inicio_dias: int | None = None
    valor_estimado: float | None = None
    cliente_existente: bool = False


def pontuar(s: SinaisLead) -> dict:
    comp: dict[str, float] = {}
    comp["fit_tecnico"] = 25 if s.necessidade_definida else 0
    if s.valor_estimado and s.valor_estimado > 0:
        # log: R$ 2 mil ~ 8 pts, R$ 20 mil ~ 17 pts, R$ 200 mil ~ 25 pts
        comp["valor"] = round(min(25.0, max(0.0, 8.5 * math.log10(s.valor_estimado / 200))), 1)
    else:
        comp["valor"] = 0
    if s.prazo_inicio_dias is None:
        comp["urgencia"] = 0
    elif s.prazo_inicio_dias <= 7:
        comp["urgencia"] = 20
    elif s.prazo_inicio_dias <= 30:
        comp["urgencia"] = 12
    else:
        comp["urgencia"] = 5
    comp["contato"] = 15 if (s.tem_email and s.tem_telefone) else 8 if (s.tem_email or s.tem_telefone) else 0
    comp["empresa"] = 10 if s.tem_empresa else 0
    comp["relacionamento"] = 5 if s.cliente_existente else 0
    score = int(round(min(100, sum(comp.values()))))
    temperatura = "quente" if score >= 70 else "morno" if score >= 40 else "frio"
    return {"score": score, "temperatura": temperatura, "componentes": comp}


def prioridade_e_sla(
    temperatura: str, valor_estimado: float | None, limite_key_account: float, agora: datetime | None = None
) -> tuple[str, datetime]:
    agora = agora or datetime.now().astimezone()
    if valor_estimado and valor_estimado >= limite_key_account:
        return "urgente", agora + timedelta(minutes=15)
    if temperatura == "quente":
        return "alta", agora + timedelta(minutes=30)
    if temperatura == "morno":
        return "media", agora + timedelta(hours=2)
    return "baixa", agora + timedelta(hours=24)
