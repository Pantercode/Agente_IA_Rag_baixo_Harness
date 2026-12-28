from agent.retrieval import rrf_fuse
from core.llm import HashEmbedder
from core.text import bm25, normalize, parecido, radicais
from ingestion.chunking import chunk_document, parse_front_matter, split_sections


def test_rrf_favorece_consenso():
    fused = dict(rrf_fuse([[1, 2, 3], [3, 1, 4]], k=60))
    assert max(fused, key=fused.get) in (1, 3)
    assert fused[1] > fused[2] and fused[3] > fused[4]


def test_rrf_lista_vazia():
    assert rrf_fuse([[], []]) == []


def test_bm25_ignora_acento_plural_e_stopword():
    docs = {1: radicais("Política de locação de máquinas"), 2: radicais("Curso de resgate em altura")}
    assert bm25(radicais("quais as LOCAÇÕES de maquina?"), docs) == [1]
    assert bm25(radicais("qual o de?"), docs) == []


def test_busca_tolera_erro_de_digitacao():
    nome = "te-10 tesoura eletrica te-10 tesoura eletrica"
    assert parecido("te-10", nome) and parecido("tesora eletrica", nome)
    assert not parecido("manipulador", nome)


def test_normalize():
    assert normalize("  Tesoura  ELÉTRICA ") == "tesoura eletrica"


def test_front_matter():
    meta, body = parse_front_matter("---\ntitulo: X\ntipo: faq\n---\n# A\ntexto")
    assert meta == {"titulo": "X", "tipo": "faq"} and body.startswith("# A")


def test_secoes_hierarquicas():
    s = split_sections("# Doc\n## A\ntexto a\n### A1\ntexto a1\n## B\ntexto b")
    assert [n for n, _ in s] == ["Doc > A", "Doc > A > A1", "Doc > B"]


def test_faq_um_chunk_por_pergunta():
    md = "# FAQ\n### P1?\nR1.\n### P2?\nR2."
    chunks = chunk_document("Perguntas", md)
    assert len(chunks) == 2
    assert chunks[0].texto.startswith("[Perguntas > FAQ > P1?]")


def test_secao_grande_divide_com_sobreposicao():
    paragrafos = "\n\n".join(f"Parágrafo {i} " + "palavra " * 120 for i in range(12))
    chunks = chunk_document("Doc", "# S\n" + paragrafos, max_tokens=400, overlap_tokens=200)
    assert len(chunks) > 2
    assert all(len(c.texto) // 4 <= 400 + 60 for c in chunks)


def test_hash_embedder_similaridade():
    e = HashEmbedder(dim=256)
    a, b, c = e.embed(["tesoura elétrica 10 metros", "tesoura elétrica de 10 m", "curso de resgate em altura"])
    dot = lambda x, y: sum(i * j for i, j in zip(x, y, strict=True))  # noqa: E731
    assert dot(a, b) > dot(a, c)
