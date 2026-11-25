"""CLI de dados.

    python -m ingestion seed [--seed 42] [--keep]   # dados sintéticos do app
    python -m ingestion index                       # RAG incremental
    python -m ingestion all                         # seed + index
"""

from __future__ import annotations

import argparse

from core.logging import setup_logging
from ingestion import indexer, seed


def main() -> None:
    setup_logging()
    p = argparse.ArgumentParser(prog="python -m ingestion")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("seed", help="gera dados sintéticos")
    s.add_argument("--seed", type=int, default=42)
    s.add_argument("--keep", action="store_true", help="não recria se já houver dados")
    sub.add_parser("index", help="indexa a base de conhecimento")
    a = sub.add_parser("all", help="seed + index")
    a.add_argument("--seed", type=int, default=42)
    args = p.parse_args()

    if args.cmd in ("seed", "all"):
        seed.carregar(seed=args.seed, reset=not getattr(args, "keep", False))
    if args.cmd in ("index", "all"):
        indexer.indexar()


if __name__ == "__main__":
    main()
