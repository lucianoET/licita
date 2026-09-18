"""Preço de loja e cascata para a pesquisa. Nada de rede: o buscador é injetado."""
import pytest

openpyxl = pytest.importorskip("openpyxl")

import mcp_processo as mp


@pytest.fixture
def arquivo(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 2, "entrada": "fita isolante"},
                            {"qtd_sol": 5, "entrada": "parafuso m6 inox"}])
    return str(arq)


def test_grava_preco_loja_e_link(arquivo):
    mp.aplicar_precos_web(arquivo, {1: {"preco": 12.90, "loja": "Loja X",
                                        "link": "https://loja.x/p/1",
                                        "data": "18/09/2026"}})
    item = mp.ler_mcp(arquivo)["itens"][0]
    assert item["preco_web"] == 12.90
    assert item["loja"] == "Loja X" and item["link"].startswith("https://")
    assert item["data_web"] == "18/09/2026"
    assert item["alvo"] == 16.77        # 12,90 x 1,30


def test_preco_sem_data_usa_a_data_de_hoje(arquivo):
    import datetime
    mp.aplicar_precos_web(arquivo, {1: {"preco": 10.0, "loja": "L", "link": "https://l/1"}})
    hoje = datetime.date.today().strftime("%d/%m/%Y")
    assert mp.ler_mcp(arquivo)["itens"][0]["data_web"] == hoje


def test_item_sem_preco_fica_pendente(arquivo):
    mp.aplicar_precos_web(arquivo, {1: {"preco": 10.0, "loja": "L", "link": "https://l/1"}})
    itens = mp.ler_mcp(arquivo)["itens"]
    assert itens[0]["status"] in (None, "")
    assert itens[1]["status"] == mp.STATUS_PENDENTE


def test_preco_sem_link_e_recusado(arquivo):
    with pytest.raises(ValueError, match="link"):
        mp.aplicar_precos_web(arquivo, {1: {"preco": 10.0, "loja": "L"}})


def test_sem_preco_web_a_mediana_vira_o_alvo_sem_overprice(arquivo):
    def buscador(texto, **kwargs):
        return [{"precoUnitario": p, "forma": "SISRP"} for p in (9.0, 10.0, 11.0)]

    mp.alvo_pela_pesquisa(arquivo, buscador=buscador)
    item = mp.ler_mcp(arquivo)["itens"][0]
    assert item["alvo"] == 10.0                    # mediana, sem os 30%
    assert item["status"] == mp.STATUS_ALVO_PESQUISA
    assert item["preco_web"] is None


def test_busca_usa_a_descricao_do_tr(arquivo):
    vistos = []

    def buscador(texto, **kwargs):
        vistos.append(texto)
        return []

    mp.alvo_pela_pesquisa(arquivo, buscador=buscador)
    assert any("fita" in t.lower() for t in vistos)


def test_sem_mediana_o_item_fica_pendente(arquivo):
    mp.alvo_pela_pesquisa(arquivo, buscador=lambda texto, **k: [])
    assert mp.ler_mcp(arquivo)["itens"][0]["status"] == mp.STATUS_PENDENTE


def test_item_com_preco_web_nao_e_pesquisado(arquivo):
    mp.aplicar_precos_web(arquivo, {1: {"preco": 10.0, "loja": "L", "link": "https://l/1"}})
    vistos = []
    mp.alvo_pela_pesquisa(arquivo, buscador=lambda texto, **k: vistos.append(texto) or [])
    assert all("fita" not in t.lower() for t in vistos)
