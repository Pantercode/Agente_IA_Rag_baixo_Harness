"""Rate limit em memória (janela deslizante). Para múltiplas réplicas, troque por Redis."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class SlidingWindowLimiter:
    def __init__(self, limite: int, janela_s: float = 60.0) -> None:
        self.limite = limite
        self.janela = janela_s
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def permitir(self, chave: str) -> tuple[bool, int]:
        """Retorna (permitido, segundos_para_tentar_de_novo)."""
        agora = time.monotonic()
        with self._lock:
            fila = self._hits[chave]
            while fila and agora - fila[0] > self.janela:
                fila.popleft()
            if len(fila) >= self.limite:
                return False, int(self.janela - (agora - fila[0])) + 1
            fila.append(agora)
            return True, 0
