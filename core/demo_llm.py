"""Modo demonstração: um "LLM" de regras para rodar o produto sem chave de API.

Ele não entende linguagem como um modelo de verdade. Usa expressões regulares para
escolher a ferramenta e redige a resposta a partir do resultado da ferramenta. Serve
para mostrar o fluxo completo (ferramentas, banco, artefatos visuais, fila) sem custo.
Com GEMINI_API_KEY configurada e LLM_PROVIDER=gemini, o Gemini assume.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from core.llm import FunctionCall, LLMResult, Msg, ToolSpec
from core.text import normalize

# Sem aviso na conversa: o modo demonstração é documentado no README e em /api/health.
AVISO = ""

SKU = re.compile(r"\b(TE|TD|LA|LT|MT|MV|TIS)-?(\d{1,2}[A-Z]?)\b", re.I)
ALTURA = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:m\b|metros)")
TELEFONE = re.compile(r"\(?\d{2}\)?\s?9?\d{4}-?\d{4}")
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", re.I)

COMPRA = r"\b(compr\w+|a venda|parcel\w+|financi\w+)\b"
POLITICA = r"garantia|quantas vezes|forma\w* de pagamento|juros|vale (mais )?a pena|desconto"

CIDADES_UF = {
    "sao paulo": "SP", "campinas": "SP", "santos": "SP", "rio de janeiro": "RJ", "niteroi": "RJ", "vitoria": "ES",
    "belo horizonte": "MG", "contagem": "MG", "minas": "MG", "curitiba": "PR", "parana": "PR",
    "florianopolis": "SC", "joinville": "SC", "porto alegre": "RS", "goiania": "GO", "brasilia": "DF",
    "cuiaba": "MT", "campo grande": "MS", "salvador": "BA", "bahia": "BA", "recife": "PE", "joao pessoa": "PB",
    "natal": "RN", "maceio": "AL", "fortaleza": "CE", "teresina": "PI", "sao luis": "MA", "manaus": "AM",
    "belem": "PA", "porto velho": "RO",
}
UFS = {"SP", "RJ", "ES", "MG", "PR", "SC", "RS", "GO", "DF", "TO", "MT", "MS", "BA", "SE", "PE", "PB", "AL",
       "RN", "CE", "PI", "MA", "AM", "PA", "RR", "AP", "AC", "RO"}

CATEGORIA = {
    "tesoura": "Tesoura", "lanca_articulada": "Lança articulada", "lanca_telescopica": "Lança telescópica",
    "manipulador_telescopico": "Manipulador telescópico", "mastro_vertical": "Mastro vertical",
    "torre_iluminacao": "Torre de iluminação",
}


def _brl(v: Any) -> str:
    try:
        return f"R$ {float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return "-"


def _num(v: Any) -> str:
    return f"{float(v):.1f}".replace(".", ",")


def extrair_uf(texto: str) -> str | None:
    for tok in re.findall(r"\b[A-Z]{2}\b", texto):
        if tok in UFS:
            return tok
    n = normalize(texto)
    for cidade, uf in CIDADES_UF.items():
        if cidade in n:
            return uf
    return None


def extrair_dias(texto: str) -> int | None:
    n = normalize(texto)
    if m := re.search(r"(\d+)\s*(mes|meses)", n):
        return int(m.group(1)) * 30
    if m := re.search(r"(\d+)\s*(semana|semanas)", n):
        return int(m.group(1)) * 7
    if m := re.search(r"(\d+)\s*(dia|dias)", n):
        return int(m.group(1))
    return None


def extrair_quantidade(texto: str) -> int:
    if m := re.search(r"\b(\d{1,2})\s*(?:x\s*)?(?:unidades|maquinas|máquinas|un\b|(?=\s*(?:TE|TD|LA|LT|MT|MV|TIS)-?\d))",
                      texto, re.I):
        return max(1, min(50, int(m.group(1))))
    return 1


def skus(texto: str) -> list[str]:
    return [f"{a.upper()}-{b.upper()}" for a, b in SKU.findall(texto)]


class DemoLLM:
    """Implementa a interface LLM de core/llm.py com regras."""

    # --------------------------------------------------------------- escolha da ferramenta
    def _decidir(self, texto: str, nomes: set[str], historico: str = "") -> FunctionCall | None:
        n = normalize(texto)
        cods = skus(texto)
        uf = extrair_uf(texto)
        dias = extrair_dias(texto)
        # O que o cliente já disse antes na conversa também vale para o cadastro do lead.
        cods_hist = cods or skus(historico)[-1:]
        uf_hist = uf or extrair_uf(historico)
        dias_hist = dias or extrair_dias(historico)

        def pode(nome: str) -> bool:
            return nome in nomes

        # Interno
        if pode("painel_vendas") and re.search(r"meta|vendas|faturamento|ranking|receita", n):
            escopo = "equipe" if re.search(r"equipe|ranking|categoria|empresa", n) else "meu"
            return FunctionCall("painel_vendas", {"escopo": escopo, "meses": 3})
        if pode("minha_fila") and "fila" in n:
            return FunctionCall("minha_fila", {})
        if pode("oportunidades") and re.search(r"venc|renova", n):
            return FunctionCall("oportunidades", {"tipo": "renovacoes"})
        if pode("oportunidades") and re.search(r"sem contato|leads", n):
            return FunctionCall("oportunidades", {"tipo": "leads_sem_contato"})
        if pode("ocupacao_frota") and re.search(r"ocios|ocupac|frota", n):
            return FunctionCall("ocupacao_frota", {})
        if pode("meus_contratos") and "contrato" in n:
            return FunctionCall("meus_contratos", {})

        # Encaminhamento
        if pode("registrar_lead") and (re.search(r"vendedor|consultor|me liga|ligar|fechar|contato", n)
                                        or TELEFONE.search(texto) or EMAIL.search(texto)):
            empresa = re.search(r"(?:[Ss]ou d[ao]|[Dd]a empresa|[Ee]mpresa)\s+([A-Z][\w&. ]{2,40}?)(?:,|\.|$)", texto)
            args: dict[str, Any] = {"resumo_necessidade": texto[:300]}
            if empresa:
                args["empresa"] = empresa.group(1).strip()
            if tel := TELEFONE.search(texto):
                args["telefone"] = tel.group(0)
            if em := EMAIL.search(texto):
                args["email"] = em.group(0)
            if uf_hist:
                args["uf"] = uf_hist
            if cods_hist:
                args["sku_interesse"] = cods_hist[0]
            if dias_hist:
                args["dias"] = dias_hist
            if re.search(COMPRA, normalize(historico + " " + texto)):
                args["modalidade"] = "compra"
            if (qtd := max(extrair_quantidade(texto), extrair_quantidade(historico))) > 1:
                args["quantidade"] = qtd
            if re.search(r"urgente|amanh|hoje|essa semana|esta semana", normalize(historico + " " + texto)):
                args["prazo_inicio_dias"] = 3
            return FunctionCall("registrar_lead", args)

        # Regras de venda e locação (sem modelo citado) estão na base de conhecimento.
        if not cods and re.search(POLITICA, n) and pode("buscar_conhecimento"):
            return FunctionCall("buscar_conhecimento", {"pergunta": texto[:300]})

        # Alugar ou comprar / compra
        quer_comprar = bool(re.search(COMPRA, n))
        if cods and quer_comprar and re.search(r"alug|loca[cr]", n):
            return FunctionCall("alugar_ou_comprar", {"sku": cods[0], "meses": max(1, min(60, (dias or 360) // 30))})
        if cods and quer_comprar:
            args = {"sku": cods[0], "uf": uf or "SP", "quantidade": min(20, extrair_quantidade(texto)),
                    "condicao": "seminova" if re.search(r"seminov|usad", n) else "nova"}
            if m := re.search(r"(\d{1,2})\s*(?:x\b|vezes|parcelas)", n):
                args["parcelas"] = max(2, min(48, int(m.group(1))))
            return FunctionCall("simular_compra", args)

        # Produto específico
        if len(cods) >= 2:
            return FunctionCall("comparar_equipamentos", {"skus": cods[:4]})
        if cods:
            if re.search(r"quanto|preco|custa|orcamento|valor|fica", n) and dias:
                return FunctionCall("simular_orcamento", {"sku": cods[0], "dias": dias, "uf": uf or "SP",
                                                          "quantidade": extrair_quantidade(texto)})
            if re.search(r"disponiv|estoque|tem .* em|pronta entrega", n):
                return FunctionCall("consultar_disponibilidade", {"sku": cods[0], "uf": uf or "SP"})
            return FunctionCall("detalhar_equipamento", {"sku": cods[0]})

        if re.search(r"seminov|usad", n):
            return FunctionCall("listar_seminovos", {})

        # Necessidade técnica -> recomendação
        alt = ALTURA.search(n)
        if re.search(r"ilumin", n) and re.search(r"canteiro|noite|obra|patio|evento", n):
            return FunctionCall("recomendar_equipamento", {"tarefa": "iluminacao"})
        if re.search(r"palete|carga|tonelada|movimentar", n):
            kg = 2000.0
            if t := re.search(r"(\d+(?:[.,]\d+)?)\s*tonelad", n):
                kg = float(t.group(1).replace(",", ".")) * 1000
            return FunctionCall("recomendar_equipamento", {
                "tarefa": "carga", "carga_kg": min(kg, 5000),
                "altura_trabalho_m": float(alt.group(1).replace(",", ".")) if alt else None})
        if alt and not re.search(r"diferenca|o que e", n):
            args = {"tarefa": "pessoas", "altura_trabalho_m": float(alt.group(1).replace(",", "."))}
            if re.search(r"galpao|interno|loja|shopping|fabrica|dentro|forro", n):
                args["ambiente"] = "interno"
                args["terreno"] = "plano"
            if re.search(r"fachada|externo|ar livre|obra|canteiro|telhado", n):
                args["ambiente"] = "externo"
            if re.search(r"terra|cascalho|irregular|rampa", n):
                args["terreno"] = "irregular"
            if re.search(r"epoxi|porcelanato|piso sensivel|nao pode marcar", n):
                args["piso_sensivel"] = True
            if m := re.search(r"porta de (\d+)\s*cm", n):
                args["largura_max_m"] = int(m.group(1)) / 100
            return FunctionCall("recomendar_equipamento", {k: v for k, v in args.items() if v is not None})

        # Catálogo / portfólio
        if re.search(r"produto|portf|catalogo|equipamento|maquina|linha|tesoura|lanca|mastro|manipulador|torre", n):
            args = {"limite": 12}
            for chave, cat in (("tesoura", "tesoura"), ("articulada", "lanca_articulada"),
                               ("telescopica", "lanca_telescopica"), ("mastro", "mastro_vertical"),
                               ("manipulador", "manipulador_telescopico"), ("torre", "torre_iluminacao")):
                if chave in n:
                    args["categoria"] = cat
            if "diesel" in n:
                args["energia"] = "diesel"
            elif "eletric" in n:
                args["energia"] = "eletrica"
            return FunctionCall("buscar_equipamentos", args)

        if pode("buscar_conhecimento"):
            return FunctionCall("buscar_conhecimento", {"pergunta": texto[:300]})
        return None

    # --------------------------------------------------------------- redação da resposta
    def _redigir(self, nome: str, d: Any) -> str:
        if isinstance(d, dict) and d.get("erro"):
            return {"login_necessario": "Para ver contratos é preciso entrar como cliente."}.get(
                d["erro"], d.get("acao") or "Não consegui consultar isso agora. Quer falar com um consultor?")
        if nome == "buscar_conhecimento":
            trechos = d.get("trechos") or []
            if not trechos:
                return "Não encontrei isso na nossa base. Posso encaminhar sua dúvida a um consultor."
            partes = []
            for t in trechos[:2]:
                corpo = t["texto"].split("\n", 1)[-1].strip()
                partes.append(f"{corpo[:420]}{'…' if len(corpo) > 420 else ''} [{t['ref']}]")
            return "\n\n".join(partes)
        if nome == "buscar_equipamentos":
            eqs = d.get("equipamentos") or []
            if not eqs:
                return "Não encontrei equipamentos com esse filtro."
            # A vitrine (artefato visual) já lista cada modelo com imagem e preço.
            return (f"Temos {len(eqs)} modelos. Clique em qualquer um para ver a ficha completa, "
                    "ou me diga a altura do trabalho e o local que eu indico o mais adequado.")
        if nome == "detalhar_equipamento":
            m, rr = d["modelo"], d.get("respostas_rapidas", {})
            return (f"**{m['nome']}** ({CATEGORIA.get(m['categoria'], m['categoria'])}, {m['energia']}): "
                    f"{_num(m['altura_trabalho_m'])} m de altura de trabalho, {m['capacidade_kg']} kg, "
                    f"largura {_num(m['largura_m'])} m.\n\n"
                    f"- Passa em porta de 80 cm: {rr.get('passa_porta_80cm', '-')}\n"
                    f"- Uso em ambiente fechado: {rr.get('uso_em_ambiente_fechado', '-')}\n"
                    f"- Terreno: {rr.get('terreno', '-')}\n"
                    f"- Treinamento: {rr.get('treinamento_exigido', '-')}\n\n"
                    f"Diária {_brl(m['diaria'])}, semanal {_brl(m['semanal'])}, mensal {_brl(m['mensal'])}. "
                    f"Para comprar nova: {_brl(m['preco_novo'])}.")
        if nome == "comparar_equipamentos":
            dz = d.get("destaques", {})
            return (f"Comparativo abaixo. Mais alto: **{dz.get('mais_alto')}**. Maior alcance: "
                    f"**{dz.get('maior_alcance')}**. Mais compacto: **{dz.get('mais_compacto')}**. "
                    f"Menor mensal: **{dz.get('menor_mensal')}**.")
        if nome == "recomendar_equipamento":
            recs = d.get("recomendados") or []
            if not recs:
                return "Nenhum modelo atende a todos esses requisitos. Um consultor pode avaliar uma solução especial."
            r = recs[0]
            txt = (f"Indico a **{r['nome']}**: {'; '.join(r['motivos']) or 'atende aos requisitos'}. "
                   f"Mensal a partir de {_brl(r['mensal'])}.")
            if len(recs) > 1:
                txt += " Alternativas: " + ", ".join(x["sku"] for x in recs[1:]) + "."
            if r["alertas"]:
                txt += "\n\n" + r["alertas"][0]
            if d.get("informacoes_faltantes"):
                txt += f"\n\nPara refinar, me diga: {', '.join(d['informacoes_faltantes'])}."
            return txt
        if nome == "simular_orcamento":
            return (f"Estimativa para {d['quantidade']}x {d['modelo']} por {d['dias_solicitados']} dias "
                    f"({d['composicao']}): **{_brl(d['total_estimado'])}**, com frete. Valor confirmado pelo consultor.")
        if nome == "simular_compra":
            txt = (f"Compra de {d['quantidade']}x {d['modelo']}, {d['condicao']}, {d['pagamento']}: "
                   f"**{_brl(d['total_estimado'])}** com entrega.")
            if d.get("parcelas"):
                txt += f" São {d['parcelas']} parcelas de **{_brl(d['valor_parcela'])}**."
            if d.get("prazo"):
                txt += f" Prazo: {d['prazo']}."
            return txt + " É uma estimativa; o consultor confirma."
        if nome == "alugar_ou_comprar":
            return (f"Para usar a {d['modelo']} por {d['meses']} meses, compensa **{d['recomendacao']}**. "
                    f"Alugar custa {_brl(d['custo_aluguel'])}; comprar custa {_brl(d['custo_compra_liquido'])}, já "
                    f"descontando a revenda. Diferença de {_brl(d['diferenca'])}.\n\n{d['premissas']}")
        if nome == "consultar_disponibilidade":
            fs = d.get("filiais") or []
            if not fs:
                return "Não há unidades livres na região agora."
            return f"{d['sku']} para {d['uf']}: " + "; ".join(
                f"{f['filial_nome']} com {f['disponiveis']} un." for f in fs[:4]) + "."
        if nome == "listar_seminovos":
            s = d.get("seminovos") or []
            return (f"Temos {len(s)} seminovos à venda; os mais em conta estão abaixo." if s
                    else "Sem seminovos disponíveis no momento.")
        if nome == "registrar_lead":
            falta = d.get("faltando_para_encaminhar") or []
            if falta:
                return f"Anotei. Para chamar o consultor da sua região, preciso de: {', '.join(falta)}."
            return "Anotei seus dados."
        if nome == "encaminhar_para_vendedor":
            if d.get("na_fila"):
                return f"Todos os consultores da região estão em atendimento. Você é o **{d.get('posicao')}º** da fila."
            try:
                ate = datetime.fromisoformat(str(d.get("contato_ate"))).astimezone(ZoneInfo("America/Sao_Paulo"))
                quando = ate.strftime("%d/%m às %H:%M")
            except (TypeError, ValueError):
                quando = "o prazo combinado"
            return f"Pronto. **{d.get('vendedor')}** (filial {d.get('filial')}) vai falar com você até {quando}."
        if nome == "painel_vendas":
            p = d.get("perfil")
            if p:
                return (f"Mês atual: {_brl(p['receita_mes_atual'])} de {_brl(p['meta_mensal'])} de meta. "
                        f"Conversão 90 dias: {float(p['conversao_90d']) * 100:.0f}%. Leads em aberto: {p['leads_abertos']}.")
            top = (d.get("ranking_mes_atual") or [{}])[0]
            return f"Receita por mês e ranking abaixo. Lidera o mês: **{top.get('vendedor_nome', '-')}**."
        if nome == "ocupacao_frota":
            linhas = [f"- {CATEGORIA.get(c['categoria'], c['categoria'])}: {c['utilizacao_pct']}% ({c['leitura']})"
                      for c in d.get("categorias", [])]
            return "Ocupação da frota:\n\n" + "\n".join(linhas)
        if nome == "minha_fila":
            f = d.get("fila") or []
            return f"Você tem {len(f)} atendimento(s) em aberto." if f else "Sua fila está vazia."
        if nome == "oportunidades":
            itens = d.get("itens") or []
            return f"{len(itens)} oportunidade(s) encontradas. {d.get('dica', '')}"
        if nome == "meus_contratos":
            c = d.get("contratos") or []
            return "\n".join(f"- Contrato {x['contrato_id']}: {x['status']}, {x['inicio']} a {x['fim']}, {_brl(x['valor_total'])}"
                             for x in c) or "Nenhum contrato encontrado."
        return "Consulta feita."

    # --------------------------------------------------------------- interface LLM
    def chat(self, messages: list[Msg], *, system: str, tools: list[ToolSpec] | None = None,
             force_text: bool = False, model: str | None = None, temperature: float = 0.2) -> LLMResult:
        nomes = {t.name for t in tools or []}
        ultima = messages[-1] if messages else {}
        if ultima.get("role") == "tool":
            r = ultima["results"][-1]
            # Lead completo: segue para o encaminhamento.
            if (r["name"] == "registrar_lead" and not force_text and "encaminhar_para_vendedor" in nomes
                    and not (r["response"] or {}).get("faltando_para_encaminhar")):
                return LLMResult(text="", calls=[FunctionCall("encaminhar_para_vendedor",
                                                              {"motivo": "cliente pediu contato do consultor"})],
                                 model="demo")
            return LLMResult(text=self._redigir(r["name"], r["response"]) + AVISO, model="demo")
        if not tools:
            # Briefing e resumo de memória: texto vazio faz o chamador usar o modelo padrão (template).
            return LLMResult(text="", model="demo")
        if force_text:
            return LLMResult(text="Não consegui concluir. Quer falar com um consultor?" + AVISO, model="demo")
        textos = [m["text"] for m in messages if m["role"] == "user" and m.get("text")]
        texto = textos[-1] if textos else ""
        call = self._decidir(texto, nomes, " ".join(textos[:-1]))
        if call and call.name in nomes:
            return LLMResult(text="", calls=[call], model="demo")
        return LLMResult(text="Posso ajudar com aluguel e compra de equipamentos, orçamento, disponibilidade e políticas."
                         + AVISO, model="demo")

    def structured(self, prompt, schema, *, system=None, model=None):
        # Força o classificador a usar a heurística de regex (agent/classifier.py).
        raise NotImplementedError("modo demonstração: classificação por heurística")
