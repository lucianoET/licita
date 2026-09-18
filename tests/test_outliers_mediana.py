"""
A mediana composta não pode ser montada com fonte fora da faixa do alvo.

Caso real (pedido_exemplo, item 6 "parafuso m6 inox", alvo R$ 65,00): a busca
textual trouxe R$ 4,00, R$ 50,00 e R$ 990,00 (um case de Starlink que casou
palavras). Só R$ 50,00 está na faixa de 0,33 a 3x o alvo; ainda assim a mediana
saía composta pelos três, "acertando" R$ 50,00 com fontes que não representam o
item. Em auditoria isso não se sustenta: com menos de duas fontes comparáveis,
é melhor devolver uma fonte só — ou nenhuma — e alertar.
"""
import precos_abertos as pa


def _f(*precos):
    return [{"precoUnitario": p, "forma": "SISRP"} for p in precos]


def test_nao_compoe_mediana_com_fonte_fora_da_faixa():
    comp = pa.compor_mediana(_f(4.0, 50.0, 990.0), 65.0)
    assert comp["selecionados"] == [50.0]
    assert comp["n"] == 1


def test_sem_nenhuma_fonte_na_faixa_nao_ha_mediana():
    assert pa.compor_mediana(_f(4.0, 990.0), 65.0) is None


def test_faixa_normal_continua_compondo_sem_o_outlier():
    comp = pa.compor_mediana(_f(10.0, 11.0, 12.0, 90.0), 11.5)
    assert 90.0 not in comp["selecionados"] and comp["mediana"] == 11.5


def test_auditoria_alerta_quando_a_mediana_tem_uma_fonte_so():
    fontes = _f(4.0, 50.0, 990.0)
    reg = pa.auditar("150413", fontes, alvo=65.0, composta=pa.compor_mediana(fontes, 65.0))
    assert reg["mediana"] == 50.0
    alerta = " ".join(reg["alertas"])
    assert "1 fonte" in alerta or "uma fonte" in alerta
    fora = [f for f in reg["fontes"] if not f["habilitada"]]
    assert all("faixa" in f["motivo"] for f in fora)


def test_fonte_unica_fora_da_faixa_nao_vira_mediana():
    """Caso real: item de alvo R$ 585 com uma única fonte de R$ 30,79 (CATMAT
    genérica de fonte de alimentação). O atalho de 'uma fonte só' pulava a faixa
    e a planilha imprimia R$ 30,79 como preço pesquisado."""
    assert pa.compor_mediana(_f(30.79), 585.0) is None
    assert pa.compor_mediana(_f(30.79), 45.49)["mediana"] == 30.79
