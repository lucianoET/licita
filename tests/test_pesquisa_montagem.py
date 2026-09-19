"""
test_pesquisa_montagem.py — MCP vira corpo de requisição do Compras.gov.

O que se protege aqui: a descrição que vai para a cotação é a do usuário
(DESCRIÇÃO (TR)), a quantidade é a otimizada, e nada sai sem passar pelo
contrato.
"""
import pytest

import compras_sessao as cs
import pesquisa_compras as pc


def _item(**extra):
    base = {"num": 1, "desc_pedido": "parafuso do anúncio",
            "desc_tr": "Parafuso sextavado M6 x 40 mm, aço inox A2",
            "un": "UN", "qtd": 250, "un_otm": "CX", "qtd_otm": 3,
            "preco_web": 1.25, "loja": "Ferragens XYZ",
            "link": "https://loja.com/parafuso", "data_web": "18/09/2026",
            "catmat": "150413", "alvo": 1.63}
    base.update(extra)
    return base


def test_item_vira_corpo_valido_do_contrato():
    corpo = pc.corpo_do_item(_item())
    assert cs.conferir_corpo("NovoItemCotacaoCommand", corpo) == []


def test_descricao_enviada_e_a_do_usuario_nao_a_do_pedido():
    """O CATMAT da pesquisa nunca reescreve a descrição; o pedido é só rastro."""
    corpo = pc.corpo_do_item(_item())
    assert corpo["descricao"].startswith("Parafuso sextavado M6")
    assert "anúncio" not in corpo["descricao"]


def test_quantidade_e_unidade_sao_as_otimizadas():
    """O item foi convertido para CX/embalagem; a cotação tem que refletir isso."""
    corpo = pc.corpo_do_item(_item())
    assert corpo["quantidade"] == 3
    assert corpo["siglaUnidadeFornecimento"] == "CX"


def test_sem_otimizacao_valem_unidade_e_quantidade_do_pedido():
    corpo = pc.corpo_do_item(_item(un_otm=None, qtd_otm=None))
    assert corpo["quantidade"] == 250
    assert corpo["siglaUnidadeFornecimento"] == "UN"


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
