"""
test_mcp_sincronizar.py — a volta do ciclo: a cotação escreve no MCP.

Depois da pesquisa oficial, o MCP tem que espelhar o que está no Compras.gov:
mesmo CATMAT, mesma mediana. É desse par que os documentos do processo tiram
o valor de referência.
"""
import openpyxl
import pytest

import mcp_processo as mp


@pytest.fixture
def mcp(tmp_path):
    caminho = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(caminho), [
        {"qtd_sol": 10, "entrada": "Parafuso sextavado M6"},
        {"qtd_sol": 5, "entrada": "Porca sextavada M6"},
    ], {"nup": "63000.000001/2026-11", "objeto": "carpintaria"})
    return str(caminho)


def item(caminho, num):
    """O item de número `num` como a planilha está agora."""
    return [i for i in mp.ler_mcp(caminho)["itens"] if i["num"] == num][0]


def test_sincronizar_grava_catmat_e_mediana(mcp):
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42}})
    assert item(mcp, 1)["catmat"] == "150413"
    assert item(mcp, 1)["mediana"] == 1.42


def test_sincronizar_nao_toca_na_descricao_do_usuario(mcp):
    """O CATMAT da pesquisa nunca reescreve a descrição — regra do processo."""
    antes = item(mcp, 1)["desc_tr"]
    assert antes, "fixture inútil: o item já nasceu sem descrição"
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "999999", "mediana": 9.99}})
    assert item(mcp, 1)["desc_tr"] == antes


def test_sincronizar_nao_mexe_nas_demais_colunas_do_item(mcp):
    """
    O módulo existe para garantir que a pesquisa só escreve CATMAT, MEDIANA e
    STATUS. Qtd, unidade, overprice, alvo e OBS são do usuário e da etapa do
    preço-alvo: um clique a mais aqui reescreve número que já foi aprovado.
    """
    antes = item(mcp, 1)
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42}})
    depois = item(mcp, 1)
    mexidas = {"catmat", "mediana", "status"}
    for chave in antes:
        if chave not in mexidas:
            assert depois[chave] == antes[chave], f"a coluna {chave} foi alterada"


def test_item_cotado_recebe_status_cotado(mcp):
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42}})
    assert item(mcp, 1)["status"] == mp.STATUS_COTADO


def test_item_sem_mediana_fica_pendente(mcp):
    """
    Parte de uma mediana já gravada: `_cel(..., None)` do openpyxl NÃO apaga
    célula, e sem esse passo o teste passaria sem exercitar o apagamento.
    """
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 7.77}})
    assert item(mcp, 1)["mediana"] == 7.77, "a mediana tem que existir antes de ser apagada"
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": None, "mediana": None,
                                      "obs": "nenhum CATMAT deu preço na faixa"}})
    depois = item(mcp, 1)
    assert depois["mediana"] is None
    assert depois["status"] == mp.STATUS_PENDENTE
    assert "faixa" in (depois["obs"] or "")


def test_item_fora_do_resultado_fica_como_estava(mcp):
    """
    Sincronizar parcialmente é o caso normal: o token do Compras.gov vive 600 s
    e vence no meio. O item que não entrou na rodada tem que sair dela idêntico
    — nem apagado, nem carimbado PENDENTE, que barraria a aprovação de um item
    que ninguém chegou a pesquisar.
    """
    antes = item(mcp, 2)
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42}})
    assert item(mcp, 2) == antes


def test_delta_continua_formula_viva(mcp):
    """Δ% é fórmula: gravar valor calculado congelaria a planilha."""
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42}})
    wb = openpyxl.load_workbook(mcp)
    ws = wb["ITENS"]
    linha = item(mcp, 1)["linha"]
    assert str(ws.cell(linha, mp.IDX["delta"]).value).startswith("=")


def test_numero_de_item_inexistente_e_erro_e_nao_silencio(mcp):
    with pytest.raises(ValueError) as e:
        mp.sincronizar_pesquisa(mcp, {99: {"catmat": "1", "mediana": 1.0}})
    assert "99" in str(e.value)


def test_item_inexistente_nao_grava_nada_dos_outros(mcp):
    """
    A recusa é do lote inteiro: gravar metade e estourar deixaria a planilha
    num estado que ninguém mandou criar, e a próxima rodada partiria dele.
    """
    antes = item(mcp, 1)
    with pytest.raises(ValueError):
        mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42},
                                      99: {"catmat": "1", "mediana": 1.0}})
    assert item(mcp, 1) == antes


def test_sincronizar_duas_vezes_e_idempotente(mcp):
    """
    A rodada seguinte repete os itens que a anterior já cotou (o razão é
    reentrante). Duas passadas iguais têm que deixar a mesma planilha — OBS que
    acumulasse, por exemplo, iria aos autos repetida.
    """
    resultado = {1: {"catmat": "150413", "mediana": 1.42, "obs": "mediana oficial"}}
    mp.sincronizar_pesquisa(mcp, resultado)
    primeira = item(mcp, 1)
    mp.sincronizar_pesquisa(mcp, resultado)
    assert item(mcp, 1) == primeira
    assert primeira["mediana"] == 1.42 and primeira["catmat"] == "150413"
