"""
Fase 3 / correção: parâmetros do modulo-pesquisa-preco.

Em 2026-09 o endpoint de MATERIAL trocou `codigoItemCatalogo` por
`tipo=codigoItemCatalogo&codigo=<catmat>`; enviar o antigo devolve 404
("Resource not found"). O de SERVIÇO continua com `codigoItemCatalogo`.
"""
import datetime

import precos_abertos as pa


def test_material_usa_tipo_e_codigo():
    p = pa._params_pesquisa("467549", servico=False, pagina=1)
    assert p["tipo"] == "codigoItemCatalogo"
    assert p["codigo"] == "467549"
    assert "codigoItemCatalogo" not in p          # o antigo causa 404


def test_servico_mantem_codigo_item_catalogo():
    p = pa._params_pesquisa("17000", servico=True, pagina=1)
    assert p["codigoItemCatalogo"] == "17000"
    assert "tipo" not in p and "codigo" not in p


def test_endpoint_por_tipo():
    assert pa._endpoint(False).endswith("1_consultarMaterial")
    assert pa._endpoint(True).endswith("3_consultarServico")


def test_janela_de_datas_em_iso():
    p = pa._params_pesquisa("467549", servico=False, pagina=1, meses=12)
    ini = datetime.date.fromisoformat(p["dataCompraInicio"])
    fim = datetime.date.fromisoformat(p["dataCompraFim"])
    assert fim == datetime.date.today()
    assert 360 <= (fim - ini).days <= 370


def test_filtros_opcionais_sao_incluidos_quando_informados():
    p = pa._params_pesquisa("467549", servico=False, pagina=2, estado="RJ", uasg="744030", tam=50)
    assert (p["estado"], p["codigoUasg"], p["pagina"], p["tamanhoPagina"]) == ("RJ", "744030", 2, 50)
    assert pa._params_pesquisa("467549", servico=False, pagina=1).get("estado") is None
