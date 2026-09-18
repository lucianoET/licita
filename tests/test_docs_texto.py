"""
Tarefas 2 e 3 (Fase 2): texto_puro() e blocos_txt() de docs_processo.
Regras de texto para o Compras.gov: references/normas.md.
"""
import copy
import json
from pathlib import Path

import pytest

import docs_processo as dp

RAIZ = Path(__file__).resolve().parents[1]
ETP = json.loads((RAIZ / "examples" / "conteudo_etp_exemplo.json").read_text(encoding="utf-8"))


# ── texto_puro ───────────────────────────────────────────────────────────────
@pytest.mark.parametrize("entrada,saida", [
    ("200×4,8 mm", "200x4,8 mm"),
    ("tensão ≥ 600 V", "tensão >= 600 V"),
    ("perda ≤ 0,35 dB/km", "perda <= 0,35 dB/km"),
    ("tolerância ±5%", "tolerância +/-5%"),
    ("entrada → saída", "entrada -> saída"),
    ("18–19 mm", "18-19 mm"),
    ("item — observação", "item - observação"),
    ("“aspas” e ‘simples’", "\"aspas\" e 'simples'"),
    ("• primeiro", "- primeiro"),
    ("etc…", "etc..."),
    ("de –10°C a +80°C", "de -10 graus C a +80 graus C"),
    ("ângulo de 90°", "ângulo de 90 graus"),
    ("resistência 10 Ω", "resistência 10 ohm"),
    ("100 µF", "100 uF"),
    ("área 2,5 mm²", "área 2,5 mm2"),
    ("valor R$ 10", "valor R$ 10"),
    ("Marca® registrada", "Marca registrada"),
    ("**negrito** simples", "negrito simples"),
])
def test_texto_puro_simbolos(entrada, saida):
    assert dp.texto_puro(entrada) == saida


def test_texto_puro_preserva_ordinal_e_acentos():
    assert dp.texto_puro("art. 9º, nº 58 – ação") == "art. 9º, nº 58 - ação"


def test_texto_puro_normaliza_espacos_e_linhas():
    assert dp.texto_puro("  a   b  \n\n\n\nc  ") == "a b\n\nc"


def test_texto_puro_idempotente():
    s = "de –10°C a 80°C, ≥ 600 V, 200×4 mm • ok…"
    assert dp.texto_puro(dp.texto_puro(s)) == dp.texto_puro(s)


def test_texto_puro_vazio():
    assert dp.texto_puro(None) == ""
    assert dp.texto_puro("") == ""


def test_simbolos_trocados():
    assert dp.simbolos_trocados("200×4 ≥ 5") == ["×", "≥"]
    assert dp.simbolos_trocados("sem nada") == []


# ── blocos_txt ───────────────────────────────────────────────────────────────
def test_blocos_primeira_linha_rascunho():
    assert dp.blocos_txt(ETP).splitlines()[0] == "RASCUNHO - REVISAR ANTES DE INSERIR NO SISTEMA"


def test_blocos_em_ordem_e_numerados():
    txt = dp.blocos_txt(ETP)
    titulos = [l for l in txt.splitlines() if l.startswith("=== ")]
    assert len(titulos) == 14
    assert titulos[0] == "=== 2 DESCRIÇÃO DA NECESSIDADE ==="        # 1 = Informações Básicas
    assert titulos[-1] == "=== 15 DECLARAÇÃO DE VIABILIDADE ==="


def test_blocos_numeracao_estavel_sem_secao():
    d = copy.deepcopy(ETP)
    del d["secoes"]["requisitos"]
    d["secoes"]["correlatas"] = "   "
    txt = dp.blocos_txt(d)
    assert "=== 4 " not in txt          # requisitos: campo 4 da tela
    assert "=== 10 " not in txt         # correlatas: campo 10
    assert "=== 5 LEVANTAMENTO DE MERCADO" in txt


def test_blocos_texto_puro_e_paragrafos_preservados():
    d = copy.deepcopy(ETP)
    d["secoes"]["requisitos"] = "**Tensão** ≥ 600 V – antichama.\n\nSegundo parágrafo, 200×4 mm."
    txt = dp.blocos_txt(d)
    assert "Tensão >= 600 V - antichama.\n\nSegundo parágrafo, 200x4 mm." in txt
    for simbolo, _ in dp.SIMBOLOS:
        assert simbolo not in txt


def test_blocos_cabecalho_com_uasg_e_objeto():
    linhas = dp.blocos_txt(ETP).splitlines()
    assert linhas[2] == "ESTUDO TÉCNICO PRELIMINAR - CMASM (UASG 744030)"
    assert linhas[3].startswith("Objeto: Registro de preços")
