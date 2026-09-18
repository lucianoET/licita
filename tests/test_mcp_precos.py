"""Preço de loja e cascata para a pesquisa. Nada de rede: o buscador é injetado."""
import pytest

openpyxl = pytest.importorskip("openpyxl")

import mcp_processo as mp


@pytest.fixture
def arquivo(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 2, "entrada": "fita isolante"},
                            {"qtd_sol": 5, "entrada": "parafuso m6 inox"}])
    return str(arq)


def test_grava_preco_loja_e_link(arquivo):
    mp.aplicar_precos_web(arquivo, {1: {"preco": 12.90, "loja": "Loja X",
                                        "link": "https://loja.x/p/1",
                                        "data": "18/09/2026"}})
    item = mp.ler_mcp(arquivo)["itens"][0]
    assert item["preco_web"] == 12.90
    assert item["loja"] == "Loja X" and item["link"].startswith("https://")
    assert item["data_web"] == "18/09/2026"
    assert item["alvo"] == 16.77        # 12,90 x 1,30


def test_preco_sem_data_usa_a_data_de_hoje(arquivo):
    import datetime
    mp.aplicar_precos_web(arquivo, {1: {"preco": 10.0, "loja": "L", "link": "https://l/1"}})
    hoje = datetime.date.today().strftime("%d/%m/%Y")
    assert mp.ler_mcp(arquivo)["itens"][0]["data_web"] == hoje


def test_item_sem_preco_fica_pendente(arquivo):
    mp.aplicar_precos_web(arquivo, {1: {"preco": 10.0, "loja": "L", "link": "https://l/1"}})
    itens = mp.ler_mcp(arquivo)["itens"]
    assert itens[0]["status"] in (None, "")
    assert itens[1]["status"] == mp.STATUS_PENDENTE


def test_preco_sem_link_e_recusado(arquivo):
    with pytest.raises(ValueError, match="link"):
        mp.aplicar_precos_web(arquivo, {1: {"preco": 10.0, "loja": "L"}})


def test_sem_preco_web_a_mediana_vira_o_alvo_sem_overprice(arquivo):
    def buscador(texto, **kwargs):
        return [{"precoUnitario": p, "forma": "SISRP"} for p in (9.0, 10.0, 11.0)]

    mp.alvo_pela_pesquisa(arquivo, buscador=buscador)
    item = mp.ler_mcp(arquivo)["itens"][0]
    assert item["alvo"] == 10.0                    # mediana, sem os 30%
    assert item["status"] == mp.STATUS_ALVO_PESQUISA
    assert item["preco_web"] is None


def test_busca_usa_a_descricao_do_tr_e_nao_a_do_pedido(arquivo):
    """
    Quem vai à busca é a DESCRIÇÃO (TR) — a especificação trabalhada —, e o pedido
    só serve de reserva para a linha que ainda não tem TR. O teste antigo assertava
    "fita" no termo, palavra presente nas DUAS colunas: passava igual com a reserva
    ativa, que é justamente o que ele deveria distinguir. Aqui as duas descrições
    não têm palavra em comum, e só a do TR pode aparecer.
    """
    wb = openpyxl.load_workbook(arquivo)
    wb["ITENS"].cell(2, mp.IDX["desc_tr"],
                     "ABRAÇADEIRA METÁLICA TIPO D 1/2 POL, AÇO GALVANIZADO")
    wb.save(arquivo)

    vistos = []
    mp.alvo_pela_pesquisa(arquivo, buscador=lambda t, **k: vistos.append(t) or [])

    assert any("abraçadeira" in t.lower() for t in vistos)
    assert not any("fita" in t.lower() for t in vistos)


def test_sem_mediana_o_item_fica_pendente(arquivo):
    mp.alvo_pela_pesquisa(arquivo, buscador=lambda texto, **k: [])
    assert mp.ler_mcp(arquivo)["itens"][0]["status"] == mp.STATUS_PENDENTE


def test_item_com_preco_web_nao_e_pesquisado(arquivo):
    mp.aplicar_precos_web(arquivo, {1: {"preco": 10.0, "loja": "L", "link": "https://l/1"}})
    vistos = []
    mp.alvo_pela_pesquisa(arquivo, buscador=lambda texto, **k: vistos.append(texto) or [])
    assert all("fita" not in t.lower() for t in vistos)


def _mediana(texto, **kwargs):
    return [{"precoUnitario": p, "forma": "SISRP"} for p in (9.0, 10.0, 11.0)]


def test_linha_com_alvo_da_mediana_nao_exibe_overprice(arquivo):
    """
    A mediana é preço público praticado e vira o alvo SEM overprice. Se a linha
    continuar exibindo OVERPRICE 30 ao lado de PREÇO WEB vazio e PREÇO-ALVO 10,00,
    nenhuma conta com as colunas visíveis chega a esse alvo — e é pelas colunas
    visíveis que o auditor lê a planilha. Pior: trocar 30 por 50 nessa linha não
    muda nada e não avisa ninguém. Overprice e motivo saem da linha da mediana.
    """
    wb = openpyxl.load_workbook(arquivo)
    wb["ITENS"].cell(2, mp.IDX["motivo"], "frete para Natal")
    wb.save(arquivo)

    mp.alvo_pela_pesquisa(arquivo, buscador=_mediana)

    ws = openpyxl.load_workbook(arquivo)["ITENS"]
    assert ws.cell(2, mp.IDX["alvo"]).value == 10.0
    assert ws.cell(2, mp.IDX["overprice"]).value in (None, "")
    assert ws.cell(2, mp.IDX["motivo"]).value in (None, "")


def test_preco_de_loja_na_linha_da_mediana_devolve_overprice_padrao_e_formula(arquivo):
    """
    O alvo da mediana sai quando o preço de loja chega; com ele tem de voltar o
    overprice padrão, senão a fórmula viva calcula preço x (1 + vazio) = preço
    enquanto a leitura aplica os 30% — planilha e autos diriam números diferentes.
    """
    mp.alvo_pela_pesquisa(arquivo, buscador=_mediana)
    mp.aplicar_precos_web(arquivo, {1: {"preco": 20.0, "loja": "L", "link": "https://l/1"}})

    ws = openpyxl.load_workbook(arquivo)["ITENS"]
    assert ws.cell(2, mp.IDX["overprice"]).value == mp.OVERPRICE_PADRAO
    assert str(ws.cell(2, mp.IDX["alvo"]).value).startswith("=")
    assert mp.ler_mcp(arquivo)["itens"][0]["alvo"] == 26.0          # 20,00 x 1,30


def test_preco_digitado_a_mao_na_linha_da_mediana_tambem_devolve_o_overprice(arquivo):
    """Mesmo caso pela via do LibreOffice: aprovar() reconcilia a linha."""
    mp.alvo_pela_pesquisa(arquivo, buscador=_mediana)
    wb = openpyxl.load_workbook(arquivo)
    wb["ITENS"].cell(2, mp.IDX["preco_web"], 20.0)
    wb.save(arquivo)

    mp.aplicar_precos_web(arquivo, {2: {"preco": 5.0, "loja": "L", "link": "https://l/2"}})
    mp.aprovar(arquivo)

    ws = openpyxl.load_workbook(arquivo)["ITENS"]
    assert ws.cell(2, mp.IDX["overprice"]).value == mp.OVERPRICE_PADRAO
    assert mp.ler_mcp(arquivo)["itens"][0]["alvo"] == 26.0


def test_preco_de_loja_apaga_o_rastro_da_pesquisa_sem_precisar_aprovar(arquivo):
    """
    Havia duas vias para a mesma coisa e elas discordavam: aprovar() reconciliava a
    linha apagando STATUS e o trecho da mediana na OBS, mas aplicar_precos_web — a
    via normal, a que Claude usa ao colher o preço no navegador — só apagava o
    STATUS. A planilha ficava com um preço de loja com link ao lado de "alvo pela
    mediana ..., sem preço de mercado", e a frase só sumia se o usuário rodasse
    --aprovar. As duas vias passam pelo mesmo _limpar_rastro_da_pesquisa.
    """
    wb = openpyxl.load_workbook(arquivo)
    wb["ITENS"].cell(2, mp.IDX["obs"], "caixa com 10 un")
    wb.save(arquivo)
    mp.alvo_pela_pesquisa(arquivo, buscador=_mediana)
    assert "mediana" in mp.ler_mcp(arquivo)["itens"][0]["obs"]

    mp.aplicar_precos_web(arquivo, {1: {"preco": 20.0, "loja": "L", "link": "https://l/1"}})

    item = mp.ler_mcp(arquivo)["itens"][0]          # sem aprovar
    assert item["status"] is None
    assert item["obs"] == "caixa com 10 un"
    assert "mediana" not in (item["obs"] or "")


def test_preco_de_loja_troca_o_literal_da_mediana_pela_formula_viva(arquivo):
    """
    O alvo da mediana é literal. Se aplicar_precos_web gravasse o preço de loja sem
    restaurar a fórmula, a planilha seguiria exibindo os 10,00 da mediana enquanto
    ler_mcp já devolveria 26,00 — o usuário aprova olhando a planilha, e ver um
    número e assinar outro é inaceitável. A célula do alvo tem de voltar a ser
    fórmula viva na própria gravação do preço, não só na aprovação.
    """
    mp.alvo_pela_pesquisa(arquivo, buscador=_mediana)
    ws = openpyxl.load_workbook(arquivo)["ITENS"]
    assert ws.cell(2, mp.IDX["alvo"]).value == 10.0          # literal da mediana

    mp.aplicar_precos_web(arquivo, {1: {"preco": 20.0, "loja": "L", "link": "https://l/1"}})

    ws = openpyxl.load_workbook(arquivo)["ITENS"]
    assert str(ws.cell(2, mp.IDX["alvo"]).value).startswith("=")
    assert mp.ler_mcp(arquivo)["itens"][0]["alvo"] == 26.0


# ─── Nº repetido: o preço de um item não vai para a linha de outro ───────────

def _duplicar_linha_do_item_1(arquivo):
    """Copiar uma linha para criar item novo e esquecer de renumerar: dois Nº 1."""
    wb = openpyxl.load_workbook(arquivo)
    ws = wb["ITENS"]
    ws.insert_rows(3)
    for chave in ("num", "desc_pedido", "un", "qtd"):
        ws.cell(3, mp.IDX[chave], ws.cell(2, mp.IDX[chave]).value)
    wb.save(arquivo)


def test_aplicar_precos_recusa_numero_repetido(arquivo):
    """
    Com dois Nº 1 na planilha, aplicar_precos_web({1: ...}) gravava o mesmo preço
    nas duas linhas sem dizer nada — e um item ia aos autos com o preço do outro.
    """
    _duplicar_linha_do_item_1(arquivo)

    with pytest.raises(ValueError, match="mais de uma linha"):
        mp.aplicar_precos_web(arquivo, {1: {"preco": 10.0, "loja": "L",
                                            "link": "https://l/1"}})

    ws = openpyxl.load_workbook(arquivo)["ITENS"]
    assert ws.cell(2, mp.IDX["preco_web"]).value in (None, "")
    assert ws.cell(3, mp.IDX["preco_web"]).value in (None, "")


def test_numero_repetido_em_outra_linha_nao_impede_o_preco_do_item_certo(arquivo):
    """A recusa é do número duplicado; o item de número único segue recebendo preço."""
    _duplicar_linha_do_item_1(arquivo)
    mp.aplicar_precos_web(arquivo, {2: {"preco": 7.0, "loja": "L", "link": "https://l/2"}})
    ws = openpyxl.load_workbook(arquivo)["ITENS"]
    assert ws.cell(4, mp.IDX["preco_web"]).value == 7.0
