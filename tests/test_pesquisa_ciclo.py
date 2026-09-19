"""
test_pesquisa_ciclo.py — a orquestração do ciclo MCP -> cotação -> MCP.

Nenhum teste toca a rede: a sessão é um dublê que registra as chamadas e
devolve respostas no mesmo formato do cliente real
({"status", "corpo", "erro"}).
"""
import pytest

import pesquisa_compras as pc


class SessaoFalsa:
    """
    Dublê da Sessao: registra chamadas e responde por rota.

    A rota casa por trecho do caminho, e os trechos se contêm: "/v1/cotacoes"
    também está dentro de "/v1/cotacoes/777/informacoes-basicas". Por isso vence
    a chave mais LONGA que casa, e não a primeira declarada — assim um teste que
    quer respostas diferentes para criar a cotação e para gravar as informações
    básicas não depende da ordem em que escreveu o dicionário.
    """

    def __init__(self, respostas=None, segundos=600):
        self.chamadas = []
        self.respostas = respostas or {}
        self._segundos = segundos

    @property
    def segundos(self):
        return self._segundos

    def valida(self, folga=30):
        return self._segundos > folga

    def pedir(self, caminho, metodo="GET", params=None, corpo=None, base=None):
        self.chamadas.append((metodo, caminho, corpo))
        casam = [c for c in self.respostas if c in caminho]
        if casam:
            return self.respostas[max(casam, key=len)]
        return {"status": 200, "corpo": {}, "erro": None}

    def get(self, c, params=None):
        return self.pedir(c, "GET", params=params)

    def post(self, c, corpo, params=None):
        return self.pedir(c, "POST", params=params, corpo=corpo)

    def put(self, c, corpo, params=None):
        return self.pedir(c, "PUT", params=params, corpo=corpo)

    def compor_fonte(self, id_fonte, compor):
        return self.put("/v1/itens-cotacao-fonte/%s" % id_fonte, bool(compor))


def _itens():
    return [
        {"num": 1, "desc_tr": "Parafuso sextavado M6", "desc_pedido": "parafuso",
         "un": "UN", "qtd": 100, "un_otm": None, "qtd_otm": None,
         "preco_web": 1.25, "loja": "XYZ", "link": "https://l.com/1",
         "data_web": "18/09/2026", "catmat": "150413", "alvo": 1.63},
        {"num": 2, "desc_tr": "Porca sextavada M6", "desc_pedido": "porca",
         "un": "UN", "qtd": 50, "un_otm": None, "qtd_otm": None,
         "preco_web": 0.80, "loja": "XYZ", "link": "https://l.com/2",
         "data_web": "18/09/2026", "catmat": None, "alvo": 1.04},
    ]


def _razao_com_cotacao(tmp_path, id_cotacao=777):
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.dados["id_cotacao"] = id_cotacao
    razao.dados["basicas_gravadas"] = True
    return razao


def test_criar_cotacao_grava_o_id_no_razao(tmp_path):
    """Sem o id no razão não há retomada: é ele que amarra o razão à cotação."""
    sessao = SessaoFalsa({"/v1/cotacoes": {"status": 201, "corpo": {"idCotacao": 777},
                                           "erro": None}})
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    pc.criar_cotacao(sessao, razao, {"objeto": "carpintaria", "nup": "63000.1/2026"})
    assert razao.dados["id_cotacao"] == 777


def test_criar_cotacao_e_idempotente(tmp_path):
    """Rodar --continuar não pode abrir uma segunda cotação vazia no sistema."""
    sessao = SessaoFalsa({"/v1/cotacoes": {"status": 201, "corpo": {"idCotacao": 777},
                                           "erro": None}})
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    pc.criar_cotacao(sessao, razao, {"objeto": "x", "nup": "y"})
    antes = len(sessao.chamadas)
    assert antes, "a primeira chamada tem que ter falado com o sistema"
    # --continuar é outro processo: o razão vem do disco, não da memória
    retomado = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    pc.criar_cotacao(sessao, retomado, {"objeto": "x", "nup": "y"})
    assert len(sessao.chamadas) == antes
    assert retomado.dados["id_cotacao"] == 777


def test_criar_cotacao_manda_titulo_e_nup(tmp_path):
    """O NUP é o que liga a cotação ao processo; sem ele ninguém a reencontra."""
    sessao = SessaoFalsa({"/v1/cotacoes": {"status": 201, "corpo": {"idCotacao": 7},
                                           "erro": None}})
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    pc.criar_cotacao(sessao, razao, {"objeto": "carpintaria",
                                     "nup": "63000.000001/2026-11"})
    basicas = [c for c in sessao.chamadas if "informacoes-basicas" in c[1]]
    assert basicas and basicas[0][0] == "PUT"
    assert "carpintaria" in basicas[0][2]["titulo"]
    assert "63000.000001/2026-11" in basicas[0][2]["observacao"]


def test_criar_cotacao_retoma_as_informacoes_basicas(tmp_path):
    """
    Queda entre criar a cotação e gravar título e NUP: o --continuar tem que
    terminar o serviço.

    Só o id no razão não basta como marca de 'pronto' — com ele, a retomada
    devolveria o id e iria embora, e o registro do governo ficaria para sempre
    com um rascunho sem título nem NUP. E não pode abrir outra cotação.
    """
    sessao = SessaoFalsa({"/v1/cotacoes": {"status": 201, "corpo": {"idCotacao": 777},
                                           "erro": None},
                          "informacoes-basicas": {"status": 500, "corpo": None,
                                                  "erro": "Server Error"}})
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    with pytest.raises(pc.ErroDoCompras):
        pc.criar_cotacao(sessao, razao, {"objeto": "x", "nup": "63000.1/2026"})
    assert razao.dados["id_cotacao"] == 777

    sessao.respostas["informacoes-basicas"] = {"status": 200, "corpo": {}, "erro": None}
    retomado = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    pc.criar_cotacao(sessao, retomado, {"objeto": "x", "nup": "63000.1/2026"})
    assert len([c for c in sessao.chamadas if c[0] == "POST"]) == 1
    assert len([c for c in sessao.chamadas if "informacoes-basicas" in c[1]]) == 2


def test_falha_ao_criar_cotacao_vira_erro_com_o_status(tmp_path):
    """Erro do backend para o ciclo com o status à vista, em vez de seguir sem id."""
    sessao = SessaoFalsa({"/v1/cotacoes": {"status": 500, "corpo": None,
                                           "erro": "Server Error"}})
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.criar_cotacao(sessao, razao, {"objeto": "x", "nup": "y"})
    assert "500" in str(e.value)


def test_lancar_itens_guarda_um_id_por_item(tmp_path):
    """O id do item é o endereço de tudo o que vem depois: CATMAT, fontes, mediana."""
    sessao = SessaoFalsa({"/v1/itens-cotacao/cotacao/": {
        "status": 201,
        "corpo": [{"idItemCotacao": 11}, {"idItemCotacao": 12}], "erro": None}})
    razao = _razao_com_cotacao(tmp_path)
    pc.lancar_itens(sessao, razao, _itens())
    assert razao.item(1)["id_item"] == 11
    assert razao.item(2)["id_item"] == 12
    assert razao.concluiu(1, "itens") and razao.concluiu(2, "itens")


def test_lancar_itens_e_uma_chamada_so(tmp_path):
    """O POST recebe array: um item por chamada multiplicaria o custo do token."""
    sessao = SessaoFalsa({"/v1/itens-cotacao/cotacao/": {
        "status": 201,
        "corpo": [{"idItemCotacao": 11}, {"idItemCotacao": 12}], "erro": None}})
    razao = _razao_com_cotacao(tmp_path)
    pc.lancar_itens(sessao, razao, _itens())
    posts = [c for c in sessao.chamadas if c[0] == "POST"]
    assert len(posts) == 1
    assert isinstance(posts[0][2], list) and len(posts[0][2]) == 2


def test_lancar_itens_e_idempotente(tmp_path):
    """Retomar não pode acrescentar a lista inteira de novo à mesma cotação."""
    sessao = SessaoFalsa({"/v1/itens-cotacao/cotacao/": {
        "status": 201,
        "corpo": [{"idItemCotacao": 11}, {"idItemCotacao": 12}], "erro": None}})
    razao = _razao_com_cotacao(tmp_path)
    pc.lancar_itens(sessao, razao, _itens())
    antes = len(sessao.chamadas)
    assert antes == 1, "o primeiro lançamento tem que ter mandado o POST"
    # --continuar é outro processo: os ids têm que ter chegado ao disco
    retomado = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    pc.lancar_itens(sessao, retomado, _itens())
    assert len(sessao.chamadas) == antes


def test_resposta_com_menos_ids_que_itens_e_erro(tmp_path):
    """Casar id com item pela ordem exige que a contagem bata; senão troca item."""
    sessao = SessaoFalsa({"/v1/itens-cotacao/cotacao/": {
        "status": 201, "corpo": [{"idItemCotacao": 11}], "erro": None}})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.lancar_itens(sessao, razao, _itens())
    assert "2" in str(e.value) and "1" in str(e.value)
    assert not razao.item(1)["id_item"] and not razao.item(2)["id_item"]


def test_item_sem_id_na_resposta_e_erro_antes_de_gravar(tmp_path):
    """
    Contagem certa com um id faltando é pior que contagem errada: o razão
    marcaria o item como lançado sem endereço, o --continuar o pularia e o
    CATMAT e a mediana dele iriam para /v1/itens-cotacao/None.

    Nada é gravado: meia lista de ids no razão é meia cotação que ninguém sabe
    retomar.
    """
    sessao = SessaoFalsa({"/v1/itens-cotacao/cotacao/": {
        "status": 201,
        "corpo": [{"idItemCotacao": 11}, {"mensagem": "ok"}], "erro": None}})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.lancar_itens(sessao, razao, _itens())
    assert "2" in str(e.value)
    assert not razao.item(1)["id_item"] and not razao.item(2)["id_item"]


def test_envio_sem_resposta_utilizavel_nao_e_reenviado(tmp_path):
    """
    POST aceito cuja resposta não permitiu casar os ids: os itens entraram na
    cotação do usuário, mas o razão ficou sem endereço nenhum.

    Reenviar seria duplicar a lista inteira no registro do governo — o pior
    resultado possível deste script. O ciclo para e manda conferir na tela.
    """
    sessao = SessaoFalsa({"/v1/itens-cotacao/cotacao/": {
        "status": 201, "corpo": {"mensagemPesquisaCompras": "ok"}, "erro": None}})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras):
        pc.lancar_itens(sessao, razao, _itens())
    antes = len(sessao.chamadas)
    assert antes == 1
    # a marca do envio é gravada ANTES do POST justamente para sobreviver a uma
    # queda: quem a lê é o processo seguinte, que abre o razão do disco
    retomado = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.lancar_itens(sessao, retomado, _itens())
    assert len(sessao.chamadas) == antes, "não pode mandar o POST de novo"
    assert "777" in str(e.value)


def test_recusa_do_backend_nao_trava_o_reenvio(tmp_path):
    """
    400/401 é o backend respondendo que NÃO aceitou — nada entrou na cotação, e
    o token vencido no meio do lançamento é o caso normal deste script.

    Tratar essa recusa como envio de resultado incerto mandaria o usuário
    conferir a tela e recomeçar à mão a cada token vencido; o certo é reenviar.
    """
    sessao = SessaoFalsa({"/v1/itens-cotacao/cotacao/": {
        "status": 401, "corpo": None, "erro": "Unauthorized"}})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.lancar_itens(sessao, razao, _itens())
    assert "401" in str(e.value)

    sessao.respostas["/v1/itens-cotacao/cotacao/"] = {
        "status": 201,
        "corpo": [{"idItemCotacao": 11}, {"idItemCotacao": 12}], "erro": None}
    retomado = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    pc.lancar_itens(sessao, retomado, _itens())
    assert retomado.item(1)["id_item"] == 11 and retomado.item(2)["id_item"] == 12
