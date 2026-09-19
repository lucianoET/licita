"""
test_mcp_sincronizar.py — a volta do ciclo: a cotação escreve no MCP.

Depois da pesquisa oficial, o MCP tem que espelhar o que está no Compras.gov:
mesmo CATMAT, mesma mediana. É desse par que os documentos do processo tiram
o valor de referência.
"""
import openpyxl
import pytest

import mcp_processo as mp


@pytest.fixture
def mcp(tmp_path):
    caminho = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(caminho), [
        {"qtd_sol": 10, "entrada": "Parafuso sextavado M6"},
        {"qtd_sol": 5, "entrada": "Porca sextavada M6"},
    ], {"nup": "63000.000001/2026-11", "objeto": "carpintaria"})
    return str(caminho)


def item(caminho, num):
    """O item de número `num` como a planilha está agora."""
    return [i for i in mp.ler_mcp(caminho)["itens"] if i["num"] == num][0]


def test_sincronizar_grava_catmat_e_mediana(mcp):
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42}})
    assert item(mcp, 1)["catmat"] == "150413"
    assert item(mcp, 1)["mediana"] == 1.42


def test_sincronizar_nao_toca_na_descricao_do_usuario(mcp):
    """O CATMAT da pesquisa nunca reescreve a descrição — regra do processo."""
    antes = item(mcp, 1)["desc_tr"]
    assert antes, "fixture inútil: o item já nasceu sem descrição"
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "999999", "mediana": 9.99}})
    assert item(mcp, 1)["desc_tr"] == antes


def test_sincronizar_nao_mexe_nas_demais_colunas_do_item(mcp):
    """
    O módulo existe para garantir que a pesquisa só escreve CATMAT, MEDIANA e
    STATUS. Qtd, unidade, overprice, alvo e OBS são do usuário e da etapa do
    preço-alvo: um clique a mais aqui reescreve número que já foi aprovado.
    """
    antes = item(mcp, 1)
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42}})
    depois = item(mcp, 1)
    mexidas = {"catmat", "mediana", "status"}
    for chave in antes:
        if chave not in mexidas:
            assert depois[chave] == antes[chave], f"a coluna {chave} foi alterada"


def test_item_cotado_recebe_status_cotado(mcp):
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42}})
    assert item(mcp, 1)["status"] == mp.STATUS_COTADO


def test_item_sem_mediana_fica_pendente(mcp):
    """
    Parte de uma mediana já gravada: `_cel(..., None)` do openpyxl NÃO apaga
    célula, e sem esse passo o teste passaria sem exercitar o apagamento.
    """
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 7.77}})
    assert item(mcp, 1)["mediana"] == 7.77, "a mediana tem que existir antes de ser apagada"
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": None, "mediana": None,
                                      "obs": "nenhum CATMAT deu preço na faixa"}})
    depois = item(mcp, 1)
    assert depois["mediana"] is None
    assert depois["status"] == mp.STATUS_PENDENTE
    assert "faixa" in (depois["obs"] or "")


def test_catmat_ausente_nao_apaga_o_que_ja_estava_na_planilha(mcp):
    """
    A assimetria é deliberada e vale nos dois sentidos: mediana ausente é
    apagada (`test_item_sem_mediana_fica_pendente`), CATMAT ausente NÃO.

    O CATMAT é a classificação do item no catálogo e segue valendo para o TR
    mesmo quando a rodada não achou preço na faixa — a rodada não descobriu que
    o código está errado, só que não houve preço. Gravar o que veio sem olhar
    põe o texto "None" na célula de um MCP já aprovado, e é dela que o TR tira
    o código do item.

    O `""` entra junto porque a rodada sem CATMAT pode devolver os dois: célula
    em branco apagaria a classificação do mesmo jeito.
    """
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42}})
    assert item(mcp, 1)["catmat"] == "150413", \
        "fixture inútil: o CATMAT tem que existir antes de a rodada sem código chegar"
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": None, "mediana": None,
                                      "obs": "nenhum CATMAT deu preço na faixa"}})
    assert item(mcp, 1)["catmat"] == "150413"
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "", "mediana": None}})
    assert item(mcp, 1)["catmat"] == "150413"


def test_item_fora_do_resultado_fica_como_estava(mcp):
    """
    Sincronizar parcialmente é o caso normal: o token do Compras.gov vive 600 s
    e vence no meio. O item que não entrou na rodada tem que sair dela idêntico
    — nem apagado, nem carimbado PENDENTE, que barraria a aprovação de um item
    que ninguém chegou a pesquisar.
    """
    antes = item(mcp, 2)
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42}})
    assert item(mcp, 2) == antes


def test_delta_continua_formula_viva(mcp):
    """Δ% é fórmula: gravar valor calculado congelaria a planilha."""
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42}})
    wb = openpyxl.load_workbook(mcp)
    ws = wb["ITENS"]
    linha = item(mcp, 1)["linha"]
    assert str(ws.cell(linha, mp.IDX["delta"]).value).startswith("=")


def test_numero_de_item_inexistente_e_erro_e_nao_silencio(mcp):
    with pytest.raises(ValueError) as e:
        mp.sincronizar_pesquisa(mcp, {99: {"catmat": "1", "mediana": 1.0}})
    assert "99" in str(e.value)


def test_item_inexistente_nao_grava_nada_dos_outros(mcp):
    """
    A recusa é do lote inteiro: gravar metade e estourar deixaria a planilha
    num estado que ninguém mandou criar, e a próxima rodada partiria dele.
    """
    antes = item(mcp, 1)
    with pytest.raises(ValueError):
        mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42},
                                      99: {"catmat": "1", "mediana": 1.0}})
    assert item(mcp, 1) == antes


def test_sincronizar_duas_vezes_e_idempotente(mcp):
    """
    A rodada seguinte repete os itens que a anterior já cotou (o razão é
    reentrante). Duas passadas iguais têm que deixar a mesma planilha — OBS que
    acumulasse, por exemplo, iria aos autos repetida.
    """
    resultado = {1: {"catmat": "150413", "mediana": 1.42, "obs": "mediana oficial"}}
    mp.sincronizar_pesquisa(mcp, resultado)
    primeira = item(mcp, 1)
    mp.sincronizar_pesquisa(mcp, resultado)
    assert item(mcp, 1) == primeira
    assert primeira["mediana"] == 1.42 and primeira["catmat"] == "150413"


# --------------------------------------------------------------- OBS da linha

def _escrever(caminho, num, **celulas):
    """Põe valores crus nas colunas da linha do item, como o usuário os veria."""
    wb = openpyxl.load_workbook(caminho)
    ws = wb["ITENS"]
    linha = item(caminho, num)["linha"]
    for chave, valor in celulas.items():
        ws.cell(linha, mp.IDX[chave]).value = valor
    wb.save(caminho)


def test_item_cotado_perde_a_obs_de_que_nao_tinha_preco_de_mercado(mcp):
    """
    O item que tirou o preço-alvo da mediana do PNCP carrega a OBS "alvo pela
    mediana de N contratação(ões) ..., sem preço de mercado". Cotado, ele passa
    a ter preço oficial de pesquisa: a frase afirma aos autos o contrário do que
    a própria linha mostra. Sai — é o mesmo rastro que
    `_limpar_rastro_da_pesquisa` tira quando o usuário digita o preço de loja.

    O resto da OBS fica: a conversão de embalagem continua explicando a linha.
    """
    _escrever(mcp, 1, obs="conversão: 250 un = 25 cx | " + mp._obs_mediana(3),
              status=mp.STATUS_ALVO_PESQUISA)
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42}})
    depois = item(mcp, 1)
    assert depois["status"] == mp.STATUS_COTADO
    assert "sem preço de mercado" not in depois["obs"]
    assert "conversão: 250 un = 25 cx" in depois["obs"]


def test_item_ainda_sem_mediana_mantem_a_obs_da_pesquisa(mcp):
    """
    Sem mediana oficial a frase continua verdadeira: o item segue sem preço de
    mercado, e é ela que explica de onde veio o preço-alvo da linha. Apagá-la
    aqui esconderia a origem do único preço que o item tem.
    """
    _escrever(mcp, 1, obs=mp._obs_mediana(3), status=mp.STATUS_ALVO_PESQUISA)
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": None, "mediana": None}})
    depois = item(mcp, 1)
    assert depois["status"] == mp.STATUS_PENDENTE
    assert "sem preço de mercado" in depois["obs"]


def test_obs_da_cotacao_nao_apaga_o_que_ja_estava_na_linha(mcp):
    """
    A OBS não é da pesquisa de preços: carrega a conversão de embalagem e a
    referência do catálogo, que a cotação não tem por que reescrever. Sobrescrever
    a célula apagaria a justificativa de 250 un → 25 cx, que vai ao TR.
    """
    _escrever(mcp, 1, obs="conversão: 250 un = 25 cx")
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": None, "mediana": None,
                                      "obs": "nenhum CATMAT deu preço na faixa"}})
    depois = item(mcp, 1)
    assert "conversão: 250 un = 25 cx" in depois["obs"]
    assert "faixa" in depois["obs"]


def test_a_nota_da_rodada_anterior_da_lugar_a_desta(mcp):
    """
    O ciclo é reentrante e repete os itens que já cotou. A nota da cotação é
    substituída, não somada: acumulada, a mesma linha iria aos autos dizendo
    duas coisas diferentes sobre a mesma rodada.
    """
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": None, "mediana": None,
                                      "obs": "nenhum CATMAT deu preço na faixa"}})
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42,
                                      "obs": "composição com 2 fontes"}})
    depois = item(mcp, 1)
    assert "faixa" not in depois["obs"]
    assert "composição com 2 fontes" in depois["obs"]


def test_a_volta_da_cotacao_nao_desaprova_o_mcp(mcp):
    """
    O ciclo é reentrante: o --continuar relê o MCP, confere a aprovação e compara
    a assinatura com a gravada no razão. Se a escrita de volta mexesse em coluna
    assinada, a própria sincronização derrubaria a aprovação — e a retomada
    pararia com "o MCP foi alterado", com a cotação já aberta no Compras.gov e
    sem caminho de volta pelo script.

    Os dublês do ciclo não pegam isso: quem responde pela assinatura lá é um
    dublê. Aqui a planilha é de verdade.
    """
    wb = openpyxl.load_workbook(mcp)
    ws = wb["ITENS"]
    for linha, i in mp._linhas_de_itens(ws):
        ws.cell(linha, mp.IDX["preco_web"]).value = 1.25
        ws.cell(linha, mp.IDX["loja"]).value = "XYZ"
        ws.cell(linha, mp.IDX["link"]).value = "https://loja.com/%s" % i["num"]
    wb.save(mcp)
    mp.aprovar(mcp)
    antes = mp.assinatura_itens(mp.ler_mcp(mcp)["itens"])

    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42,
                                      "obs": "composição com 2 fontes"}})

    depois = mp.ler_mcp(mcp)
    assert mp.conferir_aprovacao(depois) == (True, "")
    assert mp.assinatura_itens(depois["itens"]) == antes


def test_a_justificativa_da_conversao_sobrevive_a_cotacao(mcp):
    """
    A OBS de um item convertido carrega a conta de 10 un → 1 CX, que vai ao TR
    justificar a quantidade comprada. Sobrescrever a célula com a nota da
    cotação apagaria essa justificativa de dentro dos autos.
    """
    antes = item(mcp, 1)["obs"]
    assert antes and "un" in antes, "fixture inútil: o item nasceu sem OBS"
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42,
                                      "obs": "composição com 2 fontes"}})
    assert antes in item(mcp, 1)["obs"]
