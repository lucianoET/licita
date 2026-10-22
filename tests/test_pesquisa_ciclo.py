"""
test_pesquisa_ciclo.py — a orquestração do ciclo MCP -> cotação -> MCP.

Nenhum teste toca a rede: a sessão é um dublê que registra as chamadas e
devolve respostas no mesmo formato do cliente real
({"status", "corpo", "erro"}).

O POST que lança os itens não devolve id nenhum (só
`{"mensagemPesquisaCompras": ...}`), então quase todo teste daqui precisa
também da leitura de volta — é dela que os ids vêm.
"""
import io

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

    Rota que o teste não declarou é FALHA DO TESTE, e não 200 com corpo vazio.
    O padrão permissivo foi o que escondeu o laço permanente do 404 no "Compor":
    um teste que modelava o backend REFAZENDO a lista de fontes ainda assim
    respondia 200 ao PUT de um id que ele mesmo tinha apagado, e o ciclo passava.
    Dublê que responde "sim" a pergunta que ninguém programou não é dublê do
    backend — é dublê do que se espera dele.
    """

    def __init__(self, respostas=None, segundos=600):
        self.chamadas = []
        self.baixados = []
        self.respostas = dict(respostas or {})
        # a releitura do item depois do PUT do CATMAT existe em todo caminho que
        # busca fontes; o padrão é o comportamento real do backend (o código é o
        # da criação). Teste que precise de outra resposta declara a rota exata
        # — a chave mais longa vence
        self.respostas.setdefault("GET /v1/itens-cotacao/1", item_criado_com_o_primeiro_catmat)
        self._servidas = {}
        self._segundos = segundos

    @property
    def segundos(self):
        return self._segundos

    def valida(self, folga=30):
        # lê a propriedade, como a Sessao real: é o que permite a um dublê
        # derivado fazer o token vencer no meio da execução
        return self.segundos > folga

    def pedir(self, caminho, metodo="GET", params=None, corpo=None, base=None):
        self.chamadas.append((metodo, caminho, corpo))
        alvo = "%s %s" % (metodo, caminho)
        casam = [c for c in self.respostas
                 if (c in alvo if " " in c else c in caminho)]
        if not casam:
            raise AssertionError(
                "rota não declarada por este teste: %s. Declare-a em "
                "`respostas` com o que o backend responderia — o dublê não "
                "inventa 200." % alvo)
        chave = max(casam, key=len)
        resposta = self.respostas[chave]
        if callable(resposta):
            return resposta(metodo, caminho, corpo, self.chamadas)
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

    def baixar(self, caminho, params=None):
        # os params do download ficam à parte: `chamadas` só guarda o corpo, e
        # `detalhado` é obrigatório no contrato do relatório em PDF
        self.baixados.append((caminho, params))
        return self.pedir(caminho, "GET", params=params)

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
PORCA = _na_cotacao(12, "Porca sextavada M6", 222222, 50)


def _itens():
    return [
        {"num": 1, "desc_tr": "Parafuso sextavado M6", "desc_pedido": "parafuso",
         "un": "UN", "qtd": 100, "un_otm": None, "qtd_otm": None,
         "preco_web": 1.25, "loja": "XYZ", "link": "https://l.com/1",
         "data_web": "18/09/2026", "catmat": "150413", "alvo": 1.63},
        {"num": 2, "desc_tr": "Porca sextavada M6", "desc_pedido": "porca",
         "un": "UN", "qtd": 50, "un_otm": None, "qtd_otm": None,
         "preco_web": 0.80, "loja": "XYZ", "link": "https://l.com/2",
         "data_web": "18/09/2026", "catmat": "222222", "alvo": 1.04},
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


# ------------------------------------------------------------------ item a item

# o filtro que os testes da busca mandam: a janela de um ano da IN SEGES/ME
# 65/2021, que é o padrão do ciclo. `{}` não serve nem de dado de teste — é
# recusado antes da rede, e era ele o corpo que saía de verdade.
FILTRO = pc.filtro_da_busca()

GET_FONTES = "GET /v1/itens-cotacao-fonte/item-cotacao/"
POST_BUSCA = "POST /v1/itens-cotacao-fonte-compra/item-cotacao/"
PUT_CATMAT = "PUT /v1/itens-cotacao/11/"
PUT_CATMAT_2 = "PUT /v1/itens-cotacao/12/"
PUT_COMPOR = "PUT /v1/itens-cotacao-fonte/"
PUT_RECALCULO = "PUT /v1/itens-cotacao/recalculo/"

# as escritas que não devolvem corpo: troca de CATMAT, toggle "Compor",
# recálculo. O contrato não promete corpo nenhum nelas
SEM_CORPO = {"status": 200, "corpo": None, "erro": None}

# o POST da busca responde `PesquisaComprasRepresentation` — só uma mensagem.
# Os preços vêm da leitura das fontes, não dele
BUSCA_FEITA = {"status": 200,
               "corpo": {"mensagemPesquisaCompras": "pesquisa aplicada"},
               "erro": None}


def _sessao_da_busca(respostas=None):
    """
    Sessão dos testes da busca e da composição.

    Declara as escritas que esse caminho SEMPRE faz — a troca de CATMAT no item
    11, o POST da busca e o toggle "Compor" —, porque não declará-las só
    transformaria todo teste daqui em erro de rota não prevista. Quem quer outra
    resposta para uma delas a redeclara: vence a chave mais longa, e
    `PUT_CATMAT` é o prefixo de todas as trocas do item 11.
    """
    base = {PUT_CATMAT: SEM_CORPO, PUT_COMPOR: SEM_CORPO, POST_BUSCA: BUSCA_FEITA,
            GET_ITEM_11: item_criado_com_o_primeiro_catmat,
            GET_ITEM_12: item_criado_com_o_primeiro_catmat}
    base.update(respostas or {})
    return SessaoFalsa(base)


GET_ITEM_11 = "GET /v1/itens-cotacao/11"
GET_ITEM_12 = "GET /v1/itens-cotacao/12"


def item_criado_com_o_primeiro_catmat(metodo, caminho, corpo, chamadas):
    """
    O backend real (verificado em 2026-10-15): o CATMAT entra no item na
    CRIAÇÃO; o PUT /v1/itens-cotacao/{id}/{catmat}/M só consulta unidades e não
    troca nada. O dublê devolve, na releitura, o código do primeiro PUT feito
    no item — o que o MCP mandou na criação —, e os demais candidatos não
    "pegam", como na vida real.
    """
    id_item = caminho.rstrip("/").rsplit("/", 1)[-1]
    puts = [c[1] for c in chamadas
            if c[0] == "PUT" and c[1].startswith("/v1/itens-cotacao/%s/" % id_item)
            and c[1].count("/") == 5]
    codigo = int(puts[0].split("/")[4]) if puts else None
    return {"status": 200, "corpo": {"idItemCotacao": int(id_item), "codigo": codigo},
            "erro": None}


def _linhas_fonte(*precos, inicio=900, compoe=True):
    """Fontes como o backend as devolve (`ItemCotacaoFonteRepresentation`)."""
    return [{"idItemCotacaoFonte": inicio + i, "precoUnitario": p,
             "compoeConsolidacao": compoe} for i, p in enumerate(precos)]


def _pagina_fontes(linhas, total=None, paginas=1):
    """
    Uma página de fontes do item.

    O contrato devolve `PageItemCotacaoFonteRepresentation` — página do Spring,
    não array nu: é o que `fase1_carpintaria_precos.py` e `srp_main.py` já leem
    do sistema real (`?page=&size=&sort=precoUnitario,asc` → `content`).
    """
    return {"status": 200,
            "corpo": {"content": list(linhas),
                      "totalElements": len(linhas) if total is None else total,
                      "totalPages": paginas, "number": 0, "size": 100},
            "erro": None}


def _item_parafuso(catmat="150413", alvo=1.6):
    return {"num": 1, "catmat": catmat, "desc_tr": "Parafuso M6",
            "desc_pedido": "parafuso", "alvo": alvo}


def _razao_no_item(tmp_path, etapa="itens"):
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.marcar(1, id_item=11, etapa=etapa)
    return razao


def _desligadas(sessao):
    return [c[1].rsplit("/", 1)[-1]
            for c in sessao.chamadas if c[0] == "PUT" and c[2] is False]


def _ligadas(sessao):
    return [c[1].rsplit("/", 1)[-1]
            for c in sessao.chamadas if c[0] == "PUT" and c[2] is True]


# ----------------------------------------------------------- filtro da busca

def test_filtro_padrao_e_a_janela_de_um_ano_da_in_65():
    """
    IN SEGES/ME 65/2021, art. 5º, §1º: os preços da pesquisa têm que ser de
    contratações do ano anterior à data da pesquisa. Quem diz isso ao backend
    são `quantidadeTempo` + `unidadeTempo` do FiltroPesquisaComprasDTO — sem
    eles a mediana oficial se compõe de compras de qualquer idade, e é o preço
    de referência do ETP e do TR que sai errado.
    """
    assert pc.filtro_da_busca() == {"quantidadeTempo": 12, "unidadeTempo": "M"}


def test_filtro_aceita_a_janela_e_a_uf_do_usuario():
    assert pc.filtro_da_busca(meses=6, uf="rj") == \
        {"quantidadeTempo": 6, "unidadeTempo": "M", "siglaUF": "RJ"}


def test_janela_invalida_nao_chega_a_virar_filtro():
    """Zero, negativo e texto não são janela: seriam busca sem restrição."""
    for meses in (0, -3, "seis", None):
        with pytest.raises(ValueError):
            pc.filtro_da_busca(meses=meses)


def test_filtro_vazio_e_recusado():
    """
    `{}` é exatamente o corpo que ia para o POST da busca antes deste conserto:
    o backend aceita, devolve compras de qualquer idade e de qualquer UF, e
    ninguém percebe.
    """
    with pytest.raises(ValueError) as e:
        pc.conferir_filtro({})
    assert "65/2021" in str(e.value)


def test_filtro_com_campo_fora_do_contrato_e_recusado():
    """
    O campo é `siglaUF`, não `uf`. O backend ignora em silêncio o que não
    conhece: a busca sairia sem restrição nenhuma, os preços voltariam e o
    usuário acharia que pesquisou só o Rio.
    """
    with pytest.raises(ValueError) as e:
        pc.conferir_filtro({"uf": "RJ"})
    assert "uf" in str(e.value)


def test_filtro_com_unidade_de_tempo_fora_do_enum_e_recusado():
    """O enum do contrato é D|M; "MES" é 400 do backend no meio da janela."""
    with pytest.raises(ValueError):
        pc.conferir_filtro({"quantidadeTempo": 12, "unidadeTempo": "MES"})


def test_busca_nao_vai_para_a_rede_com_filtro_vazio(tmp_path):
    """
    A guarda é em `buscar_fontes_do_item`, e não só em `rodar_ciclo`: a função é
    pública e é o último ponto antes do POST da busca.
    """
    sessao = SessaoFalsa()
    with pytest.raises(ValueError):
        pc.buscar_fontes_do_item(sessao, _razao_no_item(tmp_path), _item_parafuso(),
                                 filtro={}, sugerir=lambda d: [])
    assert sessao.chamadas == []


# ------------------------------------------------------- candidatos de CATMAT

def test_candidatos_comecam_pelo_catmat_do_mcp():
    """O CATMAT que o usuário já pôs na planilha é a primeira hipótese."""
    assert pc.candidatos_catmat(_item_parafuso(),
                                sugerir=lambda d: ["999999"])[0] == "150413"


def test_candidatos_seguem_com_as_sugestoes_sem_repetir():
    """
    Repetir o código do MCP na lista gastaria duas chamadas para testar duas
    vezes a mesma hipótese, dentro de uma janela de 10 min.
    """
    assert pc.candidatos_catmat(
        _item_parafuso(), sugerir=lambda d: ["150413", "222"]) == ["150413", "222"]


def test_item_sem_catmat_usa_so_as_sugestoes():
    """Item sem CATMAT é lícito no MCP: quem propõe o código é a pesquisa."""
    assert pc.candidatos_catmat(_item_parafuso(catmat=None),
                                sugerir=lambda d: ["222", "333"]) == ["222", "333"]


def test_candidatos_leem_o_dicionario_do_sugerir_catmat():
    """
    `precos_abertos.sugerir_catmat` devolve [{'catmat', 'descricao', ...}] — é a
    chave 'catmat' que traz o código. Lendo a chave errada, o candidato viraria
    a string 'None', o backend recusaria todos e o item sairia sem CATMAT sem
    que ninguém entendesse por quê.
    """
    sugeridos = [{"catmat": "222", "descricao": "PARAFUSO", "n_contratacoes": 9}]
    assert pc.candidatos_catmat(_item_parafuso(catmat=None),
                                sugerir=lambda d: sugeridos) == ["222"]


def test_candidatos_param_no_maximo_quatro():
    """
    Cada candidato custa três chamadas e o token vive 600 s. Testar a lista
    inteira do sugeridor gastaria a janela num item só.
    """
    muitos = [str(1000 + i) for i in range(8)]
    assert len(pc.candidatos_catmat(_item_parafuso(catmat=None),
                                    sugerir=lambda d: muitos)) == pc.MAX_CANDIDATOS


def test_candidato_serve_quando_ha_preco_na_faixa_do_alvo():
    """Preço perto do alvo é sinal de que o código nomeia o artigo certo."""
    assert pc.candidato_serve([{"id": 1, "preco": 1.5}], alvo=1.6) is True


def test_candidato_nao_serve_com_tudo_fora_da_faixa():
    """Preço 60x o alvo é outro item; aceitar isso arruína a mediana."""
    assert pc.candidato_serve([{"id": 1, "preco": 99.0}], alvo=1.6) is False


def test_candidato_sem_alvo_nao_serve():
    """
    Sem preço-alvo não há critério de faixa. Dar o candidato por bom seria
    aceitar qualquer preço, e é a mediana dele que volta para o MCP aprovado.
    """
    assert pc.candidato_serve([{"id": 1, "preco": 1.5}], alvo=None) is False
    assert pc.candidato_serve([{"id": 1, "preco": 1.5}], alvo=0) is False


# --------------------------------------------------------- busca das fontes

def test_aplicar_catmat_e_buscar_fontes_grava_o_escolhido(tmp_path):
    """
    O código é testado no próprio item: trocá-lo é uma chamada, e assim não se
    cria nem se exclui item para experimentar. O que ficou tem que ficar no
    razão — é ele que volta para a planilha.
    """
    sessao = _sessao_da_busca({GET_FONTES: _pagina_fontes(_linhas_fonte(1.4, 1.6, 1.8))})
    razao = _razao_no_item(tmp_path)
    fontes = pc.buscar_fontes_do_item(sessao, razao, _item_parafuso(), filtro=FILTRO,
                                      sugerir=lambda d: [])
    assert razao.item(1)["catmat"] == "150413"
    # o contrato exige corpo nesta rota; o array vazio de
    # BuscaItemCatalogoUnidadeCommand é o corpo válido que não restringe unidade
    assert [(c[1], c[2]) for c in sessao.chamadas if c[0] == "PUT"] == \
        [("/v1/itens-cotacao/11/150413/M", [])]
    assert len(fontes) == 3
    assert razao.concluiu(1, "fontes")


def test_fontes_trazem_o_estado_do_checkbox_compor(tmp_path):
    """
    `compoeConsolidacao` é o estado atual do checkbox "Compor". Sem lê-lo,
    `aplicar_composicao` não sabe o que já está certo e chamaria o backend para
    cada fonte — chamada à toa gasta a janela de 10 min do token.
    """
    linhas = _linhas_fonte(1.5) + _linhas_fonte(1.6, inicio=901, compoe=False)
    sessao = _sessao_da_busca({GET_FONTES: _pagina_fontes(linhas)})
    fontes = pc.buscar_fontes_do_item(sessao, _razao_no_item(tmp_path),
                                      _item_parafuso(), filtro=FILTRO, sugerir=lambda d: [])
    assert [f["compoe"] for f in fontes] == [True, False]


def test_fonte_sem_o_campo_compor_conta_como_ligada(tmp_path):
    """
    `compoeConsolidacao` ausente ou nulo vale True: é assim que a fonte
    recém-buscada entra na tela do Compras.gov, já marcada em "Compor".

    Ler o padrão ao contrário não erra a mediana — quem manda nela é
    `escolher_composicao` — mas erra as chamadas: `aplicar_composicao` só fala
    com o backend para o que precisa mudar, e uma fonte que ele julgue desligada
    vira um PUT por fonte para religar o que já estava ligado, dentro da janela
    de 600 s do token. No outro sentido, a fonte que precisava sair da conta
    ficaria dentro dela.

    O dublê dos outros testes sempre manda o campo; o backend nem sempre.
    """
    linhas = [{"idItemCotacaoFonte": 900, "precoUnitario": 1.5},
              {"idItemCotacaoFonte": 901, "precoUnitario": 1.6,
               "compoeConsolidacao": None}]
    sessao = _sessao_da_busca({GET_FONTES: _pagina_fontes(linhas)})
    fontes = pc.fontes_do_item(sessao, 11)
    assert [f["compoe"] for f in fontes] == [True, True]
    # e a consequência: compor sobre elas não gasta chamada nenhuma
    pc.aplicar_composicao(sessao, _razao_no_item(tmp_path, etapa="manual"), 1,
                          fontes, alvo=1.55)
    assert [c for c in sessao.chamadas if c[0] == "PUT"] == []


def test_busca_de_fontes_segue_a_paginacao(tmp_path):
    """
    A lista de fontes é página do Spring. Parar na página 0 comporia a mediana
    sobre parte dos preços do item — e é essa mediana que vira preço de
    referência no MCP aprovado e nos documentos do processo.
    """
    sessao = _sessao_da_busca({GET_FONTES: [
        _pagina_fontes(_linhas_fonte(1.5), total=2, paginas=2),
        _pagina_fontes(_linhas_fonte(1.6, inicio=901), total=2, paginas=2)]})
    fontes = pc.buscar_fontes_do_item(sessao, _razao_no_item(tmp_path),
                                      _item_parafuso(), filtro=FILTRO, sugerir=lambda d: [])
    assert [f["id"] for f in fontes] == [900, 901]
    assert len([c for c in _gets(sessao) if "itens-cotacao-fonte" in c[1]]) == 2


def test_leitura_de_fontes_incompleta_e_erro(tmp_path):
    """
    O servidor diz ter 9 fontes, entrega 2 e não tem mais nenhuma na página
    seguinte: compor sobre o que chegou é fabricar a mediana a partir de meia
    lista, e ela vira o preço de referência do processo.
    """
    sessao = _sessao_da_busca({GET_FONTES: [
        _pagina_fontes(_linhas_fonte(1.5, 1.6), total=9, paginas=5),
        _pagina_fontes([], total=9, paginas=5)]})
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.buscar_fontes_do_item(sessao, _razao_no_item(tmp_path), _item_parafuso(),
                                 filtro=FILTRO, sugerir=lambda d: [])
    assert "9" in str(e.value)


def test_candidato_que_nao_e_o_codigo_do_item_nao_busca_compras(tmp_path):
    """
    O CATMAT nasce com o item (POST com `codigo`); o PUT /{catmat}/M só consulta
    unidades. Verificado em 2026-10-15 na cotação 1489284. Um segundo candidato,
    portanto, não "pega": a releitura do item continua mostrando o código da
    criação, e o candidato cai SEM gastar busca de compras — buscar com ele
    seria buscar com o código errado. O item fica pendente, para uma pessoa.
    """
    sessao = _sessao_da_busca({GET_FONTES: _pagina_fontes(_linhas_fonte(99.0))})
    razao = _razao_no_item(tmp_path)
    fontes = pc.buscar_fontes_do_item(sessao, razao, _item_parafuso(), filtro=FILTRO,
                                      sugerir=lambda d: ["777777"])
    assert fontes == []
    assert razao.item(1)["catmat"] is None
    assert razao.item(1)["candidatos_testados"] == ["150413", "777777"]
    assert razao.item(1)["catmat_no_sistema"] == "150413"
    assert len(_posts(sessao)) == 1, "só o código do item busca compras"


def test_item_criado_sem_catmat_para_o_ciclo_antes_da_busca(tmp_path):
    """
    Item sem código no Compras.gov faz a busca de compras devolver uma lista
    genérica, igual para todos os itens (mediana 57,00 repetida na cotação
    1489284). A releitura detecta e para antes do POST da busca.
    """
    sessao = _sessao_da_busca({"GET /v1/itens-cotacao/11": {
        "status": 200, "corpo": {"idItemCotacao": 11, "codigo": None}, "erro": None}})
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.buscar_fontes_do_item(sessao, _razao_no_item(tmp_path), _item_parafuso(),
                                 filtro=FILTRO, sugerir=lambda d: [])
    assert "SEM CATMAT" in str(e.value)
    assert _posts(sessao) == [], "nenhuma busca de compras sem código"


def test_fontes_do_candidato_anterior_nao_entram_na_conta(tmp_path):
    """
    Ninguém confirmou ainda se trocar o CATMAT apaga as fontes já buscadas. Se
    não apagar, os preços do candidato recusado continuariam na lista do item: a
    composição sairia de uma pilha acumulada, e preços de outro artigo entrariam
    na mediana oficial — que é justamente o que a recusa existe para impedir.

    A conta é sempre das fontes que o candidato aceito trouxe, e o que sobrou de
    candidato anterior sai da composição pelo checkbox "Compor".
    """
    # a premissa (trocar o CATMAT do item) caiu em 2026-10-15; o que sobra dela
    # é a garantia de que preço fora da faixa sai da composição
    velhas = _linhas_fonte(99.0)
    sessao = _sessao_da_busca({GET_FONTES: _pagina_fontes(velhas)})
    fontes = pc.buscar_fontes_do_item(sessao, _razao_no_item(tmp_path),
                                      _item_parafuso(), filtro=FILTRO,
                                      sugerir=lambda d: ["777777"])
    assert fontes == []
    assert _desligadas(sessao) == ["900"]


def test_fonte_que_sumiu_do_backend_nao_trava_o_item(tmp_path):
    """
    404 ao tirar da composição é o backend dizendo que aquela fonte não está
    mais lá — o que acontece se a troca de CATMAT apagar as fontes do candidato
    anterior (pergunta 1 de "Resta confirmar em execução", em
    docs/apis_governo.md). Os ids de `vistas` foram lidos ANTES da busca do
    candidato aceito, e nesse caso já não existem.

    Tratar esse 404 como erro travava o item para sempre: a etapa não avançava,
    o --continuar retestava os mesmos candidatos na mesma ordem e tomava o
    mesmo 404, gastando uma captura de token de 600 s por tentativa. E item que
    chega do MCP sem CATMAT precisa de um segundo candidato como regra.
    """
    velhas = _linhas_fonte(99.0)
    sessao = _sessao_da_busca({GET_FONTES: _pagina_fontes(velhas),
                          "PUT /v1/itens-cotacao-fonte/900":
                              {"status": 404, "corpo": None, "erro": "Not Found"}})
    razao = _razao_no_item(tmp_path)
    fontes = pc.buscar_fontes_do_item(sessao, razao, _item_parafuso(), filtro=FILTRO,
                                      sugerir=lambda d: ["777777"])
    assert fontes == []
    assert razao.concluiu(1, "fontes"), \
        "a etapa tem que avançar: parada aqui, a retomada repete o mesmo 404"


def test_fonte_que_sumiu_nao_esconde_recusa_de_verdade(tmp_path):
    """
    Só o 404 é "não está mais lá". 401 do token vencido, 400 e 5xx continuam
    parando o ciclo: engolidos, deixariam na cotação preços de outro artigo
    compondo a mediana oficial do item.
    """
    velhas = _linhas_fonte(99.0)
    novas = _linhas_fonte(1.5, 1.6, inicio=950)
    sessao = _sessao_da_busca({GET_FONTES: [_pagina_fontes(velhas),
                                       _pagina_fontes(novas)],
                          "PUT /v1/itens-cotacao-fonte/900":
                              {"status": 401, "corpo": None, "erro": "Unauthorized"}})
    razao = _razao_no_item(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.buscar_fontes_do_item(sessao, razao, _item_parafuso(), filtro=FILTRO,
                                 sugerir=lambda d: ["777777"])
    assert "401" in str(e.value)
    assert not razao.concluiu(1, "fontes")


def test_nenhum_candidato_serve_deixa_o_item_sem_catmat(tmp_path):
    """
    Nenhum código trouxe preço da faixa: o item fica sem CATMAT no razão, para
    que uma pessoa o resolva. E os preços que a busca trouxe saem da composição
    — deixá-los ligados poria no registro oficial a mediana de outro artigo.
    """
    sessao = _sessao_da_busca({GET_FONTES: _pagina_fontes(_linhas_fonte(500.0))})
    razao = _razao_no_item(tmp_path)
    fontes = pc.buscar_fontes_do_item(sessao, razao, _item_parafuso(), filtro=FILTRO,
                                      sugerir=lambda d: [])
    assert fontes == []
    assert razao.item(1)["catmat"] is None
    assert razao.item(1)["catmat_no_sistema"] == "150413"
    assert _desligadas(sessao) == ["900"]


def test_fonte_que_ja_esta_fora_da_composicao_nao_custa_chamada(tmp_path):
    """
    Desligar o que já está desligado é PUT gasto à toa, e o que há de escasso
    aqui é a janela de 600 s do token: uma busca traz dezenas de fontes, e a
    retomada que as encontrasse todas desligadas por uma execução anterior
    pagaria a lista inteira de novo antes de chegar ao primeiro item novo.

    Mesmo cenário do teste acima — nenhum candidato serve, tudo sai da
    composição —, só que as fontes já chegam com "Compor" desmarcado.
    """
    sessao = _sessao_da_busca({GET_FONTES: _pagina_fontes(
        _linhas_fonte(500.0, 600.0, compoe=False))})
    razao = _razao_no_item(tmp_path)
    fontes = pc.buscar_fontes_do_item(sessao, razao, _item_parafuso(), filtro=FILTRO,
                                      sugerir=lambda d: [])
    assert fontes == []
    assert razao.item(1)["catmat"] is None
    assert _desligadas(sessao) == []


def test_retomada_nao_herda_as_fontes_da_tentativa_anterior(tmp_path):
    """
    Uma execução anterior parou depois de buscar compras e antes de gravar o
    razão: as fontes que ela trouxe ficaram no item, e não se sabe de qual
    candidato eram. Contá-las como do primeiro candidato desta execução
    aprovaria um código pelos preços que outro trouxe.

    O razão diz que houve tentativa anterior (`candidatos_testados` preenchido);
    é só nesse caso que se paga a leitura a mais para separar o que já estava lá.
    """
    velhas = _linhas_fonte(1.5)      # na faixa do alvo, mas não é desta busca
    sessao = _sessao_da_busca({GET_FONTES: _pagina_fontes(velhas)})
    razao = _razao_no_item(tmp_path)
    razao.marcar(1, candidatos_testados=["150413"])
    fontes = pc.buscar_fontes_do_item(sessao, razao, _item_parafuso(), filtro=FILTRO,
                                      sugerir=lambda d: [])
    assert fontes == []
    assert razao.item(1)["catmat"] is None


def test_item_sem_tentativa_anterior_nao_paga_leitura_a_mais(tmp_path):
    """
    O caminho normal é o item recém-lançado, sem fonte nenhuma. Ler o item antes
    de trocar o CATMAT custaria uma chamada por item dentro de uma janela de
    10 min, para responder o que o razão já responde.
    """
    sessao = _sessao_da_busca({GET_FONTES: _pagina_fontes(_linhas_fonte(1.5, 1.6))})
    pc.buscar_fontes_do_item(sessao, _razao_no_item(tmp_path), _item_parafuso(),
                             filtro=FILTRO, sugerir=lambda d: [])
    assert len([c for c in _gets(sessao) if "itens-cotacao-fonte" in c[1]]) == 1


def test_catmat_desconhecido_e_so_o_candidato_descartado(tmp_path):
    """
    404 é o backend dizendo que aquele código não serve para o item. É recusa do
    candidato, não do ciclo: passa-se ao próximo sem gastar a busca de compras.
    """
    sessao = _sessao_da_busca({"PUT /v1/itens-cotacao/11/150413/":
                          {"status": 404, "corpo": None, "erro": "Not Found"},
                          GET_FONTES: _pagina_fontes(_linhas_fonte(1.5, 1.6))})
    razao = _razao_no_item(tmp_path)
    fontes = pc.buscar_fontes_do_item(sessao, razao, _item_parafuso(), filtro=FILTRO,
                                      sugerir=lambda d: ["777777"])
    # o 404 recusa o código da criação; o sugerido não é o código do item e
    # também não pega — nenhum dos dois gasta busca de compras
    assert razao.item(1)["catmat"] is None
    assert fontes == []
    assert len(_posts(sessao)) == 0, "candidato recusado não chega a buscar compras"


def test_erro_na_troca_de_catmat_para_o_ciclo(tmp_path):
    """
    Token vencido no meio do item responde 401 à troca do código — e este script
    é interrompido assim como regra. Tratar a recusa como "candidato ruim" faria
    o ciclo descartar todos calado e gravar no razão que nenhum CATMAT serve:
    mentira que vai para o MCP aprovado como célula vazia, e que o --continuar
    nem tentaria de novo, porque a etapa estaria dada por cumprida.
    """
    sessao = _sessao_da_busca({PUT_CATMAT: {"status": 401, "corpo": None,
                                       "erro": "Unauthorized"}})
    razao = _razao_no_item(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.buscar_fontes_do_item(sessao, razao, _item_parafuso(), filtro=FILTRO,
                                 sugerir=lambda d: ["777777"])
    assert "401" in str(e.value)
    assert not razao.concluiu(1, "fontes")


def test_falha_na_busca_de_compras_para_o_ciclo(tmp_path):
    """
    A busca de compras é o que traz os preços. Se ela falhar, a lista vazia não
    quer dizer "candidato ruim" — quer dizer que não se sabe. Seguir em frente
    descartaria um código bom e deixaria o item sem CATMAT por erro de rede.

    A tentativa já está no disco quando isso acontece: o item continua pendente,
    e a próxima execução sabe que as fontes que estiverem lá podem ser desta.
    """
    sessao = _sessao_da_busca({POST_BUSCA: {"status": 500, "corpo": None,
                                       "erro": "Server Error"}})
    razao = _razao_no_item(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.buscar_fontes_do_item(sessao, razao, _item_parafuso(), filtro=FILTRO,
                                 sugerir=lambda d: [])
    assert "500" in str(e.value)
    assert not razao.concluiu(1, "fontes")
    disco = _reabrir(tmp_path)
    assert disco.item(1)["candidatos_testados"] == ["150413"]
    assert disco.item(1)["catmat_no_sistema"] == "150413"


def test_busca_sem_id_do_item_nao_vai_para_a_rede(tmp_path):
    """
    Sem idItemCotacao a troca de CATMAT iria para /v1/itens-cotacao/None: o
    ciclo escreveria em endereço nenhum e leria fontes de item nenhum.
    """
    sessao = _sessao_da_busca()
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    with pytest.raises(pc.ErroDoCompras):
        pc.buscar_fontes_do_item(sessao, razao, _item_parafuso(), filtro=FILTRO,
                                 sugerir=lambda d: [])
    assert sessao.chamadas == []


# ----------------------------------------------------------- composição aplicada

def _fontes_da_composicao():
    return [{"id": 901, "preco": 1.6}, {"id": 902, "preco": 1.7},
            {"id": 903, "preco": 400.0}, {"id": 904, "preco": 500.0}]


def test_aplicar_composicao_desliga_so_as_fontes_de_fora(tmp_path):
    """
    Tirar preço da composição é o checkbox "Compor", reversível — não a exclusão
    lógica, que exige motivo. Só sai o que a escolha deixou de fora.
    """
    sessao = _sessao_da_busca()
    razao = _razao_no_item(tmp_path, etapa="manual")
    resultado = pc.aplicar_composicao(sessao, razao, 1, _fontes_da_composicao(),
                                      alvo=1.6)
    assert _desligadas(sessao) == ["904"]
    assert resultado["mediana"] == 1.7
    assert razao.item(1)["composicao"] == resultado["dentro"] == [901, 902, 903]
    assert razao.concluiu(1, "composto")


def test_aplicar_composicao_nao_mexe_no_que_ja_esta_certo(tmp_path):
    """Chamada à toa gasta a janela de 10 min do token."""
    sessao = _sessao_da_busca()
    razao = _razao_no_item(tmp_path, etapa="manual")
    fontes = [{"id": 901, "preco": 1.5}, {"id": 902, "preco": 1.6},
              {"id": 903, "preco": 1.7}]
    pc.aplicar_composicao(sessao, razao, 1, fontes, alvo=1.6)
    assert [c for c in sessao.chamadas if c[0] == "PUT"] == []


def test_aplicar_composicao_religa_fonte_que_ficou_de_fora(tmp_path):
    """
    Numa retomada, a execução anterior pode ter desligado fontes testando outro
    candidato. Se a escolhida continuar desligada, a mediana do sistema não é a
    que o razão grava — e é a do razão que vai para o MCP aprovado.
    """
    sessao = _sessao_da_busca()
    razao = _razao_no_item(tmp_path, etapa="manual")
    fontes = [{"id": 901, "preco": 1.5, "compoe": False},
              {"id": 902, "preco": 1.6, "compoe": True},
              {"id": 903, "preco": 1.7, "compoe": True}]
    pc.aplicar_composicao(sessao, razao, 1, fontes, alvo=1.6)
    assert _ligadas(sessao) == ["901"]
    assert _desligadas(sessao) == []


def test_aplicar_composicao_guarda_o_delta_para_quem_revisa(tmp_path):
    """
    Item cujos preços não alcançam o alvo volta com a composição inteira e SEM
    aviso — `aviso` só marca a descida a 2 fontes. O que denuncia o item é o
    `delta_pct`: ele tem que voltar na resposta e ficar no razão, senão o item
    passa calado e sua mediana entra no MCP aprovado como preço de referência.
    """
    sessao = _sessao_da_busca()
    razao = _razao_no_item(tmp_path, etapa="manual")
    fontes = [{"id": 901, "preco": 1.0}, {"id": 902, "preco": 2.0},
              {"id": 903, "preco": 3.0}]
    resultado = pc.aplicar_composicao(sessao, razao, 1, fontes, alvo=100.0)
    assert resultado["aviso"] is None
    assert resultado["delta_pct"] == -98.0
    assert razao.item(1)["delta_pct"] == -98.0
    assert razao.item(1)["composicao"] == [901, 902, 903]


def test_sem_fontes_nao_ha_composicao_a_aplicar(tmp_path):
    """
    Item sem fonte nenhuma não tem o que compor. Marcá-lo como composto o daria
    por resolvido, e o --continuar o pularia para sempre.
    """
    sessao = _sessao_da_busca()
    razao = _razao_no_item(tmp_path, etapa="manual")
    assert pc.aplicar_composicao(sessao, razao, 1, [], alvo=1.6) is None
    assert sessao.chamadas == []
    assert not razao.concluiu(1, "composto")


def test_falha_ao_desligar_fonte_para_o_ciclo(tmp_path):
    """
    O razão não pode registrar composição que o sistema do governo não tem: a
    mediana gravada iria para o MCP aprovado como preço de referência de uma
    composição que ninguém aplicou.
    """
    sessao = _sessao_da_busca({PUT_COMPOR: {"status": 500, "corpo": None,
                                       "erro": "Server Error"}})
    razao = _razao_no_item(tmp_path, etapa="manual")
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.aplicar_composicao(sessao, razao, 1, _fontes_da_composicao(), alvo=1.6)
    assert "500" in str(e.value)
    assert not razao.concluiu(1, "composto")


# ------------------------------------------------------------------ ciclo inteiro

POST_MANUAL = "POST /v1/itens-cotacao-fonte-manual/item-cotacao/"


def _manual(id_fonte):
    """
    O POST da fonte manual devolve `ItemCotacaoFonteManualPersistidoRepresentation`:
    o id vem em `idItemCotacaoFonteCriado`, e não em `idItemCotacaoFonte` como
    nas leituras.
    """
    return {"status": 201, "corpo": {"idItemCotacaoFonteCriado": id_fonte},
            "erro": None}


def _item_do_backend(mediana, id_item=11, status=200):
    """
    `ItemCotacaoRepresentation`: o que o PUT do método e o GET do item devolvem.

    É daqui que sai a mediana oficial — a que vai para a célula do MCP e, dela,
    para o preço de referência do ETP e do TR.
    """
    return {"status": status,
            "corpo": {"idItemCotacao": id_item, "metodoSelecionado": "MEDIANA",
                      # o item nasceu com o CATMAT do MCP (11 → 150413, 12 → 222222)
                      "codigo": {11: 150413, 12: 222222}.get(id_item),
                      "media": mediana, "mediana": mediana,
                      "menorPreco": mediana, "maiorPreco": mediana},
            "erro": None}


def _sugere(descricao):
    """
    O conftest deixa `sugerir_catmat` mudo. Sem candidato nenhum o item 2, que
    chega do MCP sem CATMAT, nem sairia da busca — e o ciclo seria exercitado
    com um item só.
    """
    return ["222222"]


class McpFalso:
    """
    Dublê do módulo mcp_processo: o ciclo não depende de planilha nenhuma.

    Só tem o que `rodar_ciclo` chama. Método a mais aqui é método que o dublê
    afirma existir sem ninguém exercitar.
    """

    def __init__(self, itens=None, aprovado=True):
        self.dados = {"processo": {"objeto": "carpintaria", "nup": "63000.1/2026",
                                   "status": "APROVADO"},
                      "itens": _itens() if itens is None else itens}
        self.aprovado = aprovado
        self.sincronizado = None
        self.sincronizacoes = 0

    def ler_mcp(self, caminho):
        return self.dados

    def conferir_aprovacao(self, dados):
        return (True, "") if self.aprovado else (False, "o MCP ainda não foi aprovado")

    def assinatura_itens(self, itens):
        return "assin-fixa"

    def sincronizar_pesquisa(self, caminho, resultados):
        self.sincronizado = resultados
        self.sincronizacoes += 1
        return caminho


@pytest.fixture
def mcp_falso(monkeypatch):
    falso = McpFalso()
    monkeypatch.setattr(pc, "mp", falso)
    return falso


FONTES_DO_ITEM_1 = _linhas_fonte(1.5, 1.6, 1.7)
FONTES_DO_ITEM_2 = _linhas_fonte(0.9, 1.0, 1.1, inicio=910)


def _respostas_do_ciclo(so_o_item_2=False):
    """
    Os dois itens do MCP, com fontes próprias: a lista de respostas do GET das
    fontes é servida uma por chamada, e cada item lê a sua uma vez.

    `so_o_item_2` monta a sessão de uma retomada em que o item 1 já está pronto
    e nenhuma chamada é feita por ele — sem isso o item 2 receberia, nesta
    execução, as respostas que na anterior foram do item 1.
    """
    fontes = [_pagina_fontes(FONTES_DO_ITEM_2)] if so_o_item_2 else [
        _pagina_fontes(FONTES_DO_ITEM_1), _pagina_fontes(FONTES_DO_ITEM_2)]
    return {
        "/v1/cotacoes": {"status": 201, "corpo": {"idCotacao": 777}, "erro": None},
        POST_ITENS: ACEITO,
        GET_ITENS: [VAZIA, _pagina([PARAFUSO, PORCA])],
        GET_FONTES: fontes,
        POST_MANUAL: [_manual(951)] if so_o_item_2 else [_manual(950), _manual(951)],
        # as escritas do item: troca de CATMAT (item 11 e item 12), toggle
        # "Compor" e recálculo. Nenhuma devolve corpo
        PUT_CATMAT: SEM_CORPO,
        PUT_CATMAT_2: SEM_CORPO,
        # a releitura do item depois da "troca": o código é o da criação
        GET_ITEM_11: item_criado_com_o_primeiro_catmat,
        GET_ITEM_12: item_criado_com_o_primeiro_catmat,
        PUT_COMPOR: SEM_CORPO,
        PUT_RECALCULO: SEM_CORPO,
        POST_BUSCA: BUSCA_FEITA,
        # a mediana oficial de cada item, na resposta do PUT do método: é ela
        # que vai para a planilha, e aqui ela confere com a que o ciclo compôs
        "PUT /v1/itens-cotacao/11/metodo/": _item_do_backend(1.55, id_item=11),
        "PUT /v1/itens-cotacao/12/metodo/": _item_do_backend(0.95, id_item=12),
    }


def _sessao_do_ciclo(segundos=600, so_o_item_2=False):
    return SessaoFalsa(_respostas_do_ciclo(so_o_item_2), segundos=segundos)


class SessaoQueVence(SessaoFalsa):
    """
    Sessão cujo token vence no meio da execução: os segundos despencam assim
    que a rota-gatilho é chamada. É o caso normal deste ciclo — 600 s de token,
    sem rota de renovação.
    """

    def __init__(self, respostas, gatilho):
        super().__init__(respostas, segundos=600)
        self.gatilho = gatilho

    @property
    def segundos(self):
        return 5 if any(self.gatilho in c[1] for c in self.chamadas) else self._segundos


def _um_item(**troca):
    """Um MCP de um item só, para os casos em que o segundo item só faz ruído."""
    item = {"num": 1, "desc_tr": "Parafuso sextavado M6", "desc_pedido": "parafuso",
            "un": "UN", "qtd": 10, "un_otm": None, "qtd_otm": None,
            "preco_web": 0.80, "loja": "XYZ", "link": "https://l.com/1",
            "data_web": "18/09/2026", "catmat": "150413", "alvo": 2.5}
    item.update(troca)
    return [item]


def _sessao_de_um_item(linhas_de_fonte, mediana=1.0):
    """
    A cotação de um item só.

    `mediana` é a que o backend devolve no PUT do método — a oficial. O padrão
    é 1,00 porque é a que a composição destes cenários produz: divergir do
    calculado é o que os testes da mediana oficial fazem de propósito.
    """
    return SessaoFalsa({
        "/v1/cotacoes": {"status": 201, "corpo": {"idCotacao": 777}, "erro": None},
        POST_ITENS: ACEITO,
        GET_ITENS: [VAZIA, _pagina([_na_cotacao(11, "Parafuso sextavado M6",
                                                150413, 10)])],
        GET_FONTES: _pagina_fontes(linhas_de_fonte),
        POST_MANUAL: _manual(950),
        PUT_CATMAT: SEM_CORPO,
        PUT_COMPOR: SEM_CORPO,
        PUT_RECALCULO: SEM_CORPO,
        POST_BUSCA: BUSCA_FEITA,
        "PUT /v1/itens-cotacao/11/metodo/": _item_do_backend(mediana),
    })


def test_ciclo_recusa_mcp_nao_aprovado(tmp_path, monkeypatch):
    """
    A aprovação é a primeira pergunta do ciclo, antes de qualquer requisição:
    uma cotação aberta na conta do usuário a partir de um MCP não aprovado é
    escrita num registro oficial que ninguém autorizou, e não há como desfazê-la
    por aqui.
    """
    falso = McpFalso(aprovado=False)
    monkeypatch.setattr(pc, "mp", falso)
    sessao = _sessao_do_ciclo()
    with pytest.raises(pc.McpNaoAprovado):
        pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"))
    assert sessao.chamadas == []
    assert falso.sincronizado is None
    assert not pc.caminho_do_razao(tmp_path / "MCP.xlsx").exists()


def test_ciclo_completo_sincroniza_o_mcp(tmp_path, mcp_falso):
    """
    O ciclo inteiro: cria a cotação, lança os itens, acha CATMAT e fontes,
    compõe e devolve mediana e CATMAT para a planilha. Sem a sincronização no
    fim, tudo o que a pesquisa oficial produziu fica só no Compras.gov.
    """
    resumo = pc.rodar_ciclo(_sessao_do_ciclo(), str(tmp_path / "MCP.xlsx"),
                            sugerir=_sugere)
    assert resumo["id_cotacao"] == 777
    assert set(mcp_falso.sincronizado) == {1, 2}
    assert mcp_falso.sincronizado[1]["catmat"] == "150413"
    assert mcp_falso.sincronizado[1]["mediana"] == 1.55
    assert mcp_falso.sincronizado[2]["catmat"] == "222222"
    assert mcp_falso.sincronizado[2]["mediana"] == 0.95
    assert resumo["parou_em"] is None


def test_metodo_mediana_e_definido_para_cada_item(tmp_path, mcp_falso):
    """
    Sem fixar o método, o item fica com o que o sistema escolher e a mediana do
    razão deixa de ser a que a cotação mostra. O recálculo é o que faz o número
    aparecer na tela de quem vai revisar o rascunho.
    """
    sessao = _sessao_do_ciclo()
    pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"), sugerir=_sugere)
    assert [c[1] for c in sessao.chamadas if "/metodo/" in c[1]] == \
        ["/v1/itens-cotacao/11/metodo/MEDIANA", "/v1/itens-cotacao/12/metodo/MEDIANA"]
    assert [c[1] for c in sessao.chamadas if "/recalculo/" in c[1]] == \
        ["/v1/itens-cotacao/recalculo/11", "/v1/itens-cotacao/recalculo/12"]
    # nenhuma das duas rotas declara requestBody no contrato
    assert all(c[2] is None for c in sessao.chamadas
               if "/metodo/" in c[1] or "/recalculo/" in c[1])


def _ciclo_de_um_item(tmp_path, monkeypatch, sessao):
    falso = McpFalso(_um_item())
    monkeypatch.setattr(pc, "mp", falso)
    pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"))
    return falso


def _leituras_do_item(sessao):
    """
    Leituras do item para confirmar a mediana — as feitas DEPOIS do PUT do
    método. A releitura logo após o PUT do CATMAT é outra pergunta (qual código
    o item tem) e não entra nesta conta.
    """
    caminhos = [c[1] for c in sessao.chamadas]
    metodo = [i for i, c in enumerate(caminhos) if "/metodo/" in c]
    inicio = metodo[0] if metodo else len(caminhos)
    return [c for c in sessao.chamadas[inicio:]
            if c[0] == "GET" and c[1] == "/v1/itens-cotacao/11"]


def test_mediana_da_planilha_e_a_que_o_compras_devolve(tmp_path, monkeypatch):
    """
    A mediana que vai para a célula do MCP — e dela para o preço de referência
    do ETP e do TR — era a única grandeza do ciclo que o script AFIRMAVA em vez
    de ler de volta.

    Elas divergem por pelo menos três caminhos: numa seleção par o Python faz a
    média das duas observações centrais e um `median()` de Java pode tomar a
    menor; o backend tem `indiceAplicado`, `compraAtualizada`, `compraMaisDeAno`
    e `compraAnuladaRevogada`, que `_fontes_normalizadas` nem lê; e o razão
    arredonda a 4 casas contra as 2 da célula. O contrato dá o número de graça —
    o PUT do método responde `ItemCotacaoRepresentation`, que tem `mediana`.
    """
    sessao = _sessao_de_um_item(_linhas_fonte(1.0, 1.05), mediana=1.07)
    sessao.respostas["GET /v1/itens-cotacao/11"] = _item_do_backend(1.07)
    falso = _ciclo_de_um_item(tmp_path, monkeypatch, sessao)
    assert falso.sincronizado[1]["mediana"] == 1.07
    assert "1,07" in falso.sincronizado[1]["obs"]
    assert "1,00" in falso.sincronizado[1]["obs"]


def test_o_razao_guarda_a_calculada_e_a_oficial(tmp_path, monkeypatch):
    """
    A calculada continua sendo a do corte da composição — é ela que decide
    quais fontes ficam. A oficial é a que vai para a planilha. Guardar só uma
    faria perder ou o critério ou o número.
    """
    caminho = str(tmp_path / "MCP.xlsx")
    falso = McpFalso(_um_item())
    monkeypatch.setattr(pc, "mp", falso)
    sessao = _sessao_de_um_item(_linhas_fonte(1.0, 1.05), mediana=1.07)
    sessao.respostas["GET /v1/itens-cotacao/11"] = _item_do_backend(1.07)
    pc.rodar_ciclo(sessao, caminho)
    razao = pc.Razao.abrir(caminho, "assin-fixa")
    assert razao.item(1)["mediana"] == 1.0
    assert razao.item(1)["mediana_oficial"] == 1.07


def test_mediana_que_confere_nao_custa_leitura_a_mais(tmp_path, monkeypatch):
    """
    Batendo com a calculada, a resposta do PUT do método basta: um GET por item
    dentro da janela de 600 s para confirmar o que dois cálculos independentes
    já dizem é chamada gasta. E nada se diz da mediana na OBS — OBS existe para
    o que a planilha não mostra.
    """
    sessao = _sessao_de_um_item(_linhas_fonte(1.0, 1.05), mediana=1.0)
    falso = _ciclo_de_um_item(tmp_path, monkeypatch, sessao)
    assert falso.sincronizado[1]["mediana"] == 1.0
    assert "oficial" not in (falso.sincronizado[1]["obs"] or "")
    assert _leituras_do_item(sessao) == []


def test_mediana_divergente_e_confirmada_depois_do_recalculo(tmp_path, monkeypatch):
    """
    A resposta do PUT do método é ANTERIOR ao `PUT .../recalculo/{id}`, que é o
    que refaz a consolidação. Divergindo da calculada, o número pode ser só o
    anterior ao recálculo — e aí a confirmação vale a chamada, na ordem certa.
    """
    sessao = _sessao_de_um_item(_linhas_fonte(1.0, 1.05), mediana=1.07)
    sessao.respostas["GET /v1/itens-cotacao/11"] = _item_do_backend(1.0)
    falso = _ciclo_de_um_item(tmp_path, monkeypatch, sessao)
    assert falso.sincronizado[1]["mediana"] == 1.0, \
        "vale a leitura feita depois do recálculo"
    assert "oficial" not in (falso.sincronizado[1]["obs"] or ""), \
        "confirmada e igual à calculada, não há divergência a relatar"
    ordem = [c[1] for c in sessao.chamadas]
    ultima_leitura = len(ordem) - 1 - ordem[::-1].index("/v1/itens-cotacao/11")
    assert ordem.index("/v1/itens-cotacao/recalculo/11") < ultima_leitura


def test_metodo_sem_mediana_faz_o_ciclo_ler_o_item(tmp_path, monkeypatch):
    """
    Resposta sem `mediana` não é mediana zero nem licença para voltar a afirmar
    a calculada: lê-se o item, que devolve o mesmo `ItemCotacaoRepresentation`.
    """
    sessao = _sessao_de_um_item(_linhas_fonte(1.0, 1.05), mediana=None)
    sessao.respostas["GET /v1/itens-cotacao/11"] = _item_do_backend(1.07)
    falso = _ciclo_de_um_item(tmp_path, monkeypatch, sessao)
    assert falso.sincronizado[1]["mediana"] == 1.07


def test_mediana_oficial_ilegivel_sai_dita_na_obs(tmp_path, monkeypatch):
    """
    Nem o PUT nem o GET deram o número: a planilha fica com a calculada, para a
    linha não ficar muda sobre uma cotação que existe — mas dizendo que é a
    calculada. Carimbar COTADO em silêncio seria afirmar aos autos que o
    Compras.gov confirmou um preço que ele não confirmou.
    """
    sessao = _sessao_de_um_item(_linhas_fonte(1.0, 1.05), mediana=None)
    # a 1ª leitura é a do código (depois do PUT do CATMAT) e responde; a da
    # mediana, depois do recálculo, é que falha
    sessao.respostas["GET /v1/itens-cotacao/11"] = [
        _item_do_backend(None), {"status": 500, "corpo": None, "erro": "Server Error"}]
    falso = _ciclo_de_um_item(tmp_path, monkeypatch, sessao)
    assert falso.sincronizado[1]["mediana"] == 1.0
    assert "oficial" in falso.sincronizado[1]["obs"]


def test_mediana_zero_do_backend_nao_vira_preco(tmp_path, monkeypatch):
    """
    R$ 0,00 com STATUS COTADO é preço de referência zerado nos autos. Zero é
    item sem nada consolidado, não mediana: vale como "não li".
    """
    sessao = _sessao_de_um_item(_linhas_fonte(1.0, 1.05), mediana=0)
    sessao.respostas["GET /v1/itens-cotacao/11"] = _item_do_backend(0)
    falso = _ciclo_de_um_item(tmp_path, monkeypatch, sessao)
    assert falso.sincronizado[1]["mediana"] == 1.0
    assert "oficial" in falso.sincronizado[1]["obs"]


def test_fonte_manual_do_mcp_entra_na_conta_da_mediana(tmp_path, monkeypatch):
    """
    O preço de internet do MCP é fonte da pesquisa (IN SEGES/ME 65/2021 art. 5º
    III) e o sistema o conta na consolidação do item. Deixá-lo fora da conta do
    ciclo faria o razão gravar uma mediana que a cotação não tem — e é a do
    razão que vai para o MCP aprovado como preço de referência do processo.

    Com as duas fontes de compra (1,00 e 1,05) a mediana seria 1,025; com o
    preço do MCP (0,80) ela é 1,00.
    """
    falso = McpFalso(_um_item())
    monkeypatch.setattr(pc, "mp", falso)
    sessao = _sessao_de_um_item(_linhas_fonte(1.0, 1.05))
    pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"))
    manuais = [c for c in sessao.chamadas if "fonte-manual" in c[1]]
    assert len(manuais) == 1
    assert manuais[0][2]["precoUnitario"] == 0.80
    assert manuais[0][2]["fonte"] == "S"
    assert falso.sincronizado[1]["mediana"] == 1.0


def test_fonte_manual_tem_o_estado_de_composicao_afirmado(tmp_path, monkeypatch):
    """
    O POST da fonte manual devolve só o id: o contrato não diz com que estado de
    "Compor" ela nasce. Supor que já compõe e ficar calado deixaria a mediana do
    razão diferente da do sistema justamente no preço que o MCP trouxe. O ciclo
    afirma o estado com uma chamada, em vez de supô-lo.
    """
    falso = McpFalso(_um_item())
    monkeypatch.setattr(pc, "mp", falso)
    sessao = _sessao_de_um_item(_linhas_fonte(1.0, 1.05))
    pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"))
    assert _ligadas(sessao) == ["950"]


def test_fonte_manual_fora_do_contrato_para_antes_do_post(tmp_path, monkeypatch):
    """
    `corpos_dos_itens` confere cada item contra o contrato antes de enviá-lo; a
    fonte manual não tinha guarda nenhuma. Sem ela, campo fora do contrato só
    apareceria como 400 do backend, sem dizer de qual linha do MCP veio.
    """
    falso = McpFalso(_um_item())
    monkeypatch.setattr(pc, "mp", falso)
    real = pc.cs.conferir_corpo

    def conferir(nome, corpo, *a, **k):
        if nome == "NovaCotacaoManualCommand":
            return ["referencia: campo obrigatório ausente"]
        return real(nome, corpo, *a, **k)

    monkeypatch.setattr(pc.cs, "conferir_corpo", conferir)
    sessao = _sessao_de_um_item(_linhas_fonte(1.0, 1.05))
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"))
    assert "item 1" in str(e.value) and "referencia" in str(e.value)
    assert [c for c in sessao.chamadas if "fonte-manual" in c[1]] == []


def test_item_sem_catmat_util_vai_pendente_com_o_codigo_que_ficou_no_sistema(
        tmp_path, monkeypatch):
    """
    Nenhum candidato deu preço na faixa: o item volta sem mediana, para uma
    pessoa resolver. E ele NÃO fica sem código no Compras.gov — fica com o
    último que o backend aceitou, que não é o do MCP. Quem for revisar o
    rascunho precisa ler isso na planilha, senão vai à tela procurar um item
    que não está mais classificado como pensa.
    """
    falso = McpFalso(_um_item())
    monkeypatch.setattr(pc, "mp", falso)
    sessao = _sessao_de_um_item(_linhas_fonte(900.0))
    pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"), sugerir=_sugere)
    resultado = falso.sincronizado[1]
    assert resultado["catmat"] is None
    assert resultado["mediana"] is None
    assert "faixa" in resultado["obs"]
    # o código que ficou é o da criação do item (o do MCP); o sugerido não pega
    assert "150413" in resultado["obs"]
    assert [c for c in sessao.chamadas if "fonte-manual" in c[1]] == []


def test_delta_grande_chega_ao_resultado_mesmo_sem_aviso(tmp_path, monkeypatch):
    """
    `escolher_composicao` só põe `aviso` quando desce a 2 fontes. O item cujos
    preços não alcançam o preço-alvo volta com a composição inteira e SEM aviso:
    quem o denuncia é o `delta_pct`. Se ele não chegar ao resultado, o item
    passa calado e sua mediana entra no MCP aprovado como preço de referência.
    """
    falso = McpFalso(_um_item())
    monkeypatch.setattr(pc, "mp", falso)
    sessao = _sessao_de_um_item(_linhas_fonte(1.0, 1.0, 1.05))
    resumo = pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"))
    assert resumo["itens"][1]["delta_pct"] == -60.0
    assert falso.sincronizado[1]["delta_pct"] == -60.0
    assert "tolerância" in falso.sincronizado[1]["obs"]


def test_item_dentro_da_tolerancia_nao_leva_observacao(tmp_path, mcp_falso):
    """
    OBS existe para o que a planilha não calcula. A coluna Δ% já mostra a
    distância do alvo: repeti-la em texto em toda linha cotada faria o leitor
    parar de ler as que dizem algo.
    """
    pc.rodar_ciclo(_sessao_do_ciclo(), str(tmp_path / "MCP.xlsx"), sugerir=_sugere)
    assert mcp_falso.sincronizado[1]["obs"] is None
    assert mcp_falso.sincronizado[2]["obs"] is None


def test_token_vencendo_para_antes_de_comecar_um_item(tmp_path, mcp_falso):
    """
    Começar um item com o token no fim deixa meio item no registro do governo:
    CATMAT trocado e fontes buscadas sem composição, ou composição sem método.
    O ciclo para ANTES de começar, e o razão fica no disco para o --continuar.
    """
    sessao = _sessao_do_ciclo(segundos=5)
    with pytest.raises(pc.SessaoAcabando):
        pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"), sugerir=_sugere)
    assert pc.caminho_do_razao(tmp_path / "MCP.xlsx").exists()
    assert [c for c in sessao.chamadas if "fonte-compra" in c[1]] == []


def test_o_que_foi_cotado_vai_para_o_mcp_antes_de_o_ciclo_parar(tmp_path, mcp_falso):
    """
    O token vence no meio como regra. O que já foi cotado tem que estar na
    planilha quando a execução termina: adiar a sincronização para o fim feliz
    faria o usuário recapturar o token sem nenhum sinal de progresso, e uma
    queda depois disso deixaria o MCP mudo sobre uma cotação que existe.
    """
    sessao = SessaoQueVence(_respostas_do_ciclo(), gatilho="/metodo/")
    with pytest.raises(pc.SessaoAcabando) as e:
        pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"), sugerir=_sugere)
    assert set(mcp_falso.sincronizado) == {1}
    assert mcp_falso.sincronizado[1]["mediana"] == 1.55
    assert "item 2" in str(e.value)
    assert e.value.resumo["itens"][1]["mediana"] == 1.55
    assert e.value.resumo["parou_em"] == 2


def test_continuar_nao_refaz_o_que_ja_foi_feito(tmp_path, mcp_falso):
    """
    Retomar sobre um ciclo completo não pode custar uma requisição sequer: cada
    uma delas reescreveria no registro do governo algo que já está lá — outra
    fonte manual do mesmo preço, outra troca de CATMAT.
    """
    caminho = str(tmp_path / "MCP.xlsx")
    pc.rodar_ciclo(_sessao_do_ciclo(), caminho, sugerir=_sugere)
    segunda = _sessao_do_ciclo()
    pc.rodar_ciclo(segunda, caminho, sugerir=_sugere)
    assert segunda.chamadas == []


def test_continuar_sincroniza_tambem_os_itens_da_execucao_anterior(tmp_path, mcp_falso):
    """
    A retomada não reprocessa o item pronto — mas ele tem que chegar à planilha
    assim mesmo, lido do razão. Sincronizar só o que ESTA execução tocou deixaria
    no MCP, sem mediana, todos os itens cotados antes da queda.
    """
    caminho = str(tmp_path / "MCP.xlsx")
    sessao = SessaoQueVence(_respostas_do_ciclo(), gatilho="/metodo/")
    with pytest.raises(pc.SessaoAcabando):
        pc.rodar_ciclo(sessao, caminho, sugerir=_sugere)
    pc.rodar_ciclo(_sessao_do_ciclo(so_o_item_2=True), caminho, sugerir=_sugere)
    assert set(mcp_falso.sincronizado) == {1, 2}
    assert mcp_falso.sincronizado[1]["mediana"] == 1.55
    assert mcp_falso.sincronizado[2]["mediana"] == 0.95


def test_retomada_nao_refaz_a_busca_de_fontes_do_item(tmp_path, mcp_falso):
    """
    `buscar_fontes_do_item` não é idempotente: repetida, testa os candidatos de
    novo no item e, como a lista de fontes já tem as aceitas, trata-as como
    sobra de tentativa anterior e as DESLIGA da composição. O item terminaria
    sem CATMAT e sem mediana por ter sido processado duas vezes. Quem guarda a
    etapa é o ciclo.
    """
    caminho = str(tmp_path / "MCP.xlsx")
    primeira = _sessao_do_ciclo()
    primeira.respostas[POST_MANUAL] = {"status": 500, "corpo": None,
                                       "erro": "Server Error"}
    with pytest.raises(pc.ErroDoCompras):
        pc.rodar_ciclo(primeira, caminho, sugerir=_sugere)
    assert pc.Razao.abrir(caminho, "assin-fixa").item(1)["etapa"] == "fontes"

    segunda = _sessao_do_ciclo()
    pc.rodar_ciclo(segunda, caminho, sugerir=_sugere)
    assert [c for c in segunda.chamadas if "/11/150413/" in c[1]] == []
    assert [c for c in segunda.chamadas
            if "fonte-compra/item-cotacao/11" in c[1]] == []
    assert mcp_falso.sincronizado[1]["mediana"] == 1.55


def _razao_interrompido(caminho, **campos):
    """
    O razão no disco como uma execução interrompida o deixou.

    A queda entre dois passos de rede é o modo normal de operação deste script
    (600 s de token, sem renovação), e é desse arquivo — não da memória — que a
    execução seguinte tira o que já foi feito.
    """
    razao = pc.Razao.abrir(caminho, "assin-fixa")
    razao.dados["id_cotacao"] = 777
    razao.dados["basicas_gravadas"] = True
    razao.marcar(1, id_item=11, catmat="150413",
                 candidatos_testados=["150413"], id_fonte_manual=950, **campos)
    razao.salvar()
    return razao


def _sessao_com_a_manual_desligada():
    """
    O item como a retomada o encontra: as duas compras compondo e a fonte
    manual do MCP (0,80) lá, com "Compor" desmarcado.
    """
    return _sessao_de_um_item(
        _linhas_fonte(1.0, 1.05)
        + [{"idItemCotacaoFonte": 950, "precoUnitario": 0.80,
            "compoeConsolidacao": False}])


def test_retomada_nao_recompoe_o_item_que_ja_tem_composicao(tmp_path, monkeypatch):
    """
    A queda entre `aplicar_composicao` e o método deixa o item composto e sem
    método — e a retomada tem que fazer só o que falta.

    `aplicar_composicao` não é idempotente: repetida, ela recebe como lista de
    entrada apenas o que ficou DENTRO da composição anterior e corta de novo
    pelos extremos dessa lista já estreitada. A mediana que voltaria ao MCP
    aprovado seria a de uma pesquisa mutilada por ter sido retomada, não a que
    o sistema do governo mostra na tela de quem revisa.
    """
    falso = McpFalso(_um_item())
    monkeypatch.setattr(pc, "mp", falso)
    caminho = str(tmp_path / "MCP.xlsx")
    _razao_interrompido(caminho, etapa="composto", composicao=[900, 901, 950],
                        mediana=1.0, delta_pct=-60.0)

    sessao = _sessao_com_a_manual_desligada()
    pc.rodar_ciclo(sessao, caminho)

    assert sessao.chamadas == [
        ("PUT", "/v1/itens-cotacao/11/metodo/MEDIANA", None),
        ("PUT", "/v1/itens-cotacao/recalculo/11", None)]
    assert falso.sincronizado[1]["mediana"] == 1.0


def test_retomada_nao_lanca_a_fonte_manual_de_novo(tmp_path, monkeypatch):
    """
    A fonte manual é o preço de internet do MCP, e o POST não é idempotente:
    lançado duas vezes, o mesmo preço entra duas vezes na consolidação do item e
    puxa a mediana oficial para ele. O razão já guarda o id da que foi lançada.
    """
    falso = McpFalso(_um_item())
    monkeypatch.setattr(pc, "mp", falso)
    caminho = str(tmp_path / "MCP.xlsx")
    _razao_interrompido(caminho, etapa="manual")

    sessao = _sessao_com_a_manual_desligada()
    pc.rodar_ciclo(sessao, caminho)

    assert [c for c in sessao.chamadas if "fonte-manual" in c[1]] == []


def test_retomada_recolhe_a_fonte_manual_ainda_que_desligada(tmp_path, monkeypatch):
    """
    Depois da busca, quem compõe o item são as fontes do candidato aceito — as
    outras já foram desligadas ali. A fonte manual é a exceção e entra por id,
    mesmo desmarcada: ela é o preço do MCP, e quem decide se ele fica dentro ou
    fora da conta é a composição desta etapa, não o estado em que a retomada a
    encontrou. Deixá-la de fora por estar desligada faria o item ser cotado sem
    o preço que o próprio mapa trouxe (IN SEGES/ME 65/2021, art. 5º, III).

    Com as duas compras (1,00 e 1,05) a mediana seria 1,025; com o preço do MCP
    (0,80) ela é 1,00 — e a fonte é religada no sistema, para que a tela mostre
    a mesma conta que o razão grava.
    """
    falso = McpFalso(_um_item())
    monkeypatch.setattr(pc, "mp", falso)
    caminho = str(tmp_path / "MCP.xlsx")
    _razao_interrompido(caminho, etapa="manual")

    sessao = _sessao_com_a_manual_desligada()
    pc.rodar_ciclo(sessao, caminho)

    assert _ligadas(sessao) == ["950"]
    assert falso.sincronizado[1]["mediana"] == 1.0


def test_item_pronto_depois_do_ponto_de_parada_tambem_vai_para_o_mcp(
        tmp_path, mcp_falso):
    """
    O razão é a verdade sobre o que está cotado, e não a ordem em que esta
    execução varreu a lista: um item já pronto tem que chegar à planilha mesmo
    estando DEPOIS do item em que o token acabou. Parar a varredura no ponto de
    parada deixaria no MCP, sem mediana, uma cotação que existe no Compras.gov.
    """
    caminho = str(tmp_path / "MCP.xlsx")
    razao = pc.Razao.abrir(caminho, "assin-fixa")
    razao.dados["id_cotacao"] = 777
    razao.dados["basicas_gravadas"] = True
    razao.marcar(1, id_item=11, etapa="itens")
    razao.marcar(2, id_item=12, etapa="pronto", catmat="222222", mediana=0.95,
                 delta_pct=-8.7)
    razao.salvar()

    sessao = _sessao_do_ciclo(segundos=5)
    with pytest.raises(pc.SessaoAcabando):
        pc.rodar_ciclo(sessao, caminho, sugerir=_sugere)
    assert sessao.chamadas == [], "item pronto não custa requisição nenhuma"
    assert set(mcp_falso.sincronizado) == {2}
    assert mcp_falso.sincronizado[2]["mediana"] == 0.95


def test_filtro_da_busca_chega_ao_post_de_cada_item(tmp_path, mcp_falso):
    """
    O filtro é o que restringe a busca de compras (UF, período). Perdido no
    caminho, a pesquisa sai com o padrão do backend e ninguém percebe: os preços
    voltam, só não são os que o usuário pediu — e viram o preço de referência do
    processo.
    """
    sessao = _sessao_do_ciclo()
    filtro = pc.filtro_da_busca(meses=6, uf="RJ")
    pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"), filtro=filtro,
                   sugerir=_sugere)
    assert [c[2] for c in sessao.chamadas if "fonte-compra" in c[1]] == \
        [filtro, filtro]


def test_busca_sem_filtro_pedido_sai_com_a_janela_de_um_ano(tmp_path, mcp_falso):
    """
    Ninguém passando filtro, o POST saía `{}` e a mediana oficial se compunha de
    compras de qualquer idade — contra a IN SEGES/ME 65/2021, art. 5º, §1º, que
    é a razão de o próprio sistema marcar `compraMaisDeAno` nas fontes. É também
    o que deixava sem teto o número de fontes por item, e com ele o número de
    capturas de token que um MCP custa.
    """
    sessao = _sessao_do_ciclo()
    pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"), sugerir=_sugere)
    assert [c[2] for c in sessao.chamadas if "fonte-compra" in c[1]] == \
        [{"quantidadeTempo": 12, "unidadeTempo": "M"}] * 2


def test_filtro_usado_fica_no_razao_item_a_item(tmp_path, mcp_falso):
    """
    Sob a IN 65/2021 o filtro é parte do rastro da pesquisa: meses depois é
    preciso poder dizer de que janela e de que UF saíram os preços que viraram
    preço de referência do processo. Vivendo só na linha de comando, ele se
    perde — e a retomada pode ter usado outro.
    """
    caminho = str(tmp_path / "MCP.xlsx")
    filtro = pc.filtro_da_busca(meses=6, uf="RJ")
    pc.rodar_ciclo(_sessao_do_ciclo(), caminho, filtro=filtro, sugerir=_sugere)
    razao = pc.Razao.abrir(caminho, "assin-fixa")
    assert razao.item(1)["filtro"] == filtro
    assert razao.item(2)["filtro"] == filtro


def test_filtro_do_razao_chega_ao_relatorio(tmp_path, mcp_falso):
    """O relatório é o que se lê antes de concluir: a janela tem que estar nele."""
    resumo = pc.rodar_ciclo(_sessao_do_ciclo(), str(tmp_path / "MCP.xlsx"),
                            sugerir=_sugere)
    assert resumo["filtro"] == {"quantidadeTempo": 12, "unidadeTempo": "M"}
    assert any("12 meses" in linha for linha in pc.relatorio(resumo))


# ------------------------------------------------------------ CLI e relatório

def _resumo(itens, id_cotacao=777, razao="/tmp/MCP.cotacao.json", parou_em=None):
    return {"id_cotacao": id_cotacao, "itens": itens, "razao": razao,
            "parou_em": parou_em}


def _cotado(catmat="150413", mediana=1.6, delta_pct=-1.8, obs=None):
    return {"catmat": catmat, "mediana": mediana, "delta_pct": delta_pct,
            "obs": obs}


def _sessao_falsa_no_lugar(monkeypatch, sessao):
    """Põe um dublê no lugar do `Sessao.do_arquivo` — nenhum token é lido."""
    monkeypatch.setattr(pc.cs.Sessao, "do_arquivo",
                        classmethod(lambda cls, *a, **k: sessao))
    return sessao


def test_mediana_redonda_sai_com_as_duas_casas_do_preco():
    """
    Preço se lê com duas casas. `%g` cru põe "12" ao lado de "1.62" na mesma
    coluna do relatório, e quem confere linha a linha passa a alinhar número
    com a vista.

    As casas a mais ficam quando o valor as tem: a mediana de duas cotações cai
    em meio centavo (1,625), e arredondá-la na tela mostraria um preço que não é
    o que foi para o MCP.
    """
    assert pc._texto_mediana(12.0) == "12.00"
    assert pc._texto_mediana(1.6) == "1.60"
    assert pc._texto_mediana(1.625) == "1.625"
    assert pc._texto_mediana(None) == "PENDENTE"


def test_relatorio_ordena_pelo_numero_e_poe_o_nao_numerico_no_fim():
    """
    O Nº do item é o que o usuário digitou no MCP: em geral inteiro, mas o
    desmembramento de uma linha produz "2A". `sorted` cru estoura comparando
    str com int, e o relatório é a última coisa que pode derrubar a execução —
    a cotação já está montada no sistema do governo, e o traceback apagaria da
    tela justamente o que o usuário precisa ler para revisá-la.

    O não numérico vai para o fim, e entre eles vale a ordem do texto: item
    fora da numeração é exceção, e exceção se lê depois da lista.
    """
    assert sorted([10, "2B", 2, "1", "2A"], key=pc._ordem) == \
        ["1", 2, 10, "2A", "2B"]


def test_relatorio_mostra_item_mediana_e_delta():
    """
    O relatório por item é o que o usuário lê antes de concluir a cotação na
    tela. Sem o número da cotação ele não a reencontra; sem a linha do item
    pendente ele conclui uma pesquisa com buraco.
    """
    linhas = pc.relatorio({
        "id_cotacao": 777,
        "itens": {1: {"catmat": "150413", "mediana": 1.6, "obs": None},
                  2: {"catmat": None, "mediana": None, "obs": "sem preço na faixa"}},
        "razao": "/tmp/MCP.cotacao.json"})
    texto = "\n".join(linhas)
    assert "777" in texto
    # a linha do item, e não o texto todo: "PENDENTE" também aparece no bloco
    # do que precisa de gente, e procurá-lo solto deixaria passar uma tabela
    # que grafa o item sem mediana com um traço qualquer
    linha_1 = [l for l in linhas if l.startswith("1 ")]
    linha_2 = [l for l in linhas if l.startswith("2 ")]
    assert linha_1 and "150413" in linha_1[0] and "1.6" in linha_1[0]
    assert linha_2 and "PENDENTE" in linha_2[0]
    assert "sem preço na faixa" in linha_2[0]


def test_relatorio_junta_num_bloco_os_itens_a_revisar():
    """
    Numa tabela de 80 linhas o olho não acha os 4 itens que precisam de gente.
    O relatório termina nomeando-os: é a única parte que vira tarefa.
    """
    linhas = pc.relatorio(_resumo({
        1: _cotado(),
        2: _cotado(catmat=None, mediana=None, delta_pct=None,
                   obs=pc.OBS_SEM_CATMAT),
        3: _cotado(catmat="333333", mediana=4.2, delta_pct=-60.0,
                   obs="mediana fora da tolerância do preço-alvo (-60.0%)"),
        4: _cotado(mediana=2.0, delta_pct=3.0)}))
    texto = "\n".join(linhas)
    assert "A REVISAR" in texto
    pendentes = [l for l in linhas if "sem mediana" in l]
    fora = [l for l in linhas if "fora da tolerância" in l and "A REVISAR" not in l]
    assert pendentes and pendentes[0].strip().endswith("2")
    assert fora and fora[-1].strip().endswith("3")


def test_relatorio_denuncia_o_delta_grande_mesmo_sem_observacao():
    """
    `aviso` só é preenchido quando a composição desce a 2 fontes. O item cujos
    preços nunca chegaram perto do preço-alvo volta com a composição inteira,
    SEM aviso — quem o denuncia é o Δ%. Um relatório que só olhasse a coluna de
    observação deixaria esse item passar calado para dentro da pesquisa
    oficial.
    """
    linhas = pc.relatorio(_resumo({1: {"catmat": "1", "mediana": 4.2,
                                       "delta_pct": -60.0, "obs": None}}))
    texto = "\n".join(linhas)
    assert "A REVISAR" in texto
    assert "-60.0" in texto


def test_relatorio_sem_pendencia_diz_que_nao_ha_nada_a_revisar():
    """
    Avisar sempre é não avisar nunca: se o bloco "A REVISAR" aparecesse também
    na execução limpa, o usuário pararia de lê-lo.
    """
    texto = "\n".join(pc.relatorio(_resumo({1: _cotado(), 2: _cotado(delta_pct=5.0)})))
    assert "A REVISAR" not in texto
    assert "nada a revisar" in texto


# ------------------------------------------------------------------ fechamento

def _sessao_do_fecho(total=1234.56, sem_metodo=False, pdf=b"%PDF-1.4 relatorio",
                     status_pdf=200):
    return SessaoFalsa({
        "valorTotal": {"status": 200,
                       "corpo": {"valorTotalCotacao": total,
                                 "possuiItemSemMetodo": sem_metodo},
                       "erro": None},
        "relatorio/pdf": {"status": status_pdf,
                          "corpo": pdf if status_pdf == 200 else None,
                          "erro": None if status_pdf == 200 else "Server Error"},
    })


def test_fechar_le_o_valor_total_e_salva_o_pdf_ao_lado_do_mcp(tmp_path):
    """
    O fecho é o que o usuário anexa ao processo: o valor total confere o que
    entrou e o PDF é a peça de comprovação da pesquisa. Salvo ao lado do MCP,
    ele fica junto do mapa que o originou.
    """
    sessao = _sessao_do_fecho()
    fecho = pc.fechar(sessao, 777, str(tmp_path / "MCP.xlsx"))
    # a rota exata: o dublê casa por trecho, e "valorTotal" sozinho também
    # casaria com um caminho de outro recurso
    assert ("GET", "/v1/itens-cotacao/cotacao/777/valorTotal", None) \
        in sessao.chamadas
    assert fecho["valor_total"] == 1234.56
    assert fecho["sem_metodo"] is False
    pdf = tmp_path / "MCP.cotacao.pdf"
    assert fecho["pdf"] == pdf
    assert pdf.read_bytes() == b"%PDF-1.4 relatorio"


def test_fechar_manda_o_detalhado_que_o_contrato_exige(tmp_path):
    """
    `detalhado` é `required: true` em GET /v1/cotacoes/{id}/relatorio/pdf — o
    plano e a spec não o mencionam, e sem ele o backend responde 400. Detalhado
    é o que traz as fontes por item, que é justamente o que se precisa
    comprovar.
    """
    sessao = _sessao_do_fecho()
    pc.fechar(sessao, 777, str(tmp_path / "MCP.xlsx"))
    assert sessao.baixados == [("/v1/cotacoes/777/relatorio/pdf",
                                {"detalhado": "true"})]


def test_fechar_avisa_quando_ha_item_sem_metodo(tmp_path):
    """
    Item sem método de cálculo não entra no valor total. Concluir a pesquisa
    nesse estado entrega ao processo um valor que não cobre a lista inteira —
    é o defeito que o `possuiItemSemMetodo` existe para denunciar, e ele tem
    que chegar ao bloco do que precisa de gente.
    """
    fecho = pc.fechar(_sessao_do_fecho(sem_metodo=True), 777,
                      str(tmp_path / "MCP.xlsx"))
    assert fecho["sem_metodo"] is True
    texto = "\n".join(pc.relatorio(_resumo({1: _cotado()}), fecho))
    assert "A REVISAR" in texto
    assert "sem método" in texto


def test_pdf_que_nao_veio_nao_derruba_o_fecho(tmp_path):
    """
    A cotação já está no sistema do governo quando o PDF é pedido. Derrubar a
    execução por causa do anexo apagaria da tela o relatório por item — e o
    PDF se rebaixa de novo a qualquer hora, o rascunho não.
    """
    fecho = pc.fechar(_sessao_do_fecho(status_pdf=500), 777,
                      str(tmp_path / "MCP.xlsx"))
    assert fecho["pdf"] is None
    assert fecho["valor_total"] == 1234.56
    assert not (tmp_path / "MCP.cotacao.pdf").exists()
    assert any("PDF" in l for l in fecho["linhas"])


def test_resposta_que_nao_e_pdf_nao_vira_arquivo(tmp_path):
    """
    Um 200 com corpo vazio, JSON de erro ou zero byte gravado como .pdf vira um
    anexo que parece existir e não abre — pior que anexo nenhum, porque ninguém
    vai conferir de novo.

    O 200 vazio era servido pelo padrão permissivo do dublê: o cenário do teste
    vinha do dublê, e não do teste. Agora está escrito.
    """
    sessao = SessaoFalsa({"valorTotal": {"status": 200,
                                         "corpo": {"valorTotalCotacao": 10.0,
                                                   "possuiItemSemMetodo": False},
                                         "erro": None},
                          "relatorio/pdf": {"status": 200, "corpo": {},
                                            "erro": None}})
    fecho = pc.fechar(sessao, 777, str(tmp_path / "MCP.xlsx"))
    assert fecho["pdf"] is None
    assert not (tmp_path / "MCP.cotacao.pdf").exists()


def test_valor_total_que_falha_nao_afirma_que_esta_tudo_certo(tmp_path):
    """
    Sem ler o valorTotal não se sabe se há item sem método. Tratar a falha como
    'não há' daria ao usuário permissão calada para concluir uma pesquisa oca:
    o desconhecido tem que aparecer como desconhecido.
    """
    # o token vencido derruba as duas leituras do fecho, não só a primeira
    sessao = SessaoFalsa({"valorTotal": {"status": 401, "corpo": None,
                                         "erro": "Unauthorized"},
                          "relatorio/pdf": {"status": 401, "corpo": None,
                                            "erro": "Unauthorized"}})
    fecho = pc.fechar(sessao, 777, str(tmp_path / "MCP.xlsx"))
    assert fecho["sem_metodo"] is None
    assert fecho["valor_total"] is None
    texto = "\n".join(pc.relatorio(_resumo({1: _cotado()}), fecho))
    assert "A REVISAR" in texto
    assert "valor total" in texto


# ------------------------------------------------------------------- a CLI

def test_cli_sem_sessao_orienta_a_captura(tmp_path, monkeypatch, capsys):
    """
    O token vive 600 s e não há rota de renovação: o usuário bate nesta parede
    em toda sessão de trabalho. A saída tem que dizer o comando, não o nome da
    exceção.
    """
    def sem_sessao(*a, **k):
        raise pc.cs.SemSessao("nenhum token guardado")

    monkeypatch.setattr(pc.cs.Sessao, "do_arquivo", classmethod(sem_sessao))
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--criar"])
    assert codigo == 1
    assert "--capturar" in capsys.readouterr().err


def test_cli_token_vencido_tambem_orienta_a_captura(tmp_path, monkeypatch, capsys):
    """
    Token guardado mas vencido é outra exceção e o mesmo conserto. Tratar só a
    ausência deixaria o caso mais comum — o token de ontem — sair como
    traceback.
    """
    def vencido(*a, **k):
        raise pc.cs.SessaoExpirada("token vencido ha 120 s")

    monkeypatch.setattr(pc.cs.Sessao, "do_arquivo", classmethod(vencido))
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--criar"])
    assert codigo == 1
    assert "--capturar" in capsys.readouterr().err


def test_cli_status_le_o_razao_sem_tocar_na_rede(tmp_path, capsys):
    """
    --status é o comando de quem acabou de ver o token vencer: ele tem que
    responder sem token e sem rede nenhuma.
    """
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.dados["id_cotacao"] = 777
    razao.marcar(1, id_item=11, etapa="pronto", mediana=1.6, catmat="150413")
    razao.salvar()
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--status"])
    saida = capsys.readouterr().out
    assert codigo == 0
    assert "777" in saida and "pronto" in saida


def test_cli_status_sem_razao_diz_que_nao_comecou(tmp_path, capsys):
    """
    Sem razão não há cotação deste MCP. Dizê-lo é o que impede o usuário de
    procurar no Compras.gov um número que não existe.
    """
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--status"])
    assert codigo == 1
    assert "não começou" in capsys.readouterr().out


def test_cli_status_nao_mexe_no_razao_nem_pede_token(tmp_path, monkeypatch, capsys):
    """
    `Razao.item()` cria a entrada ao ser lido. Um --status que passasse por ele
    e salvasse deixaria no razão itens fantasmas, que o --continuar seguinte
    trataria como trabalho pendente de verdade — chamadas de escrita no sistema
    do governo por itens que ninguém pediu.
    """
    def sem_rede(*a, **k):
        raise AssertionError("--status não pode pedir sessão")

    monkeypatch.setattr(pc.cs.Sessao, "do_arquivo", classmethod(sem_rede))
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.dados["id_cotacao"] = 777
    razao.marcar(1, id_item=11, etapa="pronto", mediana=1.6, catmat="150413")
    razao.salvar()
    antes = razao.caminho.read_bytes()
    assert pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--status"]) == 0
    assert razao.caminho.read_bytes() == antes


def test_status_escreve_na_tela_de_quem_rodou_o_comando(tmp_path, monkeypatch):
    """
    O destino da impressão é resolvido na chamada, não na assinatura da função.
    Amarrado ao `sys.stdout` do instante em que o módulo foi importado, o
    --status escreveria num descritor que já não é o terminal de quem rodou o
    comando — e este é justamente o comando de quem já viu algo dar errado e
    precisa ler a resposta.
    """
    tela = io.StringIO()
    monkeypatch.setattr(pc.sys, "stdout", tela)
    assert pc._status(tmp_path / "MCP.xlsx") == 1
    assert "--criar" in tela.getvalue()


def test_cli_status_diz_quantos_itens_faltam(tmp_path, capsys):
    """
    A pergunta do --status é "quanto falta". Uma lista de etapas sem a conta
    obriga o usuário a somá-la à mão num razão de 80 itens.
    """
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.dados["id_cotacao"] = 777
    razao.marcar(1, id_item=11, etapa="pronto", mediana=1.6, catmat="150413")
    razao.marcar(2, id_item=12, etapa="itens")
    razao.marcar(3, id_item=13, etapa="fontes")
    razao.salvar()
    assert pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--status"]) == 0
    saida = capsys.readouterr().out
    assert "2" in saida and "--continuar" in saida


def test_cli_status_com_razao_ilegivel_nao_sai_como_traceback(tmp_path, capsys):
    """
    --status é o que se roda quando algo deu errado; um razão corrompido ali
    não pode virar traceback. E o recado não é "apague e recomece": sem o
    id_cotacao o --continuar abre outra cotação e relança todos os itens no
    registro do governo.
    """
    pc.caminho_do_razao(tmp_path / "MCP.xlsx").write_text("{lixo",
                                                          encoding="utf-8")
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--status"])
    saida = capsys.readouterr().out
    assert codigo == 1
    assert "à mão" in saida and "Traceback" not in saida


def test_cli_completo_relata_fecha_e_deixa_o_concluir_com_o_usuario(
        tmp_path, monkeypatch, capsys):
    """
    A execução feliz: tabela por item, valor total, PDF — e a frase que diz que
    concluir a cotação é ato do usuário, na tela. O script para no rascunho
    pronto; concluir por conta própria assinaria uma pesquisa que ninguém
    revisou.
    """
    arquivo = tmp_path / "MCP.xlsx"
    resumo = _resumo({1: _cotado(), 2: _cotado(catmat="222222", mediana=0.95,
                                               delta_pct=-8.7)},
                     razao=str(pc.caminho_do_razao(arquivo)))
    monkeypatch.setattr(pc, "rodar_ciclo", lambda *a, **k: resumo)
    _sessao_falsa_no_lugar(monkeypatch, _sessao_do_fecho())
    codigo = pc.main(["--arquivo", str(arquivo), "--criar"])
    saida = capsys.readouterr().out
    assert codigo == 0
    assert "777" in saida and "150413" in saida
    assert "1234.56" in saida or "1.234,56" in saida
    assert (tmp_path / "MCP.cotacao.pdf").exists()
    assert "conclua" in saida.lower()


def test_cli_leva_a_janela_e_a_uf_ate_a_busca(tmp_path, monkeypatch, capsys):
    """
    De nada adianta o padrão de 12 meses se a CLI não tem como mudá-lo: a
    pesquisa de uma dispensa regional se restringe por UF, e às vezes se quer
    uma janela mais curta que a legal — com a janela registrada, que é o que a
    IN 65/2021 cobra. Mais que 12 meses o backend não aceita (ver
    `test_janela_maior_que_um_ano_e_recusada_antes_de_gastar_o_token`), então o
    exemplo aqui encurta em vez de esticar.
    """
    arquivo = tmp_path / "MCP.xlsx"
    pedidos = {}

    def espiao(sessao, caminho, filtro=None, sugerir=None):
        pedidos["filtro"] = filtro
        return _resumo({1: _cotado()}, razao=str(pc.caminho_do_razao(arquivo)))

    monkeypatch.setattr(pc, "rodar_ciclo", espiao)
    _sessao_falsa_no_lugar(monkeypatch, _sessao_do_fecho())
    codigo = pc.main(["--arquivo", str(arquivo), "--criar", "--meses", "6",
                      "--uf", "rj"])
    assert codigo == 0
    assert pedidos["filtro"] == {"quantidadeTempo": 6, "unidadeTempo": "M",
                                 "siglaUF": "RJ"}


def test_cli_sem_janela_pedida_usa_a_da_in_65(tmp_path, monkeypatch, capsys):
    arquivo = tmp_path / "MCP.xlsx"
    pedidos = {}

    def espiao(sessao, caminho, filtro=None, sugerir=None):
        pedidos["filtro"] = filtro
        return _resumo({1: _cotado()}, razao=str(pc.caminho_do_razao(arquivo)))

    monkeypatch.setattr(pc, "rodar_ciclo", espiao)
    _sessao_falsa_no_lugar(monkeypatch, _sessao_do_fecho())
    pc.main(["--arquivo", str(arquivo), "--criar"])
    assert pedidos["filtro"] == {"quantidadeTempo": 12, "unidadeTempo": "M"}


def test_cli_com_janela_invalida_nao_abre_cotacao(tmp_path, monkeypatch, capsys):
    """
    A janela é conferida antes de qualquer requisição: uma cotação aberta no
    registro do governo para só então descobrir que `--meses 0` não é janela é
    rascunho que ninguém desfaz por este script.
    """
    arquivo = tmp_path / "MCP.xlsx"

    def nao_devia(*a, **k):
        raise AssertionError("o ciclo não pode começar com janela inválida")

    monkeypatch.setattr(pc, "rodar_ciclo", nao_devia)
    sessao = _sessao_falsa_no_lugar(monkeypatch, _sessao_do_fecho())
    codigo = pc.main(["--arquivo", str(arquivo), "--criar", "--meses", "0"])
    assert codigo == 1
    assert sessao.chamadas == []
    assert "mês" in capsys.readouterr().err


def test_cli_status_mostra_o_filtro_que_a_pesquisa_usou(tmp_path, capsys):
    """
    O usuário volta ao --status dias depois, quando a tela da execução já rolou
    para fora do terminal. O filtro é rastro de auditoria da IN 65/2021: tem que
    sair daqui também.
    """
    caminho = tmp_path / "MCP.xlsx"
    razao = pc.Razao.abrir(caminho, "a")
    razao.marcar(1, id_item=11, etapa="pronto", catmat="150413", mediana=1.6,
                 delta_pct=-1.8,
                 filtro={"quantidadeTempo": 12, "unidadeTempo": "M",
                         "siglaUF": "RJ"})
    razao.salvar()
    pc.main(["--arquivo", str(caminho), "--status"])
    saida = capsys.readouterr().out
    assert "12 meses" in saida and "RJ" in saida


def test_cli_interrompido_relata_o_parcial_e_manda_capturar(
        tmp_path, monkeypatch, capsys):
    """
    A interrupção é o caso normal, não a exceção: 600 s de token. O resumo vem
    dentro do SessaoAcabando justamente para ser relatado — descartá-lo faria o
    usuário recapturar o token sem saber o que entrou nem o que ficou pendente.
    E não se fecha a cotação com o token no fim: seriam duas chamadas para
    tomar 401.
    """
    arquivo = tmp_path / "MCP.xlsx"
    resumo = _resumo({1: _cotado(),
                      2: _cotado(catmat=None, mediana=None, delta_pct=None,
                                 obs=pc.OBS_SEM_CATMAT)},
                     razao=str(pc.caminho_do_razao(arquivo)), parou_em=2)

    def para(*a, **k):
        raise pc.SessaoAcabando(
            "o token não dura mais um item: o ciclo parou antes do item 2. "
            "Rode compras_sessao.py --capturar e depois --continuar", resumo)

    monkeypatch.setattr(pc, "rodar_ciclo", para)
    sessao = _sessao_falsa_no_lugar(monkeypatch, _sessao_do_fecho())
    codigo = pc.main(["--arquivo", str(arquivo), "--criar"])
    saida, erro = capsys.readouterr()
    assert codigo == 1
    assert "150413" in saida and "PENDENTE" in saida
    assert "--continuar" in erro
    assert sessao.chamadas == []


def test_cli_lista_todos_os_itens_que_nao_montam(tmp_path, monkeypatch, capsys):
    """
    `corpos_dos_itens` para no PRIMEIRO item ruim e o nomeia pelo número do
    item. Num MCP de 80 linhas com 8 defeitos são 8 execuções — e cada uma
    custa uma captura de token de 600 s — para descobrir o que já estava todo
    na planilha. A CLI relê o MCP e lista todos de uma vez, pela LINHA, que é o
    que o usuário procura no Excel.
    """
    itens = [
        {"num": 1, "linha": 8, "desc_tr": "Parafuso sextavado M6", "un": "UN",
         "qtd": 10, "un_otm": None, "qtd_otm": None, "catmat": "150413"},
        {"num": 2, "linha": 9, "desc_tr": "", "un": "UN", "qtd": 5,
         "un_otm": None, "qtd_otm": None, "catmat": None},
        {"num": 3, "linha": 10, "desc_tr": "Porca sextavada M6", "un": "UN",
         "qtd": None, "un_otm": None, "qtd_otm": None, "catmat": None},
    ]
    monkeypatch.setattr(pc, "mp", McpFalso(itens=itens))

    def ruim(*a, **k):
        raise ValueError("item 2 sem descrição (TR): não dá para cotar")

    monkeypatch.setattr(pc, "rodar_ciclo", ruim)
    _sessao_falsa_no_lugar(monkeypatch, SessaoFalsa())
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--criar"])
    erro = capsys.readouterr().err
    assert codigo == 1
    assert "linha 9" in erro and "linha 10" in erro
    assert "linha 8" not in erro


def test_cli_continuar_sem_razao_nao_abre_cotacao_nova(tmp_path, monkeypatch,
                                                       capsys):
    """
    --continuar é retomar. Sem razão não há o que retomar, e seguir em frente
    abriria uma cotação NOVA na conta do usuário — o contrário do que ele
    pediu, num registro oficial que este script não desfaz.
    """
    def nao(*a, **k):
        raise AssertionError("o ciclo não pode rodar sem razão no --continuar")

    monkeypatch.setattr(pc, "rodar_ciclo", nao)
    _sessao_falsa_no_lugar(monkeypatch, SessaoFalsa())
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--continuar"])
    assert codigo == 1
    assert "--criar" in capsys.readouterr().err


def test_cli_criar_sobre_razao_existente_avisa_que_esta_retomando(
        tmp_path, monkeypatch, capsys):
    """
    --criar sobre cotação já começada não abre outra (o razão a torna
    idempotente), mas o usuário precisa saber disso: quem digita --criar espera
    começar do zero, e calar deixaria-o achando que o número na tela é de uma
    cotação nova.
    """
    arquivo = tmp_path / "MCP.xlsx"
    razao = pc.Razao.abrir(arquivo, "a")
    razao.dados["id_cotacao"] = 777
    razao.salvar()
    monkeypatch.setattr(pc, "rodar_ciclo",
                        lambda *a, **k: _resumo({1: _cotado()},
                                                razao=str(razao.caminho)))
    _sessao_falsa_no_lugar(monkeypatch, _sessao_do_fecho())
    assert pc.main(["--arquivo", str(arquivo), "--criar"]) == 0
    assert "retomando" in capsys.readouterr().out


@pytest.mark.parametrize("erro, trecho", [
    (lambda: pc.McpNaoAprovado("o MCP não está em condição de virar cotação: "
                               "falta aprovação"), "falta aprovação"),
    (lambda: pc.McpAlterado("o MCP mudou depois que a cotação começou"),
     "o MCP mudou"),
    (lambda: pc.ErroDoCompras("lançar itens: HTTP 500 Server Error"), "HTTP 500"),
])
def test_cli_erro_do_ciclo_sai_com_recado_e_sem_traceback(
        tmp_path, monkeypatch, capsys, erro, trecho):
    """
    Toda parada do ciclo tem que virar texto em português e código 1. Exceção
    que escapa sai como traceback: o usuário não sabe se a cotação entrou, e o
    reflexo de rodar de novo é o que duplica item no registro do governo.
    """
    def levanta(*a, **k):
        raise erro()

    monkeypatch.setattr(pc, "rodar_ciclo", levanta)
    _sessao_falsa_no_lugar(monkeypatch, SessaoFalsa())
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--criar"])
    saida = capsys.readouterr()
    assert codigo == 1
    assert trecho in saida.err
    assert "Traceback" not in saida.err


@pytest.mark.parametrize("erro", [
    lambda: pc.RazaoIlegivel(pc._recado_ilegivel("/tmp/MCP.cotacao.json",
                                                 "não é JSON válido")),
    lambda: pc.EtapaDesconhecida("o item 3 do razão está na etapa desconhecida "
                                 "'meio'"),
])
def test_cli_razao_quebrado_manda_recuperar_a_mao(tmp_path, monkeypatch, capsys,
                                                  erro):
    """
    Razão ilegível ou de outra versão não se conserta apagando: sem ele o
    --continuar perde o id_cotacao, abre outra cotação e relança todos os itens
    no registro do governo. A saída tem que mandar recuperar pelo número da
    cotação, à mão.
    """
    def levanta(*a, **k):
        raise erro()

    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.dados["id_cotacao"] = 777
    razao.salvar()
    monkeypatch.setattr(pc, "rodar_ciclo", levanta)
    _sessao_falsa_no_lugar(monkeypatch, SessaoFalsa())
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--continuar"])
    erro_texto = capsys.readouterr().err
    assert codigo == 1
    assert "à mão" in erro_texto and "Traceback" not in erro_texto


def test_cli_status_aponta_o_item_a_revisar_dias_depois(tmp_path, capsys):
    """
    Quando o usuário volta, o relatório da execução que cotou já rolou para
    fora do terminal; o --status é o que ele tem. Um item PRONTO com Δ% de -60%
    tem que aparecer ali como tarefa, e não só como número numa coluna de 80
    linhas. Item ainda em andamento fica de fora: nele, falta de mediana é
    trabalho pendente, não defeito.
    """
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.dados["id_cotacao"] = 777
    razao.marcar(1, id_item=11, etapa="pronto", catmat="150413", mediana=1.6,
                 delta_pct=-1.8)
    razao.marcar(2, id_item=12, etapa="pronto", catmat="333333", mediana=4.2,
                 delta_pct=-60.0)
    razao.marcar(3, id_item=13, etapa="fontes", catmat="204561")
    razao.salvar()
    assert pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--status"]) == 0
    saida = capsys.readouterr().out
    revisar = [l for l in saida.splitlines() if "fora da tolerância" in l]
    assert revisar and revisar[-1].strip().endswith("2")
    assert "sem mediana" not in saida


def test_relatorio_de_execucao_interrompida_se_declara_parcial():
    """
    A mesma tabela sai na execução completa e na interrompida. Sem marca de
    parcial, um relatório redirigido para arquivo afirma sobre a cotação
    inteira o que vale só para o pedaço cotado — e a cotação segue no
    Compras.gov com itens que nunca foram tocados.
    """
    parcial = "\n".join(pc.relatorio(_resumo({1: _cotado()}, parou_em=5)))
    completa = "\n".join(pc.relatorio(_resumo({1: _cotado()})))
    assert "PARCIAL" in parcial and "item 5" in parcial
    assert "PARCIAL" not in completa


def test_relatorio_sem_item_nenhum_nao_diz_que_esta_tudo_certo():
    """
    "nada a revisar" sobre uma lista vazia é falso sossego: não há item bom, há
    ausência de item — e a cotação, essa, existe no Compras.gov.
    """
    texto = "\n".join(pc.relatorio(_resumo({})))
    assert "nada a revisar" not in texto
    assert "item nenhum" in texto


def test_itens_impedidos_tambem_confere_o_contrato(tmp_path, monkeypatch):
    """
    `corpos_dos_itens` reprova pelo contrato além de pela montagem, e a lista
    que a CLI mostra tem que cobrir os dois motivos: um item barrado só pelo
    contrato ficaria fora dela, e o usuário consertaria a planilha inteira sem
    entender por que o ciclo continua parando nele.
    """
    monkeypatch.setattr(pc, "mp", McpFalso(itens=[
        {"num": 1, "linha": 8, "desc_tr": "Parafuso sextavado M6", "un": "UN",
         "qtd": 10, "un_otm": None, "qtd_otm": None, "catmat": "150413"}]))
    monkeypatch.setattr(pc.cs, "conferir_corpo",
                        lambda schema, corpo: ["campo 'codigo' fora do contrato"])
    problemas = pc.itens_impedidos(str(tmp_path / "MCP.xlsx"))
    assert len(problemas) == 1
    assert "linha 8" in problemas[0] and "fora do contrato" in problemas[0]


def test_janela_maior_que_um_ano_e_recusada_antes_de_gastar_o_token():
    """
    O backend responde 400 "A pesquisa deve ser aplicada nas compras concluídas
    até 12 meses / 365 dias." (observado 2026-09-21). Recusar aqui custa zero;
    descobrir no servidor custa uma chamada da janela de 600 s — e, se o usuário
    pediu 24 meses, ele pediu algo que a IN 65/2021 art. 5º §1º não permite.
    """
    with pytest.raises(ValueError) as e:
        pc.filtro_da_busca(meses=24)
    assert "12" in str(e.value) and "24" in str(e.value)


def test_janela_de_doze_meses_passa():
    """O teto é 12, não 11: a borda tem que ser aceita."""
    assert pc.filtro_da_busca(meses=12)["quantidadeTempo"] == 12


def test_erro_do_backend_repete_a_mensagem_de_regra_de_negocio():
    """
    Sem o texto do servidor, um 400 obriga a reproduzir a chamada à mão para
    saber o motivo — e cada tentativa custa uma captura de token de 600 s.
    """
    e = pc._falhou("buscar compras do item 2",
                   {"status": 400, "erro": "Bad Request",
                    "corpo": {"mensagem": "Um período precisa ser especificado "
                                          "para a execução da pesquisa"}})
    assert "400" in str(e) and "período precisa ser especificado" in str(e)


def test_erro_do_backend_repete_o_formato_do_spring_quando_nao_ha_mensagem():
    """Erro de desserialização vem sem `mensagem`; o pouco que há ainda ajuda."""
    e = pc._falhou("lançar a fonte manual do item 2",
                   {"status": 400, "erro": None,
                    "corpo": {"timestamp": 1, "status": 400,
                              "error": "Bad Request", "path": "/x"}})
    assert "Bad Request" in str(e)


def test_erro_sem_corpo_nenhum_ainda_diz_o_status():
    e = pc._falhou("definir método do item 3",
                   {"status": 500, "erro": None, "corpo": None})
    assert "500" in str(e) and "método do item 3" in str(e)


def test_data_de_coleta_vai_em_iso_com_hora():
    """
    O backend recusa `21/09/2026` e `2026-09-21` com 400 seco (observado
    2026-09-21); só ISO com hora passa. A hora é zero porque o MCP registra o
    dia da coleta, não a hora.
    """
    assert pc._data_iso("21/09/2026", 1) == "2026-09-21T00:00:00"
    assert pc._data_iso("2026-09-21", 1) == "2026-09-21T00:00:00"
    assert pc._data_iso("2026-09-21T13:45:00", 1) == "2026-09-21T13:45:00"


def test_data_de_coleta_ilegivel_nomeia_o_item_e_a_coluna():
    with pytest.raises(ValueError) as e:
        pc._data_iso("setembro", 7)
    assert "item 7" in str(e.value) and "DATA WEB" in str(e.value)


def test_relatorio_termina_no_endereco_da_cotacao():
    """
    O relatório nomeia os itens que precisam de gente; o endereço é para onde
    essa gente vai. Sem ele, quem leu "item 37 fora da tolerância" ainda tem
    que caçar a cotação na lista do Compras.gov.
    """
    linhas = pc.relatorio(_resumo({1: _cotado()}, id_cotacao=1447174))
    assert linhas[-1].endswith("/manter-cotacao-basica/1447174")


def test_relatorio_sem_id_nao_inventa_endereco():
    """Cotação que não chegou a existir não tem tela — e link quebrado engana."""
    linhas = pc.relatorio(_resumo({1: _cotado()}, id_cotacao=None))
    assert not any("manter-cotacao-basica" in l for l in linhas)


def test_endereco_usa_a_origem_do_compras_sessao():
    """Um segundo literal do domínio se descola do dia em que o SERPRO mudar."""
    assert pc.url_da_cotacao(9).startswith(pc.cs.ORIGEM)


def test_status_mostra_o_endereco_da_cotacao(tmp_path, capsys):
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.dados["id_cotacao"] = 1447174
    razao.marcar(1, id_item=11, etapa="pronto", mediana=1.6, catmat="150413")
    razao.salvar()
    pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--status"])
    assert "/manter-cotacao-basica/1447174" in capsys.readouterr().out
