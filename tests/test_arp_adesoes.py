"""
PRECO-04 — adesões (caronas) por item de ARP: modulo-arp/5_consultarAdesoesItem.

Limites legais conferidos por item (Lei 14.133/2021, art. 86):
  §4º cada órgão aderente: até 50% do quantitativo registrado do item
  §5º total das adesões: até o dobro (200%) do quantitativo registrado do item
"""
import pytest

import arp_abertos as aa

ADESOES = {
    ("00101/2024", "00026"): [
        {"numeroAta": "00101/2024", "unidadeGerenciadora": "744030",
         "unidadeNaoParticipante": "781402 - ESTACAO RADIO DA MARINHA_NO RIO DE JANEIRO",
         "dataAprovacaoAnalise": "2024-07-09T09:52:38", "quantidadeAprovadaAdesao": 500},
        {"numeroAta": "00101/2024", "unidadeGerenciadora": "744030",
         "unidadeNaoParticipante": "781402 - ESTACAO RADIO DA MARINHA_NO RIO DE JANEIRO",
         "dataAprovacaoAnalise": "2025-02-26T13:35:03", "quantidadeAprovadaAdesao": 600},
    ],
    ("00101/2024", "00027"): [],
}


@pytest.fixture
def api(monkeypatch):
    def falso_get(path, params, base=None):
        if "5_consultarAdesoesItem" in path:
            chave = (params["numeroAta"], params["numeroItem"])
            return {"resultado": ADESOES.get(chave, []), "paginasRestantes": 0}
        raise AssertionError("endpoint inesperado: " + path)
    monkeypatch.setattr(aa, "_get", falso_get)


def test_normaliza_adesao():
    a = aa._normalizar_adesao(ADESOES[("00101/2024", "00026")][0])
    assert a["uasg_aderente"] == "781402"
    assert a["orgao_aderente"] == "ESTACAO RADIO DA MARINHA_NO RIO DE JANEIRO"
    assert a["quantidade"] == 500
    assert a["data"] == "2024-07-09"


def test_coletar_adesoes_agrupa_por_item(api):
    itens = [{"ata": "00101/2024", "item": "00026"}, {"ata": "00101/2024", "item": "00027"}]
    mapa = aa.coletar_adesoes("744030", itens)
    assert mapa[("00101/2024", 26)]["qtd_aderida"] == 1100
    assert mapa[("00101/2024", 26)]["n_adesoes"] == 2
    assert mapa[("00101/2024", 26)]["orgaos"] == ["781402 - ESTACAO RADIO DA MARINHA_NO RIO DE JANEIRO"]
    assert mapa[("00101/2024", 27)]["qtd_aderida"] == 0


def test_adesoes_entram_na_linha_do_item(api):
    linha = {"ata": "00101/2024", "item": "00026", "qtd_homologada": 4800.0,
             "qtd_empenhada": 1100.0, "saldo": 3700.0, "valor_unit": 0.83}
    aa.aplicar_adesoes([linha], aa.coletar_adesoes("744030", [linha]))
    assert linha["qtd_aderida"] == 1100
    assert linha["n_adesoes"] == 2
    assert linha["saldo_apos_adesoes"] == 2600.0        # 3700 - 1100
    assert linha["valor_aderido"] == pytest.approx(913.0)
    assert linha["pct_aderido"] == pytest.approx(22.9, abs=0.1)   # 1100/4800
    assert linha["alertas_adesao"] == []


def test_alerta_limite_por_orgao_50pct(api, monkeypatch):
    # um único órgão aderindo a 60% do registrado: art. 86, §4º
    monkeypatch.setitem(ADESOES, ("00101/2024", "00026"),
                        [{"unidadeNaoParticipante": "781402 - ERMRJ",
                          "dataAprovacaoAnalise": "2024-07-09T09:52:38",
                          "quantidadeAprovadaAdesao": 600}])
    linha = {"ata": "00101/2024", "item": "00026", "qtd_homologada": 1000.0,
             "qtd_empenhada": 0.0, "saldo": 1000.0, "valor_unit": 1.0}
    aa.aplicar_adesoes([linha], aa.coletar_adesoes("744030", [linha]))
    assert any("50%" in a and "781402" in a for a in linha["alertas_adesao"])


def test_alerta_limite_total_dobro(api, monkeypatch):
    monkeypatch.setitem(ADESOES, ("00101/2024", "00026"), [
        {"unidadeNaoParticipante": "111111 - A", "dataAprovacaoAnalise": "2024-07-09T09:52:38",
         "quantidadeAprovadaAdesao": 450},
        {"unidadeNaoParticipante": "222222 - B", "dataAprovacaoAnalise": "2024-08-09T09:52:38",
         "quantidadeAprovadaAdesao": 450},
        {"unidadeNaoParticipante": "333333 - C", "dataAprovacaoAnalise": "2024-09-09T09:52:38",
         "quantidadeAprovadaAdesao": 450},
        {"unidadeNaoParticipante": "444444 - D", "dataAprovacaoAnalise": "2024-10-09T09:52:38",
         "quantidadeAprovadaAdesao": 450},
        {"unidadeNaoParticipante": "555555 - E", "dataAprovacaoAnalise": "2024-11-09T09:52:38",
         "quantidadeAprovadaAdesao": 450},
    ])
    linha = {"ata": "00101/2024", "item": "00026", "qtd_homologada": 1000.0,
             "qtd_empenhada": 0.0, "saldo": 1000.0, "valor_unit": 1.0}
    aa.aplicar_adesoes([linha], aa.coletar_adesoes("744030", [linha]))
    assert any("dobro" in a for a in linha["alertas_adesao"])


def test_kpis_incluem_adesoes():
    linhas = [
        {"ata": "1/24", "qtd_homologada": 100.0, "qtd_empenhada": 40.0, "valor_unit": 10.0,
         "valor_empenhado": 400.0, "qtd_aderida": 20.0, "valor_aderido": 200.0, "n_adesoes": 1},
        {"ata": "1/24", "qtd_homologada": 50.0, "qtd_empenhada": 0.0, "valor_unit": 20.0,
         "valor_empenhado": 0.0, "qtd_aderida": 0.0, "valor_aderido": 0.0, "n_adesoes": 0},
    ]
    k = aa.kpis(linhas)
    assert k["valor_aderido_total"] == 200.0
    assert k["itens_com_adesao"] == 1


def test_kpis_sem_adesoes_nao_quebra():
    linhas = [{"ata": "1/24", "qtd_homologada": 10.0, "qtd_empenhada": 1.0, "valor_unit": 2.0,
               "valor_empenhado": 2.0}]
    k = aa.kpis(linhas)
    assert k["valor_aderido_total"] == 0.0 and k["itens_com_adesao"] == 0
