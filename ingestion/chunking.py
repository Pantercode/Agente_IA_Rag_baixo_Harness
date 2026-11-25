"""Chunking por seção (headings markdown) com empacotamento e sobreposição.

Cada chunk recebe um cabeçalho contextual "[Documento > Seção]", o que melhora
tanto o embedding quanto a leitura pelo LLM na hora de citar a fonte.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from core.text import estimate_tokens

_HEADING = re.compile(r"^(#{1,4})\s+(.+?)\s*$")


@dataclass
class Chunk:
    ordem: int
    secao: str
    texto: str  # com cabeçalho contextual


def parse_front_matter(raw: str) -> tuple[dict[str, str], str]:
    if not raw.startswith("---"):
        return {}, raw
    _, fm, body = raw.split("---", 2)
    meta = {}
    for line in fm.strip().splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, body.lstrip()


def split_sections(markdown: str) -> list[tuple[str, str]]:
    """[(caminho_da_secao, corpo)] preservando a hierarquia dos títulos."""
    pilha: list[tuple[int, str]] = []
    secoes: list[tuple[str, list[str]]] = [("", [])]
    for line in markdown.splitlines():
        m = _HEADING.match(line)
        if m:
            nivel, titulo = len(m.group(1)), m.group(2)
            while pilha and pilha[-1][0] >= nivel:
                pilha.pop()
            pilha.append((nivel, titulo))
            secoes.append((" > ".join(t for _, t in pilha), []))
        else:
            secoes[-1][1].append(line)
    return [(nome, "\n".join(linhas).strip()) for nome, linhas in secoes if "\n".join(linhas).strip()]


def _paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def chunk_document(
    titulo: str,
    markdown: str,
    *,
    max_tokens: int = 800,
    overlap_tokens: int = 60,
) -> list[Chunk]:
    """Seções pequenas viram um chunk cada (ex.: uma pergunta do FAQ);
    seções grandes são divididas por parágrafos com sobreposição."""
    chunks: list[Chunk] = []
    for secao, corpo in split_sections(markdown):
        header = f"[{titulo}{' > ' + secao if secao else ''}]"
        paras = _paragraphs(corpo)
        atual: list[str] = []
        for p in paras:
            if atual and estimate_tokens("\n\n".join(atual + [p])) > max_tokens:
                chunks.append(Chunk(len(chunks), secao, f"{header}\n" + "\n\n".join(atual)))
                # sobreposição: carrega o(s) último(s) parágrafo(s) até overlap_tokens
                carry: list[str] = []
                for q in reversed(atual):
                    if estimate_tokens("\n\n".join([q] + carry)) > overlap_tokens:
                        break
                    carry.insert(0, q)
                atual = carry if len(carry) < len(atual) else []
            atual.append(p)
        if atual:
            chunks.append(Chunk(len(chunks), secao, f"{header}\n" + "\n\n".join(atual)))
    return chunks
