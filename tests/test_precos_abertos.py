"""
Testes das funções puras de precos_abertos.py (LIB-03).

Migra 1:1 as asserções do `_selftest()` (uma função test_* por bloco, para
granularidade de falha) e adiciona os casos de borda documentados em
CONCERNS.md/01-RESEARCH.md: all-outliers, single-price, zero-division em
simplificar_similares e parsing de preço malformado.

Todas as funções sob teste são puras (sem I/O de rede) — testes com literais.
"""
import pytest

from precos_abertos import (
    _parse_preco_br,
    compor_mediana,
    decode_jwt_exp,
    estatisticas,
    simplificar_similares,
)


def _fontes(valores):
    """Converte lista de floats no formato de fontes da API ({precoUnitario})."""
    return [{"precoUnitario": v} for v in valores]


# ---------------------------------------------------------------------------
# estatisticas
# ---------------------------------------------------------------------------

def test_estatisticas_remove_outliers():
    # migrado de _selftest: 1000 e 0.01 são outliers vs mediana bruta (12)
    e = estatisticas(_fontes([10, 11, 12, 12, 13, 1000, 0.01]))
    assert e["n_validos"] == 5
    assert e["mediana_bruta"] == 12
    assert e["n_fontes"] == 7


def test_estatisticas_lista_vazia_retorna_none():
    assert estatisticas([]) is None
    # fontes sem precoUnitario válido (None, 0, negativo) também viram vazio
    assert estatisticas(_fontes([0, -5]) + [{"outro": 1}]) is None


def test_estatisticas_single_price():
    # 1 preço: mediana == o próprio valor, desvio 0, sem quebrar
    e = estatisticas(_fontes([42.0]))
    assert e["n_fontes"] == 1
    assert e["n_validos"] == 1
    assert e["mediana_bruta"] == 42.0
    assert e["cv_pct"] == 0.0


def test_estatisticas_valores_extremos_nao_quebra():
    # borda all-outliers: mesmo com dispersão extrema, a banda é centrada na
    # mediana bruta (que sempre cai dentro da própria banda), então o fallback
    # `or precos` garante n_validos >= 1 — o contrato é "não quebra, retorna dict"
    e = estatisticas(_fontes([0.01, 1e9]))
    assert e is not None
    assert e["n_validos"] >= 1
    assert e["n_fontes"] == 2


# ---------------------------------------------------------------------------
# compor_mediana
# ---------------------------------------------------------------------------

def test_compor_mediana_trio_igual_ao_alvo():
    # migrado de _selftest: escolhe trio com mediana == alvo
    c = compor_mediana(_fontes([5, 8, 10, 11, 12, 40]), alvo=11)
    assert c["mediana"] == 11
    assert c["selecionados"] == [10, 11, 12]
    assert c["delta_alvo_pct"] == 0.0
    assert c["n"] == 3


def test_compor_mediana_alvo_abaixo_de_todos():
    # alvo 10 com preços a partir de 50: nada na faixa de 0,33 a 3x → sem mediana.
    # Compor assim mesmo daria um número que nenhuma fonte sustenta (ver
    # tests/test_outliers_mediana.py).
    assert compor_mediana(_fontes([50, 60, 70]), alvo=10) is None


def test_compor_mediana_um_preco_na_faixa_do_alvo():
    # migrado de _selftest: apenas 1 preço dentro da faixa do alvo → não quebra
    c3 = compor_mediana(_fontes([5, 6, 100]), alvo=100)
    assert c3 and c3["mediana"] > 0


def test_compor_mediana_single_price():
    # borda: lista com exatamente 1 preço válido → retorna n==1 sem erro
    c = compor_mediana(_fontes([42.0]), alvo=50)
    assert c["n"] == 1
    assert c["mediana"] == 42.0
    assert c["selecionados"] == [42.0]
    assert c["delta_alvo_pct"] == -16.0  # (42/50 - 1) * 100


def test_compor_mediana_sem_ninguem_na_banda_nao_compoe():
    # borda: TODOS os preços fora da banda [alvo/3, alvo*3] → não há fonte
    # comparável, então não há mediana a defender
    assert compor_mediana(_fontes([100, 200, 300]), alvo=1) is None


def test_compor_mediana_sem_precos_ou_sem_alvo_retorna_none():
    assert compor_mediana([], alvo=10) is None
    assert compor_mediana(_fontes([10, 20]), alvo=None) is None
    assert compor_mediana(_fontes([10, 20]), alvo=0) is None


# ---------------------------------------------------------------------------
# simplificar_similares
# ---------------------------------------------------------------------------

def test_simplificar_mesmo_catmat_alvos_proximos_unifica_na_maior():
    # migrado de _selftest: mesmo CATMAT + alvos próximos → unifica na maior,
    # registrando mediana_original no item alterado
    itens = [{"catalogo": "150413", "alvo": 14.0, "composta": {"mediana": 12.0}},
             {"catalogo": "150413", "alvo": 15.0, "composta": {"mediana": 18.0}}]
    simplificar_similares(itens, tol_pct=15)
    assert itens[0]["composta"]["mediana"] == 18.0
    assert itens[0]["composta"]["mediana_original"] == 12.0
    assert itens[1]["composta"]["mediana"] == 18.0
    assert "mediana_original" not in itens[1]["composta"]


def test_simplificar_catmats_diferentes_nao_mistura():
    # migrado de _selftest: CATMATs diferentes com alvo próximo NÃO se misturam
    itens2 = [{"catalogo": "AAA", "alvo": 100.0, "composta": {"mediana": 95.0}},
              {"catalogo": "BBB", "alvo": 105.0, "composta": {"mediana": 9000.0}}]
    simplificar_similares(itens2, tol_pct=15)
    assert itens2[0]["composta"]["mediana"] == 95.0
    assert itens2[1]["composta"]["mediana"] == 9000.0


def test_simplificar_alvo_zero_nao_lanca_zerodivision():
    # borda (Plano 02 Task 3, threat T-02-DOS): item com alvo=0 não pode
    # provocar ZeroDivisionError. Hoje o filtro `com = [...]` já exclui
    # alvo falsy da iteração, e a guarda interna protege a divisão — o teste
    # trava a regressão dos dois caminhos.
    itens = [{"catalogo": "X", "alvo": 0, "composta": {"mediana": 5.0}},
             {"catalogo": "X", "alvo": 10.0, "composta": {"mediana": 8.0}}]
    resultado = simplificar_similares(itens, tol_pct=15)
    # item com alvo=0 fica intocado; item válido isolado não é unificado
    assert resultado[0]["composta"]["mediana"] == 5.0
    assert resultado[1]["composta"]["mediana"] == 8.0


# ---------------------------------------------------------------------------
# _parse_preco_br (input validation — threat T-04-VAL / ASVS V5)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("entrada,esperado", [
    ("1.234,56", 1234.56),   # formato BR: '.' milhar, ',' decimal
    ("1234,56", 1234.56),    # só vírgula decimal
    ("1234.56", 1234.56),    # formato JSON-LD: ponto decimal
    ("89", 89.0),            # inteiro puro
    ("R$", None),            # malformado: só símbolo de moeda
    ("", None),              # malformado: vazio
    (None, None),            # malformado: None (vira "None" → ValueError)
    # Teste de caracterização: "1.234.56" (ponto como milhar SEM vírgula
    # decimal) — o parser atual NÃO trata este formato: não há ',' na string,
    # então nenhum replace ocorre e float("1.234.56") lança ValueError → None.
    # Comportamento real observado e fixado aqui (não é correção pedida por LIB-03).
    ("1.234.56", None),
])
def test_parse_preco_br(entrada, esperado):
    assert _parse_preco_br(entrada) == esperado


# ---------------------------------------------------------------------------
# decode_jwt_exp (informativo — NÃO valida assinatura, ver docstring da função)
# ---------------------------------------------------------------------------

def test_decode_jwt_exp_token_valido_retorna_segundos_restantes():
    import base64 as b64
    import json as js
    import time as t
    exp = t.time() + 600  # expira em ~10 min
    payload = b64.urlsafe_b64encode(js.dumps({"exp": exp}).encode()).decode().rstrip("=")
    token = f"Bearer aaa.{payload}.bbb"
    restante = decode_jwt_exp(token)
    assert 590 < restante <= 600


def test_decode_jwt_exp_token_invalido_retorna_negativo():
    assert decode_jwt_exp("nao-e-um-jwt") == -1
    assert decode_jwt_exp("") == -1


# ── composição da mediana: proximidade do alvo, para qualquer lado ──────────
# (decisão do usuário em 2026-09-17: não há preferência por mediana acima nem
# abaixo do alvo; vale a mais próxima. Empate: mais fontes, depois mais coesa.)

def test_compor_mediana_escolhe_a_mais_proxima_mesmo_abaixo_do_alvo():
    # abaixo: 9.8 (dist 0,2) vence acima: 11 (dist 1,0)
    c = compor_mediana(_fontes([9.6, 10.0, 11.0]), alvo=9.8)
    assert c["mediana"] == pytest.approx(9.8)
    assert c["selecionados"] == [9.6, 10.0]


def test_compor_mediana_empate_prefere_tres_fontes():
    # alvo 10: trio [9, 10, 11] e par [9, 11] dão mediana 10; vence o trio
    c = compor_mediana(_fontes([9, 10, 11]), alvo=10)
    assert c["n"] == 3 and c["mediana"] == pytest.approx(10)
