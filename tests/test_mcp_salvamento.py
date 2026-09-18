"""
Planilha aberta no LibreOffice na hora de escrever.

O caso é rotineiro: o usuário deixa o MCP aberto para conferir e manda o script
gravar. O openpyxl estoura `PermissionError: [Errno 13]` cru, que não diz ao
usuário nem qual arquivo nem o que fazer. Todo salvamento passa por um helper
que traduz o erro.
"""
import pytest

openpyxl = pytest.importorskip("openpyxl")

import mcp_processo as mp

PEDIDO = [{"qtd_sol": 2, "entrada": "fita isolante"}]


def _travar_o_save(monkeypatch):
    """Simula o arquivo aberto em outro programa (Errno 13 no save)."""
    def travado(self, *a, **k):
        raise PermissionError(13, "Permission denied")
    monkeypatch.setattr(openpyxl.Workbook, "save", travado)


def _pronto(tmp_path):
    arq = str(tmp_path / "MCP.xlsx")
    mp.criar_mcp(arq, PEDIDO)
    mp.aplicar_precos_web(arq, {1: {"preco": 10.0, "loja": "L", "link": "https://l/1"}})
    return arq


def test_criar_mcp_com_a_planilha_aberta(tmp_path, monkeypatch):
    _travar_o_save(monkeypatch)
    with pytest.raises(ValueError, match="feche a planilha"):
        mp.criar_mcp(str(tmp_path / "MCP.xlsx"), PEDIDO)


def test_aplicar_precos_web_com_a_planilha_aberta(tmp_path, monkeypatch):
    arq = str(tmp_path / "MCP.xlsx")
    mp.criar_mcp(arq, PEDIDO)
    _travar_o_save(monkeypatch)
    with pytest.raises(ValueError, match="feche a planilha"):
        mp.aplicar_precos_web(arq, {1: {"preco": 10.0, "loja": "L", "link": "https://l/1"}})


def test_alvo_pela_pesquisa_com_a_planilha_aberta(tmp_path, monkeypatch):
    arq = str(tmp_path / "MCP.xlsx")
    mp.criar_mcp(arq, PEDIDO)
    _travar_o_save(monkeypatch)
    with pytest.raises(ValueError, match="feche a planilha"):
        mp.alvo_pela_pesquisa(arq, buscador=lambda t, **k: [])


def test_aprovar_com_a_planilha_aberta(tmp_path, monkeypatch):
    arq = _pronto(tmp_path)
    _travar_o_save(monkeypatch)
    with pytest.raises(ValueError, match="feche a planilha"):
        mp.aprovar(arq)


def test_a_mensagem_nomeia_o_arquivo_e_o_programa(tmp_path, monkeypatch):
    arq = str(tmp_path / "MCP_ELETRICA_2026.xlsx")
    _travar_o_save(monkeypatch)
    with pytest.raises(ValueError) as erro:
        mp.criar_mcp(arq, PEDIDO)
    msg = str(erro.value)
    assert "MCP_ELETRICA_2026.xlsx" in msg
    assert "aberto em outro programa" in msg
    assert "Errno" not in msg


def test_cli_aprovar_com_a_planilha_aberta_sai_com_erro_claro(tmp_path, monkeypatch, capsys):
    arq = _pronto(tmp_path)
    _travar_o_save(monkeypatch)
    monkeypatch.setattr("sys.argv", ["mcp_processo.py", "--arquivo", arq, "--aprovar"])
    with pytest.raises(SystemExit) as saida:
        mp.main()
    assert saida.value.code == 1
    assert "feche a planilha" in capsys.readouterr().err
