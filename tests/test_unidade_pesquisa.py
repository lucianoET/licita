"""
A pesquisa de preços usa SEMPRE quantidade 1 (é uma cotação unitária), mas na
UNIDADE DO ITEM depois da otimização de embalagem: se o item virou PCT com 100,
a cotação é de 1 PCT com 100 — não de 1 UN.

Comparar preço de UN com preço de CX/PCT corrompe a mediana, então a auditoria
registra a unidade de cada fonte e alerta quando diverge da unidade do item.
"""
import pytest

import precos_abertos as pa
import srp_main as sm


# ── otimização carrega a embalagem para frente ──────────────────────────────
def test_otimizar_embalagem_devolve_embalagem_e_capacidade():
    info = {"un": "PCT", "embalagem": "pacote com 100 unidades", "qtd_emb": 100}
    otim = sm.otimizar_embalagem({"qtd_sol": 250}, info)
    assert otim["qtd"] == 3                      # 250 un → 3 pacotes
    assert otim["un"] == "PCT"
    assert otim["embalagem"] == "pacote com 100 unidades"
    assert otim["qtd_emb"] == 100


def test_otimizar_unidade_simples():
    info = {"un": "UN", "embalagem": "unidade", "qtd_emb": 1}
    otim = sm.otimizar_embalagem({"qtd_sol": 7}, info)
    assert (otim["qtd"], otim["un"], otim["qtd_emb"]) == (7, "UN", 1)


# ── payload da cotação: quantidade 1, unidade otimizada ─────────────────────
def test_criar_item_pncp_usa_unidade_otimizada_e_quantidade_1(monkeypatch):
    enviados = []
    monkeypatch.setattr(sm, "req", lambda m, p, body=None, **k: enviados.append(body) or [{"idItemCotacao": 1}])
    item = {"produto": "parafuso sextavado M6", "catmat": "150413", "un": "PCT",
            "embalagem": "pacote com 100 unidades", "qtd_emb": 100, "qtd": 3}
    sm.criar_item_pncp(999, item)
    corpo = enviados[0][0]
    assert corpo["quantidade"] == 1                       # cotação é unitária
    assert corpo["siglaUnidadeFornecimento"] == "PCT"     # unidade do item, não UN
    assert corpo["nomeUnidadeFornecimento"] == "pacote com 100 unidades"


def test_criar_item_pncp_sem_embalagem_usa_a_sigla(monkeypatch):
    enviados = []
    monkeypatch.setattr(sm, "req", lambda m, p, body=None, **k: enviados.append(body) or [{"idItemCotacao": 1}])
    sm.criar_item_pncp(999, {"produto": "cabo", "catmat": "467549", "un": "M"})
    assert enviados[0][0]["nomeUnidadeFornecimento"] == "M"


# ── auditoria registra e confere a unidade ──────────────────────────────────
def _fonte(preco, un="PCT", cap=100, forma="SISPP"):
    return {"precoUnitario": preco, "siglaUnidadeFornecimento": un,
            "capacidadeUnidadeFornecimento": cap, "forma": forma,
            "dataCompra": "2026-08-01", "nomeFornecedor": "F"}


def test_auditoria_registra_unidade_da_fonte_e_do_item():
    fontes = [_fonte(10.0), _fonte(11.0), _fonte(12.0)]
    a = pa.auditar("150413", fontes, alvo=11.5, composta=pa.compor_mediana(fontes, 11.5),
                   unidade="PCT")
    assert a["unidade_item"] == "PCT"
    assert a["fontes"][0]["unidade"] == "PCT"
    assert a["fontes"][0]["capacidade_unidade"] == 100
    assert not any("unidade" in alerta for alerta in a["alertas"])


def test_auditoria_alerta_unidade_divergente_entre_as_habilitadas():
    # item em PCT (pacote com 100) e fonte habilitada em UN: preço não comparável
    fontes = [_fonte(10.0, un="UN", cap=1), _fonte(11.0, un="UN", cap=1), _fonte(12.0)]
    a = pa.auditar("150413", fontes, alvo=10.5, composta=pa.compor_mediana(fontes, 10.5),
                   unidade="PCT")
    assert any("unidade" in alerta and "UN" in alerta for alerta in a["alertas"])


def test_auditoria_sem_unidade_informada_nao_alerta():
    fontes = [_fonte(10.0, un="UN"), _fonte(11.0, un="CX")]
    a = pa.auditar("150413", fontes, alvo=10.5, composta=pa.compor_mediana(fontes, 10.5))
    assert a["unidade_item"] is None
    assert not any("unidade" in alerta for alerta in a["alertas"])


def test_pesquisar_abertos_passa_a_unidade_do_item(monkeypatch):
    monkeypatch.setattr(pa, "coletar_precos", lambda *a, **k: [_fonte(10.0), _fonte(11.0), _fonte(12.0)])
    item = {"num": 1, "catmat": "150413", "un": "PCT", "vmerc": 10.0,
            "desc_tecnica": "PARAFUSO", "produto": "parafuso"}
    _, auditoria = sm.pesquisar_abertos([item])
    assert auditoria[0]["unidade_item"] == "PCT"


def test_criar_item_pncp_trata_resposta_em_lista_e_erro(monkeypatch):
    # a API devolve LISTA no sucesso; só o erro vem como dict com _err
    monkeypatch.setattr(sm, "req", lambda *a, **k: [{"idItemCotacao": 7}])
    assert sm._id_de_resposta(sm.criar_item_pncp(1, {"produto": "x", "catmat": "1", "un": "UN"})) == 7
    monkeypatch.setattr(sm, "req", lambda *a, **k: {"_err": 400})
    assert sm.criar_item_pncp(1, {"produto": "x", "catmat": "1", "un": "UN"}) is None


def test_aba_fontes_tem_coluna_de_unidade(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    fontes = [_fonte(10.0), _fonte(11.0), _fonte(12.0)]
    auditoria = [pa.auditar("150413", fontes, alvo=11.5,
                            composta=pa.compor_mediana(fontes, 11.5), unidade="PCT", item=1)]
    item = {"num": 1, "catmat": "150413", "qtd_sol": 1, "qtd_otm": 1, "qtd": 1, "un": "PCT",
            "conversao": "", "desc_tecnica": "PARAFUSO", "alerta": False, "vmerc": 10.0,
            "mediana_pncp": 11.5, "n_fontes": 2, "data_pesq": "", "itens_origem": [1],
            "entrada_original": "parafuso", "produto": "parafuso", "tipo_entrada": "CATÁLOGO",
            "obs": ""}
    arq = tmp_path / "p.xlsx"
    sm.gerar_planilha([item], str(arq), auditoria=auditoria)
    ws = openpyxl.load_workbook(arq)["FONTES"]
    cab = next([c.value for c in row] for row in ws.iter_rows() if row[0].value == "ITEM")
    assert "UNIDADE" in cab
    col = cab.index("UNIDADE")
    linhas = [[c.value for c in row] for row in ws.iter_rows()]
    assert any(l[col] == "PCT" for l in linhas if l[0] == 1)
    # o resumo do item informa a unidade cotada
    texto = "\n".join(str(c.value) for row in ws.iter_rows() for c in row if c.value)
    assert "1 PCT" in texto
