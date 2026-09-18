"""Criação do MCP: abas, colunas, linhas de grupo e formatação da OM."""
import pytest

openpyxl = pytest.importorskip("openpyxl")

import mcp_processo as mp


def test_cria_tres_abas(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 2, "entrada": "fita isolante"}])
    wb = openpyxl.load_workbook(arq)
    assert wb.sheetnames == ["ITENS", "PROCESSO", "FONTES"]


def test_cabecalho_da_aba_itens(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 2, "entrada": "fita isolante"}])
    ws = openpyxl.load_workbook(arq)["ITENS"]
    cab = [c.value for c in ws[1]]
    assert cab[:6] == ["Nº", "DESCRIÇÃO (PEDIDO)", "DESCRIÇÃO (TR)", "UN", "QTD",
                       "PREÇO WEB (R$)"]
    assert "PREÇO-ALVO (R$)" in cab and "STATUS" in cab and "LINK" in cab


def test_item_vai_para_a_primeira_linha_de_dados(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 2, "entrada": "fita isolante"}])
    ws = openpyxl.load_workbook(arq)["ITENS"]
    assert ws.cell(2, 1).value == 1
    assert "fita isolante" in str(ws.cell(2, 2).value).lower()


def test_formatacao_arial_12_preto_sem_preenchimento(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 1, "entrada": "fita isolante"}])
    wb = openpyxl.load_workbook(arq)
    for ws in wb.worksheets:
        for linha in ws.iter_rows():
            for c in linha:
                if c.value is None:
                    continue
                assert c.font.name == "Arial" and c.font.sz == 12
                rgb = getattr(c.font.color, "rgb", None) if c.font.color else None
                assert rgb in (None, "FF000000", "00000000")
                assert (c.fill.fill_type if c.fill else None) in (None, "none")


def test_aba_processo_traz_padroes_do_cmasm(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 1, "entrada": "fita isolante"}],
                 processo={"nup": "63125.000484/2026-48", "objeto": "Material elétrico"})
    ws = openpyxl.load_workbook(arq)["PROCESSO"]
    dados = {ws.cell(l, 1).value: ws.cell(l, 2).value for l in range(1, ws.max_row + 1)}
    assert dados["NUP"] == "63125.000484/2026-48"
    assert dados["OBJETO"] == "Material elétrico"
    assert dados["UASG"] == "744030"
    assert "Centro de Mísseis" in dados["OM"]
    assert dados["STATUS"] == "RASCUNHO"


def test_campos_do_processo_ficam_vazios_e_nao_inventados(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 1, "entrada": "fita isolante"}])
    ws = openpyxl.load_workbook(arq)["PROCESSO"]
    dados = {ws.cell(l, 1).value: ws.cell(l, 2).value for l in range(1, ws.max_row + 1)}
    assert dados["NUP"] in (None, "")
    assert dados["CPF COMPARTILHAMENTO"] in (None, "")
