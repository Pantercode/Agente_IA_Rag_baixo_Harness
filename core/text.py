"""Utilidades de texto: normalização, tokens aproximados, consultas full-text."""

from __future__ import annotations

import re
import unicodedata

STOPWORDS_PT = frozenset(
    ["a", "o", "as", "os", "um", "uma", "uns", "umas", "de", "da", "do", "das", "dos", "em", "na", "no", "nas", "nos", "por", "para", "pra", "com", "sem", "e", "ou", "que", "qual", "quais", "quando", "onde", "como", "se", "ao", "aos", "à", "às", "é", "ser", "são", "foi", "era", "tem", "têm", "ter", "me", "te", "lhe", "nos", "vos", "meu", "minha", "seu", "sua", "isso", "isto", "esse", "essa", "este", "esta", "aquele", "aquela", "mais", "menos", "muito", "muita", "já", "não", "sim", "voces", "vocês", "voce", "você", "eu", "ele", "ela", "eles", "elas", "há", "ha", "pelo", "pela", "pelos", "pelas", "até", "ate", "sobre", "entre", "também", "tambem", "só", "so"]
)

_WORD = re.compile(r"[a-z0-9]+")


def strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def normalize(text: str) -> str:
    """Minúsculas, sem acentos, espaços colapsados. Usado para busca fuzzy."""
    return re.sub(r"\s+", " ", strip_accents(text).lower()).strip()


def keywords(text: str, min_len: int = 3) -> list[str]:
    seen: dict[str, None] = {}
    for w in _WORD.findall(normalize(text)):
        if len(w) >= min_len and w not in STOPWORDS_PT:
            seen.setdefault(w, None)
    return list(seen)


def to_tsquery_or(text: str) -> str | None:
    """Monta uma tsquery OR segura (só [a-z0-9]) a partir de texto livre.

    websearch_to_tsquery usa AND, o que zera o recall para perguntas em linguagem
    natural; para busca híbrida queremos OR e deixar o ranking decidir.
    """
    words = keywords(text)
    return " | ".join(words) if words else None


def estimate_tokens(text: str) -> int:
    """Estimativa barata (~4 caracteres por token em português)."""
    return max(1, len(text) // 4)
