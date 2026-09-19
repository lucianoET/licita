"""
test_pesquisa_razao.py — o livro-razão da cotação.

O token do Compras.gov vive 600 s e não há rota de renovação: o ciclo é
interrompido no meio como regra, não como exceção. O razão é o que permite
retomar sem refazer nem duplicar o que já entrou no sistema do governo.
"""
import json

import pytest

import pesquisa_compras as pc


def test_caminho_do_razao_fica_ao_lado_do_mcp(tmp_path):
    mcp = tmp_path / "MCP_carpintaria_2026.xlsx"
    assert pc.caminho_do_razao(mcp).name == "MCP_carpintaria_2026.cotacao.json"
    assert pc.caminho_do_razao(mcp).parent == tmp_path


def test_abrir_cria_razao_novo_com_a_assinatura(tmp_path):
    mcp = tmp_path / "MCP.xlsx"
    razao = pc.Razao.abrir(mcp, "assin123")
    assert razao.dados["assinatura_mcp"] == "assin123"
    assert razao.dados["id_cotacao"] is None
    assert razao.dados["itens"] == {}


def test_razao_sobrevive_ao_disco(tmp_path):
    mcp = tmp_path / "MCP.xlsx"
    razao = pc.Razao.abrir(mcp, "assin123")
    razao.marcar(7, id_item=4242, etapa="itens")
    razao.dados["id_cotacao"] = 1445924
    razao.salvar()

    de_volta = pc.Razao.abrir(mcp, "assin123")
    assert de_volta.dados["id_cotacao"] == 1445924
    assert de_volta.item(7)["id_item"] == 4242
    assert de_volta.item(7)["etapa"] == "itens"


def test_razao_recusa_mcp_alterado(tmp_path):
    """
    Continuar sobre um MCP editado depois do início produz cotação que não
    corresponde ao mapa aprovado — e ninguém percebe olhando a tela.
    """
    mcp = tmp_path / "MCP.xlsx"
    pc.Razao.abrir(mcp, "assin123").salvar()
    with pytest.raises(pc.McpAlterado) as e:
        pc.Razao.abrir(mcp, "OUTRA")
    assert "assin123" in str(e.value)


def test_item_novo_nasce_com_a_forma_esperada(tmp_path):
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    item = razao.item(3)
    assert item["id_item"] is None
    assert item["catmat"] is None
    assert item["candidatos_testados"] == []
    assert item["id_fonte_manual"] is None
    assert item["composicao"] == []
    assert item["mediana"] is None
    assert item["etapa"] == pc.ETAPAS[0]
    # lista compartilhada entre itens faria o item 4 nascer com os candidatos de
    # CATMAT testados pelo item 3, e o ciclo pularia a busca dele
    assert razao.item(3)["candidatos_testados"] is not razao.item(4)["candidatos_testados"]


def test_marcar_preserva_o_que_ja_estava(tmp_path):
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.marcar(3, id_item=10)
    razao.marcar(3, etapa="fontes")
    assert razao.item(3)["id_item"] == 10
    assert razao.item(3)["etapa"] == "fontes"


def test_chave_do_item_e_string_no_disco_e_int_na_api(tmp_path):
    """JSON só tem chave string; usar int direto perderia o item na releitura."""
    mcp = tmp_path / "MCP.xlsx"
    razao = pc.Razao.abrir(mcp, "a")
    razao.marcar(12, id_item=99)
    razao.salvar()
    cru = json.loads((tmp_path / "MCP.cotacao.json").read_text(encoding="utf-8"))
    assert "12" in cru["itens"]
    assert pc.Razao.abrir(mcp, "a").item(12)["id_item"] == 99


def test_concluiu_compara_pela_ordem_das_etapas(tmp_path):
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.marcar(1, etapa="manual")
    assert razao.concluiu(1, "itens") is True     # já passou
    assert razao.concluiu(1, "manual") is True    # está nela
    assert razao.concluiu(1, "composto") is False # ainda não chegou


def test_salvar_escreve_em_temporario_e_troca_de_uma_vez(tmp_path, monkeypatch):
    """
    Gravar por cima zera o arquivo antes do primeiro byte. O ciclo salva depois
    de cada passo de rede, então essa janela aparece dezenas de vezes por
    execução — e um Ctrl-C dentro dela custaria a cotação inteira.
    """
    mcp = tmp_path / "MCP.xlsx"
    razao = pc.Razao.abrir(mcp, "a")

    escritos = []
    original = pc.Path.write_text

    def espiar(self, *a, **k):
        escritos.append(self.name)
        return original(self, *a, **k)

    monkeypatch.setattr(pc.Path, "write_text", espiar)
    razao.salvar()

    assert escritos == ["MCP.cotacao.json.tmp"]   # nunca escreve no razão em si
    assert not list(tmp_path.glob("*.tmp"))       # e não deixa lixo para trás
    assert json.loads((tmp_path / "MCP.cotacao.json").read_text(encoding="utf-8"))


def test_gravacao_interrompida_no_meio_nao_estraga_o_razao_anterior(tmp_path, monkeypatch):
    """
    Razão ilegível é pior do que razão velho: sem id_cotacao o --continuar abre
    outra cotação e relança todos os itens no registro do governo.
    """
    mcp = tmp_path / "MCP.xlsx"
    razao = pc.Razao.abrir(mcp, "a")
    razao.dados["id_cotacao"] = 1445924
    razao.salvar()

    def escrever_pela_metade(self, texto, *a, **k):
        self.write_bytes(texto[:20].encode("utf-8"))
        raise OSError("disco cheio no meio da escrita")

    monkeypatch.setattr(pc.Path, "write_text", escrever_pela_metade)
    razao.dados["id_cotacao"] = 999
    with pytest.raises(OSError):
        razao.salvar()

    assert pc.Razao.abrir(mcp, "a").dados["id_cotacao"] == 1445924


@pytest.mark.parametrize("conteudo,motivo", [
    ("{ isso não é json", "arquivo truncado ou corrompido"),
    ("[]", "JSON válido que não é um razão"),
    ('{"versao": 1, "assinatura_mcp": "a"}', "sem o mapa de itens"),
])
def test_razao_ilegivel_nao_vira_comeco_do_zero(tmp_path, conteudo, motivo):
    """
    Recomeçar calado sobre um razão quebrado duplica no sistema do governo tudo
    que já tinha sido lançado. Tem que parar e nomear o arquivo.
    """
    mcp = tmp_path / "MCP.xlsx"
    (tmp_path / "MCP.cotacao.json").write_text(conteudo, encoding="utf-8")
    with pytest.raises(pc.RazaoIlegivel) as e:
        pc.Razao.abrir(mcp, "a")
    assert "MCP.cotacao.json" in str(e.value)


def test_abrir_recusa_razao_de_outra_versao(tmp_path):
    """
    Razão gravado por outra versão do script pode ter outro significado nos
    mesmos campos; ler assim mesmo é retomar uma cotação que não se entende.
    """
    mcp = tmp_path / "MCP.xlsx"
    razao = pc.Razao.abrir(mcp, "a")
    razao.dados["versao"] = 99
    razao.salvar()
    with pytest.raises(pc.RazaoIlegivel) as e:
        pc.Razao.abrir(mcp, "a")
    assert "MCP.cotacao.json" in str(e.value)
    assert "99" in str(e.value)


def test_etapa_desconhecida_diz_qual_item_e_qual_etapa(tmp_path):
    """
    `tuple.index` nu diz só "x not in tuple": sem item e sem arquivo, o operador
    não tem por onde começar.
    """
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.marcar(4, etapa="revisado")
    with pytest.raises(pc.EtapaDesconhecida) as e:
        razao.concluiu(4, "itens")
    assert "4" in str(e.value)
    assert "revisado" in str(e.value)


def test_concluiu_nao_inventa_item_no_razao(tmp_path):
    """
    Consultar um número de item que não existe não pode deixar entrada no razão:
    o --continuar seguinte a trataria como trabalho pendente de verdade.
    """
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    assert razao.concluiu(99, "itens") is False
    assert razao.dados["itens"] == {}
