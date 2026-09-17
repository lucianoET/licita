"""
Tarefa 5 (Fase 2): ler_planilha() (aba PROCESSO do srp_main) e anexo_i().
"""
import csv

import pytest

openpyxl = pytest.importorskip("openpyxl")

import docs_processo as dp  # noqa: E402
import srp_main as sm  # noqa: E402


def _item(num, qtd, vmerc, mediana=None, desc="ITEM TESTE"):
    return {"num": num, "catmat": f"15041{num}", "qtd_sol": qtd, "qtd_otm": qtd, "qtd": qtd,
            "un": "UN", "conversao": "", "desc_tecnica": desc, "alerta": False,
            "vmerc": vmerc, "mediana_pncp": mediana, "n_fontes": 0, "data_pesq": "",
            "itens_origem": [num], "entrada_original": desc, "produto": desc,
            "tipo_entrada": "CATÁLOGO", "obs": ""}


@pytest.fixture
def planilha(tmp_path):
    arq = tmp_path / "SRP_PROCESSO.xlsx"
    sm.gerar_planilha([
        _item(1, 2, 10.0, mediana=12.0, desc="Fita isolante 19 mm × 10 m"),
        _item(2, 1, 20.0, desc="Abraçadeira nylon"),
        _item(3, 5, None, desc="Item sem referência"),
    ], str(arq))
    return arq


def test_ler_planilha_valores(planilha):
    itens = dp.ler_planilha(planilha)
    assert [i["num"] for i in itens] == [1, 2, 3]
    assert itens[0]["catmat"] == "150411"
    assert itens[0]["qtd"] == 2
    assert itens[0]["un"] == "UN"
    assert itens[0]["descricao"] == "Fita isolante 19 mm × 10 m"
    # mediana PNCP tem prioridade
    assert itens[0]["valor_unit"] == pytest.approx(12.0)
    # sem mediana → teto (vmerc × (1 + margem))
    margem = sm.CONFIG["margem_teto_pct"] / 100
    assert itens[1]["valor_unit"] == pytest.approx(round(20.0 * (1 + margem), 2))
    # sem referência → sem preço
    assert itens[2]["valor_unit"] is None


def test_ler_planilha_sem_aba_processo(tmp_path):
    arq = tmp_path / "outra.xlsx"
    wb = openpyxl.Workbook()
    wb.active.title = "PEDIDO"
    wb.save(arq)
    with pytest.raises(ValueError, match="PROCESSO"):
        dp.ler_planilha(arq)


ITENS = [
    {"num": 1, "catmat": "150411", "descricao": "Fita isolante 19 mm × 10 m", "un": "UN",
     "qtd": 2.0, "valor_unit": 12.0},
    {"num": 2, "catmat": "601320", "descricao": "Abraçadeira", "un": "PCT",
     "qtd": 1000.0, "valor_unit": 1.255},
]


def test_anexo_i_total_e_arquivos(tmp_path):
    xlsx, csvp, total = dp.anexo_i(ITENS, tmp_path)
    # unitário arredondado a 2 casas (meio para cima) ANTES de multiplicar:
    # 1,255 -> 1,26; total = quantidade x unitário exibido
    assert total == pytest.approx(24.0 + 1260.0)
    assert xlsx.name == "TR_AnexoI.xlsx" and csvp.name == "TR_AnexoI.csv"


def test_anexo_i_xlsx_formatacao(tmp_path):
    xlsx, _, total = dp.anexo_i(ITENS, tmp_path)
    ws = openpyxl.load_workbook(xlsx).active
    celulas = [c for row in ws.iter_rows() for c in row if c.value is not None]
    for c in celulas:
        assert c.font.name == "Arial" and c.font.sz == 12
        assert c.fill.fill_type is None
    valores = [[c.value for c in row] for row in ws.iter_rows()]
    assert ["ITEM", "CATMAT", "DESCRIÇÃO", "UNIDADE", "QUANTIDADE",
            "VALOR UNITÁRIO (R$)", "VALOR TOTAL (R$)"] in valores
    assert valores[-1][0] == "VALOR TOTAL ESTIMADO"
    assert valores[-1][-1] == pytest.approx(total)
    # descrição em texto puro
    assert any(v == "Fita isolante 19 mm x 10 m" for row in valores for v in row)


def test_anexo_i_csv_ptbr(tmp_path):
    _, csvp, _ = dp.anexo_i(ITENS, tmp_path)
    assert csvp.read_bytes().startswith(b"\xef\xbb\xbf")
    with open(csvp, encoding="utf-8-sig", newline="") as fh:
        linhas = list(csv.reader(fh, delimiter=";"))
    assert linhas[0][0] == "ITEM"
    assert linhas[2][4:] == ["1000", "1,26", "1.260,00"]
    assert linhas[-1] == ["VALOR TOTAL ESTIMADO", "", "", "", "", "", "1.284,00"]


def test_anexo_i_pronto_para_impressao(tmp_path):
    xlsx, _, _ = dp.anexo_i(ITENS, tmp_path)
    ws = openpyxl.load_workbook(xlsx).active
    assert ws.page_setup.orientation == "landscape"
    assert ws.sheet_properties.pageSetUpPr.fitToPage is True
    assert ws.page_setup.fitToWidth == 1
    assert ws.print_title_rows.replace("$", "") == "3:3"
    mescladas = {str(m) for m in ws.merged_cells.ranges}
    assert f"A{ws.max_row}:F{ws.max_row}" in mescladas     # rótulo do total não quebra
