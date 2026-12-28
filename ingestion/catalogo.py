"""Dados mestres da empresa fictícia Altivo Locações.

Modelos com códigos próprios (não são cópias de fabricantes reais); as faixas de
especificação seguem o que é típico do mercado de plataformas elevatórias.
"""

from __future__ import annotations

# (sku, nome, categoria, energia, alt_trab, alt_plat, alcance, cap_kg, larg, comp, peso,
#  uso, terreno, nao_marca_piso, 4x4, mensal, aplicacoes, descricao)
MODELOS = [
    ("TE-06", "Tesoura Elétrica TE-06", "tesoura", "eletrica", 7.8, 5.8, 0, 230, 0.76, 1.83, 1300,
     "interno", "plano", True, False, 2100, ["manutenção predial", "varejo", "instalações"],
     "Tesoura compacta para corredores estreitos e portas padrão. Pneus que não marcam o piso."),
    ("TE-08", "Tesoura Elétrica TE-08", "tesoura", "eletrica", 8.0, 6.0, 0, 230, 0.81, 2.00, 1500,
     "interno", "plano", True, False, 2500, ["instalações elétricas", "forros", "manutenção"],
     "Tesoura elétrica de 8 m, ideal para galpões, lojas e shoppings."),
    ("TE-10", "Tesoura Elétrica TE-10", "tesoura", "eletrica", 9.9, 7.9, 0, 230, 0.81, 2.44, 1850,
     "interno", "plano", True, False, 2900, ["galpões", "climatização", "sprinklers"],
     "Tesoura estreita de 10 m com extensão de plataforma de 0,9 m."),
    ("TE-12", "Tesoura Elétrica TE-12", "tesoura", "eletrica", 11.8, 9.8, 0, 320, 1.17, 2.44, 2700,
     "misto", "plano", True, False, 3500, ["centros de distribuição", "montagem industrial"],
     "Tesoura elétrica larga, maior capacidade para duas pessoas com material."),
    ("TE-14", "Tesoura Elétrica TE-14", "tesoura", "eletrica", 13.8, 11.8, 0, 320, 1.17, 2.44, 2950,
     "misto", "plano", True, False, 4100, ["indústria", "estruturas metálicas"],
     "Tesoura elétrica de 14 m para pé-direito alto em pisos nivelados."),
    ("TE-16", "Tesoura Elétrica TE-16", "tesoura", "eletrica", 15.9, 13.9, 0, 300, 1.17, 2.44, 3400,
     "misto", "plano", True, False, 5200, ["armazéns verticais", "montagem de coberturas"],
     "A maior tesoura elétrica da frota, para galpões de grande altura."),
    ("TD-12", "Tesoura Diesel 4x4 TD-12", "tesoura", "diesel", 12.0, 10.0, 0, 680, 1.75, 3.90, 4100,
     "externo", "irregular", False, True, 6200, ["obras", "fachadas", "estruturas"],
     "Tesoura todo-terreno com plataforma ampla e estabilizadores."),
    ("TD-15", "Tesoura Diesel 4x4 TD-15", "tesoura", "diesel", 15.1, 13.1, 0, 560, 2.30, 4.90, 6300,
     "externo", "irregular", False, True, 7900, ["construção civil", "montagem pesada"],
     "Tesoura diesel para canteiro, 4x4 e alta capacidade."),
    ("TD-18", "Tesoura Diesel 4x4 TD-18", "tesoura", "diesel", 18.0, 16.0, 0, 450, 2.30, 4.90, 7800,
     "externo", "irregular", False, True, 9800, ["coberturas", "fachadas altas"],
     "Tesoura diesel de 18 m, a mais alta da categoria na frota."),
    ("LA-12E", "Lança Articulada Elétrica LA-12E", "lanca_articulada", "eletrica", 12.2, 10.2, 6.3, 227,
     1.50, 5.30, 6500, "misto", "plano", True, False, 7800, ["shoppings", "indústria alimentícia"],
     "Articulada elétrica silenciosa, contorna obstáculos em ambientes internos."),
    ("LA-14H", "Lança Articulada Híbrida LA-14H", "lanca_articulada", "hibrida", 14.0, 12.0, 7.5, 230,
     1.80, 6.00, 6900, "misto", "irregular", True, True, 8900, ["obras com áreas internas e externas"],
     "Híbrida: opera em modo elétrico dentro e diesel no canteiro."),
    ("LA-16D", "Lança Articulada Diesel LA-16D", "lanca_articulada", "diesel", 15.7, 13.7, 7.6, 230,
     1.80, 6.80, 6800, "externo", "irregular", False, True, 9500, ["fachadas", "telhados", "pintura"],
     "Articulada 4x4 para canteiro, ótima para passar sobre obstáculos."),
    ("LA-20D", "Lança Articulada Diesel LA-20D", "lanca_articulada", "diesel", 20.3, 18.3, 12.4, 230,
     2.30, 8.80, 9800, "externo", "irregular", False, True, 13500, ["estruturas metálicas", "indústria"],
     "Articulada de 20 m com jib, alcance para pontos de difícil acesso."),
    ("LA-26D", "Lança Articulada Diesel LA-26D", "lanca_articulada", "diesel", 26.0, 24.0, 16.0, 230,
     2.50, 10.50, 15500, "externo", "irregular", False, True, 19800, ["usinas", "grandes estruturas"],
     "Articulada de grande porte para manutenção industrial pesada."),
    ("LT-20D", "Lança Telescópica Diesel LT-20D", "lanca_telescopica", "diesel", 20.3, 18.3, 16.8, 300,
     2.40, 9.50, 12000, "externo", "irregular", False, True, 14500, ["galpões", "pontes", "estruturas"],
     "Telescópica com grande alcance horizontal em linha reta."),
    ("LT-28D", "Lança Telescópica Diesel LT-28D", "lanca_telescopica", "diesel", 28.3, 26.3, 22.9, 300,
     2.50, 12.20, 17800, "externo", "irregular", False, True, 21500, ["mineração", "energia", "petroquímica"],
     "Telescópica de 28 m para grandes alturas e vãos."),
    ("LT-40D", "Lança Telescópica Diesel LT-40D", "lanca_telescopica", "diesel", 40.6, 38.6, 24.4, 340,
     2.50, 13.60, 20500, "externo", "irregular", False, True, 34000, ["torres", "estádios", "usinas"],
     "A maior lança da frota: 40 m de altura de trabalho."),
    ("MT-07", "Manipulador Telescópico MT-07", "manipulador_telescopico", "diesel", 7.0, 0, 4.0, 3000,
     2.30, 4.60, 7000, "externo", "irregular", False, True, 11500, ["agronegócio", "construção", "logística"],
     "Manipulador compacto para movimentação de cargas paletizadas."),
    ("MT-14", "Manipulador Telescópico MT-14", "manipulador_telescopico", "diesel", 14.0, 0, 10.5, 3600,
     2.40, 6.00, 11000, "externo", "irregular", False, True, 16500, ["construção civil", "mineração"],
     "Manipulador de 14 m com garfos, caçamba ou guincho."),
    ("MT-17", "Manipulador Telescópico MT-17", "manipulador_telescopico", "diesel", 17.0, 0, 13.0, 4000,
     2.40, 6.30, 12600, "externo", "irregular", False, True, 19500, ["obras verticais", "pré-moldados"],
     "Manipulador de maior alcance para canteiros de grande porte."),
    ("MV-06", "Mastro Vertical MV-06", "mastro_vertical", "eletrica", 6.0, 4.0, 0, 136, 0.74, 1.40, 450,
     "interno", "plano", True, False, 1600, ["lojas", "escritórios", "manutenção leve"],
     "Plataforma unipessoal leve; passa por portas e cabe em elevador de carga."),
    ("MV-08", "Mastro Vertical MV-08", "mastro_vertical", "eletrica", 8.0, 6.0, 0, 159, 0.78, 1.50, 900,
     "interno", "plano", True, False, 1950, ["iluminação", "inventário", "manutenção"],
     "Mastro autopropelido para tarefas rápidas em pequenos desníveis."),
    ("MV-10P", "Mastro Vertical com Jib MV-10P", "mastro_vertical", "eletrica", 10.0, 8.0, 3.0, 200,
     0.99, 2.50, 2600, "interno", "plano", True, False, 2600, ["prateleiras", "dutos", "forros"],
     "Mastro com braço articulado (jib) para alcançar sobre obstáculos."),
    ("TIS-4", "Torre de Iluminação Solar TIS-4", "torre_iluminacao", "solar", 7.0, 0, 0, 1, 1.40, 2.80, 900,
     "externo", "irregular", False, False, 3200, ["obras noturnas", "eventos", "estacionamentos"],
     "4 refletores LED, painel solar e baterias; operação silenciosa e sem combustível."),
    ("TIS-6", "Torre de Iluminação Solar TIS-6", "torre_iluminacao", "solar", 8.0, 0, 0, 1, 1.50, 3.20, 1200,
     "externo", "irregular", False, False, 3900, ["mineração", "grandes canteiros", "segurança patrimonial"],
     "6 refletores LED com autonomia estendida para áreas amplas."),
]

# (codigo, nome, cidade, uf, regiao, ufs_atendidas, peso_frota)
FILIAIS = [
    ("SPO", "Filial São Paulo", "São Paulo", "SP", "sudeste", ["SP"], 1.6),
    ("CPS", "Filial Campinas", "Campinas", "SP", "sudeste", ["SP"], 1.0),
    ("RIO", "Filial Rio de Janeiro", "Rio de Janeiro", "RJ", "sudeste", ["RJ", "ES"], 1.2),
    ("BHZ", "Filial Belo Horizonte", "Belo Horizonte", "MG", "sudeste", ["MG"], 1.3),
    ("CWB", "Filial Curitiba", "Curitiba", "PR", "sul", ["PR", "SC"], 1.0),
    ("POA", "Filial Porto Alegre", "Porto Alegre", "RS", "sul", ["RS"], 0.8),
    ("GYN", "Filial Goiânia", "Goiânia", "GO", "centro-oeste", ["GO", "DF", "TO"], 0.9),
    ("CGB", "Filial Cuiabá", "Cuiabá", "MT", "centro-oeste", ["MT", "MS"], 0.7),
    ("SSA", "Filial Salvador", "Salvador", "BA", "nordeste", ["BA", "SE"], 0.8),
    ("REC", "Filial Recife", "Recife", "PE", "nordeste", ["PE", "PB", "AL", "RN"], 0.8),
    ("FOR", "Filial Fortaleza", "Fortaleza", "CE", "nordeste", ["CE", "PI", "MA"], 0.6),
    ("MAO", "Filial Manaus", "Manaus", "AM", "norte", ["AM", "PA", "RR", "AP", "AC", "RO"], 0.5),
]

# (codigo, nome, carga_h, validade_meses, preco, pre_requisito, descricao)
TREINAMENTOS = [
    ("NR35", "Trabalho em Altura (NR-35)", 8, 24, 290.0, None,
     "Capacitação obrigatória para atividades acima de 2 m do nível inferior com risco de queda."),
    ("PEMT", "Operador de Plataforma Elevatória (PEMT)", 16, 24, 520.0, "NR-35 válida",
     "Teoria e prática de operação segura de tesouras, lanças e mastros, inspeção pré-uso e resgate."),
    ("MANIP", "Operador de Manipulador Telescópico", 16, 24, 690.0, None,
     "Tabela de carga, estabilidade, acessórios e movimentação segura de materiais."),
    ("RESG", "Resgate em Plataformas Elevatórias", 8, 12, 450.0, "PEMT",
     "Procedimentos de descida de emergência e plano de resgate em altura."),
]

SEGMENTOS = {
    "construcao_civil": 0.30,
    "industria": 0.20,
    "manutencao_predial": 0.14,
    "eventos": 0.08,
    "agronegocio": 0.07,
    "mineracao": 0.06,
    "energia": 0.06,
    "varejo_logistica": 0.09,
}

# Afinidade segmento -> categorias (peso relativo na escolha de equipamentos)
AFINIDADE = {
    "construcao_civil": {"tesoura": 3, "lanca_articulada": 3, "lanca_telescopica": 2, "manipulador_telescopico": 2, "torre_iluminacao": 1},
    "industria": {"tesoura": 4, "lanca_articulada": 2, "mastro_vertical": 2, "lanca_telescopica": 1},
    "manutencao_predial": {"tesoura": 3, "mastro_vertical": 4, "lanca_articulada": 1},
    "eventos": {"tesoura": 2, "mastro_vertical": 2, "torre_iluminacao": 4},
    "agronegocio": {"manipulador_telescopico": 5, "tesoura": 1, "torre_iluminacao": 1},
    "mineracao": {"lanca_telescopica": 3, "manipulador_telescopico": 2, "torre_iluminacao": 3, "lanca_articulada": 2},
    "energia": {"lanca_telescopica": 4, "lanca_articulada": 3, "torre_iluminacao": 1},
    "varejo_logistica": {"tesoura": 4, "mastro_vertical": 3},
}

CATEGORIAS = [
    "tesoura", "lanca_articulada", "lanca_telescopica",
    "manipulador_telescopico", "mastro_vertical", "torre_iluminacao",
]


def preco_novo(mensal: float) -> float:
    """Preço de venda da máquina nova: cerca de 28 mensalidades, arredondado para a centena."""
    return float(round(mensal * 28, -2))


def tarifas(mensal: float) -> tuple[float, float, float]:
    """(diaria, semanal, mensal) com descontos típicos por período mais longo."""
    return round(mensal * 0.11, 2), round(mensal * 0.42, 2), float(mensal)
