"""
A API do Dados Abertos limita requisições (HTTP 429 "Rate limit is exceeded.
Try again in N seconds"). Antes, o script imprimia o erro e seguia: o relatório
saía PARCIAL parecendo completo (388 itens de ARP viraram 111 com empenho).

Regra: repetir respeitando a espera informada e, se ainda assim falhar, marcar a
coleta como incompleta — número errado em relatório de execução é pior que erro.
"""
import pytest

import arp_abertos as aa
import precos_abertos as pa


@pytest.mark.parametrize("msg,esperado", [
    ('{ "statusCode": 429, "message": "Rate limit is exceeded. Try again in 22 seconds." }', 22),
    ("Rate limit is exceeded. Try again in 1 second.", 1),
    ("outro erro qualquer", None),
])
def test_segundos_do_429(msg, esperado):
    assert aa._segundos_do_429(msg) == esperado
    assert pa._segundos_do_429(msg) == esperado


def test_paginar_repete_apos_429(monkeypatch):
    chamadas = []
    respostas = [
        {"_err": 429, "_msg": "Rate limit is exceeded. Try again in 1 seconds."},
        {"resultado": [{"a": 1}], "paginasRestantes": 0},
    ]
    monkeypatch.setattr(aa, "_get", lambda p, params, base=None: chamadas.append(params) or respostas.pop(0))
    monkeypatch.setattr(aa.time, "sleep", lambda s: chamadas.append(("dormiu", s)))
    aa.limpar_falhas()
    out = aa._paginar("/x", {})
    assert out == [{"a": 1}]
    assert ("dormiu", 1) in chamadas          # respeitou a espera informada
    assert aa.coleta_incompleta() is False


def test_paginar_marca_incompleto_quando_nao_recupera(monkeypatch):
    monkeypatch.setattr(aa, "_get", lambda p, params, base=None: {"_err": 429, "_msg": "Rate limit is exceeded."})
    monkeypatch.setattr(aa.time, "sleep", lambda s: None)
    aa.limpar_falhas()
    assert aa._paginar("/x", {}) == []
    assert aa.coleta_incompleta() is True
    assert "429" in " ".join(aa.falhas())


def test_erro_comum_tambem_marca_incompleto(monkeypatch):
    monkeypatch.setattr(aa, "_get", lambda p, params, base=None: {"_err": 500, "_msg": "boom"})
    monkeypatch.setattr(aa.time, "sleep", lambda s: None)
    aa.limpar_falhas()
    aa._paginar("/x", {})
    assert aa.coleta_incompleta() is True


def test_precos_abertos_tambem_repete_apos_429(monkeypatch):
    respostas = [
        {"_err": 429, "_msg": "Rate limit is exceeded. Try again in 2 seconds."},
        {"resultado": [{"precoUnitario": 10.0}], "paginasRestantes": 0},
    ]
    dormiu = []
    monkeypatch.setattr(pa, "_get", lambda p, params, base=None: respostas.pop(0))
    monkeypatch.setattr(pa.time, "sleep", lambda s: dormiu.append(s))
    fontes = pa.coletar_precos("467549")
    assert [f["precoUnitario"] for f in fontes] == [10.0]
    assert dormiu == [2]


def test_timeout_repete_uma_vez_so(monkeypatch):
    """Timeout já custou 30 s: repetir 3x deixa o pipeline parado por minutos."""
    chamadas = []
    monkeypatch.setattr(pa, "_get", lambda p, params, base=None:
                        chamadas.append(p) or {"_err": "The read operation timed out"})
    monkeypatch.setattr(pa.time, "sleep", lambda s: None)
    pa._obter("/x", {})
    assert len(chamadas) == 2


def test_queda_de_conexao_ainda_repete_ate_o_limite(monkeypatch):
    chamadas = []
    monkeypatch.setattr(pa, "_get", lambda p, params, base=None:
                        chamadas.append(p) or {"_err": "Remote end closed connection"})
    monkeypatch.setattr(pa.time, "sleep", lambda s: None)
    pa._obter("/x", {})
    assert len(chamadas) == pa.TENTATIVAS
