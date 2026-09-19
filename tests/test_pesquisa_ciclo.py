"""
test_pesquisa_ciclo.py — a orquestração do ciclo MCP -> cotação -> MCP.

Nenhum teste toca a rede: a sessão é um dublê que registra as chamadas e
devolve respostas no mesmo formato do cliente real
({"status", "corpo", "erro"}).

O POST que lança os itens não devolve id nenhum (só
`{"mensagemPesquisaCompras": ...}`), então quase todo teste daqui precisa
também da leitura de volta — é dela que os ids vêm.
"""
import pytest

import pesquisa_compras as pc


class SessaoFalsa:
    """
    Dublê da Sessao: registra chamadas e responde por rota.

    A chave da rota é um trecho do caminho ("/v1/cotacoes") ou um trecho
    precedido do método ("GET /v1/itens-cotacao/cotacao/"), necessário porque o
    GET e o POST dos itens moram no mesmo caminho e respondem coisas
    diferentes. Vence a chave mais LONGA que casa, e não a primeira declarada:
    "/v1/cotacoes" também está dentro de "/v1/cotacoes/777/informacoes-basicas",
    e nenhum teste deveria depender da ordem em que escreveu o dicionário.

    O valor pode ser uma lista de respostas, servidas uma por chamada, na
    ordem — é como se escreve uma cotação que muda entre uma leitura e outra.
    Esgotada a lista, a última resposta se repete.
    """

    def __init__(self, respostas=None, segundos=600):
        self.chamadas = []
        self.respostas = respostas or {}
        self._servidas = {}
        self._segundos = segundos

    @property
    def segundos(self):
        return self._segundos

    def valida(self, folga=30):
        return self._segundos > folga

    def pedir(self, caminho, metodo="GET", params=None, corpo=None, base=None):
        self.chamadas.append((metodo, caminho, corpo))
        alvo = "%s %s" % (metodo, caminho)
        casam = [c for c in self.respostas
                 if (c in alvo if " " in c else c in caminho)]
        if not casam:
            return {"status": 200, "corpo": {}, "erro": None}
        chave = max(casam, key=len)
        resposta = self.respostas[chave]
        if isinstance(resposta, list):
            servidas = self._servidas.get(chave, 0)
            self._servidas[chave] = servidas + 1
            return resposta[min(servidas, len(resposta) - 1)]
        return resposta

    def get(self, c, params=None):
        return self.pedir(c, "GET", params=params)

    def post(self, c, corpo, params=None):
        return self.pedir(c, "POST", params=params, corpo=corpo)

    def put(self, c, corpo, params=None):
        return self.pedir(c, "PUT", params=params, corpo=corpo)

    def compor_fonte(self, id_fonte, compor):
        return self.put("/v1/itens-cotacao-fonte/%s" % id_fonte, bool(compor))

    def itens_da_cotacao(self, id_cotacao, pagina=0, tamanho=50):
        return self.get("/v1/itens-cotacao/cotacao/%s" % id_cotacao,
                        {"page": pagina, "size": tamanho})


GET_ITENS = "GET /v1/itens-cotacao/cotacao/"
POST_ITENS = "POST /v1/itens-cotacao/cotacao/"

# o que o backend responde ao POST: uma mensagem, nenhum id
ACEITO = {"status": 201, "corpo": {"mensagemPesquisaCompras": "itens incluídos"},
          "erro": None}


def _pagina(itens, total=None, paginas=1):
    """Uma página do Spring, como `PageItemCotacaoListaRepresentation`."""
    return {"status": 200,
            "corpo": {"content": list(itens),
                      "totalElements": len(itens) if total is None else total,
                      "totalPages": paginas,
                      "number": 0,
                      "size": 100},
            "erro": None}


VAZIA = _pagina([])


def _na_cotacao(id_item, descricao, codigo, quantidade):
    """Um item como a cotação o devolve (`ItemCotacaoListaRepresentation`)."""
    return {"idItemCotacao": id_item, "idCotacao": 777, "descricao": descricao,
            "codigo": codigo, "quantidade": quantidade, "tipo": "M",
            "media": None, "mediana": None, "fontesCotacao": []}


PARAFUSO = _na_cotacao(11, "Parafuso sextavado M6", 150413, 100)
PORCA = _na_cotacao(12, "Porca sextavada M6", None, 50)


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


def _reabrir(tmp_path):
    """O --continuar é outro processo: o razão vem do disco, não da memória."""
    return pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")


def _posts(sessao):
    return [c for c in sessao.chamadas if c[0] == "POST"]


def _gets(sessao):
    return [c for c in sessao.chamadas if c[0] == "GET"]


# ------------------------------------------------------------ criar a cotação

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
    retomado = _reabrir(tmp_path)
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
    pc.criar_cotacao(sessao, _reabrir(tmp_path), {"objeto": "x", "nup": "63000.1/2026"})
    assert len(_posts(sessao)) == 1
    assert len([c for c in sessao.chamadas if "informacoes-basicas" in c[1]]) == 2


def test_falha_ao_criar_cotacao_vira_erro_com_o_status(tmp_path):
    """Erro do backend para o ciclo com o status à vista, em vez de seguir sem id."""
    sessao = SessaoFalsa({"/v1/cotacoes": {"status": 500, "corpo": None,
                                           "erro": "Server Error"}})
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.criar_cotacao(sessao, razao, {"objeto": "x", "nup": "y"})
    assert "500" in str(e.value)


# ------------------------------------------------------------ lançar os itens

def test_lancar_itens_guarda_um_id_por_item(tmp_path):
    """
    O id do item é o endereço de tudo o que vem depois: CATMAT, fontes, mediana.

    Ele não vem do POST — que só devolve uma mensagem — e sim da leitura de
    volta, casada com o que foi enviado.
    """
    sessao = SessaoFalsa({POST_ITENS: ACEITO,
                          GET_ITENS: [VAZIA, _pagina([PARAFUSO, PORCA])]})
    razao = _razao_com_cotacao(tmp_path)
    pc.lancar_itens(sessao, razao, _itens())
    assert razao.item(1)["id_item"] == 11
    assert razao.item(2)["id_item"] == 12
    assert razao.concluiu(1, "itens") and razao.concluiu(2, "itens")


def test_lancar_itens_e_uma_chamada_so(tmp_path):
    """O POST recebe array: um item por chamada multiplicaria o custo do token."""
    sessao = SessaoFalsa({POST_ITENS: ACEITO,
                          GET_ITENS: [VAZIA, _pagina([PARAFUSO, PORCA])]})
    razao = _razao_com_cotacao(tmp_path)
    pc.lancar_itens(sessao, razao, _itens())
    assert len(_posts(sessao)) == 1
    assert isinstance(_posts(sessao)[0][2], list) and len(_posts(sessao)[0][2]) == 2


def test_lancar_itens_e_idempotente(tmp_path):
    """Retomar não pode acrescentar a lista inteira de novo à mesma cotação."""
    sessao = SessaoFalsa({POST_ITENS: ACEITO,
                          GET_ITENS: [VAZIA, _pagina([PARAFUSO, PORCA])]})
    razao = _razao_com_cotacao(tmp_path)
    pc.lancar_itens(sessao, razao, _itens())
    antes = len(sessao.chamadas)
    assert len(_posts(sessao)) == 1, "o primeiro lançamento tem que ter mandado o POST"
    pc.lancar_itens(sessao, _reabrir(tmp_path), _itens())
    assert len(sessao.chamadas) == antes, "nada a fazer não fala com o sistema"


def test_leitura_de_volta_com_menos_itens_e_erro(tmp_path):
    """
    Casar id com item exige que todo item enviado reapareça. Faltando um, o
    ciclo não sabe se ele não entrou ou se entrou com outra cara — e seguir
    poria a mediana de um item na linha do outro no MCP aprovado.
    """
    sessao = SessaoFalsa({POST_ITENS: ACEITO, GET_ITENS: [VAZIA, _pagina([PARAFUSO])]})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.lancar_itens(sessao, razao, _itens())
    assert "item(ns) 2" in str(e.value)
    assert not razao.item(1)["id_item"] and not razao.item(2)["id_item"]


def test_item_sem_id_na_leitura_de_volta_e_erro(tmp_path):
    """
    Item reconhecido mas sem idItemCotacao: o razão o marcaria como lançado sem
    endereço, o --continuar o pularia e o CATMAT dele iria para
    /v1/itens-cotacao/None. Nada é gravado: meia lista de ids é pior que nenhuma.
    """
    sem_id = dict(PORCA)
    sem_id.pop("idItemCotacao")
    sessao = SessaoFalsa({POST_ITENS: ACEITO,
                          GET_ITENS: [VAZIA, _pagina([PARAFUSO, sem_id])]})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.lancar_itens(sessao, razao, _itens())
    assert "item 2" in str(e.value)
    assert not razao.item(1)["id_item"] and not razao.item(2)["id_item"]


def test_leitura_de_volta_segue_a_paginacao(tmp_path):
    """
    A leitura de volta é página do Spring. Parar na página 0 de uma cotação de
    duas faria o item da segunda parecer não ter entrado, e o ciclo o
    reenviaria — item duplicado no registro do governo.
    """
    sessao = SessaoFalsa({POST_ITENS: ACEITO,
                          GET_ITENS: [VAZIA,
                                      _pagina([PARAFUSO], total=2, paginas=2),
                                      _pagina([PORCA], total=2, paginas=2)]})
    razao = _razao_com_cotacao(tmp_path)
    pc.lancar_itens(sessao, razao, _itens())
    assert razao.item(1)["id_item"] == 11 and razao.item(2)["id_item"] == 12
    # 1 leitura antes do POST + 2 páginas depois
    assert len(_gets(sessao)) == 3


def test_leitura_de_volta_incompleta_e_erro(tmp_path):
    """
    O servidor diz ter mais itens do que entregou: reconciliar contra uma lista
    que se sabe incompleta é fabricar a conclusão de que o resto não entrou.
    """
    sessao = SessaoFalsa({POST_ITENS: ACEITO,
                          GET_ITENS: [VAZIA,
                                      _pagina([PARAFUSO, PORCA], total=9, paginas=1)]})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.lancar_itens(sessao, razao, _itens())
    assert "9" in str(e.value)


def test_itens_que_ja_estavam_na_cotacao_nao_sao_reclamados(tmp_path):
    """
    O usuário monta cotações à mão: a que o ciclo recebe pode não estar vazia.

    Aqui o item alheio tem descrição, CATMAT e quantidade IGUAIS aos do item 1
    do MCP — a chave sozinha não os distingue. Só a leitura feita antes do POST
    separa um do outro; sem ela, o ciclo reclamaria o id alheio e escreveria a
    mediana dele na planilha aprovada.
    """
    alheio = _na_cotacao(9, "Parafuso sextavado M6", 150413, 100)
    sessao = SessaoFalsa({POST_ITENS: ACEITO,
                          GET_ITENS: [_pagina([alheio]),
                                      _pagina([alheio, PARAFUSO, PORCA])]})
    razao = _razao_com_cotacao(tmp_path)
    pc.lancar_itens(sessao, razao, _itens())
    assert razao.item(1)["id_item"] == 11, "o id 9 é de item que não é nosso"
    assert razao.item(2)["id_item"] == 12


def _itens_gemeos():
    """Duas linhas do MCP com a mesma descrição, CATMAT e quantidade."""
    dois = _itens()
    dois[1]["desc_tr"] = dois[0]["desc_tr"]
    dois[1]["catmat"] = dois[0]["catmat"]
    dois[1]["qtd"] = dois[0]["qtd"]
    return dois


def test_descricoes_repetidas_casam_em_grupo(tmp_path):
    """
    `validar_mcp` não proíbe duas linhas iguais, e o mesmo material em duas
    embalagens é pedido legítimo. Com a mesma chave dos dois lados e contagem
    igual, cada um fica com um id — os corpos são idênticos, então qualquer
    ordem dentro do grupo dá o mesmo resultado, e o que não pode é ficar sem id.
    """
    gemeo = _na_cotacao(12, "Parafuso sextavado M6", 150413, 100)
    sessao = SessaoFalsa({POST_ITENS: ACEITO,
                          GET_ITENS: [VAZIA, _pagina([PARAFUSO, gemeo])]})
    razao = _razao_com_cotacao(tmp_path)
    pc.lancar_itens(sessao, razao, _itens_gemeos())
    assert {razao.item(1)["id_item"], razao.item(2)["id_item"]} == {11, 12}


def test_grupo_repetido_incompleto_e_erro(tmp_path):
    """
    Duas linhas iguais enviadas e uma só na cotação: não há como saber qual das
    duas entrou. Adivinhar poria a mediana na linha errada do MCP; o ciclo para
    nomeando as duas.
    """
    sessao = SessaoFalsa({POST_ITENS: ACEITO, GET_ITENS: [VAZIA, _pagina([PARAFUSO])]})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.lancar_itens(sessao, razao, _itens_gemeos())
    assert "item(ns) 1, 2" in str(e.value)
    assert not razao.item(1)["id_item"] and not razao.item(2)["id_item"]


def test_recusa_do_backend_nao_trava_o_reenvio(tmp_path):
    """
    400/401 é o backend respondendo que NÃO aceitou — nada entrou na cotação, e
    o token vencido no meio do lançamento é o caso normal deste script.

    Tratar essa recusa como envio de resultado incerto mandaria o usuário
    conferir a tela e recomeçar à mão a cada token vencido; o certo é reenviar.
    """
    sessao = SessaoFalsa({POST_ITENS: {"status": 401, "corpo": None,
                                       "erro": "Unauthorized"},
                          GET_ITENS: VAZIA})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.lancar_itens(sessao, razao, _itens())
    assert "401" in str(e.value)

    sessao.respostas[POST_ITENS] = ACEITO
    sessao.respostas[GET_ITENS] = [VAZIA, _pagina([PARAFUSO, PORCA])]
    retomado = _reabrir(tmp_path)
    pc.lancar_itens(sessao, retomado, _itens())
    assert retomado.item(1)["id_item"] == 11 and retomado.item(2)["id_item"] == 12


# --------------------------------------------------- retomada com marca posta

def test_retomada_encontra_os_itens_que_ja_entraram(tmp_path):
    """
    O POST entrou e a leitura de volta caiu logo depois: o razão ficou com a
    marca do envio e sem id nenhum.

    A cotação no servidor é quem responde. Encontrando lá o que foi enviado, a
    retomada casa os ids e segue — sem mandar o POST de novo, que duplicaria a
    lista inteira no registro do governo. É para esta pergunta que a marca é
    gravada antes do envio.
    """
    sessao = SessaoFalsa({POST_ITENS: ACEITO,
                          GET_ITENS: [VAZIA,
                                      {"status": 502, "corpo": None,
                                       "erro": "Bad Gateway"},
                                      _pagina([PARAFUSO, PORCA])]})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras):
        pc.lancar_itens(sessao, razao, _itens())

    retomado = _reabrir(tmp_path)
    assert retomado.dados["envio_em_curso"] == [1, 2]
    pc.lancar_itens(sessao, retomado, _itens())
    assert retomado.item(1)["id_item"] == 11 and retomado.item(2)["id_item"] == 12
    assert not retomado.dados["envio_em_curso"]
    assert len(_posts(sessao)) == 1, "o POST não pode ser repetido"


def test_retomada_sem_nada_na_cotacao_reenvia(tmp_path):
    """
    Queda de transporte no POST (status 0): não se sabe se ele entrou, e a
    marca fica.

    A leitura de volta desempata. Cotação sem nada do que foi enviado significa
    que o POST não chegou a entrar, e aí reenviar é o certo — travar o ciclo
    pedindo conferência manual seria castigar o usuário por uma queda de rede.
    """
    sessao = SessaoFalsa({POST_ITENS: [{"status": 0, "corpo": None,
                                        "erro": "timed out"}, ACEITO],
                          GET_ITENS: [VAZIA, VAZIA, VAZIA,
                                      _pagina([PARAFUSO, PORCA])]})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras):
        pc.lancar_itens(sessao, razao, _itens())
    assert _reabrir(tmp_path).dados["envio_em_curso"] == [1, 2]

    retomado = _reabrir(tmp_path)
    pc.lancar_itens(sessao, retomado, _itens())
    assert retomado.item(1)["id_item"] == 11 and retomado.item(2)["id_item"] == 12
    assert len(_posts(sessao)) == 2, "o envio que não entrou tem que ser refeito"


def test_retomada_ambigua_nao_reenvia(tmp_path):
    """
    A cotação tem parte do que foi enviado: ou o resto não entrou, ou entrou
    diferente. Reenviar duplicaria o que já está lá.

    Este é o caso que continua sendo recusa: o ciclo para, nomeia o item e
    manda conferir na tela. E continua parando nas execuções seguintes, em vez
    de tentar de novo até dar certo.
    """
    sessao = SessaoFalsa({POST_ITENS: ACEITO, GET_ITENS: [VAZIA, _pagina([PARAFUSO])]})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras):
        pc.lancar_itens(sessao, razao, _itens())
    depois_do_envio = len(_posts(sessao))

    retomado = _reabrir(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.lancar_itens(sessao, retomado, _itens())
    assert len(_posts(sessao)) == depois_do_envio, "não pode mandar o POST de novo"
    assert "777" in str(e.value)
    assert not retomado.item(1)["id_item"] and not retomado.item(2)["id_item"]


def test_retomada_com_leitura_fora_do_ar_nao_reenvia(tmp_path):
    """
    A leitura de volta é o que responde se o envio entrou; sem ela não há
    resposta. O ciclo para com o erro da leitura em vez de chutar — chutar aqui
    é duplicar a lista numa cotação oficial.
    """
    sessao = SessaoFalsa({POST_ITENS: ACEITO,
                          GET_ITENS: [VAZIA, {"status": 500, "corpo": None,
                                              "erro": "Server Error"}]})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras):
        pc.lancar_itens(sessao, razao, _itens())

    retomado = _reabrir(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.lancar_itens(sessao, retomado, _itens())
    assert len(_posts(sessao)) == 1
    assert "500" in str(e.value)
