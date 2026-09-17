"""
Tarefa 4 (Fase 2): gerar_docx() — Arial 12, cor automática/preta, margens de 2 cm,
sem sombreamento, cabeçalho RASCUNHO (instruções do projeto PNCP_Assistant).
"""
import copy
import json
from pathlib import Path

import pytest

docx = pytest.importorskip("docx")
from docx.shared import Pt, RGBColor  # noqa: E402

import docs_processo as dp  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
ETP = json.loads((RAIZ / "examples" / "conteudo_etp_exemplo.json").read_text(encoding="utf-8"))
TR = {
    "tipo": "tr",
    "cabecalho": {"objeto": "Registro de preços de materiais elétricos"},
    "secoes": {k: f"Texto técnico da seção {k}, redigido para o termo de referência do processo."
               for k, *_ in dp.ESTRUTURA["tr"]["secoes"]},
}


@pytest.fixture
def etp_docx(tmp_path):
    caminho = tmp_path / "ETP.docx"
    dp.gerar_docx(ETP, caminho)
    return docx.Document(str(caminho))


def _todos_runs(d):
    for p in d.paragraphs:
        yield from p.runs
    for t in d.tables:
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    yield from p.runs
    for s in d.sections:
        for p in s.header.paragraphs:
            yield from p.runs


def test_todos_os_runs_arial_12(etp_docx):
    runs = list(_todos_runs(etp_docx))
    assert runs
    for r in runs:
        assert r.font.name == "Arial", r.text
        assert r.font.size == Pt(12), r.text


def test_estilo_normal_arial_12(etp_docx):
    st = etp_docx.styles["Normal"]
    assert st.font.name == "Arial"
    assert st.font.size == Pt(12)


def test_cor_automatica_ou_preta(etp_docx):
    for r in _todos_runs(etp_docx):
        assert r.font.color.rgb in (None, RGBColor(0, 0, 0)), r.text


def test_margens_2cm(etp_docx):
    for s in etp_docx.sections:
        # o Word grava em twips (2 cm = 1134 twips = 720090 EMU): tolerância de 0,01 cm
        for m in (s.top_margin, s.bottom_margin, s.left_margin, s.right_margin):
            assert abs(m.cm - 2) < 0.01


def test_cabecalho_rascunho(etp_docx):
    texto = " ".join(p.text for p in etp_docx.sections[0].header.paragraphs)
    assert "RASCUNHO" in texto


def test_sem_sombreamento(etp_docx):
    assert "w:shd" not in etp_docx.element.xml


def test_tabela_identificacao(etp_docx):
    celulas = [c.text for row in etp_docx.tables[0].rows for c in row.cells]
    assert "UASG" in celulas and "744030" in celulas


def test_titulos_numerados_em_ordem(etp_docx):
    titulos = [p.text for p in etp_docx.paragraphs if p.runs and p.runs[0].bold and p.text[:1].isdigit()]
    assert titulos[0] == "1. DESCRIÇÃO DA NECESSIDADE DA CONTRATAÇÃO"
    assert titulos[-1] == "13. POSICIONAMENTO CONCLUSIVO SOBRE A ADEQUAÇÃO DA CONTRATAÇÃO"


def test_paragrafos_em_texto_puro(etp_docx):
    corpo = "\n".join(p.text for p in etp_docx.paragraphs)
    assert "A falta desses materiais interrompe" in corpo
    for simbolo, _ in dp.SIMBOLOS:
        assert simbolo not in corpo


def test_tr_remete_ao_anexo_sem_tabela_de_itens(tmp_path):
    caminho = tmp_path / "TR.docx"
    dp.gerar_docx(TR, caminho, arquivo_anexo="TR_AnexoI.xlsx")
    d = docx.Document(str(caminho))
    corpo = "\n".join(p.text for p in d.paragraphs)
    assert "Anexo I" in corpo and "TR_AnexoI.xlsx" in corpo
    assert len(d.tables) == 1          # só a identificação


def test_secao_ausente_nao_gera_titulo(tmp_path):
    d0 = copy.deepcopy(ETP)
    del d0["secoes"]["resultados"]
    caminho = tmp_path / "ETP.docx"
    dp.gerar_docx(d0, caminho)
    corpo = "\n".join(p.text for p in docx.Document(str(caminho)).paragraphs)
    assert "RESULTADOS PRETENDIDOS" not in corpo
    assert "11. PROVIDÊNCIAS" in corpo
