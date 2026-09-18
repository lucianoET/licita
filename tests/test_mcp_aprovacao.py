"""O que impede aprovar, o carimbo e a detecção de alteração posterior."""
import pytest

openpyxl = pytest.importorskip("openpyxl")

import mcp_processo as mp


@pytest.fixture
def pronto(tmp_path):
    """MCP com dois itens precificados — estado em que a aprovação deve passar."""
    arq = str(tmp_path / "MCP.xlsx")
    mp.criar_mcp(arq, [{"qtd_sol": 2, "entrada": "fita isolante"},
                       {"qtd_sol": 5, "entrada": "parafuso m6 inox"}])
    mp.aplicar_precos_web(arq, {
        1: {"preco": 12.90, "loja": "L1", "link": "https://l/1"},
        2: {"preco": 50.00, "loja": "L2", "link": "https://l/2"}})
    return arq


def _editar(arq, linha, chave, valor):
    """Edita a célula como o usuário faria no LibreOffice (valor None limpa a célula)."""
    wb = openpyxl.load_workbook(arq)
    wb["ITENS"].cell(linha, mp.IDX[chave]).value = valor
    wb.save(arq)


def test_mcp_pronto_nao_tem_erro(pronto):
    assert [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"] == []


def test_item_pendente_bloqueia(pronto):
    _editar(pronto, 2, "status", mp.STATUS_PENDENTE)
    erros = [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"]
    assert any("PENDENTE" in p["msg"] for p in erros)


def test_item_sem_alvo_bloqueia(pronto):
    _editar(pronto, 2, "preco_web", None)
    erros = [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"]
    assert any("preço-alvo" in p["msg"] for p in erros)


def test_marca_sem_ou_equivalente_bloqueia(pronto):
    _editar(pronto, 2, "desc_tr", "Fita isolante marca Tramontina de 19mm")
    erros = [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"]
    assert any("equivalente" in p["msg"] for p in erros)


def test_marca_com_ou_equivalente_passa(pronto):
    _editar(pronto, 2, "desc_tr", "Fita isolante marca Tramontina de 19mm ou equivalente")
    assert [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"] == []


def test_quantidade_invalida_bloqueia(pronto):
    _editar(pronto, 2, "qtd", "algumas")
    erros = [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"]
    assert any("quantidade" in p["msg"].lower() for p in erros)


def test_descricao_do_tr_vazia_bloqueia(pronto):
    _editar(pronto, 2, "desc_tr", None)
    erros = [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"]
    assert any("descrição" in p["msg"].lower() for p in erros)
