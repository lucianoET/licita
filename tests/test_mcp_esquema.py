"""Criação do MCP: abas, colunas, linhas de grupo e formatação da OM."""
import pytest

openpyxl = pytest.importorskip("openpyxl")

import mcp_processo as mp


def test_cria_tres_abas(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 2, "entrada": "fita isolante"}])
    wb = openpyxl.load_workbook(arq)
    assert wb.sheetnames == ["ITENS", "PROCESSO", "FONTES"]


def test_cabecalho_da_aba_itens(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 2, "entrada": "fita isolante"}])
    ws = openpyxl.load_workbook(arq)["ITENS"]
    cab = [c.value for c in ws[1]]
    assert cab[:6] == ["Nº", "DESCRIÇÃO (PEDIDO)", "DESCRIÇÃO (TR)", "UN", "QTD",
                       "PREÇO WEB (R$)"]
    assert "PREÇO-ALVO (R$)" in cab and "STATUS" in cab and "LINK" in cab


def test_item_vai_para_a_primeira_linha_de_dados(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 2, "entrada": "fita isolante"}])
    ws = openpyxl.load_workbook(arq)["ITENS"]
    assert ws.cell(2, 1).value == 1
    assert "fita isolante" in str(ws.cell(2, 2).value).lower()


def test_formatacao_arial_12_preto_sem_preenchimento(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 1, "entrada": "fita isolante"}])
    wb = openpyxl.load_workbook(arq)
    for ws in wb.worksheets:
        for linha in ws.iter_rows():
            for c in linha:
                if c.value is None:
                    continue
                assert c.font.name == "Arial" and c.font.sz == 12
                rgb = getattr(c.font.color, "rgb", None) if c.font.color else None
                assert rgb in (None, "FF000000", "00000000")
                assert (c.fill.fill_type if c.fill else None) in (None, "none")


def test_aba_processo_traz_padroes_do_cmasm(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 1, "entrada": "fita isolante"}],
                 processo={"nup": "63125.000484/2026-48", "objeto": "Material elétrico"})
    ws = openpyxl.load_workbook(arq)["PROCESSO"]
    dados = {ws.cell(l, 1).value: ws.cell(l, 2).value for l in range(1, ws.max_row + 1)}
    assert dados["NUP"] == "63125.000484/2026-48"
    assert dados["OBJETO"] == "Material elétrico"
    assert dados["UASG"] == "744030"
    assert "Centro de Mísseis" in dados["OM"]
    assert dados["STATUS"] == "RASCUNHO"


def test_campos_do_processo_ficam_vazios_e_nao_inventados(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 1, "entrada": "fita isolante"}])
    ws = openpyxl.load_workbook(arq)["PROCESSO"]
    dados = {ws.cell(l, 1).value: ws.cell(l, 2).value for l in range(1, ws.max_row + 1)}
    assert dados["NUP"] in (None, "")
    assert dados["CPF COMPARTILHAMENTO"] in (None, "")


# ─── O MCP nasce sem preço inventado (spec: "Nada de chute") ─────────────────

def test_preco_alvo_e_formula_viva(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 2, "entrada": "fita isolante"}])
    ws = openpyxl.load_workbook(arq)["ITENS"]
    assert str(ws.cell(2, mp.IDX["alvo"]).value).startswith("=")


def test_colunas_da_pesquisa_nascem_vazias(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 2, "entrada": "fita isolante"}])
    ws = openpyxl.load_workbook(arq)["ITENS"]
    for chave in ("catmat", "mediana", "loja", "link", "preco_web"):
        assert ws.cell(2, mp.IDX[chave]).value in (None, ""), chave


def test_preco_de_catalogo_vira_pista_em_obs(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 2, "entrada": "fita isolante"}])
    ws = openpyxl.load_workbook(arq)["ITENS"]
    obs = str(ws.cell(2, mp.IDX["obs"]).value or "")
    assert "catálogo local" in obs and "confirmar na internet" in obs


# ─── A quantidade solicitada não some (spec: "UN, QTD — quantidade solicitada") ─

def test_qtd_traz_o_solicitado_e_qtd_otim_o_otimizado(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 250, "entrada": "fita isolante"}])
    ws = openpyxl.load_workbook(arq)["ITENS"]
    assert ws.cell(2, mp.IDX["qtd"]).value == 250
    assert ws.cell(2, mp.IDX["qtd_otm"]).value < 250
    assert ws.cell(2, mp.IDX["un"]).value == "UN"
    obs = str(ws.cell(2, mp.IDX["obs"]).value or "")
    assert "Setor pediu 250 un" in obs


def test_sem_otimizacao_qtd_e_qtd_otim_coincidem(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 3, "entrada": "notebook dell"}])
    ws = openpyxl.load_workbook(arq)["ITENS"]
    assert ws.cell(2, mp.IDX["qtd"]).value == 3
    assert ws.cell(2, mp.IDX["qtd_otm"]).value == 3
    assert ws.cell(2, mp.IDX["un"]).value == ws.cell(2, mp.IDX["un_otm"]).value


# ─── Dados da OM vêm de docs_processo.CMASM (fonte única) ────────────────────

def test_dados_da_om_vem_de_docs_processo(tmp_path):
    import docs_processo as dp
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 1, "entrada": "fita isolante"}])
    ws = openpyxl.load_workbook(arq)["PROCESSO"]
    dados = {ws.cell(l, 1).value: ws.cell(l, 2).value for l in range(1, ws.max_row + 1)}
    assert dados["OM"] == dp.CMASM["om"]
    assert dados["UASG"] == dp.CMASM["uasg"]
    assert dados["LOCAL DE ENTREGA"] == dp.CMASM["local_entrega"]
    assert dados["FORO"] == dp.CMASM["foro"]
    assert not hasattr(mp, "PADROES_OM")


# ─── Acertos de planilha ─────────────────────────────────────────────────────

def test_delta_protegido_por_iferror(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 1, "entrada": "fita isolante"}])
    ws = openpyxl.load_workbook(arq)["ITENS"]
    assert "IFERROR" in str(ws.cell(2, mp.IDX["delta"]).value)


def test_overprice_tem_formato_numerico(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 1, "entrada": "fita isolante"}])
    ws = openpyxl.load_workbook(arq)["ITENS"]
    assert ws.cell(2, mp.IDX["overprice"]).number_format == "0"


# ─── Porta de entrada: quantidade inválida é recusada com nome do item ───────

def test_ler_pedido_lista_recusa_qtd_nula():
    import srp_main as sm
    with pytest.raises(ValueError, match="fita isolante"):
        sm.ler_pedido_lista([{"qtd_sol": None, "entrada": "fita isolante"}])


def test_ler_pedido_lista_recusa_qtd_nao_numerica():
    import srp_main as sm
    with pytest.raises(ValueError, match="parafuso"):
        sm.ler_pedido_lista([{"qtd_sol": "dois", "entrada": "parafuso"}])


def test_ler_pedido_lista_coage_qtd_textual_valida():
    import srp_main as sm
    assert sm.ler_pedido_lista([{"qtd_sol": "10", "entrada": "parafuso"}])[0]["qtd_sol"] == 10


# ─── --novo não destrói um MCP que já existe ─────────────────────────────────

def _pedido_txt(tmp_path):
    arq = tmp_path / "pedido.txt"
    arq.write_text("2 fita isolante\n", encoding="utf-8")
    return str(arq)


def test_criar_mcp_recusa_sobrescrever_arquivo_existente(tmp_path):
    """
    --novo apontado para o arquivo errado apagava semanas de edição, o NUP e o
    carimbo de aprovação, e ainda saía com sucesso. Arquivo existente é recusa.
    """
    arq = str(tmp_path / "MCP.xlsx")
    mp.criar_mcp(arq, [{"qtd_sol": 1, "entrada": "fita isolante"}],
                 processo={"nup": "63125.000484/2026-48"})

    with pytest.raises(ValueError, match="já existe"):
        mp.criar_mcp(arq, [{"qtd_sol": 9, "entrada": "parafuso m6 inox"}])

    dados = mp.ler_mcp(arq)
    assert dados["processo"]["nup"] == "63125.000484/2026-48"
    assert dados["itens"][0]["qtd"] == 1


def test_criar_mcp_com_forcar_recria_do_zero(tmp_path):
    """O caso deliberado continua possível, mas tem de ser dito com todas as letras."""
    arq = str(tmp_path / "MCP.xlsx")
    mp.criar_mcp(arq, [{"qtd_sol": 1, "entrada": "fita isolante"}],
                 processo={"nup": "63125.000484/2026-48"})

    mp.criar_mcp(arq, [{"qtd_sol": 9, "entrada": "parafuso m6 inox"}], forcar=True)

    dados = mp.ler_mcp(arq)
    assert dados["itens"][0]["qtd"] == 9
    assert dados["processo"]["nup"] in (None, "")


def test_cli_novo_sobre_arquivo_existente_falha_e_nao_toca_no_arquivo(tmp_path, monkeypatch,
                                                                     capsys):
    arq = str(tmp_path / "MCP.xlsx")
    mp.criar_mcp(arq, [{"qtd_sol": 1, "entrada": "fita isolante"}],
                 processo={"nup": "63125.000484/2026-48"})

    monkeypatch.setattr("sys.argv", ["mcp_processo.py", "--arquivo", arq,
                                     "--novo", _pedido_txt(tmp_path)])
    with pytest.raises(SystemExit) as saida:
        mp.main()
    assert saida.value.code == 1
    assert "--forcar" in capsys.readouterr().err
    assert mp.ler_mcp(arq)["processo"]["nup"] == "63125.000484/2026-48"


def test_cli_novo_com_forcar_recria(tmp_path, monkeypatch, capsys):
    arq = str(tmp_path / "MCP.xlsx")
    mp.criar_mcp(arq, [{"qtd_sol": 5, "entrada": "parafuso m6 inox"}],
                 processo={"nup": "63125.000484/2026-48"})

    monkeypatch.setattr("sys.argv", ["mcp_processo.py", "--arquivo", arq,
                                     "--novo", _pedido_txt(tmp_path), "--forcar"])
    mp.main()
    assert "criado" in capsys.readouterr().out
    assert mp.ler_mcp(arq)["processo"]["nup"] in (None, "")


# ─── Quantidade de processo é inteira; vírgula é decimal, não separador ──────

def test_ler_pedido_lista_aceita_virgula_como_decimal():
    """O resto do módulo aceita vírgula em toda parte; aqui '2,0' estourava."""
    import srp_main as sm
    assert sm.ler_pedido_lista([{"qtd_sol": "2,0", "entrada": "parafuso"}])[0]["qtd_sol"] == 2


def test_ler_pedido_lista_recusa_quantidade_fracionaria():
    """
    int(float("2.7")) devolvia 2 em silêncio — 26% da quantidade sumindo entre o
    pedido do setor e os autos. Arredondar por conta própria seria pior: mudaria o
    que o setor pediu. Recusa nomeando o item.
    """
    import srp_main as sm
    with pytest.raises(ValueError, match="fita isolante"):
        sm.ler_pedido_lista([{"qtd_sol": 2.7, "entrada": "fita isolante"}])


def test_mensagem_da_quantidade_fracionaria_explica_a_regra():
    import srp_main as sm
    with pytest.raises(ValueError) as erro:
        sm.ler_pedido_lista([{"qtd_sol": "2,5", "entrada": "cabo flexível"}])
    msg = str(erro.value)
    assert "cabo flexível" in msg and "inteira" in msg
