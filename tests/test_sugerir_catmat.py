"""
Descobridor de CATMAT — replica a busca manual do Compras.gov:
termo simples -> PDM (padrão descritivo, cujo nome é o substantivo do produto)
-> itens do PDM -> ranqueados pelo número de contratações.

O nome da CLASSE não serve de índice ("câmera" está em "EQUIPAMENTO DE GRAVAÇÃO E
REPRODUÇÃO DE VÍDEO"); o nome do PDM serve ("CAMERA DE VIDEO").

O CATMAT achado é chave de BUSCA de preço; a especificação do item é a do TR.
"""
import json

import pytest

import precos_abertos as pa

PDMS = [
    {"codigoPdm": 1001, "nomePdm": "CAMERA DE VIDEO", "codigoClasse": 5836},
    {"codigoPdm": 1002, "nomePdm": "CAMERA FOTOGRAFICA", "codigoClasse": 6720},
    {"codigoPdm": 1003, "nomePdm": "ROLO PRESSOR", "codigoClasse": 5836},
    {"codigoPdm": 1004, "nomePdm": "FITA ISOLANTE", "codigoClasse": 5970},
]
ITENS = {
    1001: [
        {"codigoItem": 150000, "descricaoItem": "CÂMERA DE VÍDEO, TIPO: IP, RESOLUÇÃO: 2 MP",
         "codigoPdm": 1001, "codigoClasse": 5836},
        {"codigoItem": 150001, "descricaoItem": "CÂMERA DE VÍDEO, TIPO: IP DOME, RESOLUÇÃO: 4 MP",
         "codigoPdm": 1001, "codigoClasse": 5836},
        {"codigoItem": 150002, "descricaoItem": "CÂMERA DE VÍDEO, TIPO: ANALÓGICA",
         "codigoPdm": 1001, "codigoClasse": 5836},
    ],
    1002: [{"codigoItem": 160000, "descricaoItem": "CÂMERA FOTOGRÁFICA, TIPO: DSLR",
            "codigoPdm": 1002, "codigoClasse": 6720}],
}
CONTAGEM = {150000: 120, 150001: 45, 150002: 0, 160000: 7}

# o conftest neutraliza estas funções para o resto da suíte; aqui elas são o
# objeto do teste, então guardamos as implementações reais
REAL_SUGERIR = pa.sugerir_catmat
REAL_CONFERIR = pa.conferir_catmat


@pytest.fixture
def api(monkeypatch, tmp_path):
    monkeypatch.setenv("CATALOGO_PDM_CACHE", str(tmp_path / "pdm.json"))

    def falso_get(path, params, base=None):
        if "3_consultarPdmMaterial" in path:
            return {"resultado": PDMS if params.get("pagina", 1) == 1 else [],
                    "paginasRestantes": 0}
        if "4_consultarItemMaterial" in path:
            if params.get("codigoItem"):
                todos = [i for lista in ITENS.values() for i in lista]
                achados = [i for i in todos if str(i["codigoItem"]) == str(params["codigoItem"])]
                return {"resultado": achados, "paginasRestantes": 0}
            return {"resultado": ITENS.get(params.get("codigoPdm"), []), "paginasRestantes": 0}
        if "1_consultarMaterial" in path:
            if params.get("tipo") == "codigoPdm":
                # o painel devolve as COMPRAS do PDM: a contagem por CATMAT sai daqui
                compras = []
                for item in ITENS.get(int(params["codigo"]), []):
                    compras += [{"codigoItemCatalogo": item["codigoItem"],
                                 "descricaoItem": item["descricaoItem"],
                                 "precoUnitario": 10.0}] * CONTAGEM.get(item["codigoItem"], 0)
                return {"totalRegistros": len(compras), "resultado": compras,
                        "paginasRestantes": 0}
            return {"totalRegistros": CONTAGEM.get(int(params["codigo"]), 0), "resultado": []}
        raise AssertionError("endpoint inesperado: " + path)

    monkeypatch.setattr(pa, "_get", falso_get)
    monkeypatch.setattr(pa, "sugerir_catmat", REAL_SUGERIR)
    monkeypatch.setattr(pa, "conferir_catmat", REAL_CONFERIR)
    pa.limpar_cache_catalogo()
    return falso_get


def test_palavras_normaliza_e_descarta_ruido():
    assert pa._palavras("Câmera IP  de 2 MP") == ["camera", "ip", "mp"]


def test_pdms_por_termo(api):
    assert [p["codigoPdm"] for p in pa.pdms_por_termo("camera de video")][0] == 1001
    assert [p["codigoPdm"] for p in pa.pdms_por_termo("fita isolante")] == [1004]


def test_pdms_por_termo_ignora_produto_diferente(api):
    assert all(p["codigoPdm"] != 1003 for p in pa.pdms_por_termo("camera"))


def test_catalogo_pdm_fica_em_cache_no_disco(api, tmp_path, monkeypatch):
    pa.pdms_por_termo("camera")
    cache = tmp_path / "pdm.json"
    assert cache.exists()
    assert len(json.loads(cache.read_text(encoding="utf-8"))["pdms"]) == 4
    # segunda chamada não vai à rede
    monkeypatch.setattr(pa, "_get", lambda *a, **k: (_ for _ in ()).throw(AssertionError("foi à rede")))
    pa.limpar_cache_catalogo()
    assert pa.pdms_por_termo("camera")


def test_sugerir_catmat_ranqueia_por_contratacoes(api):
    s = pa.sugerir_catmat("camera ip")
    assert [c["catmat"] for c in s] == [150000, 150001]     # sem compras fica de fora
    assert s[0]["n_contratacoes"] == 120
    assert s[0]["pdm"] == 1001
    assert "CÂMERA DE VÍDEO" in s[0]["descricao"]


def test_sugerir_catmat_sem_correspondencia(api):
    assert pa.sugerir_catmat("guarda-chuva") == []


def test_sugerir_catmat_aceita_pdm_explicito(api):
    assert pa.sugerir_catmat("camera", pdm=1002)[0]["catmat"] == 160000


def test_conferir_catmat_detecta_descricao_incompativel(api):
    ok, desc = pa.conferir_catmat("150000", "fonte de alimentação 12 V")
    assert ok is False and "CÂMERA" in desc
    ok, _ = pa.conferir_catmat("150000", "câmera IP dome 4 MP")
    assert ok is True


def test_conferir_catmat_olha_o_substantivo_e_nao_a_especificacao(monkeypatch):
    monkeypatch.setattr(pa, "conferir_catmat", REAL_CONFERIR)
    # 410467 é SACOLA; a palavra "fita" pode aparecer no meio da especificação,
    # mas o produto é outro — a conferência compara o substantivo (antes da vírgula)
    monkeypatch.setattr(pa, "_get", lambda path, params, base=None: {"resultado": [{
        "codigoItem": 410467,
        "descricaoItem": "SACOLA, MATERIAL: PLÁSTICO BIODEGRADÁVEL, LARGURA: 50 CM, "
                         "CARACTERÍSTICAS ADICIONAIS: COM FITA DE VEDAÇÃO"}]})
    ok, _ = pa.conferir_catmat("410467", "fita isolante")
    assert ok is False


def test_conferir_catmat_desconhecido(api):
    assert pa.conferir_catmat("999999", "qualquer coisa") == (None, "")


# ── integração: a auditoria acusa CATMAT incompatível e sugere alternativas ──
import srp_main as sm  # noqa: E402


def test_alerta_quando_a_mediana_nao_chega_perto_do_alvo(monkeypatch, api):
    # CATMAT serve como chave de busca; o que a reprova é não sustentar o alvo.
    # fonte de alimentação (mediana ~30) para um item de alvo 585 = inútil
    monkeypatch.setattr(pa, "coletar_precos",
                        lambda *a, **k: [{"precoUnitario": p, "forma": "SISPP"} for p in (28., 30., 32.)])
    monkeypatch.setattr(pa, "conferir_catmat", lambda *a, **k: (False, "FONTE ALIMENTAÇÃO, ESTABILIZADA"))
    monkeypatch.setattr(pa, "sugerir_catmat",
                        lambda *a, **k: [{"catmat": 604559, "descricao": "CÂMERA VÍDEO, TIPO: PTZ",
                                          "n_contratacoes": 82, "pdm": 1, "classe": 2}])
    item = {"num": 1, "catmat": "322027", "un": "UN", "vmerc": 450.0,
            "desc_tecnica": "CÂMERA IP DOME 4 MP", "produto": "camera ip"}
    _, auditoria = sm.pesquisar_abertos([item], margem_pct=30)
    alertas = " ".join(auditoria[0]["alertas"])
    assert "faixa do preço-alvo" in alertas or "longe do preço-alvo" in alertas
    assert "604559" in alertas and "82" in alertas
    assert "FONTE ALIMENTAÇÃO" in alertas          # contexto, não acusação


def test_nao_alerta_quando_a_mediana_fecha_no_alvo(monkeypatch, api):
    # parafuso comprado como "cabeça cilíndrica": descrição diferente, mediana boa → serve
    monkeypatch.setattr(pa, "coletar_precos",
                        lambda *a, **k: [{"precoUnitario": p, "forma": "SISPP"} for p in (11., 13., 15.)])
    chamou = []
    monkeypatch.setattr(pa, "conferir_catmat", lambda *a, **k: (False, "PARAFUSO, CABEÇA CILÍNDRICA"))
    monkeypatch.setattr(pa, "sugerir_catmat", lambda *a, **k: chamou.append(1) or [])
    item = {"num": 1, "catmat": "483639", "un": "CX", "vmerc": 10.0,
            "desc_tecnica": "PARAFUSO SEXTAVADO M6 INOX", "produto": "parafuso sextavado"}
    _, auditoria = sm.pesquisar_abertos([item], margem_pct=30)
    assert chamou == []
    assert not any("alvo" in a for a in auditoria[0]["alertas"])


def test_alerta_quando_nao_ha_fonte_nenhuma(monkeypatch, api):
    monkeypatch.setattr(pa, "coletar_precos", lambda *a, **k: [])
    monkeypatch.setattr(pa, "coletar_contratacoes", lambda *a, **k: [])
    monkeypatch.setattr(pa, "conferir_catmat", lambda *a, **k: (False, "SACOLA, PLÁSTICO"))
    monkeypatch.setattr(pa, "sugerir_catmat",
                        lambda *a, **k: [{"catmat": 604732, "descricao": "FITA ISOLANTE ELÉTRICA",
                                          "n_contratacoes": 187, "pdm": 1, "classe": 2}])
    item = {"num": 1, "catmat": "410467", "un": "ROLO", "vmerc": 10.0,
            "desc_tecnica": "FITA ISOLANTE PVC", "produto": "fita isolante"}
    _, auditoria = sm.pesquisar_abertos([item])
    alertas = " ".join(auditoria[0]["alertas"])
    assert "sem fonte" in alertas and "604732" in alertas


def test_sem_alvo_nao_avalia_a_composicao(monkeypatch, api):
    monkeypatch.setattr(pa, "coletar_precos",
                        lambda *a, **k: [{"precoUnitario": p, "forma": "SISPP"} for p in (28., 30., 32.)])
    chamou = []
    monkeypatch.setattr(pa, "sugerir_catmat", lambda *a, **k: chamou.append(1) or [])
    item = {"num": 1, "catmat": "322027", "un": "UN", "vmerc": None,
            "desc_tecnica": "ITEM SEM PREÇO DE MERCADO", "produto": "item"}
    _, auditoria = sm.pesquisar_abertos([item])
    assert chamou == []
