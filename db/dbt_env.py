"""Imprime as variáveis DBT_* a partir de DATABASE_URL, para o profiles.yml do dbt.

Uso: eval "$(python -m db.dbt_env)"
"""

from __future__ import annotations

import shlex
from urllib.parse import unquote, urlparse

from core.config import settings


def main() -> None:
    u = urlparse(settings.database_url)
    valores = {
        "DBT_HOST": u.hostname or "localhost",
        "DBT_PORT": str(u.port or 5432),
        "DBT_USER": unquote(u.username or ""),
        "DBT_PASSWORD": unquote(u.password or ""),
        "DBT_DBNAME": (u.path or "/").lstrip("/") or "postgres",
    }
    for chave, valor in valores.items():
        print(f"export {chave}={shlex.quote(valor)}")


if __name__ == "__main__":
    main()
