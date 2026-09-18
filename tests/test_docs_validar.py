"""
Tarefa 1 (Fase 2): estrutura normativa e validar() de docs_processo.

Estruturas: ETP = IN SEGES/ME 58/2022 art. 9º; DFD = Decreto 10.947/2022
art. 8º; TR = Lei 14.133/2021 art. 6º, XXIII, a-j (+ art. 40, §1º).
"""
import copy
import json
from pathlib import Path

import pytest

import docs_processo as dp

RAIZ = Path(__file__).resolve().parents[1]
ETP = json.loads((RAIZ / "examples" / "conteudo_etp_exemplo.json").read_text(encoding="utf-8"))


def etp(**secoes):
    d = copy.deepcopy(ETP)
    for k, v in secoes.items():
        if v is None:
            d["secoes"].pop(k, None)
        else:
            d["secoes"][k] = v
    return d


def niveis(pend, secao=None):
    return [p["nivel"] for p in pend if secao is None or p["secao"] == secao]


# ── estrutura ────────────────────────────────────────────────────────────────
def test_estrutura_etp_segue_in58_art9():
    # ordem/títulos: test_etp_digital.py (conferidos contra ETP real do ETP Digital)
    chaves = [s[0] for s in dp.ESTRUTURA["etp"]["secoes"]]
    assert chaves == ["necessidade", "area_requisitante", "requisitos", "levantamento_mercado",
                      "solucao", "quantidades", "valor", "parcelamento", "correlatas", "pca",
                      "resultados", "providencias", "impactos_ambientais", "viabilidade"]
    obrig = {s[0] for s in dp.ESTRUTURA["etp"]["secoes"] if s[2]}
    # IN 58/2022 art. 9º §1º: incisos I, V, VI, VII e XIII
    assert obrig == {"necessidade", "quantidades", "valor", "parcelamento", "viabilidade"}


def test_estrutura_tr_segue_o_modelo_agu():
    # ordem e títulos são verificados em test_tr_modelo_agu.py (TR real assinado)
    secoes = dp.ESTRUTURA["tr"]["secoes"]
    assert [s[0] for s in secoes if s[2]] == [s[0] for s in secoes]   # todas obrigatórias
    assert len(secoes) == 12


def test_estrutura_dfd_decreto_10947_art8():
    assert [s[0] for s in dp.ESTRUTURA["dfd"]["secoes"]] == [
        "necessidade", "objeto", "quantidade", "valor", "data_pretendida",
        "prioridade", "vinculacao", "area_requisitante"]


# ── validar: completude ──────────────────────────────────────────────────────
def test_exemplo_etp_sem_pendencias():
    assert dp.validar(ETP) == []


def test_secao_obrigatoria_ausente_e_erro():
    pend = dp.validar(etp(valor=None))
    assert niveis(pend, "valor") == ["ERRO"]


def test_secao_obrigatoria_curta_e_erro():
    assert niveis(dp.validar(etp(viabilidade="Viável.")), "viabilidade") == ["ERRO"]


def test_secao_opcional_ausente_e_aviso_citando_art18():
    pend = [p for p in dp.validar(etp(resultados=None)) if p["secao"] == "resultados"]
    assert [p["nivel"] for p in pend] == ["AVISO"]
    assert "art. 18" in pend[0]["msg"]


def test_chave_desconhecida_e_erro():
    d = etp()
    d["secoes"]["necesidade"] = "x" * 50
    assert "ERRO" in niveis(dp.validar(d), "necesidade")


def test_tipo_invalido_e_erro():
    pend = dp.validar({"tipo": "edital", "secoes": {}})
    assert niveis(pend) == ["ERRO"]


# ── validar: art. 41, I (marca) ──────────────────────────────────────────────
def test_marca_sem_equivalente_e_erro():
    d = etp(requisitos="Câmeras Intelbras VIP 1230 com resolução de 2 MP, alimentação PoE e IP67.")
    assert "ERRO" in niveis(dp.validar(d), "requisitos")


def test_marca_com_equivalente_ok():
    d = etp(requisitos="Câmeras com resolução de 2 MP e alimentação PoE. Ref.: Intelbras, Hikvision ou equivalente.")
    assert niveis(dp.validar(d), "requisitos") == []


def test_referencia_com_marca_desconhecida_sem_equivalente_e_erro():
    d = etp(requisitos="Luminária LED de 18 W para sobrepor em laje. Ref.: Acmelux X200.")
    assert "ERRO" in niveis(dp.validar(d), "requisitos")


def test_palavra_marca_generica_nao_dispara():
    d = etp(requisitos="Não será exigida marca específica; a marca de qualidade INMETRO é obrigatória quando compulsória.")
    assert niveis(dp.validar(d), "requisitos") == []


# ── validar: tabela, placeholders, limites ───────────────────────────────────
TABELA = "Itens previstos:\nItem | Descrição | Qtd\n1 | Fita | 50\n"


def test_tabela_no_etp_e_aviso():
    assert niveis(dp.validar(etp(quantidades=TABELA + "x" * 40)), "quantidades") == ["AVISO"]


def test_tabela_no_tr_e_erro():
    d = {"tipo": "tr", "secoes": {"objeto": TABELA + "x" * 40}}
    assert "ERRO" in niveis(dp.validar(d), "objeto")


def test_placeholder_e_aviso_e_erro_no_modo_estrito():
    d = etp(pca="Consta do PCA 2026, item [PREENCHER] da UASG 744030.")
    assert niveis(dp.validar(d), "pca") == ["AVISO"]
    assert niveis(dp.validar(d, estrito=True), "pca") == ["ERRO"]


def test_placeholder_no_cabecalho():
    d = etp()
    d["cabecalho"]["processo"] = "[NUMERO DO PROCESSO]"
    assert niveis(dp.validar(d), "cabecalho.processo") == ["AVISO"]


def test_palavra_todo_minuscula_nao_e_placeholder():
    d = etp(solucao="A solução considera todo o ciclo de vida do objeto, sem manutenção ou assistência técnica.")
    assert niveis(dp.validar(d), "solucao") == []


def test_campo_acima_do_limite_e_aviso():
    d = etp(necessidade="Texto longo de justificativa. " * 200)
    assert niveis(dp.validar(d), "necessidade") == ["AVISO"]


# ── validar: valor total x Anexo I ───────────────────────────────────────────
def test_valor_total_confere():
    assert dp.validar(ETP, total_anexo=1240.0) == []


def test_valor_total_divergente_e_erro():
    assert niveis(dp.validar(ETP, total_anexo=1250.0), "valor_total") == ["ERRO"]


def test_valor_total_ausente_e_aviso():
    d = etp()
    del d["valor_total"]
    assert niveis(dp.validar(d, total_anexo=1240.0), "valor_total") == ["AVISO"]


# ── validar: DFD ─────────────────────────────────────────────────────────────
DFD = {
    "tipo": "dfd",
    "secoes": {
        "necessidade": "Reposição de materiais elétricos para manutenção das instalações do CMASM.",
        "objeto": "Materiais elétricos de consumo",
        "quantidade": "Conforme relação anexa",
        "valor": "R$ 1.240,00",
        "data_pretendida": "30/11/2026",
        "prioridade": "Alto",
        "vinculacao": "Não há",
        "area_requisitante": "DME - Seção de Eletrônica",
    },
}


def test_dfd_valido():
    assert dp.validar(DFD) == []


@pytest.mark.parametrize("valor,ok", [("Médio", True), ("baixa", True), ("ALTO - risco operacional", True),
                                      ("Urgente", False)])
def test_dfd_grau_de_prioridade(valor, ok):
    d = copy.deepcopy(DFD)
    d["secoes"]["prioridade"] = valor
    assert (niveis(dp.validar(d), "prioridade") == []) is ok
