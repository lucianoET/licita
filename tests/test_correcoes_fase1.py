"""
Testes das correções da revisão da Fase 1 em srp_main.py e
fase1_carpintaria_precos.py (WR-02, WR-03, WR-04, WR-05, WR-06).
"""
import pytest

pytest.importorskip("openpyxl")

import srp_main as sm
import fase1_carpintaria_precos as f1


# ── WR-02: template de abraçadeira era inalcançável (literal acentuado) ────
def test_desc_tecnica_abracadeira_usa_template():
    info = {"embalagem": "pacote com 100 unidades"}
    d = sm.gerar_desc_tecnica("Abraçadeira nylon 200x4", info)
    assert d.startswith("ABRAÇADEIRA DE NYLON 200×4 mm")


# ── WR-03: "[A PESQUISAR]" em coluna numérica quebrava o total (#VALUE!) ───
def _item(num, vmerc, mediana=None):
    return {"num": num, "catmat": "150413", "qtd_sol": 1, "qtd_otm": 1, "qtd": 2,
            "un": "UN", "conversao": "", "desc_tecnica": "ITEM TESTE",
            "alerta": False, "vmerc": vmerc, "mediana_pncp": mediana,
            "n_fontes": 0, "data_pesq": "", "itens_origem": [num],
            "entrada_original": "item teste", "produto": "item teste",
            "tipo_entrada": "CATÁLOGO",
            "obs": ""}


def test_planilha_sem_preco_referencia_nao_poe_texto_nas_colunas_numericas(tmp_path):
    from openpyxl import load_workbook
    arq = tmp_path / "p.xlsx"
    sm.gerar_planilha([_item(1, 50.0), _item(2, None)], str(arq))
    ws = load_workbook(arq)["PROCESSO"]
    textos = [c.value for row in ws.iter_rows(min_col=9, max_col=11)
              for c in row if c.value == "[A PESQUISAR]"]
    assert textos == []
    # a fórmula de Δ% precisa estar blindada contra I vazio/zero
    formulas_delta = [c.value for row in ws.iter_rows(min_col=13, max_col=13)
                      for c in row if isinstance(c.value, str) and c.value.startswith("=IF(")]
    assert formulas_delta and all("I" in f and "0" in f and "AND(" in f
                                  for f in formulas_delta)


def test_planilha_sem_preco_referencia_sinaliza_na_obs(tmp_path):
    from openpyxl import load_workbook
    arq = tmp_path / "p.xlsx"
    sm.gerar_planilha([_item(1, None)], str(arq))
    ws = load_workbook(arq)["PROCESSO"]
    obs = [c.value for row in ws.iter_rows(min_col=15, max_col=15)
           for c in row if isinstance(c.value, str) and "A PESQUISAR" in c.value]
    assert obs


# ── WR-04: id do item vem da resposta do POST; nunca "o mais recente" ──────
@pytest.mark.parametrize("resp,esperado", [
    ([{"idItemCotacao": 77}], 77),
    ({"idItemCotacao": 78}, 78),
    ({"content": [{"idItemCotacao": 79}]}, 79),
    ({"_err": 400}, None),
    ([], None),
    (None, None),
])
def test_id_de_resposta(resp, esperado):
    assert sm._id_de_resposta(resp) == esperado


def test_buscar_id_item_sem_match_nao_adivinha(monkeypatch):
    conteudo = {"content": [{"idItemCotacao": 1, "descricao": "CABO UTP CAT6"},
                            {"idItemCotacao": 2, "descricao": "CONECTOR RJ45"}]}
    monkeypatch.setattr(sm, "req", lambda *a, **k: conteudo)
    assert sm.buscar_id_item(123, sm.norm("FITA ISOLANTE")) is None


def test_buscar_id_item_match_ambiguo_retorna_none(monkeypatch):
    conteudo = {"content": [{"idItemCotacao": 1, "descricao": "CABO UTP CAT6 AZUL"},
                            {"idItemCotacao": 2, "descricao": "CABO UTP CAT6 AZUL"}]}
    monkeypatch.setattr(sm, "req", lambda *a, **k: conteudo)
    assert sm.buscar_id_item(123, sm.norm("CABO UTP CAT6 AZUL")) is None


# ── WR-05: mediana sem coeficienteVariacao não pode derrubar o worker ──────
def test_formatar_mediana_sem_cv():
    assert f1.formatar_mediana(12.5, None) == "R$12.50"
    assert f1.formatar_mediana(12.5, 8.4) == "R$12.50 CV=8%"
    assert f1.formatar_mediana(None, 3.0) == "—"


# ── WR-06: token não pode exigir edição do fonte versionado ────────────────
def test_token_vem_do_ambiente(monkeypatch):
    monkeypatch.setenv("SERPRO_TOKEN", "Bearer abc")
    assert f1.obter_token([]) == "Bearer abc"


def test_token_vem_do_argv(monkeypatch):
    monkeypatch.delenv("SERPRO_TOKEN", raising=False)
    assert f1.obter_token(["xyz"]) == "Bearer xyz"
    assert f1.obter_token([]) == ""
