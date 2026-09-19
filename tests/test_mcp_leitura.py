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


# ─── A planilha se defende: cabeçalho conferido antes de ler posição ─────────

def test_coluna_inserida_no_libreoffice_e_recusada(arquivo):
    """
    A leitura confia nas posições de COLUNAS. Basta o usuário inserir uma coluna
    no LibreOffice para tudo deslocar: na revisão a leitura devolveu
    preco_web=None, loja='4500' e link='Kabum' — números e lojas trocados de
    coluna, sem um aviso sequer. O cabeçalho é conferido antes de ler.
    """
    wb = openpyxl.load_workbook(arquivo)
    wb["ITENS"].insert_cols(2)
    wb.save(arquivo)

    with pytest.raises(ValueError, match="cabeçalho"):
        mp.ler_mcp(arquivo)


def test_mensagem_do_cabecalho_nomeia_a_coluna_e_o_que_fazer(arquivo):
    wb = openpyxl.load_workbook(arquivo)
    wb["ITENS"].cell(1, mp.IDX["loja"], "FORNECEDOR")
    wb.save(arquivo)

    with pytest.raises(ValueError) as erro:
        mp.ler_mcp(arquivo)
    msg = str(erro.value)
    assert "LOJA" in msg and "FORNECEDOR" in msg
    assert "não insira nem reordene colunas" in msg


def test_cabecalho_intacto_le_normalmente(arquivo):
    assert len(mp.ler_mcp(arquivo)["itens"]) == 2


def test_cabecalho_conferido_tambem_na_gravacao_do_preco(arquivo):
    """Gravar por posição num arquivo deslocado escreveria preço na coluna errada."""
    wb = openpyxl.load_workbook(arquivo)
    wb["ITENS"].insert_cols(2)
    wb.save(arquivo)

    with pytest.raises(ValueError, match="cabeçalho"):
        mp.aplicar_precos_web(arquivo, {1: {"preco": 10.0, "loja": "L",
                                            "link": "https://l/1"}})


# ─── Armadilha nº 1 da referência: fórmula não tem valor em cache ────────────

def test_leitura_pega_a_formula_do_alvo_nao_o_cache(arquivo):
    """
    `ler_mcp` abre com data_only=False de propósito: fórmula nunca aberta no Excel
    não tem valor em cache e data_only=True devolveria None para ela. O bruto da
    célula é o que entra na assinatura — é ele que distingue a fórmula viva do
    literal que o usuário digitou por cima, e essa troca tem de mudar o carimbo.
    """
    item = mp.ler_mcp(arquivo)["itens"][0]
    assert str(item["_alvo_bruto"]).startswith("="), "o alvo lido não é a fórmula"

    antes = mp.assinatura_itens(mp.ler_mcp(arquivo)["itens"])
    wb = openpyxl.load_workbook(arquivo)
    wb["ITENS"].cell(2, mp.IDX["alvo"]).value = 42.0      # literal por cima da fórmula
    wb.save(arquivo)

    assert mp.assinatura_itens(mp.ler_mcp(arquivo)["itens"]) != antes


@pytest.mark.parametrize("chave, valor", [("qtd_otm", 12), ("un_otm", "CX")])
def test_otimizacao_editada_depois_da_aprovacao_muda_o_carimbo(arquivo, chave, valor):
    """
    QTD OTIM. e UN OTIM. mandam no que é POSTado: `corpo_do_item` lhes dá
    precedência sobre QTD e UN. Fora da assinatura, o usuário podia editá-las
    depois de aprovar e a cotação sairia com outra quantidade e outra embalagem
    do que o mapa carimbado — sem `McpAlterado`, sem nova aprovação, sem nada.
    """
    antes = mp.assinatura_itens(mp.ler_mcp(arquivo)["itens"])
    _editar(arquivo, 2, chave, valor)
    assert mp.assinatura_itens(mp.ler_mcp(arquivo)["itens"]) != antes


def test_cli_com_coluna_inserida_diz_o_que_houve_em_vez_de_estourar(arquivo, monkeypatch,
                                                                    capsys):
    """O usuário chamou o relatório; a recusa do cabeçalho tem de chegar como
    mensagem, não como traceback do openpyxl no terminal."""
    wb = openpyxl.load_workbook(arquivo)
    wb["ITENS"].insert_cols(2)
    wb.save(arquivo)

    monkeypatch.setattr("sys.argv", ["mcp_processo.py", "--arquivo", arquivo])
    with pytest.raises(SystemExit) as saida:
        mp.main()
    assert saida.value.code == 1
    assert "cabeçalho" in capsys.readouterr().err
