"""
test_pesquisa_montagem.py — MCP vira corpo de requisição do Compras.gov.

O que se protege aqui: a descrição que vai para a cotação é a do usuário
(DESCRIÇÃO (TR)), a quantidade é a otimizada, e nada sai sem passar pelo
contrato.
"""
import datetime

import pytest

import compras_sessao as cs
import pesquisa_compras as pc


def _item(**extra):
    base = {"num": 1, "desc_pedido": "parafuso do anúncio",
            "desc_tr": "Parafuso sextavado M6 x 40 mm, aço inox A2",
            "un": "PC", "qtd": 250, "un_otm": "CX", "qtd_otm": 3,
            "preco_web": 1.25, "loja": "Ferragens XYZ",
            "link": "https://loja.com/parafuso", "data_web": "18/09/2026",
            "catmat": "150413", "alvo": 1.63}
    base.update(extra)
    return base


def test_item_vira_corpo_valido_do_contrato():
    corpo = pc.corpo_do_item(_item())
    assert cs.conferir_corpo("NovoItemCotacaoCommand", corpo) == []


def test_descricao_enviada_e_a_do_usuario_nao_a_do_pedido():
    """
    Com as duas colunas preenchidas, vai a do TR — o pedido é só rastro.

    Este teste sozinho não prova que o pedido nunca é enviado: ele só cobre o
    caso em que a do TR existe. O caso que faltava está logo abaixo.
    """
    corpo = pc.corpo_do_item(_item())
    assert corpo["descricao"].startswith("Parafuso sextavado M6")
    assert "anúncio" not in corpo["descricao"]


def test_sem_descricao_do_tr_o_pedido_nao_serve_de_reserva():
    """
    O caso que os outros testes de descrição não cobrem: eles zeram as duas
    colunas, e por isso passavam mesmo quando a do pedido era reserva. Sem
    DESCRIÇÃO (TR), o texto do anúncio da loja é o que iria para a pesquisa de
    preços oficial — texto que o usuário nunca aprovou. Tem que parar.
    """
    with pytest.raises(ValueError) as e:
        pc.corpo_do_item(_item(desc_tr=None,
                               desc_pedido="PROMOÇÃO!! parafuso 10un frete grátis",
                               num=8))
    assert "item 8" in str(e.value)


def test_quantidade_e_unidade_sao_as_otimizadas():
    """O item foi convertido para CX/embalagem; a cotação tem que refletir isso."""
    corpo = pc.corpo_do_item(_item())
    assert corpo["quantidade"] == 3
    assert corpo["siglaUnidadeFornecimento"] == "CX"


def test_sem_otimizacao_valem_unidade_e_quantidade_do_pedido():
    """
    A unidade do pedido tem que ser lida de verdade: com "UN" na fixture, este
    teste passava também se a coluna fosse ignorada e valesse só o padrão.
    """
    corpo = pc.corpo_do_item(_item(un_otm=None, qtd_otm=None))
    assert corpo["quantidade"] == 250
    assert corpo["siglaUnidadeFornecimento"] == "PC"


def test_sem_unidade_nenhuma_vale_o_padrao_un():
    """
    Unidade ausente é AVISO em validar_mcp, não ERRO: um MCP aprovado chega
    assim de propósito, e recusá-lo aqui reprovaria o que o usuário carimbou.
    Ao contrário da quantidade, "UN" não muda o quanto se compra.

    A linha é a de um item NÃO otimizado: com QTD OTIM. preenchida, unidade
    nenhuma não é contagem nua — é a embalagem que sumiu, e o teste abaixo
    mostra que isso é recusa.
    """
    corpo = pc.corpo_do_item(_item(un_otm=None, un=None, qtd_otm=None))
    assert corpo["siglaUnidadeFornecimento"] == "UN"
    assert corpo["nomeUnidadeFornecimento"] == "UN"


def test_qtd_otimizada_sem_un_otimizada_e_recusada_nomeando_o_item():
    """
    A linha otimizada tem QTD OTIM. 3 e UN OTIM. "CX". Apagada só a unidade, o
    `or` de `corpo_do_item` cai para a do pedido e a cotação sai com **3 PC** —
    3 peças no lugar de 3 caixas de 250. É o erro mais caro possível aqui: não
    derruba nada, não aparece na tela, e vira quantidade errada num registro
    oficial de pesquisa de preços.

    A quantidade otimizada só existe em função da embalagem: sem a embalagem ela
    não é quantidade nenhuma.
    """
    with pytest.raises(ValueError) as e:
        pc.corpo_do_item(_item(un_otm=None, num=6))
    assert "item 6" in str(e.value)
    assert "UN OTIM" in str(e.value)


def test_qtd_otimizada_zerada_nao_exige_un_otimizada():
    """
    Zero na coluna otimizada é célula não preenchida: a cotação sai com a
    quantidade e a unidade do pedido, que é par coerente. Recusar aqui barraria
    a linha comum do MCP que nunca foi otimizada.
    """
    corpo = pc.corpo_do_item(_item(qtd_otm=0, un_otm=None))
    assert corpo["quantidade"] == 250
    assert corpo["siglaUnidadeFornecimento"] == "PC"


def test_un_otimizada_em_branco_conta_como_ausente():
    """Célula com espaços é célula vazia, e o `or` cairia nela do mesmo jeito."""
    with pytest.raises(ValueError):
        pc.corpo_do_item(_item(un_otm="   "))


def test_catmat_do_mcp_vai_como_inteiro():
    assert pc.corpo_do_item(_item())["codigo"] == 150413


def test_item_sem_catmat_vai_sem_codigo():
    corpo = pc.corpo_do_item(_item(catmat=None))
    assert corpo["codigo"] is None
    assert cs.conferir_corpo("NovoItemCotacaoCommand", corpo) == []


def test_descricao_longa_e_cortada_no_limite_do_contrato():
    corpo = pc.corpo_do_item(_item(desc_tr="x" * 1200))
    assert len(corpo["descricao"]) == 1000
    assert cs.conferir_corpo("NovoItemCotacaoCommand", corpo) == []


def test_unidade_longa_e_cortada_nos_7_caracteres():
    corpo = pc.corpo_do_item(_item(un_otm="FRASCO GRANDE"))
    assert len(corpo["siglaUnidadeFornecimento"]) == 7
    assert cs.conferir_corpo("NovoItemCotacaoCommand", corpo) == []


def test_tipo_e_sempre_material():
    """O fluxo do MCP é de material; serviço tem outro catálogo (CATSER)."""
    assert pc.corpo_do_item(_item())["tipo"] == "M"


def test_item_sem_descricao_e_erro_nomeando_o_item():
    with pytest.raises(ValueError) as e:
        pc.corpo_do_item(_item(desc_tr=None, desc_pedido=None, num=7))
    assert "item 7" in str(e.value)


def test_quantidade_fracionada_vira_inteiro_para_cima():
    """A API só aceita inteiro; arredondar para baixo compraria menos que o pedido."""
    assert pc.corpo_do_item(_item(qtd_otm=2.3))["quantidade"] == 3


def test_lista_sai_na_ordem_dos_itens_do_mcp():
    itens = [_item(num=3, desc_tr="c"), _item(num=1, desc_tr="a"),
             _item(num=2, desc_tr="b")]
    corpos = pc.corpos_dos_itens(itens)
    assert [c["descricao"] for c in corpos] == ["a", "b", "c"]


def test_lista_reprova_antes_de_mandar_se_algum_item_nao_passa():
    itens = [_item(num=1), _item(num=2, desc_tr=None, desc_pedido=None)]
    with pytest.raises(ValueError) as e:
        pc.corpos_dos_itens(itens)
    assert "item 2" in str(e.value)


def test_item_sem_quantidade_nenhuma_e_erro_nomeando_o_item():
    """Quantidade inventada entra calada na cotação oficial; melhor parar."""
    with pytest.raises(ValueError) as e:
        pc.corpo_do_item(_item(qtd_otm=None, qtd=None, num=9))
    assert "item 9" in str(e.value)


def test_quantidade_otimizada_zerada_cai_para_a_do_pedido():
    """Zero na coluna otimizada é célula não preenchida, não pedido de zero."""
    assert pc.corpo_do_item(_item(qtd_otm=0))["quantidade"] == 250


def test_quantidade_negativa_e_recusada_nomeando_o_item():
    """Negativo é dado corrompido: cotar a do pedido mandaria 250 na unidade CX."""
    with pytest.raises(ValueError) as e:
        pc.corpo_do_item(_item(qtd_otm=-3, num=4))
    assert "item 4" in str(e.value)
    assert "negativa" in str(e.value)


def test_catmat_com_casa_decimal_da_planilha_vira_inteiro():
    """Célula numérica volta como 150413.0; é o mesmo código, não erro."""
    assert pc.corpo_do_item(_item(catmat="150413.0"))["codigo"] == 150413


def test_catmat_fracionado_e_erro_nomeando_o_item():
    """O ValueError nu do int() não diz qual linha do MCP consertar."""
    with pytest.raises(ValueError) as e:
        pc.corpo_do_item(_item(catmat="150413.5", num=5))
    assert "item 5" in str(e.value)
    assert "150413.5" in str(e.value)


def test_quantidade_nao_numerica_e_erro_nomeando_o_item_e_a_coluna():
    """
    Célula com "a definir", "250 UN" ou "1,5": o erro nu do float() não diz
    qual linha nem qual coluna do MCP o operador tem que consertar.
    """
    with pytest.raises(ValueError) as e:
        pc.corpo_do_item(_item(qtd_otm="a definir", num=6))
    assert "item 6" in str(e.value)
    assert "qtd_otm" in str(e.value)


def test_quantidade_so_com_espacos_cai_para_a_do_pedido():
    """Célula com espaço em branco é célula vazia, não quantidade inválida."""
    assert pc.corpo_do_item(_item(qtd_otm="   "))["quantidade"] == 250


def test_descricao_so_com_espacos_e_recusada():
    """
    "   " passa pelo `if not descricao` e o contrato aceita string em branco:
    a cotação sairia com descrição vazia e ninguém seria avisado.
    """
    with pytest.raises(ValueError) as e:
        pc.corpo_do_item(_item(desc_tr="   ", num=2))
    assert "item 2" in str(e.value)


def test_descricao_vai_sem_os_espacos_das_pontas():
    """Espaço herdado da célula viraria parte do texto no registro oficial."""
    corpo = pc.corpo_do_item(_item(desc_tr="  Parafuso M6  "))
    assert corpo["descricao"] == "Parafuso M6"


def test_catmat_zero_e_erro_nas_duas_grafias():
    """Zero não é código; o contrato aceitaria os dois calado."""
    for zero in ("0", 0):
        with pytest.raises(ValueError) as e:
            pc.corpo_do_item(_item(catmat=zero, num=3))
        assert "item 3" in str(e.value)


def test_catmat_negativo_e_erro_nomeando_o_item():
    """Código negativo é dado corrompido, e o schema só exige que seja inteiro."""
    with pytest.raises(ValueError) as e:
        pc.corpo_do_item(_item(catmat="-5", num=4))
    assert "item 4" in str(e.value)
    assert "-5" in str(e.value)


def test_lista_reprova_item_que_o_contrato_recusa(monkeypatch):
    """
    A promessa é "conferidos antes de sair", não "conferidos nos testes".

    O corte de `_corta` impede que a montagem produza campo longo demais, então
    para ver a conferência agir é preciso levantar o limite do corte — que é
    exatamente o cenário defendido: alguém mexe no corte, ou acrescenta campo
    sem corte, e o contrato é o que segura. A reclamação tem que chegar colada
    ao item, porque no POST só existe o array.
    """
    monkeypatch.setattr(pc, "MAX_DESCRICAO", 5000)
    with pytest.raises(ValueError) as e:
        pc.corpos_dos_itens([_item(num=1), _item(num=2, desc_tr="x" * 1200)])
    assert "item 2" in str(e.value)
    assert "descricao" in str(e.value)
    assert "1000" in str(e.value)


# ------------------------------------------------------------------ fonte manual

def test_fonte_manual_e_corpo_valido_do_contrato():
    corpo = pc.corpo_da_fonte_manual(_item())
    assert cs.conferir_corpo("NovaCotacaoManualCommand", corpo) == []


def test_fonte_manual_entra_como_sitio_eletronico():
    """Preço de loja é inciso III; declarar outra coisa desfigura a trilha."""
    assert pc.corpo_da_fonte_manual(_item())["fonte"] == "S"


def test_link_da_loja_vai_em_referencia():
    """Sem o link no corpo, o preço deixa de ser conferível por quem audita."""
    corpo = pc.corpo_da_fonte_manual(_item())
    assert corpo["referencia"] == "https://loja.com/parafuso"


def test_loja_vai_em_marca():
    assert pc.corpo_da_fonte_manual(_item())["marca"] == "Ferragens XYZ"


def test_preco_e_o_preco_web_nao_o_alvo():
    """O alvo é preço com overprice; lançar o alvo como cotação seria inventar preço."""
    assert pc.corpo_da_fonte_manual(_item())["precoUnitario"] == 1.25


def test_item_sem_link_nao_vira_fonte_manual():
    """Fonte sem referência não se sustenta — e o contrato a exige."""
    with pytest.raises(ValueError) as e:
        pc.corpo_da_fonte_manual(_item(link=None, num=4))
    assert "item 4" in str(e.value)


def test_item_sem_preco_web_nao_vira_fonte_manual():
    """Sem preço não há cotação a lançar: o contrato exige precoUnitario."""
    with pytest.raises(ValueError) as e:
        pc.corpo_da_fonte_manual(_item(preco_web=None, num=5))
    assert "item 5" in str(e.value)


def test_nome_longo_e_cortado_em_150():
    corpo = pc.corpo_da_fonte_manual(_item(desc_tr="y" * 400))
    assert len(corpo["nome"]) == 150
    assert cs.conferir_corpo("NovaCotacaoManualCommand", corpo) == []


def test_link_longo_e_cortado_em_500():
    corpo = pc.corpo_da_fonte_manual(_item(link="https://loja.com/" + "z" * 600))
    assert len(corpo["referencia"]) == 500
    assert cs.conferir_corpo("NovaCotacaoManualCommand", corpo) == []


def test_sem_data_web_usa_a_data_da_execucao():
    """
    A data é escolhida pelo chamador, não pelo relógio de dentro da função: é
    o que deixa o ciclo repetir a mesma cotação com a mesma data. A data do
    teste é propositalmente diferente da de hoje — com a de hoje, uma função
    que ignorasse o parâmetro passaria igual.
    """
    corpo = pc.corpo_da_fonte_manual(_item(data_web=None), hoje="15/03/2026")
    assert corpo["dataCotacao"] == "2026-03-15T00:00:00"


def test_data_da_cotacao_e_a_da_coleta_do_preco():
    """
    Com data no MCP, é ela que vale: o preço foi coletado naquele dia, e datá-lo
    de hoje diria à pesquisa oficial que a coleta é mais recente do que foi.
    """
    assert pc.corpo_da_fonte_manual(_item(), hoje="15/03/2026")["dataCotacao"] \
        == "2026-09-18T00:00:00"


def test_sem_data_nenhuma_cai_no_dia_de_hoje_e_passa_no_contrato():
    """dataCotacao é obrigatória: deixá-la vazia reprovaria o corpo no contrato."""
    corpo = pc.corpo_da_fonte_manual(_item(data_web=None))
    assert corpo["dataCotacao"] == datetime.datetime.combine(
        datetime.date.today(), datetime.time()).isoformat()
    assert cs.conferir_corpo("NovaCotacaoManualCommand", corpo) == []


def test_item_sem_loja_ainda_passa_no_contrato():
    """'marca' não é obrigatória; item sem loja não pode travar o lançamento."""
    corpo = pc.corpo_da_fonte_manual(_item(loja=None))
    assert corpo["marca"] is None
    assert cs.conferir_corpo("NovaCotacaoManualCommand", corpo) == []


def test_nome_da_fonte_nao_usa_o_texto_do_pedido():
    """
    Mesma regra de `corpo_do_item`: o texto do pedido é anúncio de loja, que
    ninguém aprovou, e a fonte manual entra no mesmo registro oficial. Sem
    DESCRIÇÃO (TR) o item para aqui, em vez de nomear a fonte com propaganda.
    """
    with pytest.raises(ValueError) as e:
        pc.corpo_da_fonte_manual(_item(desc_tr=None,
                                       desc_pedido="PROMOÇÃO!! frete grátis",
                                       num=3))
    assert "item 3" in str(e.value)


def test_quantidade_da_fonte_e_a_mesma_do_item():
    """
    A fonte é cotação DAQUELA quantidade; divergir do item faz o sistema
    comparar preço de 3 caixas com preço de outra coisa.
    """
    assert pc.corpo_da_fonte_manual(_item())["quantidade"] == 3
    assert pc.corpo_da_fonte_manual(
        _item(qtd_otm=None))["quantidade"] == 250


def test_fonte_manual_sem_quantidade_nenhuma_e_recusada():
    """Quantidade inventada entraria calada no registro oficial (item 9)."""
    with pytest.raises(ValueError) as e:
        pc.corpo_da_fonte_manual(_item(qtd_otm=None, qtd=None, num=9))
    assert "item 9" in str(e.value)


def test_preco_web_zerado_ou_negativo_e_recusado_nomeando_o_item():
    """
    Preço 0 ou negativo é célula corrompida, e o contrato aceita os dois calado:
    entrariam na composição e puxariam a mediana devolvida ao MCP.
    """
    for ruim in (0, -1.5, "0"):
        with pytest.raises(ValueError) as e:
            pc.corpo_da_fonte_manual(_item(preco_web=ruim, num=6))
        assert "item 6" in str(e.value)


def test_preco_web_nao_numerico_e_erro_nomeando_o_item():
    """Célula com "sob consulta" ou "1,25": o erro nu do float() não diz a linha."""
    with pytest.raises(ValueError) as e:
        pc.corpo_da_fonte_manual(_item(preco_web="sob consulta", num=7))
    assert "item 7" in str(e.value)
    assert "sob consulta" in str(e.value)


def test_data_web_so_com_espacos_cai_para_a_data_da_execucao():
    """Célula com espaço em branco é célula vazia: data em branco na cotação."""
    corpo = pc.corpo_da_fonte_manual(_item(data_web="  "), hoje="15/03/2026")
    assert corpo["dataCotacao"] == "2026-03-15T00:00:00"


def test_marca_longa_e_cortada_em_80():
    """'marca' também tem limite no contrato, e o corpo inteiro é recusado se estourar."""
    corpo = pc.corpo_da_fonte_manual(_item(loja="Ferragens " * 30))
    assert len(corpo["marca"]) == 80
    assert cs.conferir_corpo("NovaCotacaoManualCommand", corpo) == []
