"""
A planilha do processo é anexada aos autos e os textos vão para o Compras.gov:
padrão da OM = Arial 12, cor preta/automática, sem preenchimento colorido.
Alerta se distingue por NEGRITO e pelo prefixo "ALERTA:", não por cor.
"""
import pytest

openpyxl = pytest.importorskip("openpyxl")

import precos_abertos as pa  # noqa: E402
import srp_main as sm  # noqa: E402


def _item(num, vmerc, alerta=False):
    return {"num": num, "catmat": "467549", "qtd_sol": 1, "qtd_otm": 1, "qtd": 1, "un": "UN",
            "conversao": "", "desc_tecnica": "CABO DE REDE CAT6", "alerta": alerta,
            "vmerc": vmerc, "mediana_pncp": 11.5, "n_fontes": 3, "data_pesq": "18/09/2026",
            "itens_origem": [num], "entrada_original": "cabo", "produto": "cabo",
            "tipo_entrada": "CATÁLOGO", "obs": ""}


@pytest.fixture
def planilha(tmp_path):
    fontes = [{"precoUnitario": p, "forma": "SISRP", "niFornecedor": "1",
               "nomeFornecedor": "F", "dataCompra": "2026-08-01", "quantidade": 1,
               "siglaUnidadeFornecimento": "CX"} for p in (10.0, 11.0, 12.0)]
    auditoria = [pa.auditar("467549", fontes, alvo=11.5,
                            composta=pa.compor_mediana(fontes, 11.5), item=1,
                            descricao="CABO DE REDE CAT6", unidade="UN")]
    arq = tmp_path / "p.xlsx"
    sm.gerar_planilha([_item(1, 10.0, alerta=True)], str(arq), auditoria=auditoria)
    return openpyxl.load_workbook(arq)


def _celulas(wb):
    return [c for ws in wb.worksheets for linha in ws.iter_rows() for c in linha
            if c.value is not None]


def test_toda_a_planilha_em_arial_12(planilha):
    fora = {(c.font.name, c.font.sz) for c in _celulas(planilha)
            if c.font.name != "Arial" or c.font.sz != 12}
    assert not fora, f"fontes fora do padrão: {fora}"


def test_sem_cor_de_fonte_e_sem_preenchimento(planilha):
    for c in _celulas(planilha):
        rgb = getattr(c.font.color, "rgb", None) if c.font.color else None
        assert rgb in (None, "FF000000", "00000000"), f"{c.coordinate}: fonte colorida {rgb}"
        preenche = c.fill.fill_type if c.fill else None
        assert preenche in (None, "none"), f"{c.coordinate}: preenchimento {preenche}"


def test_alerta_marcado_por_negrito_e_texto(planilha):
    alertas = [c for c in _celulas(planilha)
               if isinstance(c.value, str) and c.value.startswith("ALERTA:")]
    assert alertas, "a aba FONTES deve trazer os alertas da auditoria"
    assert all(c.font.bold for c in alertas)
