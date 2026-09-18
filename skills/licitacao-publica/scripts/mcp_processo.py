#!/usr/bin/env python3
"""
mcp_processo.py — Mapa Comparativo de Preços (MCP) de um processo.

Um .xlsx por processo, três abas:
  ITENS    — o mapa que o usuário edita e aprova
  PROCESSO — NUP, CPF, objeto, datas e o estado (RASCUNHO/APROVADO/PESQUISADO)
  FONTES   — trilha de auditoria da IN 65/2021 (preenchida na etapa da pesquisa)

Regra que o módulo existe para garantir: a DESCRIÇÃO (TR) é do usuário; a etapa da
pesquisa só escreve CATMAT, MEDIANA e a aba FONTES. Ver
docs/superpowers/specs/2026-09-18-mcp-preco-alvo-design.md
"""
import argparse, datetime, hashlib, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import srp_main as sm                                   # noqa: E402
import precos_abertos as pa                             # noqa: E402

from openpyxl import Workbook, load_workbook            # noqa: E402
from openpyxl.styles import Alignment, Border, Font, Side  # noqa: E402
from openpyxl.utils import get_column_letter            # noqa: E402

FONTE_PADRAO, TAMANHO_PADRAO = "Arial", 12
F = Font(name=FONTE_PADRAO, size=TAMANHO_PADRAO, color="000000")
FB = Font(name=FONTE_PADRAO, size=TAMANHO_PADRAO, bold=True, color="000000")
_b = Side(style="thin", color="000000")
BORDA = Border(left=_b, right=_b, top=_b, bottom=_b)
QUEBRA = Alignment(wrap_text=True, vertical="top")
FMT_R = 'R$ #,##0.00'
FMT_P = '0.0%'
MARCA_GRUPO = "▶"

# (chave, título, largura, formato)
COLUNAS = [
    ("num", "Nº", 6, None),
    ("desc_pedido", "DESCRIÇÃO (PEDIDO)", 38, None),
    ("desc_tr", "DESCRIÇÃO (TR)", 50, None),
    ("un", "UN", 8, None),
    ("qtd", "QTD", 8, None),
    ("preco_web", "PREÇO WEB (R$)", 14, FMT_R),
    ("loja", "LOJA", 18, None),
    ("link", "LINK", 40, None),
    ("data_web", "DATA WEB", 12, None),
    ("overprice", "OVERPRICE (%)", 13, None),
    ("motivo", "MOTIVO", 24, None),
    ("alvo", "PREÇO-ALVO (R$)", 15, FMT_R),
    ("un_otm", "UN OTIM.", 10, None),
    ("qtd_otm", "QTD OTIM.", 10, None),
    ("catmat", "CATMAT", 10, None),
    ("mediana", "MEDIANA (R$)", 14, FMT_R),
    ("delta", "Δ% ALVO", 10, FMT_P),
    ("status", "STATUS", 16, None),
    ("obs", "OBS", 30, None),
]
IDX = {chave: i + 1 for i, (chave, *_r) in enumerate(COLUNAS)}
LINHA_CABECALHO = 1
OVERPRICE_PADRAO = 30


def _cel(ws, linha, col, valor, negrito=False, fmt=None):
    c = ws.cell(linha, col, valor)
    c.font = FB if negrito else F
    c.border = BORDA
    c.alignment = QUEBRA
    if fmt:
        c.number_format = fmt
    return c


def _aba_itens(wb, processados):
    ws = wb.create_sheet("ITENS")
    for chave, titulo, largura, _fmt in COLUNAS:
        _cel(ws, LINHA_CABECALHO, IDX[chave], titulo, negrito=True)
        ws.column_dimensions[get_column_letter(IDX[chave])].width = largura
    linha = LINHA_CABECALHO + 1
    for p in processados:
        _escrever_item(ws, linha, p)
        linha += 1
    ws.freeze_panes = f"A{LINHA_CABECALHO + 1}"
    return ws


def _escrever_item(ws, linha, p):
    valores = {
        "num": p["num"],
        "desc_pedido": p.get("entrada_original") or p.get("produto"),
        "desc_tr": p.get("desc_tecnica"),
        "un": p.get("un"),
        "qtd": p.get("qtd"),
        "preco_web": p.get("vmerc"),
        "overprice": OVERPRICE_PADRAO,
        "un_otm": p.get("un"),
        "qtd_otm": p.get("qtd_otm"),
        "obs": p.get("obs"),
    }
    for chave, _titulo, _largura, fmt in COLUNAS:
        _cel(ws, linha, IDX[chave], valores.get(chave), fmt=fmt)
    _formula_alvo(ws, linha)
    _formula_delta(ws, linha)


def _formula_alvo(ws, linha):
    """Alvo = preço web x (1 + overprice%). Fórmula viva: mexeu no overprice, recalcula."""
    web = f"{get_column_letter(IDX['preco_web'])}{linha}"
    over = f"{get_column_letter(IDX['overprice'])}{linha}"
    c = ws.cell(linha, IDX["alvo"])
    c.value = f'=IF({web}="","",{web}*(1+{over}/100))'
    c.number_format = FMT_R


def _formula_delta(ws, linha):
    alvo = f"{get_column_letter(IDX['alvo'])}{linha}"
    med = f"{get_column_letter(IDX['mediana'])}{linha}"
    c = ws.cell(linha, IDX["delta"])
    c.value = f'=IF(OR({med}="",{alvo}=""),"",{med}/{alvo}-1)'
    c.number_format = FMT_P


# campos da aba PROCESSO: (rótulo, chave, valor padrão)
CAMPOS_PROCESSO = [
    ("NUP", "nup", ""),
    ("OBJETO", "objeto", ""),
    ("TIPO", "tipo", "SRP"),
    ("MODALIDADE", "modalidade", "Pregão eletrônico"),
    ("SETOR REQUISITANTE", "setor", ""),
    ("RESPONSÁVEL", "responsavel", ""),
    ("CPF COMPARTILHAMENTO", "cpf", ""),
    ("ITEM DO PCA", "item_pca", ""),
    ("OM", "om", None),                 # None = vem do CMASM
    ("UASG", "uasg", None),
    ("LOCAL DE ENTREGA", "local_entrega", None),
    ("FORO", "foro", None),
    ("STATUS", "status", "RASCUNHO"),
    ("APROVADO EM", "aprovado_em", ""),
    ("ASSINATURA ITENS", "assinatura_itens", ""),
]
PADROES_OM = {"om": "Centro de Mísseis e Armas Submarinas Almirante Luiz Antonio Pinto de Neves",
              "uasg": "744030",
              "local_entrega": "Ilha do Engenho, s/nº, Porto Velho, São Gonçalo/RJ, "
                               "de segunda a sexta-feira, das 9h às 15h",
              "foro": "Justiça Federal, Seção Judiciária do Rio de Janeiro"}


def _aba_processo(wb, processo):
    ws = wb.create_sheet("PROCESSO")
    ws.column_dimensions["A"].width = 26
    ws.column_dimensions["B"].width = 70
    for i, (rotulo, chave, padrao) in enumerate(CAMPOS_PROCESSO, 1):
        valor = processo.get(chave)
        if valor in (None, ""):
            valor = PADROES_OM.get(chave, padrao if padrao is not None else "")
        _cel(ws, i, 1, rotulo, negrito=True)
        _cel(ws, i, 2, valor)
    return ws


def criar_mcp(caminho, itens_brutos, processo=None):
    """Cria o MCP a partir do pedido. itens_brutos: [{qtd_sol, entrada}]."""
    processados = sm.processar_pedido(sm.ler_pedido_lista(itens_brutos))
    wb = Workbook()
    wb.remove(wb.active)
    _aba_itens(wb, processados)
    _aba_processo(wb, processo or {})
    wb.create_sheet("FONTES")
    wb.save(caminho)
    return caminho
