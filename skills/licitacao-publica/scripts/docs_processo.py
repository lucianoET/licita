#!/usr/bin/env python3
"""
docs_processo.py — monta DFD, ETP e TR a partir de conteúdo JSON já redigido.

Fluxo: a skill licitacao-publica redige o texto de cada seção num JSON
(references/conteudo-json.md); este script VALIDA o conteúdo contra a norma e GERA:
  <TIPO>_campos.txt     um bloco por campo do Compras.gov (texto puro)
  <TIPO>.docx           Arial 12, cor automática, margens 2 cm, cabeçalho RASCUNHO
  TR_AnexoI.xlsx/.csv   tabela de itens (somente TR)

Nada é gerado se houver pendência de nível ERRO. O script não redige texto,
não chama IA e não acessa a rede.

Uso:
  python docs_processo.py etp conteudo_etp.json [--saida DIR] [--estrito]
  python docs_processo.py tr  conteudo_tr.json  [--planilha SRP_PROCESSO.xlsx]
  python docs_processo.py dfd conteudo_dfd.json

Base legal das estruturas (conferida em 2026-09-17):
  DFD  Decreto nº 10.947/2022, art. 8º, I a VIII
  ETP  IN SEGES/ME nº 58/2022, art. 9º (obrigatórios: §1º, incisos I, V, VI, VII e XIII)
       = Lei nº 14.133/2021, art. 18, §§1º e 2º
  TR   Lei nº 14.133/2021, art. 6º, XXIII, "a" a "j", e art. 40, §1º
"""
import argparse
import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

# ─── DEFAULTS DA OM ──────────────────────────────────────────────────────────
CMASM = {
    "om": "Centro de Mísseis e Armas Submarinas Almirante Luiz Antonio Pinto de Neves",
    "sigla": "CMASM",
    "uasg": "744030",
    "local_entrega": "Ilha do Engenho, s/nº, Porto Velho, São Gonçalo/RJ, "
                     "de segunda a sexta-feira, das 9h às 15h",
    "cidade": "São Gonçalo/RJ",
    "foro": "Justiça Federal, Seção Judiciária do Rio de Janeiro",
}

# ─── ESTRUTURA NORMATIVA ─────────────────────────────────────────────────────
# Ponto ÚNICO de ajuste de ordem/títulos. Cada seção:
#   (chave, título do campo, obrigatória, mínimo de caracteres)
# A posição na lista é o número do campo (estável mesmo se faltar seção).
ESTRUTURA = {
    "dfd": {
        "titulo": "DOCUMENTO DE FORMALIZAÇÃO DA DEMANDA",
        "base": "Decreto nº 10.947/2022, art. 8º",
        "secoes": [
            ("necessidade", "JUSTIFICATIVA DA NECESSIDADE DA CONTRATAÇÃO", True, 40),
            ("objeto", "DESCRIÇÃO SUCINTA DO OBJETO", True, 15),
            ("quantidade", "QUANTIDADE A SER CONTRATADA", True, 3),
            ("valor", "ESTIMATIVA PRELIMINAR DO VALOR DA CONTRATAÇÃO", True, 3),
            ("data_pretendida", "DATA PRETENDIDA PARA A CONCLUSÃO DA CONTRATAÇÃO", True, 6),
            ("prioridade", "GRAU DE PRIORIDADE", True, 4),
            ("vinculacao", "VINCULAÇÃO OU DEPENDÊNCIA COM OUTRA DEMANDA", True, 3),
            ("area_requisitante", "ÁREA REQUISITANTE E RESPONSÁVEL", True, 10),
        ],
    },
    # Títulos, ordem e numeração conferidos contra o ETP 41/2026 da UASG 744030
    # (examples/samples/), impresso pelo ETP Digital. O campo 1 da tela é
    # "Informações Básicas" (nº do processo, preenchido pelo sistema): por isso
    # "offset": 1 — o conteúdo redigido começa no campo 2 e termina no 15.
    # O sistema insere a tabela de itens dentro da seção "solução como um todo".
    "etp": {
        "titulo": "ESTUDO TÉCNICO PRELIMINAR",
        "base": "IN SEGES/ME nº 58/2022, art. 9º; Lei nº 14.133/2021, art. 18",
        "offset": 1,
        "secoes": [
            ("necessidade", "DESCRIÇÃO DA NECESSIDADE", True, 40),
            ("area_requisitante", "ÁREA REQUISITANTE", False, 10),
            ("requisitos", "DESCRIÇÃO DOS REQUISITOS DA CONTRATAÇÃO", False, 40),
            ("levantamento_mercado", "LEVANTAMENTO DE MERCADO", False, 40),
            ("solucao", "DESCRIÇÃO DA SOLUÇÃO COMO UM TODO", False, 40),
            ("quantidades", "ESTIMATIVA DAS QUANTIDADES A SEREM CONTRATADAS", True, 40),
            ("valor", "ESTIMATIVA DO VALOR DA CONTRATAÇÃO", True, 40),
            ("parcelamento", "JUSTIFICATIVA PARA O PARCELAMENTO OU NÃO DA SOLUÇÃO", True, 40),
            ("correlatas", "CONTRATAÇÕES CORRELATAS E/OU INTERDEPENDENTES", False, 5),
            ("pca", "ALINHAMENTO ENTRE A CONTRATAÇÃO E O PLANEJAMENTO", False, 5),
            ("resultados", "BENEFÍCIOS A SEREM ALCANÇADOS COM A CONTRATAÇÃO", False, 40),
            ("providencias", "PROVIDÊNCIAS A SEREM ADOTADAS", False, 20),
            ("impactos_ambientais", "POSSÍVEIS IMPACTOS AMBIENTAIS", False, 20),
            ("viabilidade", "DECLARAÇÃO DE VIABILIDADE", True, 40),
        ],
    },
    # Ordem e títulos conferidos contra o TR 744030/000046/2026 assinado
    # (examples/samples/), gerado pelo TR Digital com o modelo da Câmara Nacional de
    # Modelos de Licitações e Contratos (CGU/AGU) — Aquisições, atualização DEZ/2025.
    # Garantia/manutenção é subtítulo do MODELO DE EXECUÇÃO e obrigações das partes
    # ficam nos anexos (minuta/instrumento substitutivo), não no corpo do TR.
    "tr": {
        "titulo": "TERMO DE REFERÊNCIA",
        "base": ("Lei nº 14.133/2021, art. 6º, XXIII, e art. 40, §1º; modelo CGU/AGU "
                 "de TR — Aquisições (DEZ/2025)"),
        "secoes": [
            ("objeto", "CONDIÇÕES GERAIS DA CONTRATAÇÃO", True, 40),
            ("fundamentacao", "FUNDAMENTAÇÃO E DESCRIÇÃO DA NECESSIDADE DA CONTRATAÇÃO", True, 40),
            ("solucao", "DESCRIÇÃO DA SOLUÇÃO COMO UM TODO CONSIDERADO O CICLO DE VIDA DO OBJETO",
             True, 40),
            ("requisitos", "REQUISITOS DA CONTRATAÇÃO", True, 40),
            ("execucao", "MODELO DE EXECUÇÃO DO OBJETO", True, 40),
            ("gestao", "MODELO DE GESTÃO DO CONTRATO", True, 40),
            ("sancoes", "INFRAÇÕES E SANÇÕES ADMINISTRATIVAS", True, 40),
            ("pagamento", "CRITÉRIOS DE MEDIÇÃO E DE PAGAMENTO", True, 40),
            ("selecao", "FORMA E CRITÉRIOS DE SELEÇÃO DO FORNECEDOR E FORMA DE FORNECIMENTO",
             True, 40),
            ("valor", "ESTIMATIVAS DO VALOR DA CONTRATAÇÃO", True, 40),
            ("orcamento", "ADEQUAÇÃO ORÇAMENTÁRIA", True, 20),
            ("disposicoes", "DISPOSIÇÕES FINAIS", True, 20),
        ],
    },
}

# Chaves que existiam antes e agora têm lugar certo no modelo da AGU: em vez de
# "seção desconhecida", o erro diz onde o texto entra.
REALOCADAS = {
    "tr": {
        "garantia": "garantia, manutenção e assistência técnica é subtítulo do MODELO DE EXECUÇÃO "
                    "DO OBJETO no modelo da AGU: mova o texto para a seção 'execucao'",
        "obrigacoes": "obrigações da contratante e da contratada ficam no anexo (minuta de contrato "
                      "ou instrumento substitutivo), não no corpo do TR",
    },
}

LIMITE_CAMPO = 4000          # ~limite dos campos de justificativa no Compras.gov
PRIORIDADES = {"baixo", "baixa", "medio", "media", "alto", "alta"}

# marcas recorrentes nos processos da OM (sem termos ambíguos: HP, 3M, Coral, Tigre)
MARCAS_CONHECIDAS = (
    "intelbras", "hikvision", "tp-link", "tplink", "furukawa", "tramontina",
    "stanley", "bosch", "makita", "dewalt", "suvinil", "sherwin-williams",
    "legrand", "schneider", "siemens", "weg", "fluke", "ubiquiti", "cisco",
    "mikrotik", "vonder", "gedore", "epson", "lenovo", "dell", "pial",
)
_RE_MARCA = re.compile(
    r"\b(?:" + "|".join(re.escape(m) for m in MARCAS_CONHECIDAS) + r")\b"
    r"|\bref(?:er[êe]ncia)?\.?\s*:"
    r"|\bmarca\s+(?-i:[A-Z0-9])",
    re.I,
)
_RE_EQUIV = re.compile(r"equivalente|similar|superior", re.I)
_RE_FRASE = re.compile(r"(?<=[.;!?])\s+|\n+")
_RE_TABELA = re.compile(r"^[^\n]*\|[^\n]*\|[^\n]*$|\t", re.M)
# case-sensitive de propósito: "todo" (pt) não é marcador; TODO/TBD/XXX são
_RE_PLACEHOLDER = re.compile(r"\[\s*(?i:preencher|n[uú]mero|data|nome)|\bTBD\b|\bXXX+\b|\bTODO\b")


# ─── HELPERS ─────────────────────────────────────────────────────────────────
def _p(nivel, secao, msg):
    return {"nivel": nivel, "secao": secao, "msg": msg}


def _sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFKD", str(s or ""))
                   if not unicodedata.combining(c))


def _num(x):
    """float de célula/JSON; None se vazio ou não numérico. Aceita '1.234,56'."""
    if x is None or isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip().replace("R$", "").strip()
    if not s:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _br(v):
    """1234.5 -> '1.234,50'"""
    return f"{float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _brl(v):
    return "R$ " + _br(v)


def cabecalho(doc):
    """Cabeçalho do documento com os defaults da OM para campos ausentes/vazios."""
    proprios = {k: v for k, v in (doc.get("cabecalho") or {}).items() if v not in (None, "")}
    return {**CMASM, **proprios}


# ─── VALIDAÇÃO ───────────────────────────────────────────────────────────────
def validar(doc, estrito=False, total_anexo=None):
    """
    Confere o conteúdo contra a estrutura normativa. Retorna lista de
    pendências {nivel: 'ERRO'|'AVISO', secao, msg}. Lista vazia = pronto.
    total_anexo: soma dos itens (qtd x valor unitário) para conferir valor_total.
    """
    tipo = doc.get("tipo")
    if tipo not in ESTRUTURA:
        return [_p("ERRO", "tipo", f"tipo deve ser um de {sorted(ESTRUTURA)} (recebido: {tipo!r})")]
    est = ESTRUTURA[tipo]
    secoes = doc.get("secoes") or {}
    pend = []

    conhecidas = {s[0] for s in est["secoes"]}
    realocadas = REALOCADAS.get(tipo, {})
    for k in sorted(set(secoes) - conhecidas):
        pend.append(_p("ERRO", k, realocadas.get(
            k, f"seção desconhecida para {tipo.upper()}: confira o nome da chave")))

    for k, titulo, obrig, minimo in est["secoes"]:
        txt = str(secoes.get(k) or "").strip()
        if len(txt) < minimo:
            if obrig:
                pend.append(_p("ERRO", k, f"seção obrigatória ausente ou incompleta: {titulo}"))
            elif tipo == "etp":
                pend.append(_p("AVISO", k, f"seção ausente: {titulo}. Justificar a não aplicação "
                                           "(Lei 14.133, art. 18, §2º)"))
            else:
                pend.append(_p("AVISO", k, f"seção ausente: {titulo}"))
            continue
        if len(txt) > LIMITE_CAMPO:
            pend.append(_p("AVISO", k, f"{len(txt)} caracteres: pode exceder o limite do campo "
                                       f"no sistema (~{LIMITE_CAMPO})"))
        pend += _checar_texto(tipo, k, txt, estrito)

    for campo, valor in (doc.get("cabecalho") or {}).items():
        pend += _checar_placeholder(f"cabecalho.{campo}", str(valor or ""), estrito)

    if tipo == "dfd":
        pr = _sem_acento(str(secoes.get("prioridade") or "")).strip().lower()
        palavras = re.findall(r"[a-z]+", pr)
        if pr and (not palavras or palavras[0] not in PRIORIDADES):
            pend.append(_p("ERRO", "prioridade", "grau de prioridade deve ser Baixo, Médio ou Alto "
                                                 "(Decreto 10.947/2022, art. 8º, VI)"))

    if total_anexo is not None:
        vt = _num(doc.get("valor_total"))
        if vt is None:
            pend.append(_p("AVISO", "valor_total", "valor_total não informado: não foi possível "
                                                   "conferir com a soma dos itens"))
        elif abs(vt - total_anexo) > 0.01:
            pend.append(_p("ERRO", "valor_total", f"valor_total {_brl(vt)} difere da soma dos itens "
                                                  f"{_brl(total_anexo)}"))
    return pend


def _checar_texto(tipo, secao, txt, estrito):
    pend = []
    for frase in _RE_FRASE.split(txt):
        if _RE_MARCA.search(frase) and not _RE_EQUIV.search(frase):
            pend.append(_p("ERRO", secao, "marca ou referência sem 'ou equivalente' "
                                          f"(Lei 14.133, art. 41, I): \"{frase.strip()[:80]}\""))
    if _RE_TABELA.search(txt):
        pend.append(_p("ERRO" if tipo == "tr" else "AVISO", secao,
                       "tabela no corpo do texto: itens vão no Anexo I; o sistema não preserva tabelas"))
    pend += _checar_placeholder(secao, txt, estrito)
    return pend


def _checar_placeholder(secao, txt, estrito):
    m = _RE_PLACEHOLDER.search(txt or "")
    if not m:
        return []
    return [_p("ERRO" if estrito else "AVISO", secao, f"marcador pendente: {m.group(0)}")]


# ─── TEXTO PURO (Compras.gov) ────────────────────────────────────────────────
# Ordem importa: "°C" antes de "°". Ordinal "º" (nº, 9º) é preservado.
SIMBOLOS = [
    ("**", ""),
    ("×", "x"), ("≥", ">="), ("≤", "<="), ("±", "+/-"),
    ("→", "->"), ("←", "<-"), ("−", "-"), ("–", "-"), ("—", "-"),
    ("“", '"'), ("”", '"'), ("‘", "'"), ("’", "'"),
    ("•", "-"), ("●", "-"), ("▪", "-"), ("◦", "-"), ("…", "..."),
    ("°C", " graus C"), ("°", " graus"), ("Ω", " ohm"), ("µ", "u"), ("μ", "u"),
    ("²", "2"), ("³", "3"), ("®", ""), ("©", ""), ("™", ""),
    (" ", " "),
]


def texto_puro(s):
    """Texto sem formatação nem símbolos que o Compras.gov corrompe (normas.md)."""
    if not s:
        return ""
    s = unicodedata.normalize("NFC", str(s)).replace("\r\n", "\n")
    for a, b in SIMBOLOS:
        s = s.replace(a, b)
    s = re.sub(r"[ \t]+\n", "\n", s)
    s = re.sub(r"\n[ \t]+", "\n", s)
    s = re.sub(r"[ ]{2,}", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def simbolos_trocados(s):
    """Símbolos de SIMBOLOS presentes em s (para informar o usuário)."""
    s = s or ""
    return [a for a, _ in SIMBOLOS if a in s and a.strip()]


# ─── SAÍDA: BLOCOS DE TEXTO POR CAMPO ────────────────────────────────────────
AVISO_RASCUNHO = "RASCUNHO - REVISAR ANTES DE INSERIR NO SISTEMA"


def _secoes_presentes(doc):
    """[(número do campo, chave, título, texto puro)] das seções preenchidas."""
    est = ESTRUTURA[doc["tipo"]]
    secoes = doc.get("secoes") or {}
    saida = []
    for n, (k, titulo, _obrig, _min) in enumerate(est["secoes"], 1 + est.get("offset", 0)):
        txt = texto_puro(secoes.get(k))
        if txt:
            saida.append((n, k, titulo, txt))
    return saida


def blocos_txt(doc):
    """Um bloco '=== n TÍTULO ===' por campo, na ordem do sistema, em texto puro."""
    est = ESTRUTURA[doc["tipo"]]
    cab = cabecalho(doc)
    linhas = [AVISO_RASCUNHO, "", f"{est['titulo']} - {cab['sigla']} (UASG {cab['uasg']})"]
    if cab.get("objeto"):
        linhas.append(f"Objeto: {texto_puro(cab['objeto'])}")
    linhas.append("")
    for n, _k, titulo, txt in _secoes_presentes(doc):
        linhas += [f"=== {n} {titulo} ===", txt, ""]
    return "\n".join(linhas).rstrip() + "\n"


# ─── SAÍDA: .DOCX ────────────────────────────────────────────────────────────
# python-docx é opcional: validação e blocos de texto funcionam sem ela.
try:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt
except ImportError:  # pragma: no cover
    Document = None

FONTE, TAMANHO = "Arial", 12


def _run(p, texto, bold=False):
    """Run em Arial 12, cor automática (explícito em cada run: o texto é copiado)."""
    r = p.add_run(texto)
    r.bold = True if bold else None
    r.font.name = FONTE
    r.font.size = Pt(TAMANHO)
    r._element.rPr.rFonts.set(qn("w:eastAsia"), FONTE)
    return r


def gerar_docx(doc, caminho, arquivo_anexo=None):
    """Documento para arquivo/assinatura: Arial 12, margens 2 cm, sem cores."""
    if Document is None:
        raise SystemExit("python-docx não instalado: .venv/bin/pip install python-docx")
    est = ESTRUTURA[doc["tipo"]]
    cab = cabecalho(doc)
    d = Document()

    normal = d.styles["Normal"]
    normal.font.name = FONTE
    normal.font.size = Pt(TAMANHO)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONTE)

    for s in d.sections:
        s.top_margin = s.bottom_margin = s.left_margin = s.right_margin = Cm(2)
        _run(s.header.paragraphs[0], f"RASCUNHO PARA REVISÃO - {est['titulo']}", bold=True)

    def par(texto="", bold=False, centro=False):
        p = d.add_paragraph()
        _run(p, texto, bold)
        if centro:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        return p

    par(cab["om"].upper(), bold=True, centro=True)
    par(f"UASG {cab['uasg']}", centro=True)
    par()
    par(est["titulo"], bold=True, centro=True)
    if cab.get("objeto"):
        par(texto_puro(cab["objeto"]), centro=True)
    par()

    identificacao = [
        ("Órgão", cab["om"]), ("Sigla", cab["sigla"]), ("UASG", cab["uasg"]),
        ("Modalidade", cab.get("modalidade", "")),
        ("Processo administrativo", cab.get("processo", "")),
        ("Item no PCA", cab.get("item_pca", "")),
        ("Elaborado por", cab.get("elaborado_por", "")),
        ("Data", cab.get("data", "")),
    ]
    tabela = d.add_table(rows=0, cols=2)
    tabela.style = "Table Grid"
    for rotulo, valor in identificacao:
        c1, c2 = tabela.add_row().cells
        _run(c1.paragraphs[0], rotulo, bold=True)
        _run(c2.paragraphs[0], texto_puro(valor))
    par()

    for n, _k, titulo, txt in _secoes_presentes(doc):
        par(f"{n}. {titulo}", bold=True)
        for bloco in re.split(r"\n\s*\n", txt):
            par(bloco)

    if doc["tipo"] == "tr":
        par(f"{len(est['secoes']) + 1}. ANEXOS", bold=True)
        par("Anexo I - Relação de itens, quantitativos e valores estimados "
            f"(arquivo {arquivo_anexo or 'TR_AnexoI.xlsx'}).")

    par()
    par(f"{cab['cidade']}, {cab.get('data') or '____ de ____________ de ______'}.", centro=True)
    par()
    par("_______________________________________", centro=True)
    par(cab.get("elaborado_por") or "Responsável pela elaboração", centro=True)
    d.save(str(caminho))
    return caminho


# ─── ANEXO I (TR) ────────────────────────────────────────────────────────────
def _unit(v):
    """Preço unitário com 2 casas, arredondamento comercial (1,255 -> 1,26)."""
    from decimal import Decimal, ROUND_HALF_UP
    return float(Decimal(str(v)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _qtd(v):
    return int(v) if float(v).is_integer() else v


def _norm_hdr(s):
    return re.sub(r"\s+", " ", _sem_acento(s).upper()).strip()


def ler_planilha(caminho):
    """
    Itens da aba PROCESSO gerada por srp_main.gerar_planilha. Colunas achadas
    pelo nome do cabeçalho. valor_unit = V.UNIT.TR (se houver valor calculado
    em cache) > MED.PNCP > TETO; None quando nada disso existe.
    """
    from openpyxl import load_workbook
    wb = load_workbook(caminho, data_only=True)
    if "PROCESSO" not in wb.sheetnames:
        raise ValueError(f"{caminho}: aba PROCESSO não encontrada")
    ws = wb["PROCESSO"]

    hdr_linha, cols = None, {}
    for r in range(1, 11):
        nomes = {_norm_hdr(c.value): c.column for c in ws[r] if c.value is not None}
        if "CATMAT" in nomes:
            hdr_linha, cols = r, nomes
            break
    if not hdr_linha:
        raise ValueError(f"{caminho}: cabeçalho com CATMAT não encontrado na aba PROCESSO")

    def col(exatos=(), prefixo=None):
        for n in exatos:
            if n in cols:
                return cols[n]
        if prefixo:
            for n, i in cols.items():
                if n.startswith(prefixo):
                    return i
        return None

    idx = {
        "num": col(("NO", "N", "Nº", "ITEM")) or 1,
        "catmat": col(("CATMAT",)),
        "qtd": col(("QTD", "QUANTIDADE")),
        "un": col(("UN", "UNIDADE")),
        "desc": col(prefixo="DESCRICAO"),
        "teto": col(prefixo="TETO"),
        "med": col(prefixo="MED"),
        "vunit": col(("V.UNIT.TR",)),
    }
    itens = []
    for row in ws.iter_rows(min_row=hdr_linha + 1):
        def v(k):
            return row[idx[k] - 1].value if idx[k] else None
        if not v("catmat") and not v("desc"):
            continue                       # linha vazia ou de total
        valor = _num(v("vunit")) or _num(v("med")) or _num(v("teto"))
        itens.append({
            "num": int(_num(v("num")) or len(itens) + 1),
            "catmat": str(v("catmat") or ""),
            "descricao": str(v("desc") or ""),
            "un": str(v("un") or ""),
            "qtd": _num(v("qtd")),
            "valor_unit": valor,
        })
    return itens


def total_itens(itens):
    """Soma de quantidade x unitário (2 casas), igual à exibida no Anexo I."""
    return round(sum(round(i["qtd"] * _unit(i["valor_unit"]), 2) for i in itens), 2)


ANEXO_CAB = ["ITEM", "CATMAT", "DESCRIÇÃO", "UNIDADE", "QUANTIDADE",
             "VALOR UNITÁRIO (R$)", "VALOR TOTAL (R$)"]


def anexo_i(itens, pasta):
    """Grava TR_AnexoI.xlsx e .csv (pt-BR). Retorna (xlsx, csv, total)."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, Side

    pasta = Path(pasta)
    linhas = []
    for i in itens:
        unit = _unit(i["valor_unit"])
        linhas.append((i["num"], i["catmat"], texto_puro(i["descricao"]), i["un"],
                       _qtd(i["qtd"]), unit, round(i["qtd"] * unit, 2)))
    total = total_itens(itens)

    wb = Workbook()
    ws = wb.active
    ws.title = "ANEXO I"
    ws.append(["ANEXO I DO TERMO DE REFERÊNCIA - RELAÇÃO DE ITENS"])
    ws.append([])
    ws.append(ANEXO_CAB)
    for l in linhas:
        ws.append(list(l))
    ws.append(["VALOR TOTAL ESTIMADO", None, None, None, None, None, total])

    fonte, negrito = Font(name=FONTE, size=TAMANHO), Font(name=FONTE, size=TAMANHO, bold=True)
    lado = Side(style="thin", color="000000")
    borda = Border(left=lado, right=lado, top=lado, bottom=lado)
    ultima = ws.max_row
    for row in ws.iter_rows():
        for c in row:
            c.font = negrito if c.row in (1, 3, ultima) else fonte
            if c.row >= 3:
                c.border = borda
                c.alignment = Alignment(wrap_text=True, vertical="top")
            if c.column in (6, 7) and c.row > 3:
                c.number_format = "#,##0.00"
    for letra, largura in zip("ABCDEFG", (7, 10, 64, 13, 15, 16, 16)):
        ws.column_dimensions[letra].width = largura
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=7)
    ws.merge_cells(start_row=ultima, start_column=1, end_row=ultima, end_column=6)
    ws.cell(ultima, 1).alignment = Alignment(horizontal="right", vertical="top")
    # impressão: paisagem, 1 página de largura, cabeçalho repetido
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = "3:3"
    xlsx = pasta / "TR_AnexoI.xlsx"
    wb.save(xlsx)

    csvp = pasta / "TR_AnexoI.csv"
    with open(csvp, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(ANEXO_CAB)
        for num, catmat, desc, un, qtd, unit, tot in linhas:
            w.writerow([num, catmat, desc, un, str(qtd).replace(".", ","), _br(unit), _br(tot)])
        w.writerow(["VALOR TOTAL ESTIMADO", "", "", "", "", "", _br(total)])
    return xlsx, csvp, total


# ─── CLI ─────────────────────────────────────────────────────────────────────
def carregar(caminho):
    try:
        dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise SystemExit(f"JSON inválido em {caminho}: linha {e.lineno}, coluna {e.colno}: {e.msg}")
    if not isinstance(dados, dict):
        raise SystemExit(f"{caminho}: o conteúdo deve ser um objeto JSON")
    return dados


def _item(i, n):
    return {
        "num": int(_num(i.get("num")) or n),
        "catmat": str(i.get("catmat") or ""),
        "descricao": str(i.get("descricao") or ""),
        "un": str(i.get("un") or ""),
        "qtd": _num(i.get("qtd")),
        "valor_unit": _num(i.get("valor_unit")),
    }


def _validar_itens(itens):
    pend = []
    for i in itens:
        if not i["qtd"] or i["qtd"] <= 0:
            pend.append(_p("ERRO", f"item {i['num']}", "item sem quantidade"))
        if not i["valor_unit"] or i["valor_unit"] <= 0:
            pend.append(_p("ERRO", f"item {i['num']}", "item sem preço: concluir a pesquisa antes do documento"))
        if not i["descricao"].strip():
            pend.append(_p("ERRO", f"item {i['num']}", "item sem descrição"))
    return pend


def _imprimir(pend, trocas):
    for p in sorted(pend, key=lambda p: p["nivel"] != "ERRO"):
        print(f"[{p['nivel']}] {p['secao']}: {p['msg']}", file=sys.stderr)
    if trocas:
        print("Símbolos convertidos para texto puro: " + " ".join(trocas), file=sys.stderr)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Valida e gera DFD/ETP/TR (texto por campo + .docx + Anexo I) a partir de JSON.")
    ap.add_argument("tipo", choices=sorted(ESTRUTURA))
    ap.add_argument("conteudo", help="JSON redigido (ver references/conteudo-json.md)")
    ap.add_argument("--planilha", help="xlsx do srp_main (aba PROCESSO) para o Anexo I")
    ap.add_argument("--saida", help="pasta de saída (padrão: pasta do JSON)")
    ap.add_argument("--estrito", action="store_true", help="marcadores pendentes viram ERRO")
    a = ap.parse_args(argv)

    doc = carregar(a.conteudo)
    doc.setdefault("tipo", a.tipo)
    pend = []
    if doc["tipo"] != a.tipo:
        pend.append(_p("ERRO", "tipo", f"o JSON é {doc['tipo']!r}, mas o comando pediu {a.tipo!r}"))
        _imprimir(pend, [])
        print("Nada gerado: corrija os ERROS acima.", file=sys.stderr)
        return 1

    itens = [_item(i, n) for n, i in enumerate(doc.get("itens") or [], 1)]
    if a.planilha:
        # a planilha do processo é a fonte atualizada da pesquisa de preços
        if itens:
            pend.append(_p("AVISO", "itens", "--planilha informada: itens do JSON ignorados"))
        itens = ler_planilha(a.planilha)
    total = None
    if itens:
        erros_itens = _validar_itens(itens)
        pend += erros_itens
        if not erros_itens:
            total = total_itens(itens)
    elif a.tipo == "tr":
        pend.append(_p("ERRO", "itens", "TR sem itens: informe 'itens' no JSON ou --planilha "
                                        "(Anexo I obrigatório)"))
    if Document is None:
        pend.append(_p("ERRO", "ambiente", "python-docx não instalado: .venv/bin/pip install python-docx"))
    pend += validar(doc, a.estrito, total)
    _imprimir(pend, simbolos_trocados(json.dumps(doc.get("secoes"), ensure_ascii=False)))
    if any(p["nivel"] == "ERRO" for p in pend):
        print("Nada gerado: corrija os ERROS acima.", file=sys.stderr)
        return 1

    pasta = Path(a.saida) if a.saida else Path(a.conteudo).resolve().parent
    pasta.mkdir(parents=True, exist_ok=True)
    pref = a.tipo.upper()
    gerados = []
    txt = pasta / f"{pref}_campos.txt"
    txt.write_text(blocos_txt(doc), encoding="utf-8")
    gerados.append(txt)
    nome_anexo = None
    if a.tipo == "tr":
        xlsx, csvp, _ = anexo_i(itens, pasta)
        gerados += [xlsx, csvp]
        nome_anexo = xlsx.name
    gerados.append(gerar_docx(doc, pasta / f"{pref}.docx", nome_anexo))

    for g in gerados:
        print(f"OK {g}")
    avisos = sum(p["nivel"] == "AVISO" for p in pend)
    if avisos:
        print(f"{avisos} aviso(s): revisar antes de inserir no sistema.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
