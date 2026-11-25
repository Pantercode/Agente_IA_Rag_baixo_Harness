"""Integração opcional com Langfuse (self-hosted). Sem chaves, vira no-op."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar

from core.config import settings
from core.logging import get_logger

log = get_logger(__name__)
F = TypeVar("F", bound=Callable[..., Any])

_client = None
if settings.langfuse_enabled:
    try:
        from langfuse import Langfuse
        from langfuse import observe as _lf_observe

        _client = Langfuse(
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key,
            host=settings.langfuse_host,
        )
    except Exception:  # noqa: BLE001
        log.exception("langfuse_indisponivel")
        _client = None


def observe(name: str, as_type: str | None = None) -> Callable[[F], F]:
    if _client is None:
        return lambda fn: fn
    kwargs: dict[str, Any] = {"name": name}
    if as_type:
        kwargs["as_type"] = as_type
    return _lf_observe(**kwargs)  # type: ignore[return-value]


def _safe(fn: Callable[[], Any]) -> Any:
    if _client is None:
        return None
    try:
        return fn()
    except Exception:  # noqa: BLE001 - observabilidade nunca derruba a requisição
        return None


def update_trace(**kwargs: Any) -> None:
    _safe(lambda: _client.update_current_trace(**kwargs))


def update_generation(model: str, tokens_in: int, tokens_out: int) -> None:
    _safe(lambda: _client.update_current_generation(
        model=model, usage_details={"input": tokens_in, "output": tokens_out}))


def score(name: str, value: float, comment: str | None = None) -> None:
    _safe(lambda: _client.score_current_trace(name=name, value=value, comment=comment))


def trace_id() -> str | None:
    return _safe(lambda: _client.get_current_trace_id())


def flush() -> None:
    _safe(lambda: _client.flush())
