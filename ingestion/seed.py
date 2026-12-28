"""Gerador de dados sintéticos realistas e reprodutíveis (seed fixa).

Gera 18 meses de operação: frota por filial, vendedores com perfis distintos,
carteira de clientes B2B, contratos com sazonalidade e leads com conversão
coerente com a senioridade de cada vendedor. O status da frota é derivado dos
contratos ativos, então disponibilidade e receita "batem" entre si.
"""

from __future__ import annotations

import random
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from faker import Faker

from core.db import Banco
from core.logging import get_logger
from domain.tarifas import Tarifa, desconto_percentual, melhor_composicao
from ingestion.catalogo import AFINIDADE, CATEGORIAS, FILIAIS, MODELOS, SEGMENTOS, TREINAMENTOS, preco_novo, tarifas

log = get_logger(__name__)

TABELAS = [
    "app.itens_contrato", "app.contratos", "app.leads", "app.clientes", "app.vendedores",
    "app.frota", "app.estoque_novos", "app.modelos", "app.filiais", "app.treinamentos",
]

PESO_CATEGORIA_FROTA = {
    "tesoura": 5, "lanca_articulada": 2.2, "lanca_telescopica": 1.2,
    "manipulador_telescopico": 1.3, "mastro_vertical": 2.5, "torre_iluminacao": 1.5,
}
CONVERSAO_NIVEL = {"junior": 0.18, "pleno": 0.26, "senior": 0.33, "key_account": 0.38}
CAPACIDADE_NIVEL = {"junior": 10, "pleno": 8, "senior": 6, "key_account": 4}
META_NIVEL = {"junior": 60000, "pleno": 110000, "senior": 180000, "key_account": 350000}
SAZONALIDADE = {1: 0.8, 2: 0.85, 3: 1.0, 4: 1.05, 5: 1.1, 6: 1.1, 7: 1.15, 8: 1.2, 9: 1.15, 10: 1.1, 11: 1.0, 12: 0.75}


def _peso(rng: random.Random, opcoes: dict[str, float]) -> str:
    return rng.choices(list(opcoes), weights=list(opcoes.values()))[0]


def _poisson(rng: random.Random, lam: float) -> int:
    # Knuth; lam pequeno
    limite, k, p = pow(2.718281828, -lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limite:
            return k
        k += 1


def gerar(seed: int = 42, hoje: date | None = None) -> dict[str, list[tuple]]:
    rng = random.Random(seed)
    fake = Faker("pt_BR")
    fake.seed_instance(seed)
    hoje = hoje or date.today()
    dados: dict[str, list[tuple]] = defaultdict(list)

    # --- filiais e modelos ----------------------------------------------------
    filiais = []
    for i, (cod, nome, cidade, uf, regiao, ufs, peso) in enumerate(FILIAIS, start=1):
        filiais.append({"id": i, "codigo": cod, "uf": uf, "ufs": ufs, "peso": peso, "regiao": regiao})
        dados["filiais"].append((i, cod, nome, cidade, uf, regiao, f"(00) 3000-{1000 + i}",
                                 f"{cod.lower()}@altivo.example", ufs))
    modelos = []
    for i, m in enumerate(MODELOS, start=1):
        (sku, nome, cat, energia, at, ap, alc, cap, larg, comp, peso, uso, terreno, nmp, x4,
         mensal, aplic, desc) = m
        d, s, me = tarifas(mensal)
        modelos.append({"id": i, "sku": sku, "categoria": cat, "tarifa": Tarifa(d, s, me), "peso": peso, "preco_novo": preco_novo(mensal)})
        dados["modelos"].append((i, sku, nome, cat, energia, at, ap, alc, cap, larg, comp, peso, uso,
                                 terreno, nmp, x4, d, s, me, preco_novo(mensal), desc, aplic))
    for i, t in enumerate(TREINAMENTOS, start=1):
        dados["treinamentos"].append((i, *t))

    # --- frota ------------------------------------------------------------------
    frota = []  # dicts mutáveis: status derivado depois
    fid = 0
    for f in filiais:
        for m in modelos:
            lam = PESO_CATEGORIA_FROTA[m["categoria"]] * f["peso"] * (0.9 if m["peso"] > 10000 else 1.3)
            for _ in range(_poisson(rng, lam)):
                fid += 1
                ano = rng.randint(2016, hoje.year - 1)
                frota.append({"id": fid, "modelo_id": m["id"], "filial_id": f["id"], "ano": ano,
                              "horimetro": (hoje.year - ano) * rng.randint(250, 700),
                              "ocupado_ate": None})
    # Máquinas novas a pronta entrega: filiais maiores e modelos mais leves têm mais estoque.
    for f in filiais:
        for m in modelos:
            qtd = _poisson(rng, f["peso"] * (0.3 if m["peso"] > 10000 else 0.9))
            if qtd:
                dados["estoque_novos"].append((m["id"], f["id"], qtd))
    por_filial_modelo: dict[tuple[int, int], list[dict]] = defaultdict(list)
    for u in frota:
        por_filial_modelo[(u["filial_id"], u["modelo_id"])].append(u)

    # --- vendedores -------------------------------------------------------------
    vendedores = []
    vid = 0
    for f in filiais:
        n = 2 if f["peso"] >= 1.0 else 1
        for _ in range(n):
            vid += 1
            nivel = rng.choices(["junior", "pleno", "senior"], weights=[3, 4, 3])[0]
            vendedores.append({"id": vid, "filial_id": f["id"], "ufs": f["ufs"], "nivel": nivel})
    for f_cod in ("SPO", "RIO"):  # key accounts nacionais
        vid += 1
        f = next(x for x in filiais if x["codigo"] == f_cod)
        todas = sorted({u for x in filiais for u in x["ufs"]})
        vendedores.append({"id": vid, "filial_id": f["id"], "ufs": todas, "nivel": "key_account"})
    for v in vendedores:
        v["conv"] = max(0.08, min(0.5, CONVERSAO_NIVEL[v["nivel"]] + rng.uniform(-0.06, 0.06)))
        v["resp_min"] = rng.randint(8, 90) if v["nivel"] != "junior" else rng.randint(20, 180)
        nome = fake.name()
        email = f"{fake.user_name()}.{v['id']}@altivo.example"
        segs = rng.sample(list(SEGMENTOS), k=3)
        esps = rng.sample(CATEGORIAS, k=3 if v["nivel"] != "key_account" else 4)
        v["segmentos"], v["especialidades"] = segs, esps
        dados["vendedores"].append((v["id"], nome, email, fake.phone_number(), v["filial_id"], v["ufs"],
                                    segs, esps, v["nivel"], CAPACIDADE_NIVEL[v["nivel"]],
                                    META_NIVEL[v["nivel"]], True))

    # --- clientes -------------------------------------------------------------
    clientes = []
    for cid in range(1, 451):
        f = rng.choices(filiais, weights=[x["peso"] for x in filiais])[0]
        uf = rng.choice(f["ufs"])
        seg = _peso(rng, SEGMENTOS)
        porte = rng.choices(["pequeno", "medio", "grande"], weights=[5, 3, 1.5])[0]
        candidatos = [v for v in vendedores if uf in v["ufs"] and v["nivel"] != "key_account"]
        if porte == "grande" and rng.random() < 0.5:
            candidatos = [v for v in vendedores if v["nivel"] == "key_account"]
        dono = rng.choice(candidatos) if candidatos and rng.random() < 0.7 else None
        clientes.append({"id": cid, "uf": uf, "seg": seg, "porte": porte, "vendedor": dono, "filial": f})
        dados["clientes"].append((cid, fake.company(), fake.cnpj(), seg, porte, fake.city(), uf,
                                  fake.name(), fake.company_email(), dono["id"] if dono else None,
                                  datetime.combine(hoje - timedelta(days=rng.randint(30, 900)), time(9))))

    # --- contratos e leads ------------------------------------------------------
    contrato_id = item_id = lead_id = 0
    inicio_hist = hoje - timedelta(days=540)
    dia = inicio_hist
    while dia <= hoje + timedelta(days=20):
        base = 6.5 * SAZONALIDADE[dia.month] * (0.35 if dia.weekday() >= 5 else 1.0)
        for _ in range(_poisson(rng, base)):
            cli = rng.choice(clientes)
            vend = cli["vendedor"] or rng.choice([v for v in vendedores if cli["uf"] in v["ufs"]] or vendedores)
            filial_id = vend["filial_id"] if vend["nivel"] != "key_account" else cli["filial"]["id"]
            criado = datetime.combine(dia - timedelta(days=rng.randint(1, 20)), time(rng.randint(8, 18), rng.randint(0, 59)))
            # lead correspondente
            lead_id += 1
            ganho = rng.random() < vend["conv"] * (1.6 if cli["vendedor"] else 1.0)
            em_aberto = dia > hoje - timedelta(days=4) and not ganho
            status_lead = (rng.choice(["novo", "qualificado", "encaminhado", "em_negociacao"]) if em_aberto
                           else "ganho" if ganho else "perdido")
            afin = AFINIDADE[cli["seg"]]
            cat = _peso(rng, afin)
            resp = criado + timedelta(minutes=max(3, rng.gauss(vend["resp_min"], vend["resp_min"] / 3)))
            dados["leads"].append((lead_id, cli["id"], vend["id"],
                                   rng.choices(["site", "telefone", "indicacao", "evento"], weights=[5, 3, 2, 1])[0],
                                   cli["seg"], cli["uf"], cat, None, status_lead, criado,
                                   resp if status_lead != "novo" else None,
                                   datetime.combine(dia, time(17)) if status_lead in ("ganho", "perdido") else None))
            if not ganho:
                continue

            contrato_id += 1
            tipo = rng.choices(["locacao", "treinamento", "venda_seminovo", "venda_nova"], weights=[82, 9, 5, 4])[0]
            itens = []
            if tipo == "locacao":
                dias_loc = rng.choice([3, 5, 7, 10, 15, 20, 30, 30, 45, 60, 90, 120, 180])
                fim = dia + timedelta(days=dias_loc - 1)
                for _ in range(rng.choices([1, 2, 3], weights=[6, 3, 1])[0]):
                    opcoes = [m for m in modelos if m["categoria"] == cat] or modelos
                    m = rng.choice(opcoes)
                    qtd = rng.choices([1, 2, 3, 4, 6], weights=[10, 5, 2, 1, 0.5])[0]
                    comp = melhor_composicao(dias_loc, m["tarifa"])
                    desc = desconto_percentual(qtd, dias_loc) + rng.uniform(0, 6)
                    unit = round(comp.total * (1 - desc / 100), 2)
                    periodo = "mensal" if comp.mensal else "semanal" if comp.semanal else "diaria"
                    itens.append((m, qtd, periodo, unit))
            elif tipo == "treinamento":
                fim = dia
                t = rng.choice(TREINAMENTOS)
                itens.append((None, rng.randint(3, 20), "unico", t[4], t[1]))
            elif tipo == "venda_nova":
                fim = dia
                m = rng.choice([x for x in modelos if x["preco_novo"] <= 150000])
                itens.append((m, 1, "unico", round(m["preco_novo"] * rng.uniform(0.93, 1.0), 2)))
            else:
                fim = dia
                m = rng.choice(modelos)
                itens.append((m, 1, "unico", round(m["tarifa"].mensal * rng.uniform(9, 14), 2)))

            if fim < hoje:
                status = "cancelado" if rng.random() < 0.03 else "encerrado"
            elif dia <= hoje:
                status = "ativo"
            else:
                status = "proposta"
            if tipo != "locacao" and status == "ativo":
                status = "encerrado"

            total = 0.0
            for it in itens:
                item_id += 1
                m, qtd, periodo, unit = it[0], it[1], it[2], it[3]
                frota_id = None
                if tipo == "locacao" and status == "ativo":
                    livres = [u for u in por_filial_modelo[(filial_id, m["id"])]
                              if u["ocupado_ate"] is None or u["ocupado_ate"] < dia]
                    if livres:
                        u = rng.choice(livres)
                        u["ocupado_ate"] = fim
                        frota_id = u["id"]
                descricao = it[4] if len(it) > 4 else (m and next(x[2] for x in MODELOS if x[0] == m["sku"]))
                dados["itens_contrato"].append((item_id, contrato_id, m["id"] if m else None, frota_id,
                                                descricao, qtd, periodo, unit))
                total += unit * qtd
            dados["contratos"].append((contrato_id, cli["id"], vend["id"], filial_id, tipo, status, dia, fim,
                                       round(total, 2), datetime.combine(dia - timedelta(days=1), time(15))))
        dia += timedelta(days=1)

    # --- status da frota --------------------------------------------------------
    for u in frota:
        preco = None
        if u["ocupado_ate"] and u["ocupado_ate"] >= hoje:
            status = "locado"
        else:
            r = rng.random()
            if r < 0.06:
                status = "manutencao"
            elif r < 0.08:
                status = "reservado"
            elif r < 0.12 and u["ano"] <= hoje.year - 5:
                status = "a_venda"
                m = modelos[u["modelo_id"] - 1]
                preco = round(m["tarifa"].mensal * rng.uniform(8, 12), -2)
            else:
                status = "disponivel"
        dados["frota"].append((u["id"], f"ALT{u['filial_id']:02d}{u['id']:05d}", u["modelo_id"], u["filial_id"],
                               u["ano"], u["horimetro"], status, preco))
    return dados


INSERTS = {
    "filiais": "INSERT INTO app.filiais (id, codigo, nome, cidade, uf, regiao, telefone, email, ufs_atendidas) VALUES (?,?,?,?,?,?,?,?,?)",
    "modelos": """INSERT INTO app.modelos (id, sku, nome, categoria, energia, altura_trabalho_m, altura_plataforma_m,
                  alcance_horizontal_m, capacidade_kg, largura_m, comprimento_m, peso_kg, uso, terreno, nao_marca_piso,
                  tracao_4x4, diaria, semanal, mensal, preco_novo, descricao, aplicacoes)
                  VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
    "treinamentos": "INSERT INTO app.treinamentos (id, codigo, nome, carga_horaria_h, validade_meses, preco_por_aluno, pre_requisito, descricao) VALUES (?,?,?,?,?,?,?,?)",
    "frota": "INSERT INTO app.frota (id, numero_serie, modelo_id, filial_id, ano, horimetro, status, preco_venda) VALUES (?,?,?,?,?,?,?,?)",
    "estoque_novos": "INSERT INTO app.estoque_novos (modelo_id, filial_id, quantidade) VALUES (?,?,?)",
    "vendedores": """INSERT INTO app.vendedores (id, nome, email, telefone, filial_id, ufs, segmentos, especialidades,
                     nivel, capacidade_dia, meta_mensal, ativo) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
    "clientes": """INSERT INTO app.clientes (id, razao_social, cnpj, segmento, porte, cidade, uf, contato_nome,
                   contato_email, vendedor_id, criado_em) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
    "leads": """INSERT INTO app.leads (id, cliente_id, vendedor_id, origem, segmento, uf, categoria, valor_estimado,
                status, criado_em, primeiro_contato_em, fechado_em) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
    "contratos": """INSERT INTO app.contratos (id, cliente_id, vendedor_id, filial_id, tipo, status, inicio, fim,
                    valor_total, criado_em) VALUES (?,?,?,?,?,?,?,?,?,?)""",
    "itens_contrato": """INSERT INTO app.itens_contrato (id, contrato_id, modelo_id, frota_id, descricao, quantidade,
                         periodo, valor_unitario) VALUES (?,?,?,?,?,?,?,?)""",
}
ORDEM = ["filiais", "modelos", "treinamentos", "frota", "estoque_novos", "vendedores", "clientes", "leads", "contratos", "itens_contrato"]


def carregar(db: Banco, seed: int = 42, reset: bool = True) -> dict[str, int]:
    with db.connection(escrita=True) as conn:
        if not reset and conn.execute("SELECT count(*) AS n FROM app.modelos").fetchone()["n"]:
            log.info("seed_ignorado_ja_existe")
            return {}
    dados = gerar(seed)
    with db.connection(escrita=True) as conn:
        for tabela in TABELAS:
            conn.execute(f"DELETE FROM {tabela}")
    # Transação separada: no DuckDB, recriar uma chave apagada na mesma transação viola a unicidade.
    with db.connection(escrita=True) as conn:
        for nome in ORDEM:
            conn.inserir(INSERTS[nome], dados[nome])
    contagem = {k: len(v) for k, v in dados.items()}
    log.info("seed_ok", **contagem)
    return contagem
