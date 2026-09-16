"""
Testes de srp_main._chave_consolidacao (consolidação de itens por CATMAT).

Regra de domínio (IN SEGES 65/2021, docs/pncp_pesquisa_metodologia.md):
pesquisa de preços é POR ITEM, nunca por bloco — dois produtos distintos não
podem colapsar em um só item do processo por compartilharem CATMAT genérica.

Testa a função pura extraída no Plano 01-03, sem acionar processar_pedido()
(que depende de identificar_item/otimizar_embalagem, não puras).
"""
import pytest

pytest.importorskip("openpyxl")  # srp_main faz sys.exit no import sem openpyxl

from srp_main import _chave_consolidacao  # noqa: E402


def test_mesmo_catmat_mesmo_modelo_consolidam():
    # mesmo modelo detectável (TL-SG2210P) em entradas com texto ao redor
    # diferente → mesma chave → consolidam (é o mesmo produto)
    k1 = _chave_consolidacao("322027", "Switch TL-SG2210P 8 portas", "Switch gerenciavel")
    k2 = _chave_consolidacao("322027", "Switch TL-SG2210P para rack", "Switch gerenciavel")
    assert k1 == k2
    assert k1 == "322027_sg2210p"  # regex captura o núcleo do modelo normalizado


def test_mesmo_catmat_modelos_diferentes_nao_consolidam():
    # mesma CATMAT, modelos diferentes (VIP1430D vs TL-SG2210P) → chaves
    # diferentes → NÃO consolidam (regra "por item, nunca por bloco")
    k1 = _chave_consolidacao("322027", "Camera VIP1430D", "Camera IP")
    k2 = _chave_consolidacao("322027", "Switch TL-SG2210P", "Switch gerenciavel")
    assert k1 != k2


def test_catmats_diferentes_mesmo_modelo_nao_consolidam():
    # CATMATs diferentes nunca consolidam, mesmo com modelo igual
    k1 = _chave_consolidacao("322027", "Switch TL-SG2210P", "Switch")
    k2 = _chave_consolidacao("999999", "Switch TL-SG2210P", "Switch")
    assert k1 != k2


def test_sem_modelo_produtos_com_palavras_distintas_nao_consolidam():
    # sem modelo detectável, o fallback usa as 3 primeiras palavras (len>=4)
    # ordenadas do nome do produto — palavras distintas → chaves distintas
    k1 = _chave_consolidacao("322027",
                             "Camera dome infravermelho branca",
                             "Camera dome infravermelho branca")
    k2 = _chave_consolidacao("322027",
                             "Camera bullet infravermelho preta",
                             "Camera bullet infravermelho preta")
    assert k1 != k2


def test_sem_modelo_specs_diferentes_mesmas_palavras_colapsam_GAP_CONHECIDO():
    # GAP CONHECIDO (01-RESEARCH.md, Duplication Inventory item 7):
    # dois produtos de specs DIFERENTES (parafuso M6 vs M8), mesma CATMAT
    # genérica, SEM modelo detectável pelo regex (M6/M8 têm só 1 dígito,
    # o regex exige \d{2,6}) → o fallback por palavras (len>=4) descarta
    # exatamente os tokens de spec curtos ("m6", "20mm") e gera a MESMA
    # chave → os itens colapsam INDEVIDAMENTE.
    #
    # Este teste FIXA o comportamento real atual (caracterização). LIB-03
    # pede COBERTURA, não correção — quando a lógica de consolidação for
    # corrigida (fase futura), este assert deve ser invertido para k1 != k2.
    k1 = _chave_consolidacao("322027",
                             "Parafuso sextavado inox M6 20mm",
                             "Parafuso sextavado inox")
    k2 = _chave_consolidacao("322027",
                             "Parafuso sextavado inox M8 25mm",
                             "Parafuso sextavado inox")
    assert k1 == k2  # comportamento atual (indesejado); trava regressão silenciosa
    assert k1 == "322027_inox_parafuso_sextavado"


def test_fallback_ordena_palavras_e_limita_a_tres():
    # o fallback ordena alfabeticamente as 3 primeiras palavras len>=4 —
    # a mesma descrição com ordem de palavras trocada gera a mesma chave
    k1 = _chave_consolidacao("111111", "sem modelo aqui", "cabo rede categoria")
    k2 = _chave_consolidacao("111111", "sem modelo aqui", "categoria cabo rede")
    assert k1 == k2
