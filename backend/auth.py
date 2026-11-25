"""Sessão assinada (HMAC-SHA256) com papel e id do usuário.

Em produção, troque por OIDC/JWT do seu IdP; o contrato (papel + usuario_id vindos
de um token verificado, nunca do corpo da requisição) permanece o mesmo.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, status

from core.config import settings

PAPEIS = ("visitante", "cliente", "vendedor", "gestor")


@dataclass(frozen=True)
class Sessao:
    papel: str
    usuario_id: int | None

    @property
    def interno(self) -> bool:
        return self.papel in ("vendedor", "gestor")


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def _sign(payload: str) -> str:
    return _b64(hmac.new(settings.session_secret.encode(), payload.encode(), hashlib.sha256).digest())


def emitir_token(papel: str, usuario_id: int | None, ttl_s: int | None = None) -> str:
    if papel not in PAPEIS:
        raise ValueError("papel inválido")
    exp = int(time.time()) + (ttl_s or settings.session_ttl_hours * 3600)
    payload = _b64(json.dumps({"p": papel, "u": usuario_id, "exp": exp}).encode())
    return f"{payload}.{_sign(payload)}"


def verificar_token(token: str) -> Sessao | None:
    try:
        payload, assinatura = token.split(".", 1)
    except ValueError:
        return None
    if not hmac.compare_digest(assinatura, _sign(payload)):
        return None
    try:
        dados = json.loads(_unb64(payload))
    except (ValueError, json.JSONDecodeError):
        return None
    if dados.get("exp", 0) < time.time() or dados.get("p") not in PAPEIS:
        return None
    return Sessao(dados["p"], dados.get("u"))


def sessao_atual(authorization: str | None = Header(default=None)) -> Sessao:
    """Sem token = visitante anônimo. Token inválido = 401 (não rebaixa silenciosamente)."""
    if not authorization:
        return Sessao("visitante", None)
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Use Authorization: Bearer <token>")
    s = verificar_token(authorization[7:].strip())
    if s is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sessão inválida ou expirada")
    return s


def exigir_interno(s: Sessao = Depends(sessao_atual)) -> Sessao:
    if not s.interno:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Acesso restrito à equipe comercial")
    return s


def exigir_gestor(s: Sessao = Depends(sessao_atual)) -> Sessao:
    if s.papel != "gestor":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Acesso restrito a gestores")
    return s
