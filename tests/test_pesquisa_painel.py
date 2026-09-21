"""
test_pesquisa_painel.py — o painel de revisão: razão + planilha numa página.

Nada aqui toca a rede. O painel é leitura: abre o `<mcp>.cotacao.json` e o
`.xlsx`, junta os dois e escreve um HTML ao lado. A regra de negócio é a mesma
do terminal — os testes que importam são os que provam isso, porque um painel
que calcula por conta própria é uma segunda verdade sobre registro oficial.
"""
import json

import pytest

import mcp_processo as mp
import pesquisa_compras as pc


@pytest.fixture
def mcp(tmp_path):
    caminho = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(caminho), [
        {"qtd_sol": 10, "entrada": "Parafuso sextavado M6"},
        {"qtd_sol": 5, "entrada": "Lâmpada LED 9 W"},
    ], {"nup": "63000.000001/2026-11", "objeto": "manutenção"})
    mp.aplicar_precos_web(str(caminho), {
        1: {"preco": 14.20, "loja": "Loja A", "link": "https://a.exemplo/1"},
        2: {"preco": 5.07, "loja": "Loja B", "link": "https://b.exemplo/2"},
    })
    return str(caminho)


def assinatura(caminho):
    return mp.assinatura_itens(mp.ler_mcp(caminho)["itens"])


def gravar_razao(caminho_mcp, itens, id_cotacao=1447174, assin=None):
    """Um razão no disco, no formato que o ciclo grava."""
    destino = pc.caminho_do_razao(caminho_mcp)
    destino.write_text(json.dumps({
        "versao": pc.VERSAO_RAZAO,
        "mcp": destino.name,
        "assinatura_mcp": assinatura(caminho_mcp) if assin is None else assin,
        "id_cotacao": id_cotacao,
        "itens": itens,
        "basicas_gravadas": True,
        "ids_previos": [],
        "envio_em_curso": [],
    }, ensure_ascii=False), encoding="utf-8")
    return destino


def item_pronto(**campos):
    base = {"id_item": 7298655, "catmat": "406114", "catmat_no_sistema": "406114",
            "candidatos_testados": ["406114"],
            "filtro": {"quantidadeTempo": 12, "unidadeTempo": "M"},
            "id_fonte_manual": 245379760, "composicao": [1, 2, 3, 4, 5, 6],
            "mediana": 17.45, "mediana_oficial": 17.45, "delta_pct": -5.5,
            "aviso": None, "etapa": "pronto"}
    base.update(campos)
    return base


def linha(dados, num):
    return [i for i in dados["itens"] if str(i["num"]) == str(num)][0]


# ------------------------------------------------------- juntar as duas fontes

def test_painel_junta_descricao_da_planilha_com_mediana_do_razao(mcp):
    gravar_razao(mcp, {"1": item_pronto()})
    dados = pc.dados_do_painel(mcp)
    um = linha(dados, 1)
    assert um["desc"] == mp.ler_mcp(mcp)["itens"][0]["desc_tr"]
    assert um["mediana"] == 17.45
    assert um["catmat"] == "406114"


def test_painel_mostra_o_preco_alvo_da_planilha(mcp):
    """Sem o alvo, o Δ% na tela é número sem régua."""
    gravar_razao(mcp, {"1": item_pronto()})
    alvo = mp.ler_mcp(mcp)["itens"][0]["alvo"]
    assert alvo, "fixture inútil: o item nasceu sem preço-alvo"
    assert linha(pc.dados_do_painel(mcp), 1)["alvo"] == alvo


def test_painel_mostra_a_quantidade_que_foi_para_a_cotacao(mcp):
    """
    A coluna otimizada é a que virou item no Compras.gov. Mostrar a do pedido
    esconderia justamente o erro de embalagem que o painel existe para pegar.
    """
    import openpyxl
    wb = openpyxl.load_workbook(mcp)
    ws = wb["ITENS"]
    ws.cell(mp.LINHA_CABECALHO + 1, mp.IDX["un_otm"]).value = "CX"
    ws.cell(mp.LINHA_CABECALHO + 1, mp.IDX["qtd_otm"]).value = 2
    wb.save(mcp)
    gravar_razao(mcp, {"1": item_pronto()})
    um = linha(pc.dados_do_painel(mcp), 1)
    assert um["un"] == "CX"
    assert um["qtd"] == 2


# ------------------------------------------------------------ o que pede gente

def test_item_sem_mediana_sai_como_pendente(mcp):
    gravar_razao(mcp, {"1": item_pronto(catmat=None, mediana=None,
                                        mediana_oficial=None, delta_pct=None)})
    assert linha(pc.dados_do_painel(mcp), 1)["atencao"] == pc.ATENCAO_PENDENTE


def test_item_com_delta_estourado_sai_como_fora(mcp):
    gravar_razao(mcp, {"1": item_pronto(mediana=14.6, mediana_oficial=14.6,
                                        delta_pct=188.0)})
    assert linha(pc.dados_do_painel(mcp), 1)["atencao"] == pc.ATENCAO_FORA


def test_item_dentro_da_tolerancia_sai_como_ok(mcp):
    gravar_razao(mcp, {"1": item_pronto(delta_pct=-5.5)})
    assert linha(pc.dados_do_painel(mcp), 1)["atencao"] == pc.ATENCAO_OK


def test_item_com_observacao_sai_marcado_mesmo_com_delta_bom(mcp):
    """`aviso` é o corte de composição a 2 fontes: sustenta menos e precisa de olho."""
    gravar_razao(mcp, {"1": item_pronto(aviso="composição desceu a 2 fontes")})
    um = linha(pc.dados_do_painel(mcp), 1)
    assert um["atencao"] == pc.ATENCAO_OBS
    assert "2 fontes" in um["obs"]


def test_item_ainda_nao_lancado_nao_vira_pendente(mcp):
    """
    O ciclo parou antes dele: falta trabalho, não falta preço. Contá-lo como
    PENDENTE mandaria o usuário resolver na tela um item que nem existe lá.
    """
    gravar_razao(mcp, {"1": item_pronto()})
    dois = linha(pc.dados_do_painel(mcp), 2)
    assert dois["atencao"] == pc.ATENCAO_ANDAMENTO
    assert dois["etapa"] == pc.ETAPA_NAO_LANCADO
    assert "2" not in " ".join(pc.dados_do_painel(mcp)["a_revisar"])


def test_a_revisar_do_painel_e_o_mesmo_texto_do_terminal(mcp):
    """
    A garantia central: uma regra só, em Python. Se o painel montasse a própria
    lista, painel e terminal poderiam discordar sobre o que concluir.
    """
    gravar_razao(mcp, {"1": item_pronto(delta_pct=188.0),
                       "2": item_pronto(id_item=2, catmat=None, mediana=None,
                                        mediana_oficial=None, delta_pct=None)})
    dados = pc.dados_do_painel(mcp)
    prontos = {"1": pc._resultado_do_item(item_pronto(delta_pct=188.0)),
               "2": pc._resultado_do_item(item_pronto(
                   id_item=2, catmat=None, mediana=None,
                   mediana_oficial=None, delta_pct=None))}
    assert dados["a_revisar"] == pc._a_revisar({"itens": prontos})


# ------------------------------------------------------ honestidade da leitura

def test_painel_usa_a_mediana_oficial_quando_ela_diverge_da_calculada(mcp):
    gravar_razao(mcp, {"1": item_pronto(mediana=17.45, mediana_oficial=19.90)})
    um = linha(pc.dados_do_painel(mcp), 1)
    assert um["mediana"] == 19.90
    assert "19,90" in um["obs"]


def test_painel_acusa_planilha_alterada_depois_da_cotacao(mcp):
    """
    Assinatura diferente quer dizer que a descrição e o alvo na tela não são os
    que foram cotados. Desenhar isso sem dizer nada é mostrar um processo que
    não existe.
    """
    gravar_razao(mcp, {"1": item_pronto()}, assin="0000000000000000")
    avisos = " ".join(pc.dados_do_painel(mcp)["avisos"])
    assert "mudou" in avisos and "0000000000000000" in avisos


def test_painel_segue_sem_a_planilha_e_diz_que_seguiu(mcp):
    """
    Planilha aberta no LibreOffice ou apagada não pode derrubar a revisão: o
    razão sozinho já diz mediana e Δ%. Mas a página tem que confessar a falta.
    """
    gravar_razao(mcp, {"1": item_pronto()})
    import os
    os.remove(mcp)
    dados = pc.dados_do_painel(mcp)
    assert linha(dados, 1)["mediana"] == 17.45
    assert linha(dados, 1)["desc"] is None
    assert any("planilha" in a for a in dados["avisos"])


def test_painel_mostra_a_janela_da_busca(mcp):
    """Rastro da IN 65/2021: de que janela saíram os preços."""
    gravar_razao(mcp, {"1": item_pronto()})
    assert "12 meses" in " ".join(pc.dados_do_painel(mcp)["filtros"])


def test_painel_traz_o_endereco_da_cotacao(mcp):
    gravar_razao(mcp, {"1": item_pronto()}, id_cotacao=1447174)
    assert pc.dados_do_painel(mcp)["url_cotacao"].endswith("/1447174")


def test_painel_nao_inventa_endereco_por_item(mcp):
    """
    O frontend do Compras.gov tem uma rota só com id: `manter-cotacao-basica/:id`.
    A tela do item é aba dentro dela. Link por item seria endereço inventado.
    """
    gravar_razao(mcp, {"1": item_pronto()})
    assert "url" not in linha(pc.dados_do_painel(mcp), 1)


def test_painel_recusa_razao_ilegivel(mcp):
    pc.caminho_do_razao(mcp).write_text("{ isto não é json", encoding="utf-8")
    with pytest.raises(pc.RazaoIlegivel):
        pc.dados_do_painel(mcp)


def test_painel_sem_razao_nenhum_nao_desenha_pagina(mcp):
    with pytest.raises(pc.SemCotacao):
        pc.dados_do_painel(mcp)


def test_linha_que_nao_da_para_cotar_aparece_nomeada(mcp):
    """
    Item sem DESCRIÇÃO (TR) derruba `corpo_do_item`. No painel isso é diagnóstico,
    não exceção: a página existe para mostrar o que está torto na planilha.
    """
    import openpyxl
    wb = openpyxl.load_workbook(mcp)
    ws = wb["ITENS"]
    ws.cell(mp.LINHA_CABECALHO + 2, mp.IDX["desc_tr"]).value = None
    wb.save(mcp)
    gravar_razao(mcp, {"1": item_pronto()}, assin="ignorada")
    dois = linha(pc.dados_do_painel(mcp), 2)
    assert dois["problema"] and "descrição" in dois["problema"].lower()


# ------------------------------------------------------------------- a página

def test_html_embute_os_dados_do_painel(mcp):
    gravar_razao(mcp, {"1": item_pronto()})
    html = pc.html_do_painel(pc.dados_do_painel(mcp))
    assert "406114" in html and "1447174" in html


def test_html_escapa_fim_de_script_vindo_da_planilha(mcp):
    """
    A descrição é texto do usuário e vai para dentro de um <script>. Um
    `</script>` na célula fecharia a tag e quebraria a página inteira.
    """
    import openpyxl
    wb = openpyxl.load_workbook(mcp)
    wb["ITENS"].cell(mp.LINHA_CABECALHO + 1, mp.IDX["desc_tr"]).value = \
        "Parafuso </script><b>x</b>"
    wb.save(mcp)
    gravar_razao(mcp, {"1": item_pronto()}, assin="ignorada")
    html = pc.html_do_painel(pc.dados_do_painel(mcp))
    assert "</script><b>" not in html
    assert "<\\/script>" in html


def test_html_nao_depende_de_rede_para_abrir(mcp):
    """
    A página abre por file:// numa máquina da OM. Script ou folha de estilo de
    CDN deixaria o painel em branco exatamente onde ele precisa funcionar.
    """
    gravar_razao(mcp, {"1": item_pronto()})
    html = pc.html_do_painel(pc.dados_do_painel(mcp))
    assert "<script src=" not in html
    assert "<link rel=\"stylesheet\"" not in html


def test_gerar_painel_grava_ao_lado_do_mcp(mcp):
    gravar_razao(mcp, {"1": item_pronto()})
    destino = pc.gerar_painel(mcp)
    assert destino == pc.caminho_do_painel(mcp)
    assert destino.exists()
    assert destino.name == "MCP.painel.html"


def test_cli_painel_escreve_a_pagina_e_nao_pede_token(mcp, capsys):
    gravar_razao(mcp, {"1": item_pronto()})
    assert pc.main(["--arquivo", mcp, "--painel"]) == 0
    saida = capsys.readouterr().out
    assert "MCP.painel.html" in saida
    assert pc.RECADO_CAPTURA not in saida


def test_cli_painel_sem_cotacao_nao_estoura(mcp, capsys):
    assert pc.main(["--arquivo", mcp, "--painel"]) == 1
    assert "--criar" in capsys.readouterr().out
