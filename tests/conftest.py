import os

# Testes nunca usam rede: provedores fake.
os.environ.setdefault("LLM_PROVIDER", "fake")
os.environ.setdefault("EMBEDDINGS_PROVIDER", "fake")
os.environ.setdefault("SESSION_SECRET", "segredo-de-teste")

import pytest  # noqa: E402

from ingestion.catalogo import MODELOS, preco_novo, tarifas  # noqa: E402


@pytest.fixture
def modelos() -> list[dict]:
    """Catálogo no formato de analytics.dim_modelo."""
    out = []
    for (sku, nome, cat, energia, at, ap, alc, cap, larg, comp, peso, uso, terreno, nmp, x4,
         mensal, aplic, desc) in MODELOS:
        d, s, m = tarifas(mensal)
        out.append({
            "sku": sku, "nome": nome, "categoria": cat, "energia": energia, "altura_trabalho_m": at,
            "altura_plataforma_m": ap, "alcance_horizontal_m": alc, "capacidade_kg": cap, "largura_m": larg,
            "comprimento_m": comp, "peso_kg": peso, "uso": uso, "terreno": terreno, "nao_marca_piso": nmp,
            "tracao_4x4": x4, "diaria": d, "semanal": s, "mensal": m, "preco_novo": preco_novo(mensal),
        })
    return out
