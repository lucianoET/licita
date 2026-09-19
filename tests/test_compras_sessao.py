"""
test_compras_sessao.py — sessão autenticada no Pesquisa de Preços (Compras.gov).

O que estes testes protegem:
  - a leitura de validade do JWT (o token vive 10 min; errar isso manda o
    script bater no backend com credencial vencida);
  - o arquivo de sessão (credencial do usuário: fora do repo e em modo 600);
  - o contrato do cliente HTTP (Bearer, método, corpo JSON, erro como dado);
  - a captura pelo navegador (só aceita POST no caminho do nonce).
"""
import base64
import json
import os
import socket
import threading
import time
import urllib.error
import urllib.request

import pytest

import compras_sessao as cs


def _jwt(**payload):
    """JWT de mentira: só o payload importa para a leitura de validade."""
    cabecalho = base64.urlsafe_b64encode(b'{"alg":"none"}').rstrip(b"=")
    corpo = base64.urlsafe_b64encode(
        json.dumps(payload).encode("utf-8")).rstrip(b"=")
    return (cabecalho + b"." + corpo + b".x").decode("ascii")


def _porta_livre():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    porta = s.getsockname()[1]
    s.close()
    return porta


# ------------------------------------------------------------------ validade

def test_expira_em_le_o_exp_do_jwt():
    agora = 1_700_000_000
    assert cs.expira_em(_jwt(exp=agora + 600), agora=agora) == 600


def test_expira_em_negativo_quando_ja_venceu():
    agora = 1_700_000_000
    assert cs.expira_em(_jwt(exp=agora - 45), agora=agora) == -45


def test_expira_em_none_quando_o_token_nao_e_jwt():
    assert cs.expira_em("isto-nao-e-um-jwt") is None
    assert cs.expira_em(_jwt(sub="alguem")) is None


def test_sessao_valida_respeita_a_folga():
    agora = time.time()
    curta = cs.Sessao(_jwt(exp=int(agora) + 10))
    assert curta.valida(folga=30) is False
    assert curta.valida(folga=5) is True


# ------------------------------------------------------------------ arquivo

def test_arquivo_de_sessao_fica_em_modo_600(tmp_path, monkeypatch):
    destino = tmp_path / "sessao.json"
    monkeypatch.setenv("DEV_LICITA_SESSAO", str(destino))
    cs.gravar_sessao({"access": _jwt(exp=9_999_999_999), "refresh": "r"})
    assert destino.exists()
    assert oct(os.stat(destino).st_mode & 0o777) == "0o600"
    assert cs.ler_sessao()["refresh"] == "r"


def test_arquivo_de_sessao_nao_fica_no_repo(tmp_path, monkeypatch):
    monkeypatch.delenv("DEV_LICITA_SESSAO", raising=False)
    caminho = str(cs.arquivo_sessao())
    assert "DEV_Licita" not in caminho
    assert caminho.endswith(os.path.join(".config", "dev_licita", "compras_sessao.json"))


def test_ler_sessao_devolve_none_com_arquivo_corrompido(tmp_path, monkeypatch):
    destino = tmp_path / "sessao.json"
    destino.write_text("{isto nao e json", encoding="utf-8")
    monkeypatch.setenv("DEV_LICITA_SESSAO", str(destino))
    assert cs.ler_sessao() is None


def test_do_arquivo_reclama_quando_nao_ha_sessao(tmp_path, monkeypatch):
    monkeypatch.setenv("DEV_LICITA_SESSAO", str(tmp_path / "nao-existe.json"))
    with pytest.raises(cs.SemSessao):
        cs.Sessao.do_arquivo()


def test_do_arquivo_reclama_quando_o_token_venceu(tmp_path, monkeypatch):
    destino = tmp_path / "sessao.json"
    monkeypatch.setenv("DEV_LICITA_SESSAO", str(destino))
    cs.gravar_sessao({"access": _jwt(exp=int(time.time()) - 5)})
    with pytest.raises(cs.SessaoExpirada):
        cs.Sessao.do_arquivo()


# ------------------------------------------------------------------ cliente

class _Resposta:
    def __init__(self, corpo, status=200):
        # bytes passam crus: o relatório em PDF não é texto e não se codifica
        self._corpo = corpo if isinstance(corpo, bytes) else corpo.encode("utf-8")
        self.status = status

    def read(self):
        return self._corpo

    def getcode(self):
        return self.status

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _capturar_requisicao(monkeypatch, resposta=None):
    """Troca o urlopen e devolve a lista onde as requisições são anotadas."""
    vistas = []

    def falso(req, timeout=None):
        vistas.append(req)
        return resposta or _Resposta('{"ok":true}')

    monkeypatch.setattr(cs.urllib.request, "urlopen", falso)
    return vistas


def test_pedir_manda_bearer_e_origem(monkeypatch):
    vistas = _capturar_requisicao(monkeypatch)
    sessao = cs.Sessao("tok-123")
    r = sessao.get("/v1/cotacoes/1")
    assert r["status"] == 200 and r["corpo"] == {"ok": True}
    req = vistas[0]
    assert req.get_header("Authorization") == "Bearer tok-123"
    assert req.get_header("Origin") == cs.ORIGEM
    assert req.get_method() == "GET"
    assert req.full_url.startswith(cs.BASE + "/v1/cotacoes/1")


def test_pedir_serializa_corpo_json_e_usa_o_metodo_pedido(monkeypatch):
    vistas = _capturar_requisicao(monkeypatch)
    cs.Sessao("t").post("/v1/itens-cotacao/cotacao/9", {"descricao": "porca M6"})
    req = vistas[0]
    assert req.get_method() == "POST"
    assert req.get_header("Content-type") == "application/json"
    assert json.loads(req.data) == {"descricao": "porca M6"}


def test_delete_nao_manda_corpo(monkeypatch):
    vistas = _capturar_requisicao(monkeypatch)
    cs.Sessao("t").delete("/v1/itens-cotacao/77")
    assert vistas[0].get_method() == "DELETE"
    assert vistas[0].data is None


def test_params_vazios_nao_entram_na_url(monkeypatch):
    vistas = _capturar_requisicao(monkeypatch)
    cs.Sessao("t").get("/v1/x", {"page": 0, "size": None, "q": ""})
    assert vistas[0].full_url.endswith("/v1/x?page=0")


def test_erro_http_vira_dado_e_nao_excecao(monkeypatch):
    import io

    def falso(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {},
                                     io.BytesIO(b'{"message":"sem permissao"}'))

    monkeypatch.setattr(cs.urllib.request, "urlopen", falso)
    r = cs.Sessao("t").get("/v1/cotacoes/1")
    assert r["status"] == 403
    assert r["corpo"] == {"message": "sem permissao"}


def test_baixar_devolve_os_bytes_crus(monkeypatch):
    """
    O relatório da cotação vem em application/pdf. `pedir` decodifica a
    resposta como UTF-8 com 'replace' e ainda tenta lê-la como JSON: um PDF
    passado por ali volta com cada byte inválido trocado por U+FFFD, e o
    arquivo salvo não abre. `baixar` existe para não mexer no que veio.
    """
    pdf = b"%PDF-1.4\n\xff\xd8\x00\x80fim"
    vistas = _capturar_requisicao(monkeypatch, _Resposta(pdf))
    r = cs.Sessao("t").baixar("/v1/cotacoes/7/relatorio/pdf",
                              {"detalhado": "true"})
    assert r["status"] == 200
    assert r["corpo"] == pdf
    assert vistas[0].get_method() == "GET"
    assert vistas[0].get_header("Authorization") == "Bearer t"
    assert vistas[0].full_url.endswith("/v1/cotacoes/7/relatorio/pdf?detalhado=true")


def test_baixar_nao_levanta_por_http(monkeypatch):
    """
    Mesmo contrato dos outros métodos: erro é dado, não exceção. O ciclo trata
    o PDF que não veio como aviso — a cotação já está no sistema do governo, e
    derrubar a execução por causa do anexo apagaria o relatório por item que o
    usuário precisa ler.
    """
    import io

    def falso(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 500, "Server Error", {},
                                     io.BytesIO(b"falhou"))

    monkeypatch.setattr(cs.urllib.request, "urlopen", falso)
    r = cs.Sessao("t").baixar("/v1/cotacoes/7/relatorio/pdf")
    assert r["status"] == 500 and r["corpo"] is None


def test_falha_de_transporte_vira_status_zero(monkeypatch):
    def falso(req, timeout=None):
        raise OSError("conexao recusada")

    monkeypatch.setattr(cs.urllib.request, "urlopen", falso)
    r = cs.Sessao("t").get("/v1/cotacoes/1")
    assert r["status"] == 0 and "recusada" in r["erro"]


# ------------------------------------------------------------------ sondagem

def test_buscar_contrato_para_no_primeiro_que_responde(monkeypatch):
    chamados = []

    def falso_get(self, caminho, params=None):
        chamados.append(caminho)
        if caminho == "/v2/api-docs":
            return {"status": 200, "corpo": {"openapi": "3.0"}, "erro": None}
        return {"status": 404, "corpo": None, "erro": "Not Found"}

    monkeypatch.setattr(cs.Sessao, "get", falso_get)
    caminho, contrato, achados = cs.buscar_contrato(cs.Sessao("t"))
    assert caminho == "/v2/api-docs" and contrato == {"openapi": "3.0"}
    # parou ali: não seguiu para os candidatos seguintes
    assert chamados[-1] == "/v2/api-docs"
    assert len(achados) == chamados.index("/v2/api-docs") + 1


def test_buscar_contrato_sem_achar_relata_todas_as_tentativas(monkeypatch):
    monkeypatch.setattr(cs.Sessao, "get",
                        lambda self, c, params=None: {"status": 404, "corpo": None, "erro": "x"})
    caminho, contrato, achados = cs.buscar_contrato(cs.Sessao("t"))
    assert caminho is None and contrato is None
    assert len(achados) == len(cs.CAMINHOS_CONTRATO)


def test_html_nao_conta_como_contrato(monkeypatch):
    """Swagger-UI devolve 200 com HTML; isso não é o contrato."""
    monkeypatch.setattr(
        cs.Sessao, "get",
        lambda self, c, params=None: {"status": 200, "corpo": "<html>swagger</html>",
                                      "erro": None})
    caminho, contrato, _ = cs.buscar_contrato(cs.Sessao("t"))
    assert caminho is None and contrato is None


def test_renovar_sem_refresh_token_nao_bate_na_rede(monkeypatch):
    monkeypatch.setattr(cs.Sessao, "pedir",
                        lambda *a, **k: pytest.fail("não devia tentar renovar sem refresh"))
    caminho, info = cs.tentar_renovar(cs.Sessao("t", refresh=None))
    assert caminho is None and "refreshToken" in info["erro"]


def test_renovar_para_no_candidato_que_responde_200(monkeypatch):
    def falso(self, caminho, metodo="GET", params=None, corpo=None, base=None):
        if caminho == "/v1/token/refresh" and "refreshToken" in corpo:
            return {"status": 200, "corpo": {"accessToken": "novo"}, "erro": None}
        return {"status": 404, "corpo": None, "erro": "Not Found"}

    monkeypatch.setattr(cs.Sessao, "pedir", falso)
    caminho, info = cs.tentar_renovar(cs.Sessao("t", refresh="r"))
    assert caminho == "/v1/token/refresh"
    assert info["resposta"]["corpo"]["accessToken"] == "novo"


# ------------------------------------------------------------------ captura

def test_linha_js_carrega_o_nonce_e_os_dois_tokens():
    js = cs.linha_js(8777, "abc123")
    assert "http://127.0.0.1:8777/abc123" in js
    assert "accessToken" in js and "refreshToken" in js
    assert "no-cors" in js  # senão o navegador barra a resposta do localhost


def _postar(porta, caminho, corpo):
    req = urllib.request.Request(
        "http://127.0.0.1:%d/%s" % (porta, caminho),
        data=json.dumps(corpo).encode("utf-8"),
        headers={"Content-Type": "text/plain"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=3) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def _capturar_em_thread(porta, monkeypatch_env, tmp_path, espera=8):
    destino = tmp_path / "sessao.json"
    os.environ["DEV_LICITA_SESSAO"] = str(destino)
    resultado = {}
    cs._Coletor.nonce = ""  # sorteado dentro de capturar(); espera-se por ele abaixo

    def alvo():
        import io
        resultado["dados"] = cs.capturar(porta, espera, saida=io.StringIO())

    t = threading.Thread(target=alvo, daemon=True)
    t.start()
    for _ in range(50):  # o nonce só existe depois que o ouvinte sobe
        if cs._Coletor.nonce:
            break
        time.sleep(0.05)
    assert cs._Coletor.nonce, "o ouvinte nao subiu"
    return t, resultado, destino


def test_captura_recebe_o_token_do_navegador(tmp_path):
    porta = _porta_livre()
    guardado = os.environ.get("DEV_LICITA_SESSAO")
    t, resultado, destino = _capturar_em_thread(porta, None, tmp_path)
    try:
        token = _jwt(exp=int(time.time()) + 600, numero_uasg="744030")
        codigo = None
        for _ in range(30):
            try:
                codigo = _postar(porta, cs._Coletor.nonce, {"access": token, "refresh": "r"})
                break
            except OSError:
                time.sleep(0.1)
        assert codigo == 204
        t.join(timeout=5)
        assert resultado["dados"]["uasg"] == "744030"
        assert json.loads(destino.read_text())["refresh"] == "r"
    finally:
        if guardado is None:
            os.environ.pop("DEV_LICITA_SESSAO", None)
        else:
            os.environ["DEV_LICITA_SESSAO"] = guardado


def test_captura_ignora_post_no_caminho_errado(tmp_path):
    """Qualquer página aberta no navegador pode postar no localhost: só o nonce vale."""
    porta = _porta_livre()
    guardado = os.environ.get("DEV_LICITA_SESSAO")
    t, resultado, destino = _capturar_em_thread(porta, None, tmp_path, espera=3)
    try:
        codigo = None
        for _ in range(30):
            try:
                codigo = _postar(porta, "caminho-errado", {"access": "roubado"})
                break
            except OSError:
                time.sleep(0.1)
        assert codigo == 404
        t.join(timeout=6)
        assert resultado["dados"] is None
        assert not destino.exists()
    finally:
        if guardado is None:
            os.environ.pop("DEV_LICITA_SESSAO", None)
        else:
            os.environ["DEV_LICITA_SESSAO"] = guardado


# ------------------------------------------------------------------ contrato local

def test_contrato_do_repo_e_o_openapi_do_backend():
    """O OpenAPI versionado é a fonte de verdade dos corpos da etapa 3."""
    doc = cs.contrato_local()
    assert doc is not None, "docs/serpro_pesqpreco_openapi.json sumiu do repo"
    assert "/v1/itens-cotacao/cotacao/{idCotacao}" in doc["paths"]
    assert "NovaCotacaoManualCommand" in doc["components"]["schemas"]


def test_contrato_local_ausente_devolve_none(tmp_path):
    assert cs.contrato_local(tmp_path / "nao-existe.json") is None


def test_contrato_local_corrompido_devolve_none(tmp_path):
    ruim = tmp_path / "contrato.json"
    ruim.write_text("{nao e json", encoding="utf-8")
    assert cs.contrato_local(ruim) is None


def test_campos_da_fonte_manual_batem_com_o_contrato():
    """
    A fonte manual é por onde o preço de internet do MCP entra na cotação.
    Se o backend mudar o schema, é aqui que se descobre — antes de o script
    mandar um corpo inválido para o sistema do governo.
    """
    campos = cs.campos_do_corpo("NovaCotacaoManualCommand")
    obrigatorios = {c for c, d in campos.items() if d["obrigatorio"]}
    assert obrigatorios == {"nome", "quantidade", "precoUnitario",
                            "dataCotacao", "referencia", "fonte"}
    # o link da loja vai em 'referencia': precisa caber
    assert campos["referencia"]["maxLength"] == 500
    assert campos["nome"]["maxLength"] == 150
    assert set(campos["fonte"]["enum"]) == set("BCAFMOST")


def test_campos_do_novo_item_batem_com_o_contrato():
    campos = cs.campos_do_corpo("NovoItemCotacaoCommand")
    assert campos["tipo"]["enum"] == ["M", "S"]          # material / serviço
    assert campos["descricao"]["maxLength"] == 1000
    assert "codigo" in campos and "quantidade" in campos


def test_excluir_fonte_exige_motivo_no_contrato():
    """Tirar preço da composição é ato auditável: o sistema pede motivo."""
    campos = cs.campos_do_corpo("ExcluirItemCotacaoFonteCommand")
    assert campos["motivoExclusaoCotacao"]["enum"] == list("1234567")
    assert campos["justificativaExclusaoCotacao"]["maxLength"] == 1000


def test_campos_do_corpo_com_schema_inexistente_nao_quebra():
    assert cs.campos_do_corpo("SchemaQueNaoExiste") == {}


def test_cotacao_usa_informacoes_basicas(monkeypatch):
    """GET /v1/cotacoes/{id} responde 405; a cotação vem de informacoes-basicas."""
    vistas = _capturar_requisicao(monkeypatch)
    cs.Sessao("t").cotacao(1445924)
    assert vistas[0].full_url.endswith("/v1/cotacoes/1445924/informacoes-basicas")


# ------------------------------------------------------------------ composição

def test_compor_fonte_manda_booleano_puro(monkeypatch):
    """
    Tirar preço da composição é o checkbox "Compor": PUT com um booleano no
    corpo, sem motivo e sem justificativa. Se isto virar um objeto, o backend
    recusa e o fluxo do MCP para.
    """
    vistas = _capturar_requisicao(monkeypatch)
    cs.Sessao("t").compor_fonte(881, False)
    req = vistas[0]
    assert req.get_method() == "PUT"
    assert req.full_url.endswith("/v1/itens-cotacao-fonte/881")
    assert json.loads(req.data) is False


def test_compor_fonte_religa(monkeypatch):
    vistas = _capturar_requisicao(monkeypatch)
    cs.Sessao("t").compor_fonte(881, True)
    assert json.loads(vistas[0].data) is True


def test_excluir_fonte_e_outra_coisa_e_leva_corpo_no_delete(monkeypatch):
    """
    Excluir preço é ato diferente de descompor: DELETE com motivo. O urllib
    não manda corpo em DELETE por padrão — se isso regredir, o backend recebe
    exclusão sem motivo.
    """
    vistas = _capturar_requisicao(monkeypatch)
    cs.Sessao("t").excluir_fonte(881, 3, "preço 4x acima da mediana das demais fontes")
    req = vistas[0]
    assert req.get_method() == "DELETE"
    corpo = json.loads(req.data)
    assert corpo["motivoExclusaoCotacao"] == "3"
    assert corpo["justificativaExclusaoCotacao"].startswith("preço 4x")


def test_fontes_mapeiam_os_incisos_da_in_65():
    """
    O inciso é o que sustenta o preço no processo. O mapa saiu do próprio
    frontend (trocarLetraPorInciso), não de interpretação nossa.
    """
    assert cs.FONTES["S"] == ("Sítios Eletrônicos Especializados", "III")
    assert cs.FONTES["F"][1] == "IV"
    assert cs.FONTES["O"][1] == cs.FONTES["B"][1] == "I"
    assert cs.FONTES["A"][1] == "II"
    assert {cs.FONTES[c][1] for c in "MTS"} == {"III"}


def test_preco_de_internet_entra_como_sitio_eletronico():
    """O preço web do MCP é sítio eletrônico especializado (IN 65, art. 5º III)."""
    assert cs.FONTE_INTERNET == "S"
    assert cs.FONTES[cs.FONTE_INTERNET][1] == "III"


def test_letras_de_fonte_batem_com_o_enum_do_contrato():
    campos = cs.campos_do_corpo("NovaCotacaoManualCommand")
    assert set(campos["fonte"]["enum"]) == set(cs.FONTES)


def test_fonte_automatica_nao_e_oferecida_como_manual():
    """
    'C' (Compras.gov.br) existe nos dados mas não no combo de fonte manual:
    é o próprio sistema que a insere ao buscar compras. Mandar 'C' numa fonte
    manual seria declarar como pesquisa de sítio o que é compra homologada.
    """
    assert "C" in cs.FONTES and cs.FONTE_INTERNET != "C"
    assert cs.FONTES["C"][1] == cs.FONTES["O"][1] == "I"


def test_motivos_de_exclusao_batem_com_o_enum_do_contrato():
    campos = cs.campos_do_corpo("ExcluirItemCotacaoFonteCommand")
    do_contrato = {int(c) for c in campos["motivoExclusaoCotacao"]["enum"]}
    assert do_contrato == set(cs.MOTIVOS_EXCLUSAO)
    assert cs.MOTIVOS_EXCLUSAO[7] == "Outros"


def test_limite_de_justificativa_e_o_da_tela_nao_o_do_contrato():
    """A tela corta em 500; mandar 1000 passa no contrato e trunca na leitura."""
    campos = cs.campos_do_corpo("ExcluirItemCotacaoFonteCommand")
    assert campos["justificativaExclusaoCotacao"]["maxLength"] == 1000
    assert cs.MAX_JUSTIFICATIVA == 500


# ------------------------------------------------------------------ conferência de corpo

def test_conferir_corpo_aceita_corpo_valido():
    corpo = {"nome": "Porca sextavada M6", "quantidade": 100, "precoUnitario": 1.25,
             "dataCotacao": "18/09/2026", "referencia": "https://loja.com/x",
             "fonte": "S"}
    assert cs.conferir_corpo("NovaCotacaoManualCommand", corpo) == []


def test_conferir_corpo_acusa_obrigatorio_faltando():
    corpo = {"nome": "Porca", "quantidade": 1, "precoUnitario": 1.0,
             "dataCotacao": "18/09/2026", "fonte": "S"}
    problemas = cs.conferir_corpo("NovaCotacaoManualCommand", corpo)
    assert any("referencia" in p and "obrigat" in p for p in problemas)


def test_conferir_corpo_acusa_campo_desconhecido():
    """Campo inventado é erro nosso: o backend ignora em silêncio e o dado se perde."""
    corpo = {"nome": "x", "quantidade": 1, "precoUnitario": 1.0,
             "dataCotacao": "18/09/2026", "referencia": "y", "fonte": "S",
             "linkDaLoja": "https://loja.com"}
    problemas = cs.conferir_corpo("NovaCotacaoManualCommand", corpo)
    assert any("linkDaLoja" in p for p in problemas)


def test_conferir_corpo_acusa_texto_longo_demais():
    corpo = {"nome": "x" * 151, "quantidade": 1, "precoUnitario": 1.0,
             "dataCotacao": "18/09/2026", "referencia": "y", "fonte": "S"}
    problemas = cs.conferir_corpo("NovaCotacaoManualCommand", corpo)
    assert any("nome" in p and "150" in p for p in problemas)


def test_conferir_corpo_acusa_enum_invalido():
    """Mandar 'C' numa fonte manual declararia compra homologada como pesquisa de sítio."""
    corpo = {"nome": "x", "quantidade": 1, "precoUnitario": 1.0,
             "dataCotacao": "18/09/2026", "referencia": "y", "fonte": "Z"}
    problemas = cs.conferir_corpo("NovaCotacaoManualCommand", corpo)
    assert any("fonte" in p and "Z" in p for p in problemas)


def test_conferir_corpo_ignora_campo_nulo_nao_obrigatorio():
    corpo = {"nome": "x", "quantidade": 1, "precoUnitario": 1.0,
             "dataCotacao": "18/09/2026", "referencia": "y", "fonte": "S",
             "marca": None}
    assert cs.conferir_corpo("NovaCotacaoManualCommand", corpo) == []


def test_campo_obrigatorio_nulo_acusa_uma_vez_so():
    """
    Sem o `continue` do valor nulo, um obrigatório em None seria acusado duas
    vezes — ausente e fora do enum. Uma reprovação por problema, não duas.
    """
    corpo = {"nome": "x", "quantidade": 1, "precoUnitario": 1.0,
             "dataCotacao": "18/09/2026", "referencia": "y", "fonte": None}
    problemas = cs.conferir_corpo("NovaCotacaoManualCommand", corpo)
    assert len(problemas) == 1
    assert "fonte" in problemas[0] and "obrigat" in problemas[0]


def test_conferir_corpo_sem_contrato_nao_reprova(tmp_path):
    """Sem o arquivo do contrato não dá para conferir — e não se inventa reprovação."""
    assert cs.conferir_corpo("NovaCotacaoManualCommand", {},
                             contrato=cs.contrato_local(tmp_path / "nada.json")) == []
