"""
test_pesquisa_razao.py — o livro-razão da cotação.

O token do Compras.gov vive 600 s e não há rota de renovação: o ciclo é
interrompido no meio como regra, não como exceção. O razão é o que permite
retomar sem refazer nem duplicar o que já entrou no sistema do governo.
"""
import json

import pytest

import pesquisa_compras as pc


def test_caminho_do_razao_fica_ao_lado_do_mcp(tmp_path):
    mcp = tmp_path / "MCP_carpintaria_2026.xlsx"
    assert pc.caminho_do_razao(mcp).name == "MCP_carpintaria_2026.cotacao.json"
    assert pc.caminho_do_razao(mcp).parent == tmp_path


def test_abrir_cria_razao_novo_com_a_assinatura(tmp_path):
    mcp = tmp_path / "MCP.xlsx"
    razao = pc.Razao.abrir(mcp, "assin123")
    assert razao.dados["assinatura_mcp"] == "assin123"
    assert razao.dados["id_cotacao"] is None
    assert razao.dados["itens"] == {}


def test_razao_sobrevive_ao_disco(tmp_path):
    mcp = tmp_path / "MCP.xlsx"
    razao = pc.Razao.abrir(mcp, "assin123")
    razao.marcar(7, id_item=4242, etapa="itens")
    razao.dados["id_cotacao"] = 1445924
    razao.salvar()

    de_volta = pc.Razao.abrir(mcp, "assin123")
    assert de_volta.dados["id_cotacao"] == 1445924
    assert de_volta.item(7)["id_item"] == 4242
    assert de_volta.item(7)["etapa"] == "itens"


def test_razao_recusa_mcp_alterado(tmp_path):
    """
    Continuar sobre um MCP editado depois do início produz cotação que não
    corresponde ao mapa aprovado — e ninguém percebe olhando a tela.
    """
    mcp = tmp_path / "MCP.xlsx"
    pc.Razao.abrir(mcp, "assin123").salvar()
    with pytest.raises(pc.McpAlterado) as e:
        pc.Razao.abrir(mcp, "OUTRA")
    assert "assin123" in str(e.value)


def test_item_novo_nasce_com_a_forma_esperada(tmp_path):
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    item = razao.item(3)
    assert item["id_item"] is None
    assert item["catmat"] is None
    assert item["candidatos_testados"] == []
    assert item["id_fonte_manual"] is None
    assert item["composicao"] == []
    assert item["mediana"] is None
    assert item["etapa"] == pc.ETAPAS[0]


def test_marcar_preserva_o_que_ja_estava(tmp_path):
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.marcar(3, id_item=10)
    razao.marcar(3, etapa="fontes")
    assert razao.item(3)["id_item"] == 10
    assert razao.item(3)["etapa"] == "fontes"


def test_chave_do_item_e_string_no_disco_e_int_na_api(tmp_path):
    """JSON só tem chave string; usar int direto perderia o item na releitura."""
    mcp = tmp_path / "MCP.xlsx"
    razao = pc.Razao.abrir(mcp, "a")
    razao.marcar(12, id_item=99)
    razao.salvar()
    cru = json.loads((tmp_path / "MCP.cotacao.json").read_text(encoding="utf-8"))
    assert "12" in cru["itens"]
    assert pc.Razao.abrir(mcp, "a").item(12)["id_item"] == 99


def test_concluiu_compara_pela_ordem_das_etapas(tmp_path):
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.marcar(1, etapa="manual")
    assert razao.concluiu(1, "itens") is True     # já passou
    assert razao.concluiu(1, "manual") is True    # está nela
    assert razao.concluiu(1, "composto") is False # ainda não chegou
