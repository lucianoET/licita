"""
PRECO-01 — busca textual no PNCP (pncp.gov.br/api/search), sem token.

Contrato verificado ao vivo em 2026-09-18 (a API não tem documentação oficial):
  - `q` e `tipos_documento` são obrigatórios (sem tipos_documento → HTTP 400);
  - tipos_documento: edital | ata | contrato;
  - filtros que funcionam: ufs (maiúsculas), modalidades, status, pagina, tam_pagina;
  - **`tem_resultado` é ACEITO e IGNORADO** — o total não muda: filtrar no cliente;
  - **parâmetro desconhecido é ignorado em silêncio** — um nome errado devolve tudo
    sem erro, então só mandamos chaves da lista branca;
  - a conexão cai de vez em quando ("Remote end closed connection"): repetir.
Encadeamento do preço: busca → /v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens →
/itens/{n}/resultados (valorUnitarioHomologado).
"""
import pytest

import precos_abertos as pa


# o conftest neutraliza coletar_pncp_texto para o resto da suíte; aqui é o alvo do teste
REAL_COLETAR = pa.coletar_pncp_texto      # capturada no import, antes das fixtures
REAL_GET = pa._get


@pytest.fixture(autouse=True)
def _real(monkeypatch):
    monkeypatch.setattr(pa, "coletar_pncp_texto", REAL_COLETAR)
    pa.limpar_falhas()          # _FALHAS é global: cada teste começa limpo


HIT = {
    "numero_controle_pncp": "00394502000144-1-008775/2025",
    "orgao_cnpj": "00394502000144", "ano": "2025", "numero_sequencial": "8775",
    "orgao_nome": "MUNICIPIO X", "unidade_nome": "UNID", "unidade_codigo": "1759",
    "uf": "RJ", "municipio_nome": "Niterói", "modalidade_licitacao_id": "8",
    "modalidade_licitacao_nome": "Dispensa", "data_publicacao_pncp": "2025-10-13T08:19:23",
    "tem_resultado": True, "title": "Aviso de Contratação Direta nº 11/2025",
    "description": "Aquisição de material elétrico", "item_url": "/compras/00394502000144/2025/8775",
}
ITEM = {"numeroItem": 1, "descricao": "Fita Isolante Elétrica material básico: filme de pvc antichama",
        "quantidade": 27.0, "unidadeMedida": "Unidade", "temResultado": True,
        "valorUnitarioEstimado": 7.24, "materialOuServicoNome": "Material"}
RESULTADO = {"numeroItem": 1, "niFornecedor": "40179209000189",
             "nomeRazaoSocialFornecedor": "DONE COMERCIO LTDA", "quantidadeHomologada": 27.0,
             "valorUnitarioHomologado": 6.0, "dataInclusao": "2025-10-31T12:19:24"}


# ─── contrato da busca ───────────────────────────────────────────────────────
def test_parametro_fora_da_lista_branca_e_erro():
    """A API ignora nome errado em silêncio: melhor estourar do que devolver tudo."""
    with pytest.raises(ValueError):
        pa._params_busca("fita", uf_errado="RJ")


def test_params_busca_obrigatorios_e_filtros():
    p = pa._params_busca("fita isolante", tipos="edital", ufs="RJ", modalidades=6,
                         status="encerradas", pagina=2, tam=50)
    assert p["q"] == "fita isolante" and p["tipos_documento"] == "edital"
    assert p["ufs"] == "RJ" and p["modalidades"] == "6" and p["status"] == "encerradas"
    assert p["pagina"] == 2 and p["tam_pagina"] == 50
    assert "tem_resultado" not in p        # a API ignora: filtro é no cliente


def test_tipo_documento_invalido_e_erro():
    with pytest.raises(ValueError):
        pa._params_busca("fita", tipos="ata_registro_preco")


def test_buscar_pncp_normaliza_e_filtra_por_resultado(monkeypatch):
    sem_resultado = dict(HIT, tem_resultado=False, numero_controle_pncp="x-1-000001/2025")
    monkeypatch.setattr(pa, "_obter",
                        lambda p, params, base=None: {"total": 2, "items": [HIT, sem_resultado]})
    todas = pa.buscar_pncp("fita isolante")
    assert [c["controle_pncp"] for c in todas] == [HIT["numero_controle_pncp"],
                                                   "x-1-000001/2025"]
    c = todas[0]
    assert (c["cnpj"], c["ano"], c["sequencial"]) == ("00394502000144", "2025", "8775")
    assert c["uf"] == "RJ" and c["modalidade"] == "Dispensa"
    assert c["data"] == "2025-10-13"
    assert c["url"].startswith("https://pncp.gov.br/")

    so_com = pa.buscar_pncp("fita isolante", com_resultado=True)
    assert [c["controle_pncp"] for c in so_com] == [HIT["numero_controle_pncp"]]


def test_busca_repete_quando_a_conexao_cai(monkeypatch):
    respostas = [{"_err": "Remote end closed connection without response"},
                 {"total": 1, "items": [HIT]}]
    monkeypatch.setattr(pa, "_get", lambda *a, **k: respostas.pop(0))
    monkeypatch.setattr(pa.time, "sleep", lambda s: None)
    assert len(pa.buscar_pncp("fita isolante")) == 1


# ─── coleta de preços a partir do texto ──────────────────────────────────────
def _falso_obter(monkeypatch, itens=None, resultados=None, itens_extra=None):
    def obter(path, params=None, base=None, tentativas=None):
        if path.endswith("/api/search/"):
            return {"total": 1, "items": [HIT]}
        if path.endswith("/resultados"):
            return resultados if resultados is not None else [RESULTADO]
        if path.endswith("/itens"):
            return itens if itens is not None else [ITEM]
        return {}
    monkeypatch.setattr(pa, "_obter", obter)


def test_coletar_pncp_texto_devolve_fonte_no_formato_comum(monkeypatch):
    _falso_obter(monkeypatch)
    fontes = pa.coletar_pncp_texto("fita isolante")
    assert len(fontes) == 1
    f = fontes[0]
    assert f["precoUnitario"] == 6.0
    assert f["quantidade"] == 27.0
    assert f["niFornecedor"] == "40179209000189"
    assert f["estado"] == "RJ"
    assert f["dataResultado"] == "2025-10-31"
    assert f["origem"] == pa.ORIGEM_BUSCA_PNCP
    assert f["governamental"] is True
    assert f["idCompra"] == HIT["numero_controle_pncp"]
    assert pa._eh_governamental(f)                      # entra na auditoria como pública


def test_filtro_de_palavras_e_ou_nao_e(monkeypatch):
    """Exigir TODAS as palavras zera o resultado — a regra é casar QUALQUER uma."""
    item = dict(ITEM, descricao="FITA AUTOFUSAO 19MM")   # não tem 'isolante'
    _falso_obter(monkeypatch, itens=[item])
    assert pa.coletar_pncp_texto("fita isolante") != []


def test_item_sem_palavra_nenhuma_e_descartado(monkeypatch):
    _falso_obter(monkeypatch, itens=[dict(ITEM, descricao="CIMENTO CP II 50KG")])
    assert pa.coletar_pncp_texto("fita isolante") == []


def test_item_sem_resultado_homologado_e_descartado(monkeypatch):
    _falso_obter(monkeypatch, resultados=[dict(RESULTADO, valorUnitarioHomologado=0)])
    assert pa.coletar_pncp_texto("fita isolante") == []


def test_respeita_teto_de_compras_consultadas(monkeypatch):
    consultas = []

    def obter(path, params=None, base=None, tentativas=None):
        if path.endswith("/api/search/"):
            return {"total": 30, "items": [dict(HIT, numero_sequencial=str(i))
                                           for i in range(30)]}
        consultas.append(path)
        return [ITEM] if path.endswith("/itens") else [RESULTADO]

    monkeypatch.setattr(pa, "_obter", obter)
    pa.coletar_pncp_texto("fita isolante", max_compras=3)
    assert len([c for c in consultas if c.endswith("/itens")]) == 3


# ─── relevância: 'fita veda rosca' entra por causa de 'fita' ─────────────────
def test_relevancia_conta_palavras_casadas():
    termos = {"fita", "isolante", "eletrica"}
    assert pa._relevancia("Fita Isolante Elétrica antichama", termos) == 3
    assert pa._relevancia("Fita veda rosca", termos) == 1
    assert pa._relevancia("Cimento", termos) == 0


def test_fontes_ordenadas_por_relevancia_e_com_o_termo_casado(monkeypatch):
    itens = [dict(ITEM, numeroItem=1, descricao="FITA VEDA ROSCA"),
             dict(ITEM, numeroItem=2, descricao="FITA ISOLANTE ELETRICA 19MM")]

    def obter(path, params=None, base=None, tentativas=None):
        if path.endswith("/api/search/"):
            return {"total": 1, "items": [HIT]}
        if path.endswith("/resultados"):
            n = int(path.split("/itens/")[1].split("/")[0])
            return [dict(RESULTADO, numeroItem=n, valorUnitarioHomologado=5.0 * n)]
        return itens

    monkeypatch.setattr(pa, "_obter", obter)
    fontes = pa.coletar_pncp_texto("fita isolante eletrica")
    assert [f["numeroItemCompra"] for f in fontes] == [2, 1]        # mais aderente primeiro
    assert fontes[0]["palavras_casadas"] == 3 and fontes[1]["palavras_casadas"] == 1


def test_descarta_os_fracos_quando_ha_fontes_aderentes_suficientes(monkeypatch):
    """Com 3+ itens casando todas as palavras, 'fita veda rosca' não entra na mediana."""
    itens = [dict(ITEM, numeroItem=i, descricao="FITA ISOLANTE ELETRICA") for i in (1, 2, 3)]
    itens.append(dict(ITEM, numeroItem=4, descricao="FITA VEDA ROSCA"))

    def obter(path, params=None, base=None, tentativas=None):
        if path.endswith("/api/search/"):
            return {"total": 1, "items": [HIT]}
        if path.endswith("/resultados"):
            n = int(path.split("/itens/")[1].split("/")[0])
            return [dict(RESULTADO, numeroItem=n)]
        return itens

    monkeypatch.setattr(pa, "_obter", obter)
    fontes = pa.coletar_pncp_texto("fita isolante eletrica")
    assert sorted(f["numeroItemCompra"] for f in fontes) == [1, 2, 3]


def test_auditoria_mostra_o_termo_casado():
    f = {"precoUnitario": 10.0, "forma": "PNCP-14133", "governamental": True,
         "palavras_casadas": 2, "origem": pa.ORIGEM_BUSCA_PNCP}
    reg = pa.auditar("texto", [f])
    assert reg["fontes"][0]["palavras_casadas"] == 2


# ─── integração: última fonte quando a CATMAT não devolve preço ─────────────
import srp_main as sm  # noqa: E402


def _item(num, vmerc, produto="fita isolante"):
    return {"num": num, "catmat": "410467", "qtd_sol": 1, "qtd_otm": 1, "qtd": 1, "un": "UN",
            "conversao": "", "desc_tecnica": "FITA ISOLANTE 19MM", "alerta": False,
            "vmerc": vmerc, "mediana_pncp": None, "n_fontes": 0, "data_pesq": "",
            "itens_origem": [num], "entrada_original": produto, "produto": produto,
            "tipo_entrada": "TEXTO", "obs": ""}


def _fonte_pncp(preco):
    return {"precoUnitario": preco, "forma": "PNCP-14133", "governamental": True,
            "origem": pa.ORIGEM_BUSCA_PNCP, "palavras_casadas": 2, "quantidade": 1,
            "dataResultado": "2026-01-13", "niFornecedor": "1", "descricaoItem": "FITA ISOLANTE",
            "siglaUnidadeFornecimento": "UN", "idCompra": "x-1-000001/2026", "numeroItemCompra": 1}


def test_busca_textual_entra_quando_a_catmat_nao_tem_preco(monkeypatch):
    chamadas = {}
    monkeypatch.setattr(pa, "coletar_precos", lambda *a, **k: [])
    monkeypatch.setattr(pa, "coletar_contratacoes", lambda *a, **k: [])
    monkeypatch.setattr(pa, "coletar_pncp_texto",
                        lambda texto, **k: chamadas.setdefault("texto", texto) and None
                        or [_fonte_pncp(6.0), _fonte_pncp(7.0), _fonte_pncp(8.0)])
    processados, auditoria = sm.pesquisar_abertos([_item(1, 6.0)])
    assert processados[0]["mediana_pncp"]
    assert "fita" in chamadas["texto"].lower()
    reg = auditoria[0]
    assert any("textual" in o.lower() for o in reg["observacoes"] + reg["alertas"])


def test_busca_textual_nao_roda_quando_ja_ha_fontes(monkeypatch):
    usou = []
    monkeypatch.setattr(pa, "coletar_precos",
                        lambda *a, **k: [{"precoUnitario": 5.0 + i, "forma": "SISRP"}
                                         for i in range(6)])
    monkeypatch.setattr(pa, "coletar_contratacoes", lambda *a, **k: [])
    monkeypatch.setattr(pa, "coletar_pncp_texto", lambda *a, **k: usou.append(1) or [])
    sm.pesquisar_abertos([_item(1, 6.0)])
    assert usou == []


def test_limita_consultas_de_resultado_por_compra(monkeypatch):
    """Edital grande casa dezenas de itens: uma consulta de resultado por item
    derrubaria o ritmo (e o limite de requisições). Só os mais aderentes."""
    itens = [dict(ITEM, numeroItem=i, descricao=f"FITA ISOLANTE ELETRICA MODELO {i}")
             for i in range(1, 41)]
    consultas = []

    def obter(path, params=None, base=None, tentativas=None):
        if path.endswith("/api/search/"):
            return {"total": 1, "items": [HIT]}
        if path.endswith("/resultados"):
            consultas.append(path)
            return [dict(RESULTADO, numeroItem=int(path.split("/itens/")[1].split("/")[0]))]
        return itens

    monkeypatch.setattr(pa, "_obter", obter)
    fontes = pa.coletar_pncp_texto("fita isolante eletrica")
    assert len(consultas) <= pa.MAX_ITENS_POR_COMPRA
    assert len(fontes) <= pa.MAX_ITENS_POR_COMPRA


# ─── defesa contra compra lenta (uma contratação travou 92 s no /itens real) ──
def test_itens_da_compra_nao_repete_compra_lenta(monkeypatch):
    chamadas = []
    monkeypatch.setattr(pa, "_get", lambda p, params, base=None:
                        chamadas.append(p) or {"_err": "The read operation timed out"})
    monkeypatch.setattr(pa.time, "sleep", lambda s: None)
    assert pa.itens_da_compra("1", "2025", "1") == []
    assert len(chamadas) == 1          # repetir só multiplica a espera


def test_timeout_menor_para_o_pncp(monkeypatch):
    vistos = {}
    monkeypatch.setattr(pa, "_get", REAL_GET)          # o conftest bloqueia _get
    monkeypatch.setattr(pa.urllib.request, "urlopen",
                        lambda req, timeout=None: vistos.setdefault("t", timeout) and None)
    for base, esperado in ((pa.BASE_PNCP, pa.TIMEOUT_PNCP), (None, pa.TIMEOUT)):
        vistos.clear()
        try:
            pa._get("/x", {}, base=base)
        except Exception:
            pass
        assert vistos["t"] == esperado
    assert pa.TIMEOUT_PNCP < pa.TIMEOUT


def test_para_quando_estoura_o_tempo(monkeypatch):
    compras = [dict(HIT, numero_sequencial=str(i)) for i in range(5)]
    consultadas = []
    relogio = iter([0, 0, 1, 999, 999, 999, 999])

    def obter(path, params=None, base=None, tentativas=None):
        if path.endswith("/api/search/"):
            return {"total": 5, "items": compras}
        if path.endswith("/itens"):
            consultadas.append(path)
            return [ITEM]
        return [RESULTADO]

    monkeypatch.setattr(pa, "_obter", obter)
    monkeypatch.setattr(pa.time, "monotonic", lambda: next(relogio))
    pa.limpar_falhas()
    pa.coletar_pncp_texto("fita isolante")
    assert len(consultadas) < 5
    assert any("tempo" in f.lower() for f in pa.falhas())


def test_tempo_e_conferido_tambem_entre_os_itens_da_mesma_compra(monkeypatch):
    """Uma compra com vários itens não pode estourar o teto sozinha."""
    itens = [dict(ITEM, numeroItem=i, descricao="FITA ISOLANTE ELETRICA") for i in range(1, 7)]
    resultados = []
    relogio = iter([0] * 4 + [999] * 40)

    def obter(path, params=None, base=None, tentativas=None):
        if path.endswith("/api/search/"):
            return {"total": 1, "items": [HIT]}
        if path.endswith("/resultados"):
            resultados.append(path)
            return [RESULTADO]
        return itens

    monkeypatch.setattr(pa, "_obter", obter)
    monkeypatch.setattr(pa.time, "monotonic", lambda: next(relogio))
    pa.limpar_falhas()
    pa.coletar_pncp_texto("fita isolante eletrica")
    assert len(resultados) < len(itens)
    assert pa.coleta_incompleta()


# ─── fallback: scan de contratacoes/publicacao quando a busca textual falha ───
def test_fallback_para_o_scan_quando_a_busca_cai(monkeypatch):
    """/api/search sem documentação pode sair do ar; o scan público continua de pé."""
    chamadas = []

    def obter(path, params=None, base=None, tentativas=None):
        chamadas.append(path)
        if path.endswith("/api/search/"):
            return {"_err": 503, "_msg": "indisponível"}
        return {"totalRegistros": 1, "totalPaginas": 1, "paginasRestantes": 0, "data": [{
            "numeroControlePNCP": "00394502000144-1-000708/2026",
            "objetoCompra": "Aquisição de fita isolante e material elétrico",
            "anoCompra": 2026, "sequencialCompra": 708, "modalidadeNome": "Dispensa",
            "modalidadeId": 8, "dataPublicacaoPncp": "2026-08-10T00:00:00",
            "orgaoEntidade": {"cnpj": "00394502000144", "razaoSocial": "MARINHA"},
            "unidadeOrgao": {"ufSigla": "RJ", "municipioNome": "Niterói",
                             "codigoUnidade": "744030", "nomeUnidade": "CMASM"}}]}

    monkeypatch.setattr(pa, "_obter", obter)
    achadas = pa.buscar_pncp("fita isolante", ufs="RJ")
    assert [c["controle_pncp"] for c in achadas] == ["00394502000144-1-000708/2026"]
    assert achadas[0]["uf"] == "RJ" and achadas[0]["cnpj"] == "00394502000144"
    assert any("contratacoes/publicacao" in c for c in chamadas)
    assert pa.coleta_incompleta() is False        # o fallback resolveu: não é falha


def test_scan_filtra_objeto_por_qualquer_palavra(monkeypatch):
    def obter(path, params=None, base=None, tentativas=None):
        if path.endswith("/api/search/"):
            return {"_err": 503}
        return {"paginasRestantes": 0, "data": [
            {"numeroControlePNCP": "a", "objetoCompra": "Aquisição de cimento e areia",
             "anoCompra": 2026, "sequencialCompra": 1, "orgaoEntidade": {"cnpj": "1"},
             "unidadeOrgao": {"ufSigla": "RJ"}},
            {"numeroControlePNCP": "b", "objetoCompra": "Material elétrico: fita, cabos",
             "anoCompra": 2026, "sequencialCompra": 2, "orgaoEntidade": {"cnpj": "2"},
             "unidadeOrgao": {"ufSigla": "RJ"}}]}

    monkeypatch.setattr(pa, "_obter", obter)
    assert [c["controle_pncp"] for c in pa.buscar_pncp("fita isolante")] == ["b"]


def test_scan_usa_modalidades_e_janela_de_datas(monkeypatch):
    vistos = []

    def obter(path, params=None, base=None, tentativas=None):
        if path.endswith("/api/search/"):
            return {"_err": 503}
        vistos.append(params)
        return {"paginasRestantes": 0, "data": []}

    monkeypatch.setattr(pa, "_obter", obter)
    pa.buscar_pncp("fita isolante")
    assert {p["codigoModalidadeContratacao"] for p in vistos} == set(pa.MODALIDADES_SCAN)
    for p in vistos:
        assert len(p["dataInicial"]) == 8 and len(p["dataFinal"]) == 8   # AAAAMMDD


def test_busca_textual_usa_o_termo_de_cada_item_nao_o_cache_da_catmat(monkeypatch):
    """Itens 1..4 do pedido_exemplo compartilham a CATMAT genérica 322027. O cache
    por CATMAT fazia o item 'câmera IP' herdar as fontes achadas pelo texto da
    'fonte de alimentação' — preço de access point virando referência de câmera."""
    termos = []
    monkeypatch.setattr(pa, "coletar_precos", lambda *a, **k: [])
    monkeypatch.setattr(pa, "coletar_contratacoes", lambda *a, **k: [])
    monkeypatch.setattr(pa, "coletar_pncp_texto",
                        lambda texto, **k: termos.append(texto) or [_fonte_pncp(10.0)])
    itens = [_item(1, 8.0, produto="fonte de alimentação 12v"),
             _item(2, 450.0, produto="camera ip dome")]
    sm.pesquisar_abertos(itens)
    assert termos == ["fonte de alimentação 12v", "camera ip dome"]


def test_mesmo_termo_so_consulta_uma_vez(monkeypatch):
    termos = []
    monkeypatch.setattr(pa, "coletar_precos", lambda *a, **k: [])
    monkeypatch.setattr(pa, "coletar_contratacoes", lambda *a, **k: [])
    monkeypatch.setattr(pa, "coletar_pncp_texto",
                        lambda texto, **k: termos.append(texto) or [_fonte_pncp(10.0)])
    sm.pesquisar_abertos([_item(1, 8.0, produto="fita isolante"),
                          _item(2, 8.0, produto="fita isolante")])
    assert termos == ["fita isolante"]
