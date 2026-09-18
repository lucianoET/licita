"""Ida e volta: o usuário edita a planilha e o script relê sem distorcer."""
import pytest

openpyxl = pytest.importorskip("openpyxl")

import mcp_processo as mp


@pytest.fixture
def arquivo(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 2, "entrada": "fita isolante"},
                            {"qtd_sol": 5, "entrada": "parafuso m6 inox"}],
                 processo={"nup": "63125.000484/2026-48"})
    return str(arq)


def _editar(arq, linha, chave, valor):
    wb = openpyxl.load_workbook(arq)
    ws = wb["ITENS"]
    ws.cell(linha, mp.IDX[chave], valor)
    wb.save(arq)


def test_le_itens_e_processo(arquivo):
    dados = mp.ler_mcp(arquivo)
    assert dados["processo"]["nup"] == "63125.000484/2026-48"
    assert [i["num"] for i in dados["itens"]] == [1, 2]


def test_edicao_do_usuario_volta_na_leitura(arquivo):
    _editar(arquivo, 2, "qtd", 7)
    _editar(arquivo, 2, "desc_tr", "FITA ISOLANTE 19MM X 20M, ANTICHAMA, CLASSE A")
    assert mp.ler_mcp(arquivo)["itens"][0]["qtd"] == 7
    assert "ANTICHAMA" in mp.ler_mcp(arquivo)["itens"][0]["desc_tr"]


def test_preco_em_texto_no_formato_brasileiro(arquivo):
    _editar(arquivo, 2, "preco_web", "R$ 1.234,56")
    assert mp.ler_mcp(arquivo)["itens"][0]["preco_web"] == 1234.56


def test_alvo_e_recalculado_na_leitura_nao_lido_da_formula(arquivo):
    """openpyxl devolve None para fórmula nunca aberta no Excel: o alvo é calculado."""
    _editar(arquivo, 2, "preco_web", 10.0)
    _editar(arquivo, 2, "overprice", 50)
    assert mp.ler_mcp(arquivo)["itens"][0]["alvo"] == 15.0


def test_alvo_literal_sem_preco_web_e_preservado(arquivo):
    wb = openpyxl.load_workbook(arquivo)
    ws = wb["ITENS"]
    ws.cell(2, mp.IDX["preco_web"], None)
    ws.cell(2, mp.IDX["alvo"], 42.0)
    wb.save(arquivo)
    assert mp.ler_mcp(arquivo)["itens"][0]["alvo"] == 42.0


def test_linha_de_grupo_nao_vira_item(arquivo):
    wb = openpyxl.load_workbook(arquivo)
    ws = wb["ITENS"]
    ws.insert_rows(2)
    ws.cell(2, 1, "\u25b6 MATERIAL ELÉTRICO")
    wb.save(arquivo)
    itens = mp.ler_mcp(arquivo)["itens"]
    assert len(itens) == 2
    assert itens[0]["grupo"] == "MATERIAL ELÉTRICO"


def test_linha_em_branco_no_meio_e_ignorada(arquivo):
    wb = openpyxl.load_workbook(arquivo)
    ws = wb["ITENS"]
    ws.insert_rows(3)
    wb.save(arquivo)
    assert len(mp.ler_mcp(arquivo)["itens"]) == 2
