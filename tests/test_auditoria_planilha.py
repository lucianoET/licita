"""
LIB-02 — exportação da trilha de auditoria junto do xlsx do processo:
aba FONTES (padrão de duas abas + FONTES) e arquivo JSON ao lado.
"""
import json

import pytest

openpyxl = pytest.importorskip("openpyxl")

import precos_abertos as pa  # noqa: E402
import srp_main as sm  # noqa: E402


def _fonte(preco, forma="SISPP", **extra):
    d = {"precoUnitario": preco, "dataCompra": "2026-08-01", "forma": forma, "modalidade": 6,
         "codigoUasg": "744030", "nomeUasg": "CMASM", "nomeOrgao": "COMANDO DA MARINHA",
         "estado": "RJ", "niFornecedor": "10505707000103", "nomeFornecedor": "FORNECEDOR X",
         "marca": "M", "quantidade": 1, "idCompra": 1, "numeroItemCompra": 1,
         "descricaoItem": "CABO", "dataResultado": "2026-08-10"}
    d.update(extra)
    return d


def _item(num, vmerc, mediana=None):
    return {"num": num, "catmat": "467549", "qtd_sol": 1, "qtd_otm": 1, "qtd": 1, "un": "UN",
            "conversao": "", "desc_tecnica": "CABO DE REDE CAT6", "alerta": False,
            "vmerc": vmerc, "mediana_pncp": mediana, "n_fontes": 0, "data_pesq": "",
            "itens_origem": [num], "entrada_original": "cabo", "produto": "cabo",
            "tipo_entrada": "CATÁLOGO", "obs": ""}


@pytest.fixture
def auditoria():
    fontes = [_fonte(10.0), _fonte(11.0), _fonte(12.0, forma="SISRP"), _fonte(90.0)]
    return [pa.auditar("467549", fontes, alvo=11.5,
                       composta=pa.compor_mediana(fontes, 11.5),
                       parametros=pa._params_pesquisa("467549", pagina=1),
                       item=1, descricao="CABO DE REDE CAT6")]


def test_aba_fontes_uma_linha_por_fonte(tmp_path, auditoria):
    arq = tmp_path / "p.xlsx"
    sm.gerar_planilha([_item(1, 10.0, mediana=11.5)], str(arq), auditoria=auditoria)
    wb = openpyxl.load_workbook(arq)
    assert wb.sheetnames == ["PEDIDO", "PROCESSO", "FONTES"]
    ws = wb["FONTES"]
    linhas = [[c.value for c in row] for row in ws.iter_rows()]
    cab = next(l for l in linhas if l[0] == "ITEM")
    for coluna in ("CATMAT", "PREÇO (R$)", "HABILITADA", "MOTIVO", "FORNECEDOR",
                   "UASG", "DATA DA COMPRA", "FORMA", "ORIGEM"):
        assert coluna in cab, coluna
    dados = linhas[linhas.index(cab) + 1:]
    assert len([l for l in dados if l[0] == 1]) == 4
    hab = cab.index("HABILITADA")
    assert sorted(l[hab] for l in dados if l[0] == 1) == ["NÃO", "NÃO", "SIM", "SIM"]


def test_aba_fontes_registra_norma_e_alertas(tmp_path, auditoria):
    arq = tmp_path / "p.xlsx"
    sm.gerar_planilha([_item(1, 10.0, mediana=11.5)], str(arq), auditoria=auditoria)
    texto = "\n".join(str(c.value) for row in openpyxl.load_workbook(arq)["FONTES"].iter_rows()
                      for c in row if c.value)
    assert "IN SEGES/ME 65/2021" in texto
    assert "dadosabertos.compras.gov.br" in texto
    assert "mínimo 3 fontes" in texto        # só 2 habilitadas neste caso


def test_sem_auditoria_planilha_fica_com_duas_abas(tmp_path):
    arq = tmp_path / "p.xlsx"
    sm.gerar_planilha([_item(1, 10.0)], str(arq))
    assert openpyxl.load_workbook(arq).sheetnames == ["PEDIDO", "PROCESSO"]


def test_salvar_auditoria_json(tmp_path, auditoria):
    destino = sm.salvar_auditoria(auditoria, tmp_path / "SRP.xlsx")
    assert destino.name == "SRP_auditoria.json"
    dados = json.loads(destino.read_text(encoding="utf-8"))
    assert dados["norma"].startswith("IN SEGES/ME 65/2021")
    assert dados["itens"][0]["catalogo"] == "467549"
    assert len(dados["itens"][0]["fontes"]) == 4


def test_pesquisar_abertos_produz_auditoria(monkeypatch):
    """pesquisar_abertos devolve um registro por item, sem rede."""
    fontes = [_fonte(10.0), _fonte(11.0), _fonte(12.0, forma="SISRP"), _fonte(90.0)]
    monkeypatch.setattr(pa, "coletar_precos", lambda *a, **k: fontes)
    itens = [_item(1, 10.0)]
    processados, auditoria = sm.pesquisar_abertos(itens, margem_pct=15)
    assert processados[0]["mediana_pncp"] == pytest.approx(11.5)
    assert len(auditoria) == 1
    reg = auditoria[0]
    assert reg["item"] == 1
    assert reg["catalogo"] == "467549"
    assert reg["alvo"] == pytest.approx(11.5)
    assert reg["descricao"] == "CABO DE REDE CAT6"
    assert reg["n_habilitadas"] == 2
    assert reg["parametros"]["codigo"] == "467549"


def test_pesquisar_abertos_sem_fontes_registra_auditoria(monkeypatch):
    monkeypatch.setattr(pa, "coletar_precos", lambda *a, **k: [])
    monkeypatch.setattr(pa, "coletar_contratacoes", lambda *a, **k: [])
    monkeypatch.setattr(pa, "conferir_catmat", lambda *a, **k: (True, "CABO"))
    monkeypatch.setattr(pa, "sugerir_catmat", lambda *a, **k: [])
    _, auditoria = sm.pesquisar_abertos([_item(1, 10.0)])
    assert auditoria[0]["n_consultadas"] == 0
    assert auditoria[0]["alertas"]


def test_id_compra_vai_como_texto_na_planilha(tmp_path, auditoria):
    # id de compra tem 17 dígitos: como número vira notação científica e perde dígitos
    auditoria[0]["fontes"][0]["id_compra"] = 15301005900192020
    arq = tmp_path / "p.xlsx"
    sm.gerar_planilha([_item(1, 10.0, mediana=11.5)], str(arq), auditoria=auditoria)
    ws = openpyxl.load_workbook(arq)["FONTES"]
    cab = next([c.value for c in row] for row in ws.iter_rows() if row[0].value == "ITEM")
    col = cab.index("ID COMPRA") + 1
    valores = [ws.cell(r, col).value for r in range(1, ws.max_row + 1)]
    assert "15301005900192020" in valores


def test_item_de_pesquisa_compartilhado_por_variantes_e_legitimo(monkeypatch):
    # parafuso M2/M3/M4: mesmo item de pesquisa, alvos próximos (<=30%) →
    # não é erro; a auditoria registra o compartilhamento como justificativa
    fontes = [_fonte(10.0), _fonte(11.0), _fonte(12.0, forma="SISRP")]
    monkeypatch.setattr(pa, "coletar_precos", lambda *a, **k: fontes)
    itens = [_item(1, 10.0), _item(2, 11.5)]
    itens[1]["desc_tecnica"] = "PARAFUSO M4"
    _, auditoria = sm.pesquisar_abertos(itens)
    for reg in auditoria:
        assert not any("mais de um item" in a for a in reg["alertas"])
        assert any("compartilhado" in o and "[1, 2]" in o for o in reg["observacoes"])


def test_catmat_generica_com_alvos_distantes_gera_alerta(monkeypatch):
    # fonte de alimentação (alvo 45) e câmera IP (alvo 585) na mesma CATMAT:
    # a mediana única não representa nenhum dos dois → pesquisa por bloco
    fontes = [_fonte(10.0), _fonte(11.0), _fonte(12.0, forma="SISRP")]
    monkeypatch.setattr(pa, "coletar_precos", lambda *a, **k: fontes)
    itens = [_item(1, 35.0), _item(2, 450.0)]
    itens[1]["desc_tecnica"] = "CÂMERA IP 2 MP"
    _, auditoria = sm.pesquisar_abertos(itens)
    # o alerta é do item divergente (o de alvo maior), não do grupo inteiro:
    # ver tests/test_catmat_compartilhada.py
    assert any("diverge" in a for a in auditoria[1]["alertas"])
    assert not any("diverge" in a for a in auditoria[0]["alertas"])


def test_item_sem_alvo_compartilhando_catmat_gera_alerta(monkeypatch):
    # sem preço-alvo não dá para afirmar que são variantes → alerta
    fontes = [_fonte(10.0), _fonte(11.0), _fonte(12.0, forma="SISRP")]
    monkeypatch.setattr(pa, "coletar_precos", lambda *a, **k: fontes)
    _, auditoria = sm.pesquisar_abertos([_item(1, 10.0), _item(2, None)])
    assert any("sem preço-alvo" in a for a in auditoria[1]["alertas"])
    # o irmão com alvo não é acusado de compartilhamento (outros alertas podem existir)
    assert not any("CATMAT" in a for a in auditoria[0]["alertas"])


def test_aba_fontes_mostra_observacoes(tmp_path, auditoria):
    auditoria[0]["observacoes"] = ["item de pesquisa compartilhado com os itens [1, 2]"]
    arq = tmp_path / "p.xlsx"
    sm.gerar_planilha([_item(1, 10.0, mediana=11.5)], str(arq), auditoria=auditoria)
    texto = "\n".join(str(c.value) for row in openpyxl.load_workbook(arq)["FONTES"].iter_rows()
                      for c in row if c.value)
    assert "OBSERVAÇÃO: item de pesquisa compartilhado com os itens [1, 2]" in texto
