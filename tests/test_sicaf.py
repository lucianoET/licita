"""
PRECO-03 — situação do fornecedor da fonte de preço (SICAF).

`/modulo-fornecedor/1_consultarFornecedor` (Dados Abertos, sem token) exige
`ativo` e aceita `cnpj` OU `cpf`. A pergunta que a auditoria precisa responder é:
a fonte que entrou na mediana veio de fornecedor com cadastro ativo e habilitado
a licitar? Fonte de fornecedor sem cadastro ativo continua registrada — vira
alerta, não descarte automático.
"""
import pytest

import precos_abertos as pa


REGISTRO = {
    "ativo": True, "cnpj": "01968236000189", "cpf": None, "habilitadoLicitar": True,
    "codigoCnae": 4634601, "nomeCnae": "COMÉRCIO ATACADISTA",
    "nomeMunicipio": "São Gonçalo", "ufSigla": "RJ",
    "naturezaJuridicaId": 2062, "naturezaJuridicaNome": "SOCIEDADE EMPRESÁRIA LIMITADA",
    "porteEmpresaId": 1, "porteEmpresaNome": "MICROEMPRESA",
    "nomeRazaoSocialFornecedor": "MENMAR COMERCIO DE ALIMENTOS LTDA",
}


# o conftest neutraliza consultar_fornecedor para o resto da suíte; aqui é o alvo do teste
REAL_CONSULTAR = pa.consultar_fornecedor


@pytest.fixture(autouse=True)
def _limpar_cache(monkeypatch):
    monkeypatch.setattr(pa, "consultar_fornecedor", REAL_CONSULTAR)
    pa.limpar_cache_sicaf()
    yield
    pa.limpar_cache_sicaf()


def test_normalizar_fornecedor():
    f = pa._normalizar_fornecedor(REGISTRO)
    assert f["ni"] == "01968236000189"
    assert f["nome"] == "MENMAR COMERCIO DE ALIMENTOS LTDA"
    assert f["encontrado"] is True
    assert f["ativo"] is True and f["habilitado"] is True
    assert f["porte"] == "MICROEMPRESA" and f["uf"] == "RJ"


def test_consultar_fornecedor_usa_cnpj_e_exige_ativo(monkeypatch):
    vistos = []
    monkeypatch.setattr(pa, "_get", lambda p, params, base=None: vistos.append((p, params))
                        or {"resultado": [REGISTRO]})
    f = pa.consultar_fornecedor("01.968.236/0001-89")
    path, params = vistos[0]
    assert path.endswith("/modulo-fornecedor/1_consultarFornecedor")
    assert params["ativo"] == "true"
    assert params["cnpj"] == "01968236000189" and "cpf" not in params
    assert f["habilitado"] is True


def test_consultar_fornecedor_cpf_para_11_digitos(monkeypatch):
    vistos = []
    monkeypatch.setattr(pa, "_get", lambda p, params, base=None: vistos.append(params) or {"resultado": []})
    pa.consultar_fornecedor("123.456.789-09")
    assert vistos[0]["cpf"] == "12345678909" and "cnpj" not in vistos[0]


def test_consultar_fornecedor_sem_cadastro_ativo(monkeypatch):
    monkeypatch.setattr(pa, "_get", lambda p, params, base=None: {"resultado": []})
    f = pa.consultar_fornecedor("01968236000189")
    assert f == {"ni": "01968236000189", "encontrado": False, "ativo": False, "habilitado": False}


def test_consultar_fornecedor_usa_cache(monkeypatch):
    chamadas = []
    monkeypatch.setattr(pa, "_get", lambda p, params, base=None: chamadas.append(params)
                        or {"resultado": [REGISTRO]})
    pa.consultar_fornecedor("01968236000189")
    pa.consultar_fornecedor("01968236000189")
    assert len(chamadas) == 1


def test_anotar_sicaf_consulta_cada_fornecedor_uma_vez(monkeypatch):
    chamadas = []
    monkeypatch.setattr(pa, "_get", lambda p, params, base=None: chamadas.append(params)
                        or {"resultado": [REGISTRO]})
    fontes = [{"niFornecedor": "01968236000189"}, {"niFornecedor": "01968236000189"},
              {"niFornecedor": None}]
    pa.anotar_sicaf(fontes)
    assert len(chamadas) == 1
    assert fontes[0]["sicaf"]["habilitado"] is True
    assert fontes[1]["sicaf"] is fontes[0]["sicaf"]
    assert "sicaf" not in fontes[2]          # fonte sem CNPJ não gera consulta


def test_auditoria_registra_e_alerta_fornecedor_sem_sicaf():
    fontes = [
        {"precoUnitario": 10.0, "forma": "SISRP", "niFornecedor": "1",
         "sicaf": {"encontrado": True, "ativo": True, "habilitado": True, "porte": "EPP"}},
        {"precoUnitario": 11.0, "forma": "SISRP", "niFornecedor": "2",
         "sicaf": {"encontrado": False, "ativo": False, "habilitado": False}},
        {"precoUnitario": 12.0, "forma": "SISPP", "niFornecedor": "3",
         "sicaf": {"encontrado": True, "ativo": True, "habilitado": False}},
    ]
    reg = pa.auditar("467549", fontes, alvo=11.0)
    habilitadas = [f for f in reg["fontes"] if f["habilitada"]]
    assert all("sicaf" in f for f in reg["fontes"])
    assert habilitadas[0]["sicaf"]["habilitado"] is True
    alerta = " ".join(reg["alertas"])
    assert "SICAF" in alerta
    assert "2" in alerta and "3" in alerta      # os dois CNPJs problemáticos


def test_auditoria_sem_anotacao_nao_alerta_sicaf():
    fontes = [{"precoUnitario": 10.0, "forma": "SISRP"}, {"precoUnitario": 11.0, "forma": "SISRP"},
              {"precoUnitario": 12.0, "forma": "SISPP"}]
    reg = pa.auditar("467549", fontes, alvo=11.0)
    assert "SICAF" not in " ".join(reg["alertas"])


# ─── integração com o fluxo do processo ──────────────────────────────────────
openpyxl = pytest.importorskip("openpyxl")

import srp_main as sm  # noqa: E402


def _item(num, vmerc):
    return {"num": num, "catmat": "467549", "qtd_sol": 1, "qtd_otm": 1, "qtd": 1, "un": "UN",
            "conversao": "", "desc_tecnica": "CABO DE REDE CAT6", "alerta": False,
            "vmerc": vmerc, "mediana_pncp": None, "n_fontes": 0, "data_pesq": "",
            "itens_origem": [num], "entrada_original": "cabo", "produto": "cabo",
            "tipo_entrada": "CATÁLOGO", "obs": ""}


def _fonte(preco, ni, forma="SISPP"):
    return {"precoUnitario": preco, "dataCompra": "2026-08-01", "forma": forma, "modalidade": 6,
            "codigoUasg": "744030", "niFornecedor": ni, "nomeFornecedor": "FORNECEDOR " + ni,
            "quantidade": 1, "idCompra": 1, "numeroItemCompra": 1, "descricaoItem": "CABO"}


def test_pesquisar_abertos_consulta_sicaf_so_das_fontes_da_mediana(monkeypatch):
    """Uma consulta por fornecedor de fonte habilitada — não pelas 100 fontes do painel."""
    fontes = ([_fonte(10.0, "1"), _fonte(11.0, "2", "SISRP"), _fonte(12.0, "3")]
              + [_fonte(500.0 + i, f"9{i}") for i in range(20)])
    consultados = []
    monkeypatch.setattr(pa, "coletar_precos", lambda *a, **k: [dict(f) for f in fontes])
    monkeypatch.setattr(pa, "coletar_contratacoes", lambda *a, **k: [])
    monkeypatch.setattr(pa, "consultar_fornecedor",
                        lambda ni: consultados.append(str(ni)) or
                        {"ni": str(ni), "encontrado": True, "ativo": True,
                         "habilitado": str(ni) != "2", "porte": "EPP"})
    _, auditoria = sm.pesquisar_abertos([_item(1, 10.0)])
    reg = auditoria[0]
    habilitadas = [f for f in reg["fontes"] if f["habilitada"]]
    assert habilitadas and all(f["sicaf"] for f in habilitadas)
    assert set(consultados) <= {f["cnpj_fornecedor"] for f in habilitadas}
    assert len(consultados) <= len(habilitadas)
    assert "SICAF" in " ".join(reg["alertas"])


def test_aba_fontes_traz_situacao_sicaf(tmp_path):
    fontes = [dict(_fonte(10.0, "1"), sicaf={"encontrado": True, "ativo": True,
                                             "habilitado": True, "porte": "MICROEMPRESA"}),
              dict(_fonte(11.0, "2", "SISRP"), sicaf={"encontrado": False, "ativo": False,
                                                      "habilitado": False}),
              dict(_fonte(12.0, "3"), sicaf=None)]
    auditoria = [pa.auditar("467549", fontes, alvo=11.0, item=1, descricao="CABO")]
    arq = tmp_path / "p.xlsx"
    sm.gerar_planilha([_item(1, 10.0)], str(arq), auditoria=auditoria)
    linhas = [[c.value for c in row] for row in openpyxl.load_workbook(arq)["FONTES"].iter_rows()]
    cab = next(l for l in linhas if l[0] == "ITEM")
    assert "SICAF" in cab
    col = cab.index("SICAF")
    dados = [l for l in linhas[linhas.index(cab) + 1:] if l[0] == 1]
    situacoes = [l[col] for l in dados]
    assert "HABILITADO" in situacoes
    assert any(s and "NÃO" in s for s in situacoes)   # fornecedor sem cadastro ativo
    assert "-" in situacoes                            # fonte sem consulta
