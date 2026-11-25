"""Gera evals/dataset.jsonl a partir de evals/perguntas.py.

    python -m evals.gerar_dataset
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from evals.perguntas import todas

SAIDA = Path(__file__).parent / "dataset.jsonl"


def main() -> None:
    itens = todas()
    with SAIDA.open("w", encoding="utf-8") as f:
        for it in itens:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    print(f"{len(itens)} perguntas -> {SAIDA}")
    for tema, n in Counter(i["tema"] for i in itens).most_common():
        print(f"  {tema:<16}{n}")


if __name__ == "__main__":
    main()
