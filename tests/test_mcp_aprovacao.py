"""O que impede aprovar, o carimbo e a detecção de alteração posterior."""
import pytest

openpyxl = pytest.importorskip("openpyxl")

import mcp_processo as mp


@pytest.fixture
def pronto(tmp_path):
    """MCP com dois itens precificados — estado em que a aprovação deve passar."""
    arq = str(tmp_path / "MCP.xlsx")
    mp.criar_mcp(arq, [{"qtd_sol": 2, "entrada": "fita isolante"},
                       {"qtd_sol": 5, "entrada": "parafuso m6 inox"}])
    mp.aplicar_precos_web(arq, {
        1: {"preco": 12.90, "loja": "L1", "link": "https://l/1"},
        2: {"preco": 50.00, "loja": "L2", "link": "https://l/2"}})
    return arq


def _editar(arq, linha, chave, valor):
    """Edita a célula como o usuário faria no LibreOffice (valor None limpa a célula)."""
    wb = openpyxl.load_workbook(arq)
    wb["ITENS"].cell(linha, mp.IDX[chave]).value = valor
    wb.save(arq)


def test_mcp_pronto_nao_tem_erro(pronto):
    assert [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"] == []


def test_item_pendente_bloqueia(pronto):
    _editar(pronto, 2, "status", mp.STATUS_PENDENTE)
    erros = [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"]
    assert any("PENDENTE" in p["msg"] for p in erros)


def test_item_sem_alvo_bloqueia(pronto):
    _editar(pronto, 2, "preco_web", None)
    erros = [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"]
    assert any("preço-alvo" in p["msg"] for p in erros)


def test_marca_sem_ou_equivalente_bloqueia(pronto):
    _editar(pronto, 2, "desc_tr", "Fita isolante marca Tramontina de 19mm")
    erros = [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"]
    assert any("equivalente" in p["msg"] for p in erros)


def test_marca_com_ou_equivalente_passa(pronto):
    _editar(pronto, 2, "desc_tr", "Fita isolante marca Tramontina de 19mm ou equivalente")
    assert [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"] == []


def test_quantidade_invalida_bloqueia(pronto):
    _editar(pronto, 2, "qtd", "algumas")
    erros = [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"]
    assert any("quantidade" in p["msg"].lower() for p in erros)


def test_descricao_do_tr_vazia_bloqueia(pronto):
    _editar(pronto, 2, "desc_tr", None)
    erros = [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"]
    assert any("descrição" in p["msg"].lower() for p in erros)


def test_aprovar_carimba_status_data_e_assinatura(pronto):
    mp.aprovar(pronto)
    proc = mp.ler_mcp(pronto)["processo"]
    assert proc["status"] == "APROVADO"
    assert proc["aprovado_em"] and len(proc["assinatura_itens"]) == 16


def test_aprovar_com_erro_nao_carimba(pronto):
    _editar(pronto, 2, "qtd", None)
    with pytest.raises(ValueError, match="quantidade"):
        mp.aprovar(pronto)
    assert mp.ler_mcp(pronto)["processo"]["status"] == "RASCUNHO"


def test_conferir_aprovacao_aceita_arquivo_intacto(pronto):
    mp.aprovar(pronto)
    ok, msg = mp.conferir_aprovacao(mp.ler_mcp(pronto))
    assert ok is True and msg == ""


def test_alteracao_depois_do_carimbo_e_detectada(pronto):
    mp.aprovar(pronto)
    _editar(pronto, 2, "qtd", 99)
    ok, msg = mp.conferir_aprovacao(mp.ler_mcp(pronto))
    assert ok is False and "alterado" in msg.lower()


def test_editar_obs_depois_do_carimbo_nao_invalida(pronto):
    mp.aprovar(pronto)
    _editar(pronto, 2, "obs", "conferido com o requisitante")
    ok, _msg = mp.conferir_aprovacao(mp.ler_mcp(pronto))
    assert ok is True


def test_trocar_o_link_depois_do_carimbo_e_detectado(pronto):
    """
    O link é a fonte auditável do preço (IN 65/2021 é feita de rastreabilidade):
    trocar o anúncio depois de aprovado muda a origem do número que foi assinado.
    """
    mp.aprovar(pronto)
    _editar(pronto, 2, "link", "https://outra-loja/9")
    ok, msg = mp.conferir_aprovacao(mp.ler_mcp(pronto))
    assert ok is False and "alterado" in msg.lower()


def test_trocar_a_loja_depois_do_carimbo_e_detectada(pronto):
    mp.aprovar(pronto)
    _editar(pronto, 2, "loja", "Outra Loja")
    ok, _msg = mp.conferir_aprovacao(mp.ler_mcp(pronto))
    assert ok is False


def test_mcp_nao_aprovado_e_recusado(pronto):
    ok, msg = mp.conferir_aprovacao(mp.ler_mcp(pronto))
    assert ok is False and "não foi aprovado" in msg.lower()


def test_aprovar_restaura_a_formula_do_alvo_quando_ha_preco_web(tmp_path):
    """
    A cascata da pesquisa grava o alvo como literal. Se depois o usuário digitar o
    PREÇO WEB à mão, aquele literal não recalcula: a planilha continua mostrando a
    mediana antiga enquanto a leitura já devolve o alvo novo. O usuário aprova
    olhando a planilha — ver um número e assinar outro é inaceitável. Por isso
    aprovar() devolve a fórmula viva antes de validar e carimbar.
    """
    arq = str(tmp_path / "MCP.xlsx")
    mp.criar_mcp(arq, [{"qtd_sol": 2, "entrada": "fita isolante"}])
    mp.alvo_pela_pesquisa(arq, buscador=lambda texto, **k: [
        {"precoUnitario": p, "forma": "SISRP"} for p in (9.0, 10.0, 11.0)])
    assert mp.ler_mcp(arq)["itens"][0]["alvo"] == 10.0          # literal da mediana

    _editar(arq, 2, "preco_web", 20.0)                          # digitado no LibreOffice
    _editar(arq, 2, "link", "https://l/1")
    mp.aprovar(arq)

    wb = openpyxl.load_workbook(arq)
    assert str(wb["ITENS"].cell(2, mp.IDX["alvo"]).value).startswith("=")
    assert mp.ler_mcp(arq)["itens"][0]["alvo"] == 26.0          # 20,00 x 1,30


def test_cli_status_mostra_pendencias(pronto, capsys, monkeypatch):
    _editar(pronto, 2, "qtd", None)
    monkeypatch.setattr("sys.argv", ["mcp_processo.py", "--arquivo", pronto, "--status"])
    mp.main()
    saida = capsys.readouterr().out
    assert "RASCUNHO" in saida and "quantidade" in saida


def test_cli_aprovar_carimba(pronto, capsys, monkeypatch):
    monkeypatch.setattr("sys.argv", ["mcp_processo.py", "--arquivo", pronto, "--aprovar"])
    mp.main()
    assert "APROVADO" in capsys.readouterr().out
    assert mp.ler_mcp(pronto)["processo"]["status"] == "APROVADO"


def test_preco_de_loja_apaga_o_status_e_a_obs_da_pesquisa(tmp_path):
    """
    A cascata da pesquisa carimba STATUS "ALVO DA PESQUISA" e escreve na OBS que o
    alvo veio da mediana do PNCP "sem preço de mercado". No instante em que o preço
    de loja é digitado, as duas frases deixam de ser verdade — e elas vão aos autos.
    Ao restaurar a fórmula do alvo, aprovar() limpa o STATUS e remove da OBS apenas
    o trecho da mediana, preservando o resto (conversão de embalagem, pista de
    catálogo), que continua válido.
    """
    arq = str(tmp_path / "MCP.xlsx")
    mp.criar_mcp(arq, [{"qtd_sol": 2, "entrada": "fita isolante"}])
    _editar(arq, 2, "obs", "caixa com 10 un")
    mp.alvo_pela_pesquisa(arq, buscador=lambda texto, **k: [
        {"precoUnitario": p, "forma": "SISRP"} for p in (9.0, 10.0, 11.0)])
    depois_da_pesquisa = mp.ler_mcp(arq)["itens"][0]
    assert depois_da_pesquisa["status"] == mp.STATUS_ALVO_PESQUISA
    assert "mediana" in depois_da_pesquisa["obs"]

    _editar(arq, 2, "preco_web", 20.0)                          # digitado no LibreOffice
    _editar(arq, 2, "link", "https://l/1")
    mp.aprovar(arq)

    item = mp.ler_mcp(arq)["itens"][0]
    assert item["status"] is None
    assert item["obs"] == "caixa com 10 un"


def test_pendente_que_recebe_preco_de_loja_volta_a_poder_ser_aprovado(tmp_path):
    """
    Ciclo completo do item que a pesquisa não achou: pesquisa sem fontes carimba
    PENDENTE, o preço de loja chega depois e o carimbo tem de sair. Enquanto o
    STATUS PENDENTE sobrevivia ao preço, o item ficava impossível de aprovar e a
    planilha ia aos autos afirmando "sem preço de loja" havendo preço e link.
    """
    arq = str(tmp_path / "MCP.xlsx")
    mp.criar_mcp(arq, [{"qtd_sol": 2, "entrada": "fita isolante"}])
    mp.alvo_pela_pesquisa(arq, buscador=lambda texto, **k: [])      # nenhuma fonte
    assert mp.ler_mcp(arq)["itens"][0]["status"] == mp.STATUS_PENDENTE

    mp.aplicar_precos_web(arq, {1: {"preco": 12.90, "loja": "L1", "link": "https://l/1"}})
    assert mp.ler_mcp(arq)["itens"][0]["status"] is None

    mp.aprovar(arq)
    assert mp.ler_mcp(arq)["processo"]["status"] == "APROVADO"


def test_preco_novo_sem_loja_nao_herda_a_loja_antiga(pronto):
    """LOJA integra a assinatura: deixar a loja velha ao lado do preço novo faria
    os autos apontarem para quem não vendeu aquele preço."""
    mp.aplicar_precos_web(pronto, {1: {"preco": 19.90, "link": "https://l/9"}})
    item = mp.ler_mcp(pronto)["itens"][0]
    assert item["link"] == "https://l/9" and item["loja"] is None


def test_preco_digitado_a_mao_desfaz_o_pendente_e_deixa_o_aviso_do_link(tmp_path):
    """
    O caso mais comum da vida real: a pesquisa não achou nada, o usuário abre o MCP
    no LibreOffice, digita o preço que encontrou na loja e manda aprovar. Linha com
    preço não tem status de falta — o PENDENTE sai na reconciliação e a aprovação
    passa. Digitação à mão costuma vir sem LINK; isso não bloqueia (o link chega
    depois), mas a validação tem de continuar avisando, porque é o AVISO que faz o
    usuário notar que falta a fonte auditável do preço.
    """
    arq = str(tmp_path / "MCP.xlsx")
    mp.criar_mcp(arq, [{"qtd_sol": 2, "entrada": "fita isolante"}])
    mp.alvo_pela_pesquisa(arq, buscador=lambda texto, **k: [])      # nenhuma fonte
    assert mp.ler_mcp(arq)["itens"][0]["status"] == mp.STATUS_PENDENTE

    _editar(arq, 2, "preco_web", 15.0)                              # digitado, sem link
    mp.aprovar(arq)

    dados = mp.ler_mcp(arq)
    assert dados["processo"]["status"] == "APROVADO"
    assert dados["itens"][0]["status"] is None
    assert dados["itens"][0]["alvo"] == 19.5                        # 15,00 x 1,30
    avisos = [p for p in mp.validar_mcp(dados) if p["nivel"] == "AVISO"]
    assert any("sem link" in p["msg"] for p in avisos)


def test_carimbo_vai_pelo_rotulo_mesmo_com_linha_inserida_na_aba_processo(pronto):
    """
    O usuário insere uma linha no topo da aba PROCESSO (um título, por exemplo) e
    todos os campos descem uma linha. A leitura sempre foi por rótulo; a gravação
    do carimbo ia por posição fixa da constante CAMPOS_PROCESSO. O resultado era
    silencioso e grave: STATUS, APROVADO EM e ASSINATURA caíam um campo acima —
    "APROVADO" por cima do FORO, que vai para o TR — e conferir_aprovacao passava a
    recusar um MCP recém-aprovado. Gravar é por rótulo, como ler.
    """
    import docs_processo as dp

    wb = openpyxl.load_workbook(pronto)
    ws = wb["PROCESSO"]
    ws.insert_rows(1)
    ws.cell(1, 1, "MAPA COMPARATIVO DE PREÇOS")
    wb.save(pronto)

    mp.aprovar(pronto)

    ws = openpyxl.load_workbook(pronto)["PROCESSO"]
    campos = {ws.cell(l, 1).value: ws.cell(l, 2).value for l in range(1, ws.max_row + 1)}
    assert campos["STATUS"] == "APROVADO"
    assert campos["APROVADO EM"] and ":" in str(campos["APROVADO EM"])
    assert len(str(campos["ASSINATURA ITENS"])) == 16
    assert campos["FORO"] == dp.CMASM["foro"]

    ok, msg = mp.conferir_aprovacao(mp.ler_mcp(pronto))
    assert ok is True, msg


def test_carimbo_recusa_aba_processo_sem_o_rotulo_do_campo(pronto):
    """Rótulo apagado: erro dizendo qual campo faltou, nunca escrita por posição."""
    wb = openpyxl.load_workbook(pronto)
    ws = wb["PROCESSO"]
    for l in range(1, ws.max_row + 1):
        if ws.cell(l, 1).value == "ASSINATURA ITENS":
            ws.cell(l, 1).value = None
    wb.save(pronto)

    with pytest.raises(ValueError, match="ASSINATURA ITENS"):
        mp.aprovar(pronto)


def test_numero_de_item_repetido_bloqueia(pronto):
    """
    Dois Nº 1 (linha copiada no LibreOffice) fazem a planilha e os autos falarem de
    itens diferentes com o mesmo número. É ERRO: renumerar antes de aprovar.
    """
    _editar(pronto, 3, "num", 1)
    erros = [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"]
    assert any("repetido" in p["msg"] for p in erros)
    with pytest.raises(ValueError, match="repetido"):
        mp.aprovar(pronto)


def test_numeracao_sem_repeticao_nao_acusa(pronto):
    assert not any("repetido" in p["msg"]
                   for p in mp.validar_mcp(mp.ler_mcp(pronto)))


def test_quantidade_zero_bloqueia(pronto):
    """Quantidade zero não é pedido: é item que não deveria estar no processo."""
    _editar(pronto, 2, "qtd", 0)
    erros = [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"]
    assert any("quantidade" in p["msg"].lower() for p in erros)
    with pytest.raises(ValueError, match="quantidade"):
        mp.aprovar(pronto)


def test_quantidade_negativa_bloqueia(pronto):
    _editar(pronto, 2, "qtd", -5)
    erros = [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"]
    assert any("quantidade" in p["msg"].lower() for p in erros)


def test_mcp_sem_nenhum_item_nao_aprova(pronto):
    """
    Planilha com as três abas, cabeçalho no lugar e nenhuma linha de item: sem o
    bloqueio, validar_mcp não teria o que reprovar e o MCP vazio saía APROVADO —
    carimbo de aprovação num processo sem item nenhum.
    """
    wb = openpyxl.load_workbook(pronto)
    ws = wb["ITENS"]
    ws.delete_rows(2, ws.max_row)
    wb.save(pronto)

    assert mp.ler_mcp(pronto)["itens"] == []
    erros = [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"]
    assert any("sem itens" in p["msg"] for p in erros)
    with pytest.raises(ValueError, match="sem itens"):
        mp.aprovar(pronto)
    assert mp.ler_mcp(pronto)["processo"]["status"] == "RASCUNHO"


def test_reordenar_as_linhas_nao_invalida_o_carimbo(tmp_path):
    """
    A assinatura cobre o CONTEÚDO dos itens, não a ordem em que estão na planilha:
    ordena por Nº antes de resumir. Sem isso, arrastar a linha de um item para cima
    no LibreOffice — que não muda nada do processo — passaria a acusar "o MCP foi
    alterado depois de aprovado" e mandaria o usuário aprovar de novo sem motivo.
    """
    arq = str(tmp_path / "MCP.xlsx")
    mp.criar_mcp(arq, [{"qtd_sol": 2, "entrada": "fita isolante"},
                       {"qtd_sol": 5, "entrada": "parafuso m6 inox"}])
    _editar(arq, 2, "desc_tr", "FITA ISOLANTE 19MM X 20M, ANTICHAMA, CLASSE A")
    _editar(arq, 3, "desc_tr", "PARAFUSO SEXTAVADO M6 X 30MM, AÇO INOXIDÁVEL")
    mp.alvo_pela_pesquisa(arq, buscador=lambda t, **k: [
        {"precoUnitario": v, "forma": "SISRP"}
        for v in ((9.0, 10.0, 11.0) if "fita" in t.lower() else (49.0, 50.0, 51.0))])
    mp.aprovar(arq)
    assert mp.conferir_aprovacao(mp.ler_mcp(arq))[0] is True

    wb = openpyxl.load_workbook(arq)                 # troca as duas linhas de lugar
    ws = wb["ITENS"]
    for col in mp.IDX.values():
        a, b = ws.cell(2, col).value, ws.cell(3, col).value
        ws.cell(2, col).value, ws.cell(3, col).value = b, a
    wb.save(arq)

    itens = mp.ler_mcp(arq)["itens"]
    assert [i["num"] for i in itens] == [2, 1]       # a ordem na planilha mudou
    ok, msg = mp.conferir_aprovacao(mp.ler_mcp(arq))
    assert ok is True, msg


# ─── --status: flag aceita e nunca lida passou a ser lida ────────────────────

def test_cli_status_junto_com_aprovar_relata_depois_do_carimbo(pronto, capsys, monkeypatch):
    """
    `--status` era aceita e nunca lida (`a.status` não aparecia no corpo de main()):
    funcionava por coincidência, porque o relatório é o caminho padrão quando não há
    outra ação. Agora é lida de verdade — pedida junto com uma ação, o relatório sai
    depois dela.
    """
    monkeypatch.setattr("sys.argv", ["mcp_processo.py", "--arquivo", pronto,
                                     "--aprovar", "--status"])
    mp.main()
    saida = capsys.readouterr().out
    assert "APROVADO em" in saida
    assert "2 itens" in saida and "status APROVADO" in saida


def test_cli_aprovar_sem_status_nao_relata(pronto, capsys, monkeypatch):
    """Sem a flag, o comportamento de sempre: --aprovar só carimba e informa."""
    monkeypatch.setattr("sys.argv", ["mcp_processo.py", "--arquivo", pronto, "--aprovar"])
    mp.main()
    saida = capsys.readouterr().out
    assert "APROVADO em" in saida
    assert "itens" not in saida
