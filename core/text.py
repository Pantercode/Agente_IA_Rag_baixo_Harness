"""Utilidades de texto: normalização, radicais, BM25, busca tolerante a erro de digitação."""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Sequence
from difflib import SequenceMatcher

import snowballstemmer

STOPWORDS_PT = frozenset(
    ["a", "o", "as", "os", "um", "uma", "uns", "umas", "de", "da", "do", "das", "dos", "em", "na", "no", "nas", "nos", "por", "para", "pra", "com", "sem", "e", "ou", "que", "qual", "quais", "quando", "onde", "como", "se", "ao", "aos", "à", "às", "é", "ser", "são", "foi", "era", "tem", "têm", "ter", "me", "te", "lhe", "nos", "vos", "meu", "minha", "seu", "sua", "isso", "isto", "esse", "essa", "este", "esta", "aquele", "aquela", "mais", "menos", "muito", "muita", "já", "não", "sim", "voces", "vocês", "voce", "você", "eu", "ele", "ela", "eles", "elas", "há", "ha", "pelo", "pela", "pelos", "pelas", "até", "ate", "sobre", "entre", "também", "tambem", "só", "so"]
)

_WORD = re.compile(r"[a-z0-9]+")


def strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


_STOP_SEM_ACENTO = frozenset(strip_accents(w) for w in STOPWORDS_PT)


def normalize(text: str) -> str:
    """Minúsculas, sem acentos, espaços colapsados. Usado para busca fuzzy."""
    return re.sub(r"\s+", " ", strip_accents(text).lower()).strip()


def keywords(text: str, min_len: int = 3) -> list[str]:
    seen: dict[str, None] = {}
    for w in _WORD.findall(normalize(text)):
        if len(w) >= min_len and w not in STOPWORDS_PT:
            seen.setdefault(w, None)
    return list(seen)


def radicais(text: str) -> list[str]:
    """Palavras-chave reduzidas ao radical ("locações" e "locação" viram a mesma), com repetição."""
    # O stemmer guarda estado interno: uma instância por chamada evita corrida entre threads.
    stem = snowballstemmer.stemmer("portuguese")
    palavras = [w for w in _WORD.findall(normalize(text)) if len(w) >= 2 and w not in _STOP_SEM_ACENTO]
    return [strip_accents(r) for r in stem.stemWords(palavras)]


def bm25(consulta: Sequence[str], documentos: dict[int, list[str]], k1: float = 1.2, b: float = 0.75) -> list[int]:
    """Ids dos documentos que contêm algum termo da consulta, do mais ao menos relevante."""
    if not documentos:
        return []
    media = sum(map(len, documentos.values())) / len(documentos) or 1.0
    contagens = {i: Counter(t) for i, t in documentos.items()}
    notas: dict[int, float] = defaultdict(float)
    for termo in set(consulta):
        com_termo = [i for i, c in contagens.items() if termo in c]
        idf = math.log(1 + (len(documentos) - len(com_termo) + 0.5) / (len(com_termo) + 0.5))
        for i in com_termo:
            tf = contagens[i][termo]
            notas[i] += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * len(documentos[i]) / media))
    return sorted(notas, key=lambda i: (-notas[i], i))


def parecido(termo: str, texto: str, corte: float = 0.8) -> bool:
    """Todas as palavras do termo aparecem no texto, tolerando erro de digitação. Entradas normalizadas."""
    if termo in texto:
        return True
    palavras = texto.split()
    return all(any(SequenceMatcher(None, t, p).ratio() >= corte for p in palavras) for t in termo.split())


def estimate_tokens(text: str) -> int:
    """Estimativa barata (~4 caracteres por token em português)."""
    return max(1, len(text) // 4)
