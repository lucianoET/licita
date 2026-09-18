"""
PRECO-05 — fonte "contratações Lei 14.133" (Dados Abertos, modulo-contratacoes).

O endpoint 2_consultarItensContratacoes já traz valorUnitarioResultado e o
fornecedor quando temResultado=true, então não é preciso consultar o endpoint 3
item a item. As fontes saem normalizadas no MESMO formato do modulo-pesquisa-preco,
para reaproveitar compor_mediana/estatisticas/auditar.
"""
import datetime

import pytest

import precos_abertos as pa

ITEM = {
    "idCompra": "15304605900292025",
    "idCompraItem": "1530460590029202500011",
    "idContratacaoPNCP": "32479123000143-1-000282/2025",
    "codItemCatalogo": 467549,
    "descricaoResumida": "Cabo Rede Computador",
    "descricaodetalhada": "CABO REDE COMPUTADOR, 24 AWG, CATEGORIA 6E, 305 M",
    "unidadeMedida": "CX",
    "quantidade": 20.0,
    "quantidadeResultado": 10.0,
    "valorUnitarioEstimado": 600.0,
    "valorUnitarioResultado": 557.7,
    "valorTotalResultado": 5577.0,
    "dataResultado": "2026-03-11 00:00:00.0000000",
    "dataInclusaoPncp": "2026-01-09T07:08:39",
    "codFornecedor": "63620292000185",
    "nomeFornecedor": "VS LICITANTES LTDA",
    "unidadeOrgaoCodigoUnidade": "153046",
    "orgaoEntidadeCnpj": "32479123000143",
    "criterioJulgamentoNome": "Menor preço",
    "temResultado": True,
    "situacaoCompraItemNome": "Homologado",
}


# ── parâmetros da consulta ──────────────────────────────────────────────────
def test_params_contratacoes():
    p = pa._params_contratacoes("467549", pagina=1, meses=12)
    assert p["codItemCatalogo"] == "467549"
    assert p["temResultado"] == "true"
    assert p["materialOuServico"] == "M"
    ini = datetime.date.fromisoformat(p["dataInclusaoPncpInicial"])
    fim = datetime.date.fromisoformat(p["dataInclusaoPncpFinal"])
    assert fim == datetime.date.today() and 360 <= (fim - ini).days <= 370


def test_params_contratacoes_limita_janela_a_365_dias():
    # a API recusa com HTTP 400 "Período inicial e final maior que 365 dias"
    for meses in (12, 24, 36):
        p = pa._params_contratacoes("467549", pagina=1, meses=meses)
        dias = (datetime.date.fromisoformat(p["dataInclusaoPncpFinal"])
                - datetime.date.fromisoformat(p["dataInclusaoPncpInicial"])).days
        assert dias <= 365, (meses, dias)
    # janelas curtas passam intactas
    p = pa._params_contratacoes("467549", pagina=1, meses=6)
    dias = (datetime.date.fromisoformat(p["dataInclusaoPncpFinal"])
            - datetime.date.fromisoformat(p["dataInclusaoPncpInicial"])).days
    assert 175 <= dias <= 190


def test_params_contratacoes_respeita_minimo_de_pagina():
    # a API recusa tamanhoPagina fora de 10..500 com HTTP 400
    assert pa._params_contratacoes("467549", pagina=1, tam=5)["tamanhoPagina"] == 10
    assert pa._params_contratacoes("467549", pagina=1, tam=900)["tamanhoPagina"] == 500


def test_params_contratacoes_servico():
    p = pa._params_contratacoes("17000", servico=True, pagina=1)
    assert p["materialOuServico"] == "S"


# ── normalização para o formato comum de fonte ──────────────────────────────
def test_normalizar_contratacao():
    f = pa._normalizar_contratacao(ITEM)
    assert f["precoUnitario"] == pytest.approx(557.7)
    assert f["quantidade"] == pytest.approx(10.0)
    assert f["dataCompra"] == "2026-03-11"
    assert f["siglaUnidadeFornecimento"] == "CX"
    assert f["niFornecedor"] == "63620292000185"
    assert f["nomeFornecedor"] == "VS LICITANTES LTDA"
    assert f["codigoUasg"] == "153046"
    assert f["idCompra"] == "15304605900292025"
    assert f["origem"] == "PNCP / contratações Lei 14.133"
    assert f["governamental"] is True          # contratação pública
    assert "CABO REDE" in f["descricaoItem"]


def test_normalizar_contratacao_sem_resultado_e_descartada():
    sem = dict(ITEM, valorUnitarioResultado=None, temResultado=False)
    assert pa._normalizar_contratacao(sem) is None
    assert pa._normalizar_contratacao(dict(ITEM, valorUnitarioResultado=0)) is None


# ── coleta (sem rede nos testes) ────────────────────────────────────────────
def test_coletar_contratacoes_pagina_e_normaliza(monkeypatch):
    paginas = [
        {"resultado": [ITEM, dict(ITEM, valorUnitarioResultado=600.0)], "paginasRestantes": 1},
        {"resultado": [dict(ITEM, valorUnitarioResultado=None)], "paginasRestantes": 0},
    ]
    chamadas = []

    def falso_get(path, params, base=None):
        chamadas.append((path, params))
        return paginas[params["pagina"] - 1]

    monkeypatch.setattr(pa, "_get", falso_get)
    fontes = pa.coletar_contratacoes("467549", meses=12)
    assert [f["precoUnitario"] for f in fontes] == [557.7, 600.0]   # a sem resultado sai
    assert chamadas[0][0].endswith("2_consultarItensContratacoes_PNCP_14133")


def test_coletar_contratacoes_erro_devolve_vazio(monkeypatch):
    monkeypatch.setattr(pa, "_get", lambda *a, **k: {"_err": 400, "_msg": "ruim"})
    assert pa.coletar_contratacoes("467549") == []


# ── auditoria entende a fonte nova ──────────────────────────────────────────
def test_auditoria_aceita_contratacao_como_fonte_governamental():
    fontes = [pa._normalizar_contratacao(dict(ITEM, valorUnitarioResultado=v))
              for v in (10.0, 11.0, 12.0)]
    a = pa.auditar("467549", fontes, alvo=11.5, composta=pa.compor_mediana(fontes, 11.5))
    assert not any("governamental" in alerta for alerta in a["alertas"])
    assert a["fontes"][0]["origem"] == "PNCP / contratações Lei 14.133"


def test_auditoria_origem_padrao_quando_a_fonte_nao_informa():
    fontes = [{"precoUnitario": 10.0}, {"precoUnitario": 11.0}]
    a = pa.auditar("467549", fontes, alvo=10.5, composta=pa.compor_mediana(fontes, 10.5))
    assert a["fontes"][0]["origem"] == "Compras.gov.br Dados Abertos"


# ── integração com o fluxo do srp_main ──────────────────────────────────────
import srp_main as sm  # noqa: E402


def _item_processo(num=1, vmerc=500.0):
    return {"num": num, "catmat": "467549", "un": "CX", "vmerc": vmerc,
            "desc_tecnica": "CABO DE REDE CAT6", "produto": "cabo de rede"}


def _fonte_painel(preco):
    return {"precoUnitario": preco, "forma": "SISPP", "dataCompra": "2026-08-01",
            "siglaUnidadeFornecimento": "CX", "nomeFornecedor": "F"}


def test_complementa_com_contratacoes_quando_ha_poucas_fontes(monkeypatch):
    monkeypatch.setattr(pa, "coletar_precos", lambda *a, **k: [_fonte_painel(500.0)])
    monkeypatch.setattr(pa, "coletar_contratacoes",
                        lambda *a, **k: [pa._normalizar_contratacao(dict(ITEM, valorUnitarioResultado=v,
                                                                        unidadeMedida="CX"))
                                         for v in (540.0, 560.0)])
    _, auditoria = sm.pesquisar_abertos([_item_processo()], margem_pct=15)
    reg = auditoria[0]
    assert reg["n_consultadas"] == 3
    origens = {f["origem"] for f in reg["fontes"]}
    assert pa.ORIGEM_CONTRATACOES in origens
    assert any("contratações" in o for o in reg["observacoes"])


def test_nao_complementa_quando_o_painel_ja_tem_fontes(monkeypatch):
    monkeypatch.setattr(pa, "coletar_precos", lambda *a, **k: [_fonte_painel(p) for p in (500., 510., 520.)])
    chamou = []
    monkeypatch.setattr(pa, "coletar_contratacoes", lambda *a, **k: chamou.append(1) or [])
    _, auditoria = sm.pesquisar_abertos([_item_processo()])
    assert chamou == []
    assert auditoria[0]["n_consultadas"] == 3


def test_complementa_quando_o_painel_nao_retorna_nada(monkeypatch):
    monkeypatch.setattr(pa, "coletar_precos", lambda *a, **k: [])
    monkeypatch.setattr(pa, "coletar_contratacoes",
                        lambda *a, **k: [pa._normalizar_contratacao(dict(ITEM, valorUnitarioResultado=v))
                                         for v in (500.0, 520.0, 530.0)])
    processados, auditoria = sm.pesquisar_abertos([_item_processo()], margem_pct=15)
    assert processados[0]["mediana_pncp"]
    assert auditoria[0]["n_consultadas"] == 3


# ── janelas de 365 dias (a API não aceita período maior) ────────────────────
def test_janelas_divide_periodo_longo():
    js = pa._janelas_contratacoes(24)
    assert len(js) == 2
    for ini, fim in js:
        assert (datetime.date.fromisoformat(fim) - datetime.date.fromisoformat(ini)).days <= 365
    # cobrem ~24 meses no total, sem buraco entre elas
    assert (datetime.date.fromisoformat(js[0][1])
            - datetime.date.fromisoformat(js[-1][0])).days >= 720
    assert js[0][0] == js[1][1]        # a janela seguinte termina onde a primeira começa


def test_janelas_periodo_curto_e_uma_so():
    assert len(pa._janelas_contratacoes(12)) == 1
    assert len(pa._janelas_contratacoes(6)) == 1


def test_coletar_contratacoes_consulta_todas_as_janelas(monkeypatch):
    vistos = []

    def falso_get(path, params, base=None):
        vistos.append((params["dataInclusaoPncpInicial"], params["dataInclusaoPncpFinal"]))
        return {"resultado": [dict(ITEM, valorUnitarioResultado=100.0 + len(vistos))],
                "paginasRestantes": 0}

    monkeypatch.setattr(pa, "_get", falso_get)
    fontes = pa.coletar_contratacoes("467549", meses=24)
    assert len(vistos) == 2                      # duas janelas
    assert [f["precoUnitario"] for f in fontes] == [101.0, 102.0]
