"""Build na Vercel (chamado por [tool.vercel.scripts] no pyproject.toml): telas e banco."""

import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
NPM = shutil.which("npm") or "npm"


def rodar(*cmd: str, pasta: Path = RAIZ) -> None:
    print("$", *cmd, flush=True)
    subprocess.run(cmd, cwd=pasta, check=True)


rodar(NPM, "ci", "--no-audit", "--no-fund", pasta=RAIZ / "frontend")
rodar(NPM, "run", "build", pasta=RAIZ / "frontend")
rodar(sys.executable, "-m", "db.preparar", "--recriar")
