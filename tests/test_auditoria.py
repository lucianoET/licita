"""
LIB-02 — trilha de auditoria da pesquisa de preços (IN SEGES/ME 65/2021).

Para cada item: fontes consultadas, quais foram habilitadas ou desabilitadas
e por quê, mediana resultante, data, endpoint e parâmetros da consulta.
"""
import json

import pytest

import precos_abertos as pa


def fonte(preco, **extra):
    d = {"precoUnitario": preco, "dataCompra": "2026-08-01", "forma": "SISPP", "modalidade": 6,
         "codigoUasg": "744030", "nomeUasg": "CMASM", "nomeOrgao": "COMANDO DA MARINHA",
         "estado": "RJ", "niFornecedor": "10505707000103", "nomeFornecedor": "FORNECEDOR X",
         "marca": "MARCA Y", "quantidade": 10, "idCompra": 123, "numeroItemCompra": 3,
         "descricaoItem": "CABO REDE", "dataResultado": "2026-08-10"}
    d.update(extra)
    return d


FONTES = [fonte(10.0), fonte(11.0), fonte(12.0), fonte(100.0, nomeFornecedor="OUTLIER")]


def test_auditoria_estrutura_e_metadados():
    comp = pa.compor_mediana(FONTES, 11.5)
    a = pa.auditar("467549", FONTES, alvo=11.5, composta=comp,
                   parametros=pa._params_pesquisa("467549", pagina=1))
    assert a["catalogo"] == "467549"
    assert a["norma"].startswith("IN SEGES/ME 65/2021")
    assert a["endpoint"].endswith("1_consultarMaterial")
    assert a["parametros"]["codigo"] == "467549"
    assert a["n_consultadas"] == 4
    assert a["metodo"] == "mediana composta ao preço-alvo"
    assert a["alvo"] == 11.5
    assert a["mediana"] == pytest.approx(comp["mediana"])
    assert len(a["data_pesquisa"]) == 10        # ISO


def test_auditoria_marca_habilitadas_e_motivos():
    comp = pa.compor_mediana(FONTES, 11.5)
    a = pa.auditar("467549", FONTES, alvo=11.5, composta=comp)
    por_preco = {f["preco"]: f for f in a["fontes"]}
    assert por_preco[11.0]["habilitada"] and por_preco[12.0]["habilitada"]
    assert "compõe a mediana" in por_preco[11.0]["motivo"]
    assert not por_preco[10.0]["habilitada"]
    assert "não selecionada" in por_preco[10.0]["motivo"]
    assert not por_preco[100.0]["habilitada"]
    assert "fora da faixa" in por_preco[100.0]["motivo"]
    assert a["n_habilitadas"] == 2


def test_auditoria_preserva_dados_da_fonte():
    a = pa.auditar("467549", FONTES, alvo=11.5, composta=pa.compor_mediana(FONTES, 11.5))
    f = a["fontes"][0]
    for campo in ("preco", "quantidade", "data_compra", "forma", "modalidade", "uasg",
                  "orgao", "uf", "cnpj_fornecedor", "fornecedor", "marca", "id_compra",
                  "item_compra", "habilitada", "motivo"):
        assert campo in f
    assert f["uasg"] == "744030" and f["fornecedor"] == "FORNECEDOR X"


def test_auditoria_sem_alvo_usa_mediana_bruta():
    a = pa.auditar("467549", FONTES, alvo=None, composta=None)
    assert a["metodo"] == "mediana dos preços válidos"
    assert a["mediana"] == pytest.approx(pa.estatisticas(FONTES)["mediana_bruta"])
    # outlier estatístico (banda de 3x a mediana) fica desabilitado
    por_preco = {f["preco"]: f for f in a["fontes"]}
    assert por_preco[100.0]["habilitada"] is False
    assert por_preco[11.0]["habilitada"] is True


def test_auditoria_sem_fontes():
    a = pa.auditar("467549", [], alvo=10.0, composta=None)
    assert a["n_consultadas"] == 0 and a["fontes"] == [] and a["mediana"] is None
    assert "sem fontes" in a["metodo"]


def test_auditoria_alerta_minimo_de_tres_fontes():
    poucas = [fonte(10.0), fonte(11.0)]
    a = pa.auditar("467549", poucas, alvo=10.5, composta=pa.compor_mediana(poucas, 10.5))
    assert any("3 fontes" in alerta for alerta in a["alertas"])


def test_auditoria_precos_iguais_nao_colapsam():
    iguais = [fonte(10.0), fonte(10.0, nomeFornecedor="B"), fonte(10.0, nomeFornecedor="C")]
    a = pa.auditar("467549", iguais, alvo=10.0, composta=pa.compor_mediana(iguais, 10.0))
    assert len(a["fontes"]) == 3
    assert sum(f["habilitada"] for f in a["fontes"]) == 3


def test_auditoria_serializa_em_json():
    a = pa.auditar("467549", FONTES, alvo=11.5, composta=pa.compor_mediana(FONTES, 11.5))
    assert json.loads(json.dumps(a))["catalogo"] == "467549"
