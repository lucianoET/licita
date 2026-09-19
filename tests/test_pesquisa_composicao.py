"""
test_pesquisa_composicao.py — escolher quais preços compõem a mediana.

Procedimento do usuário, que este módulo automatiza: mantém o máximo de
fontes e vai tirando pelos extremos até a mediana chegar perto do preço-alvo.
Com piso, porque mediana de duas observações é frágil se o processo for
questionado.
"""
import pesquisa_compras as pc


def _fontes(*precos):
    return [{"id": 100 + i, "preco": p} for i, p in enumerate(precos)]


def test_sem_fontes_nao_ha_composicao():
    """Item sem preço coletado não tem o que compor; quem chama precisa saber."""
    assert pc.escolher_composicao([], alvo=10.0) is None


def test_sem_alvo_nao_ha_composicao():
    """Sem preço-alvo não há critério de corte: mexer na composição seria arbítrio."""
    assert pc.escolher_composicao(_fontes(1, 2, 3), alvo=None) is None


def test_alvo_zero_nao_ha_composicao():
    """
    Alvo zerado é coluna não preenchida, não preço. Além de não dar critério de
    corte, é o curto-circuito que segura a divisão do `delta_pct`.
    """
    assert pc.escolher_composicao(_fontes(1, 2, 3), alvo=0.0) is None


def test_alvo_negativo_nao_ha_composicao():
    """
    Preço-alvo negativo não existe: é dado corrompido. Seguir em frente daria
    uma composição cortada contra um alvo de fantasia e um `delta_pct` que
    ninguém consegue ler — melhor devolver nada e obrigar a olhar a planilha.
    """
    assert pc.escolher_composicao(_fontes(1.0, 2.0, 3.0), alvo=-10.0) is None


def test_ordem_de_chegada_das_fontes_nao_muda_a_composicao():
    """
    Cortar "pelos extremos" só é verdade sobre lista ordenada por preço, e
    `fontes_do_item` devolve o que o sistema do governo quiser. Sem ordenar,
    `atual[1:]` tira a primeira fonte que chegou, não a mais barata.

    Estes cinco preços na ordem em que a API os devolveu, contra alvo de
    184,54: ordenando, ficam 159,24 e 188,55 (mediana 173,895); sem ordenar,
    ficariam 148,24 e 188,55 (mediana 168,395). São medianas diferentes indo
    para um registro federal de pesquisa de preços.
    """
    ordem_api = _fontes(148.62, 159.24, 148.24, 188.55, 124.96)
    r = pc.escolher_composicao(ordem_api, alvo=184.54)
    precos = [f["preco"] for f in ordem_api if f["id"] in r["dentro"]]
    assert sorted(precos) == [159.24, 188.55]
    assert r["mediana"] == 173.895
    # `dentro` sai em ordem de preço, não na ordem de chegada nem ao contrário
    por_id = {f["id"]: f["preco"] for f in ordem_api}
    assert [por_id[i] for i in r["dentro"]] == [159.24, 188.55]
    # e a mesma cotação em ordem crescente decide igual
    crescente = pc.escolher_composicao(
        _fontes(124.96, 148.24, 148.62, 159.24, 188.55), alvo=184.54)
    assert crescente["mediana"] == r["mediana"]
    assert len(crescente["dentro"]) == len(r["dentro"])


def test_nao_corta_quando_a_mediana_ja_esta_dentro_da_tolerancia():
    """
    Mediana que já serve não compra fonte nenhuma — em nenhum degrau, não só no
    último.

    Sete cotações honestas em torno do alvo: a mediana das sete é 100,00 contra
    alvo de 101,00, a 1% dele e bem dentro da tolerância. Cortar as duas pontas
    baixas zeraria esse 1% e custaria duas fontes que sustentam a mediana num
    registro federal de pesquisa de preços. Não se paga esse preço por nada.
    """
    fontes = _fontes(95.0, 97.0, 99.0, 100.0, 101.0, 103.0, 105.0)
    r = pc.escolher_composicao(fontes, alvo=101.0)
    assert len(r["dentro"]) == 7 and r["fora"] == []
    assert r["mediana"] == 100.0
    assert r["aviso"] is None


def test_para_de_cortar_quando_nao_aproxima_mais():
    """
    Cortar fonte que não melhora a mediana só enfraquece a pesquisa.

    Com 5 / 8 / 10 / 110 / 200 e alvo 80,00 o primeiro corte vale (mediana de
    10,00 para 60,00) e o segundo não: saia qual extremo sair, a mediana se
    afasta de novo. Para-se com quatro fontes, a 20,00 do alvo — ainda fora da
    tolerância de 8,00, de propósito, para que quem segure o laço seja esta
    trava e não a da tolerância.
    """
    r = pc.escolher_composicao(_fontes(5.0, 8.0, 10.0, 110.0, 200.0), alvo=80.0)
    assert len(r["dentro"]) == 4
    assert r["mediana"] == 60.0


def test_corta_pelo_extremo_alto_para_descer_a_mediana():
    """Mediana acima do alvo desce tirando os preços mais caros, não os do meio."""
    fontes = _fontes(10.0, 11.0, 30.0, 40.0, 50.0)
    r = pc.escolher_composicao(fontes, alvo=11.0)
    precos_dentro = {f["preco"] for f in fontes if f["id"] in r["dentro"]}
    assert 50.0 not in precos_dentro and 40.0 not in precos_dentro
    assert r["mediana"] == 11.0


def test_corta_pelo_extremo_baixo_para_subir_a_mediana():
    """O corte é pelos dois extremos: preço irrisório também distorce a mediana."""
    fontes = _fontes(1.0, 2.0, 3.0, 40.0, 41.0)
    r = pc.escolher_composicao(fontes, alvo=40.0)
    precos_dentro = {f["preco"] for f in fontes if f["id"] in r["dentro"]}
    assert 1.0 not in precos_dentro and 2.0 not in precos_dentro
    assert r["mediana"] == 40.0


def test_nao_desce_abaixo_do_piso_minimo():
    """
    Mediana de uma fonte só não é mediana.

    Com 1, 2, 3, 4 e 900 contra alvo de 900,00, a única composição que alcança
    o alvo é o 900 sozinho. Descer até lá zeraria o desvio e destruiria a
    pesquisa: sobra uma cotação, e uma cotação não tem mediana. Ficam três.

    O número é literal de propósito. Comparar com `pc.PISO_MINIMO` mediria o
    código contra a própria constante que o código usa: baixar a constante para
    1 devolveria uma fonte só e o teste ainda passaria, justamente na violação
    que ele existe para pegar.
    """
    r = pc.escolher_composicao(_fontes(1.0, 2.0, 3.0, 4.0, 900.0), alvo=900.0)
    assert len(r["dentro"]) == 3
    assert r["aviso"] is None


def test_nao_desce_a_duas_quando_tres_ja_estao_dentro_da_tolerancia():
    """
    Descer a 2 fontes por um ganho de centavos enfraquece a pesquisa à toa.
    Só vale a pena quando 3 fontes não chegam perto do alvo.

    Com 10,00 / 10,50 / 11,00 e alvo 10,00 a mediana fica a 0,50 do alvo —
    dentro da tolerância. Cortar o 11,00 aproximaria 0,25, e é justamente esse
    ganho barato que a trava recusa: a fonte cortada vale mais que os centavos.
    """
    r = pc.escolher_composicao(_fontes(10.0, 10.50, 11.0), alvo=10.0)
    assert len(r["dentro"]) == 3
    assert r["aviso"] is None


def test_nao_sacrifica_fonte_quando_nem_duas_alcancam_o_alvo():
    """
    Fonte entregue por um ganho que não muda nada é fonte perdida à toa.

    Com 1 a 5 e alvo 100,00 nenhuma composição chega perto: três fontes dão
    mediana 4,00 e duas dariam 4,50. Os 0,50 são reais e não valem nada — o
    item precisa de gente, não de composição mais magra. Mantém-se o piso
    preferido e o `delta_pct` grande fica à vista de quem revisa.
    """
    r = pc.escolher_composicao(_fontes(1.0, 2.0, 3.0, 4.0, 5.0), alvo=100.0)
    assert len(r["dentro"]) == 3
    assert r["aviso"] is None


def test_desce_a_duas_fontes_so_quando_e_o_unico_caminho_e_avisa():
    """
    A exceção é permitida quando compra o alvo, e fica registrada: quem revisa
    precisa ver.

    Com 70 / 80 / 120 e alvo 100,00 as três fontes dão mediana 80,00 — 20,00
    fora, além da tolerância de 10,00. Cortar o 70 leva a mediana a exatamente
    100,00: aí a fonte sacrificada comprou o alvo.
    """
    r = pc.escolher_composicao(_fontes(70.0, 80.0, 120.0), alvo=100.0)
    assert len(r["dentro"]) == 2
    assert r["mediana"] == 100.0
    assert r["aviso"] and "2" in r["aviso"]


def test_fora_e_o_complemento_de_dentro():
    """Cada fonte recebe uma decisão e só uma: é isso que vira clique de 'Compor'."""
    fontes = _fontes(1.0, 2.0, 3.0, 4.0, 500.0)
    r = pc.escolher_composicao(fontes, alvo=2.5)
    assert set(r["dentro"]) | set(r["fora"]) == {f["id"] for f in fontes}
    assert not set(r["dentro"]) & set(r["fora"])


def test_delta_e_relativo_ao_alvo_e_em_pontos_percentuais():
    """O desvio é lido contra o alvo; outro denominador esconderia o afastamento."""
    r = pc.escolher_composicao(_fontes(11.0, 11.0, 11.0), alvo=10.0)
    assert r["delta_pct"] == 10.0


def test_menos_fontes_que_o_piso_mantem_todas():
    """Com 2 fontes não há o que cortar: descartar deixaria a pesquisa sem mediana."""
    r = pc.escolher_composicao(_fontes(3.0, 90.0), alvo=3.0)
    assert len(r["dentro"]) == 2 and r["fora"] == []
