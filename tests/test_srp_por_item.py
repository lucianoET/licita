"""
Testes de srp_por_item.py (correções da revisão da Fase 1: CR-01, WR-01, WR-07).

Só funções puras / de arquivo — nenhuma chamada à API SERPRO. O import do
módulo não pode ter efeito colateral (o fluxo roda só em main()).
"""
import json

import pytest

import srp_por_item as spi


# ── CR-01: linha de log não pode quebrar quando não há mediana ──────────────
@pytest.mark.parametrize("status", ["SEM_FONTES", "SEM_FONTES_VALIDAS",
                                    "ERRO_INSERT", "ERRO_FONTES"])
def test_formatar_linha_sem_mediana_nao_lanca(status):
    linha = spi.formatar_linha(4, status, 120.0, None, "ALICATE UNIVERSAL 8 POL")
    assert status in linha
    assert "—" in linha          # mediana ausente sinalizada
    assert "---" in linha        # sem razão calculável


def test_formatar_linha_com_mediana_classifica_razao():
    ok = spi.formatar_linha(0, "OK", 100.0, 110.0, "X")
    revisar = spi.formatar_linha(0, "OK", 100.0, 300.0, "X")
    assert "R$110.00" in ok and "| OK |" in ok
    assert "REVISAR" in revisar


# ── WR-07: estado corrompido não pode ser zerado em silêncio ───────────────
def test_load_state_arquivo_inexistente_retorna_vazio(tmp_path):
    assert spi.load_state(tmp_path / "nao_existe.json") == {"itens": {}}


def test_load_state_corrompido_aborta(tmp_path):
    p = tmp_path / "estado.json"
    p.write_text("{ isto não é json", encoding="utf-8")
    with pytest.raises(SystemExit):
        spi.load_state(p)


def test_load_state_valido(tmp_path):
    p = tmp_path / "estado.json"
    p.write_text(json.dumps({"itens": {"3": {"status": "OK"}}}), encoding="utf-8")
    assert spi.load_state(p)["itens"]["3"]["status"] == "OK"


# ── WR-01: fontes habilitadas na API == fontes da mediana composta ─────────
def _fonte(fid, preco, tipo="SISPP"):
    return {"idItemCotacaoFonte": fid, "precoUnitario": preco, "tipoFonte": tipo}


def test_planejar_fontes_habilita_so_as_da_composicao():
    # caso reproduzido na revisão: [10, 11, 12], alvo 11.5 → composição [11, 12]
    fontes = [_fonte(1, 10.0), _fonte(2, 11.0), _fonte(3, 12.0)]
    plano = spi.planejar_fontes(fontes, 11.5)
    assert plano["status"] == "OK"
    assert sorted(plano["habilitar"]) == [2, 3]
    assert plano["desabilitar"] == [1]
    assert plano["mediana"] == pytest.approx(11.5)
    assert plano["n"] == 2


def test_planejar_fontes_mantem_governamental_e_recalcula_mediana():
    # composição ótima p/ alvo 10.5 é [10, 11] (mediana 10.5), que deixa de
    # fora a única governamental (SISRP, 20). A IN exige ≥1 governamental
    # habilitada → ela volta, e a mediana informada passa a ser a do
    # conjunto realmente habilitado: median(10, 11, 20) = 11.
    fontes = [_fonte(1, 10.0, "OUTRA"), _fonte(2, 11.0, "OUTRA"),
              _fonte(3, 20.0, "SISRP")]
    plano = spi.planejar_fontes(fontes, 10.5)
    assert sorted(plano["habilitar"]) == [1, 2, 3]
    assert plano["desabilitar"] == []
    assert plano["mediana"] == pytest.approx(11.0)
    assert plano["n"] == 3


def test_planejar_fontes_outliers_sempre_desabilitados():
    fontes = [_fonte(1, 1.0), _fonte(2, 100.0), _fonte(3, 105.0), _fonte(4, 900.0)]
    plano = spi.planejar_fontes(fontes, 100.0)
    assert 1 in plano["desabilitar"] and 4 in plano["desabilitar"]
    assert set(plano["habilitar"]) == {2, 3}
    # nenhuma fonte fica nas duas listas nem de fora
    assert not set(plano["habilitar"]) & set(plano["desabilitar"])
    assert set(plano["habilitar"]) | set(plano["desabilitar"]) == {1, 2, 3, 4}


def test_planejar_fontes_sem_fontes():
    assert spi.planejar_fontes([], 10.0)["status"] == "SEM_FONTES"


def test_selecionar_fontes_aplica_plano_na_api_so_com_put(monkeypatch):
    # a API recebe exatamente o plano: habilita as da composição, desabilita
    # as demais — e nenhuma fonte é apagada (só PUT true/false)
    fontes = [_fonte(1, 10.0), _fonte(2, 11.0), _fonte(3, 12.0)]
    chamadas = []
    monkeypatch.setattr(spi, "api_get", lambda path, timeout=10: (200, {"content": fontes}))
    monkeypatch.setattr(spi, "api_put",
                        lambda path, body, timeout=10: chamadas.append((path, body)) or (200, {}))
    med, n, status = spi.selecionar_fontes_para_item(999, 10.0, 0.15)  # alvo 11.5
    assert (status, n) == ("OK", 2)
    assert med == pytest.approx(11.5)
    estado = {p.rsplit("/", 1)[1]: b for p, b in chamadas}
    assert estado == {"1": False, "2": True, "3": True}
