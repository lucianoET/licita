# Ciclo MCP → Cotação no Compras.gov → MCP — Plano de Implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A partir de um MCP aprovado, criar e preencher a pesquisa de preços no Compras.gov e devolver CATMAT e mediana oficiais para o MCP.

**Architecture:** Um módulo novo, `pesquisa_compras.py`, que lê o MCP com `mcp_processo.ler_mcp`, fala com o backend do SERPRO pelo cliente já existente `compras_sessao.Sessao`, e grava o progresso num livro-razão JSON ao lado da planilha. O razão é o que torna o pipeline reentrante — obrigatório, porque o token do Compras.gov vive 600 s e não há rota de renovação. A escrita de volta na planilha fica em `mcp_processo.sincronizar_pesquisa`, junto do resto do código que conhece o esquema de colunas.

**Tech Stack:** Python 3 stdlib + openpyxl (já em uso). pytest. Sem dependências novas.

**Spec:** `docs/superpowers/specs/2026-09-18-pesquisa-compras-etapa3.md`
**Contrato da API:** `docs/serpro_pesqpreco_openapi.json` · resumo em `docs/apis_governo.md` §5

---

## Contexto que o implementador precisa saber

Este é um repositório de automação de licitação pública brasileira (Lei 14.133/2021). Tudo em português: nomes de função, variáveis, docstrings, mensagens, commits.

**Módulos existentes que este plano usa:**

- `skills/licitacao-publica/scripts/compras_sessao.py` — cliente HTTP autenticado do backend do Pesquisa de Preços. Já tem: `Sessao.get/post/put/delete`, `Sessao.compor_fonte(id, bool)`, `Sessao.itens_da_cotacao`, `Sessao.fontes_do_item`, `campos_do_corpo(nome_schema)`, `FONTES`, `FONTE_INTERNET`, `SemSessao`, `SessaoExpirada`. **Todo método devolve `{"status": int, "corpo": ..., "erro": ...}` e nunca levanta exceção por HTTP.**
- `skills/licitacao-publica/scripts/mcp_processo.py` — a planilha MCP. Já tem: `ler_mcp(caminho) -> {"processo": {...}, "itens": [...]}`, `conferir_aprovacao(dados) -> (ok, motivo)`, `assinatura_itens(itens) -> str`, `IDX` (coluna por chave), `_cel`, `_apagar`, `_salvar`, `STATUS_PENDENTE`.
- `skills/licitacao-publica/scripts/precos_abertos.py` — `sugerir_catmat(descricao)` devolve candidatos de CATMAT.

**Campos de um item do MCP** (saída de `ler_mcp`): `linha, grupo, num, desc_pedido, desc_tr, un, qtd, preco_web, loja, link, data_web, overprice, motivo, alvo, un_otm, qtd_otm, catmat, mediana, status, obs`.

**Teste:** pytest a partir da raiz do repo. `tests/conftest.py` já bloqueia a rede (`precos_abertos._get`) e neutraliza `sugerir_catmat`. **Nenhum teste deste plano acessa a rede:** todo teste que exercita chamada HTTP faz monkeypatch de `Sessao.pedir` ou dos atalhos.

**Estilo de teste deste repo:** cada teste verifica um comportamento que importa, com docstring dizendo *por que* importa. Depois de escrever os testes de uma task, verifique por mutação: quebre a linha de produção que o teste deveria proteger e confirme que o teste falha.

---

## Estrutura de arquivos

| arquivo | responsabilidade |
|---|---|
| `skills/licitacao-publica/scripts/pesquisa_compras.py` | **criar** — o ciclo inteiro: razão, montagem dos itens, candidatos de CATMAT, fonte manual, composição, CLI |
| `skills/licitacao-publica/scripts/compras_sessao.py` | **modificar** — acrescentar `conferir_corpo()` |
| `skills/licitacao-publica/scripts/mcp_processo.py` | **modificar** — acrescentar `STATUS_COTADO` e `sincronizar_pesquisa()` |
| `tests/test_pesquisa_razao.py` | **criar** — livro-razão e reentrância |
| `tests/test_pesquisa_montagem.py` | **criar** — MCP → corpo da API, e validação contra o contrato |
| `tests/test_pesquisa_composicao.py` | **criar** — composição pelos extremos |
| `tests/test_pesquisa_ciclo.py` | **criar** — orquestração, token vencido, MCP alterado |
| `tests/test_mcp_sincronizar.py` | **criar** — escrita de volta na planilha |

---

### Task 1: Validar corpo de requisição contra o contrato

Antes de mandar qualquer coisa para o sistema do governo, o script confere o corpo contra o OpenAPI versionado. Erro de campo vira mensagem local, não HTTP 400 no meio do ciclo.

**Files:**
- Modify: `skills/licitacao-publica/scripts/compras_sessao.py` (depois de `campos_do_corpo`)
- Test: `tests/test_compras_sessao.py` (acrescentar ao fim)

- [ ] **Step 1: Write the failing tests**

Acrescente ao fim de `tests/test_compras_sessao.py`:

```python


# ------------------------------------------------------------------ conferência de corpo

def test_conferir_corpo_aceita_corpo_valido():
    corpo = {"nome": "Porca sextavada M6", "quantidade": 100, "precoUnitario": 1.25,
             "dataCotacao": "18/09/2026", "referencia": "https://loja.com/x",
             "fonte": "S"}
    assert cs.conferir_corpo("NovaCotacaoManualCommand", corpo) == []


def test_conferir_corpo_acusa_obrigatorio_faltando():
    corpo = {"nome": "Porca", "quantidade": 1, "precoUnitario": 1.0,
             "dataCotacao": "18/09/2026", "fonte": "S"}
    problemas = cs.conferir_corpo("NovaCotacaoManualCommand", corpo)
    assert any("referencia" in p and "obrigat" in p for p in problemas)


def test_conferir_corpo_acusa_campo_desconhecido():
    """Campo inventado é erro nosso: o backend ignora em silêncio e o dado se perde."""
    corpo = {"nome": "x", "quantidade": 1, "precoUnitario": 1.0,
             "dataCotacao": "18/09/2026", "referencia": "y", "fonte": "S",
             "linkDaLoja": "https://loja.com"}
    problemas = cs.conferir_corpo("NovaCotacaoManualCommand", corpo)
    assert any("linkDaLoja" in p for p in problemas)


def test_conferir_corpo_acusa_texto_longo_demais():
    corpo = {"nome": "x" * 151, "quantidade": 1, "precoUnitario": 1.0,
             "dataCotacao": "18/09/2026", "referencia": "y", "fonte": "S"}
    problemas = cs.conferir_corpo("NovaCotacaoManualCommand", corpo)
    assert any("nome" in p and "150" in p for p in problemas)


def test_conferir_corpo_acusa_enum_invalido():
    """Mandar 'C' numa fonte manual declararia compra homologada como pesquisa de sítio."""
    corpo = {"nome": "x", "quantidade": 1, "precoUnitario": 1.0,
             "dataCotacao": "18/09/2026", "referencia": "y", "fonte": "Z"}
    problemas = cs.conferir_corpo("NovaCotacaoManualCommand", corpo)
    assert any("fonte" in p and "Z" in p for p in problemas)


def test_conferir_corpo_ignora_campo_nulo_nao_obrigatorio():
    corpo = {"nome": "x", "quantidade": 1, "precoUnitario": 1.0,
             "dataCotacao": "18/09/2026", "referencia": "y", "fonte": "S",
             "marca": None}
    assert cs.conferir_corpo("NovaCotacaoManualCommand", corpo) == []


def test_conferir_corpo_sem_contrato_nao_reprova(tmp_path):
    """Sem o arquivo do contrato não dá para conferir — e não se inventa reprovação."""
    assert cs.conferir_corpo("NovaCotacaoManualCommand", {},
                             contrato=cs.contrato_local(tmp_path / "nada.json")) == []
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_compras_sessao.py -q -k conferir_corpo`
Expected: 7 failures, `AttributeError: module 'compras_sessao' has no attribute 'conferir_corpo'`

- [ ] **Step 3: Write the implementation**

Em `compras_sessao.py`, logo depois da função `campos_do_corpo`:

```python
def conferir_corpo(nome_schema, corpo, contrato=None):
    """
    Problemas do corpo em relação ao contrato, como lista de mensagens. Lista
    vazia = passou. Sem contrato local, devolve vazio: não se inventa reprovação
    a partir de arquivo ausente.
    """
    campos = campos_do_corpo(nome_schema, contrato if contrato is not None
                             else contrato_local())
    if not campos:
        return []
    problemas = []
    for campo, definicao in campos.items():
        if definicao["obrigatorio"] and corpo.get(campo) in (None, ""):
            problemas.append("%s: campo obrigatório ausente" % campo)
    for campo, valor in corpo.items():
        if campo not in campos:
            problemas.append("%s: campo não existe em %s" % (campo, nome_schema))
            continue
        if valor is None:
            continue
        definicao = campos[campo]
        limite = definicao["maxLength"]
        if limite and isinstance(valor, str) and len(valor) > limite:
            problemas.append("%s: %d caracteres, o limite é %d"
                             % (campo, len(valor), limite))
        if definicao["enum"] and valor not in definicao["enum"]:
            problemas.append("%s: valor %r fora de %s"
                             % (campo, valor, definicao["enum"]))
    return problemas
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_compras_sessao.py -q`
Expected: todos passam (47 testes)

- [ ] **Step 5: Verify by mutation**

Troque `if definicao["enum"] and valor not in definicao["enum"]:` por `if False:` e rode os testes: `test_conferir_corpo_acusa_enum_invalido` tem que falhar. Desfaça a mutação.

- [ ] **Step 6: Commit**

```bash
cd /home/luc/DEV_Licita
git add skills/licitacao-publica/scripts/compras_sessao.py tests/test_compras_sessao.py
git commit -m "Compras.gov: corpo conferido contra o contrato antes de sair"
```

---

### Task 2: Livro-razão da cotação

O token vive 600 s e não há renovação. Sem razão, uma lista de 40 itens não termina — e retomar sem ele duplicaria itens no sistema do governo.

O razão só cumpre esse papel se for confiável nos dois sentidos: gravar não pode destruí-lo (troca atômica) e ler não pode inventá-lo de novo (razão ilegível é erro, não motivo para recomeçar). As duas coisas levam ao mesmo estrago — cotação duplicada no registro do governo — e por isso estão aqui, e não numa task de polimento depois.

**Files:**
- Create: `skills/licitacao-publica/scripts/pesquisa_compras.py`
- Test: `tests/test_pesquisa_razao.py`

- [ ] **Step 1: Write the failing tests**

Crie `tests/test_pesquisa_razao.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_razao.py -q`
Expected: erro de coleta, `ModuleNotFoundError: No module named 'pesquisa_compras'`

- [ ] **Step 3: Write the implementation**

Crie `skills/licitacao-publica/scripts/pesquisa_compras.py`:

```python
#!/usr/bin/env python3
"""
pesquisa_compras.py — ciclo MCP → cotação no Compras.gov → MCP (etapa 3).

Lê o MCP aprovado, cria e preenche a pesquisa de preços no Compras.gov e
devolve CATMAT e mediana oficiais para a planilha.

O token do Compras.gov vive 600 s e o backend não tem rota de renovação, então
o ciclo é interrompido no meio como regra. Todo progresso vai para um
livro-razão ao lado do MCP (`<mcp>.cotacao.json`) e `--continuar` retoma de
onde parou, sem refazer nem duplicar o que já entrou no sistema do governo.

Concluir a cotação não é deste script: é ato do usuário, na tela, depois de
revisar. O script para no rascunho pronto.

Uso:
  python3 pesquisa_compras.py --arquivo MCP.xlsx --criar
  python3 pesquisa_compras.py --arquivo MCP.xlsx --continuar
  python3 pesquisa_compras.py --arquivo MCP.xlsx --status

Sem dependências externas além das já usadas pelo repo.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import compras_sessao as cs          # noqa: E402
import mcp_processo as mp            # noqa: E402
import precos_abertos as pa          # noqa: E402

VERSAO_RAZAO = 1

# ordem do ciclo por item; comparar posição diz o que já foi feito
ETAPAS = ("criado", "itens", "catmat", "fontes", "manual", "composto", "pronto")


class McpAlterado(Exception):
    """O MCP mudou depois que a cotação começou."""


class RazaoIlegivel(Exception):
    """
    O razão existe mas não serve para retomar: corrompido, de outra versão ou
    editado à mão.

    É erro, e não motivo para começar do zero: um razão descartado faz o
    --continuar perder o id_cotacao, abrir outra cotação e relançar todos os
    itens no registro do governo.
    """


class EtapaDesconhecida(Exception):
    """Etapa fora de ETAPAS: razão de outra versão, ou nome errado na chamada."""


def caminho_do_razao(caminho_mcp):
    """`<mcp sem extensão>.cotacao.json`, ao lado da planilha."""
    p = Path(caminho_mcp)
    return p.with_name(p.stem + ".cotacao.json")


def _item_vazio():
    """
    Estado inicial de um item.

    É função, e não constante copiada rasa, de propósito: as listas têm que ser
    novas a cada item. Compartilhadas, o item 2 apareceria com os candidatos de
    CATMAT testados pelo item 1, o ciclo pularia a busca e o CATMAT errado
    entraria no MCP aprovado.
    """
    return {"id_item": None, "catmat": None, "candidatos_testados": [],
            "id_fonte_manual": None, "composicao": [], "mediana": None,
            "etapa": ETAPAS[0]}


def _recado_ilegivel(caminho, motivo):
    return ("o livro-razão %s %s: não dá para retomar a cotação por ele. "
            "Recupere à mão, pelo número da cotação no Compras.gov — apagar o "
            "razão faria o --continuar abrir outra cotação e duplicar os itens "
            "no registro do governo" % (caminho, motivo))


class Razao:
    """Progresso da cotação, por item. Único ponto de verdade da reentrância."""

    def __init__(self, caminho, dados):
        self.caminho = Path(caminho)
        self.dados = dados

    @classmethod
    def abrir(cls, caminho_mcp, assinatura):
        """
        Carrega o razão existente ou cria um novo. Assinatura diferente da
        gravada levanta McpAlterado: continuar sobre um MCP editado produz
        cotação que não corresponde ao mapa aprovado.

        Razão ilegível também levanta, em vez de virar razão novo: recomeçar
        calado é o caminho da duplicação.
        """
        caminho = caminho_do_razao(caminho_mcp)
        if caminho.exists():
            return cls(caminho, cls._ler(caminho, assinatura))
        return cls(caminho, {"versao": VERSAO_RAZAO,
                             "mcp": Path(caminho_mcp).name,
                             "assinatura_mcp": assinatura,
                             "id_cotacao": None,
                             "itens": {}})

    @staticmethod
    def _ler(caminho, assinatura):
        """Lê e confere o razão do disco antes de deixar o ciclo confiar nele."""
        try:
            dados = json.loads(caminho.read_text(encoding="utf-8"))
        except ValueError as e:
            raise RazaoIlegivel(_recado_ilegivel(caminho, "não é JSON válido (%s)" % e))
        if not isinstance(dados, dict):
            raise RazaoIlegivel(_recado_ilegivel(caminho, "não tem a forma de um razão"))
        if dados.get("versao") != VERSAO_RAZAO:
            raise RazaoIlegivel(_recado_ilegivel(
                caminho, "é da versão %r, e este script só lê a versão %s"
                % (dados.get("versao"), VERSAO_RAZAO)))
        if not isinstance(dados.get("itens"), dict):
            raise RazaoIlegivel(_recado_ilegivel(caminho, "está sem o mapa de itens"))
        gravada = dados.get("assinatura_mcp")
        if gravada != assinatura:
            raise McpAlterado(
                "o MCP mudou depois que a cotação começou (assinatura %s no "
                "razão, %s na planilha): aprove o MCP de novo e recomece a "
                "cotação, ou restaure a versão aprovada" % (gravada, assinatura))
        return dados

    def salvar(self):
        """
        Grava em temporário e troca de uma vez, como compras_sessao.gravar_sessao.

        write_text direto zera o arquivo antes do primeiro byte: um Ctrl-C nessa
        janela — e o ciclo salva depois de cada passo de rede, então a janela
        aparece dezenas de vezes por execução — deixaria o razão ilegível. Sem
        razão não há id_cotacao, o --continuar abre outra cotação e relança todos
        os itens no registro do governo.
        """
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        temporario = self.caminho.with_name(self.caminho.name + ".tmp")
        temporario.write_text(
            json.dumps(self.dados, ensure_ascii=False, indent=2), encoding="utf-8")
        temporario.replace(self.caminho)
        return self.caminho

    def item(self, num):
        """Estado do item, criando a entrada vazia se for a primeira vez."""
        return self.dados["itens"].setdefault(str(num), _item_vazio())

    def marcar(self, num, **campos):
        """Atualiza campos do item sem apagar o que já estava."""
        self.item(num).update(campos)
        return self.item(num)

    def concluiu(self, num, etapa):
        """
        True se o item já alcançou (ou passou de) essa etapa.

        Consulta não grava: perguntar por um item que nunca existiu deixaria no
        razão uma entrada fantasma, que o --continuar seguinte trataria como
        trabalho pendente de verdade.
        """
        atual = self.dados["itens"].get(str(num), _item_vazio())["etapa"]
        return self._posicao(atual, num) >= self._posicao(etapa)

    def _posicao(self, etapa, num=None):
        """
        Posição da etapa no ciclo.

        Nome fora de ETAPAS levanta com item e etapa no texto: o ValueError nu
        do tuple.index não diz nem qual item nem qual razão, e tratar o nome
        desconhecido como "ainda não" faria o ciclo refazer no sistema do
        governo passos que já deu.
        """
        if etapa not in ETAPAS:
            onde = ("o item %s do razão %s está na" % (num, self.caminho)
                    if num is not None else "consulta a")
            raise EtapaDesconhecida(
                "%s etapa desconhecida %r; as do ciclo são: %s"
                % (onde, etapa, ", ".join(ETAPAS)))
        return ETAPAS.index(etapa)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_razao.py -q`
Expected: 16 passed

- [ ] **Step 5: Verify by mutation**

Cada troca abaixo tem que derrubar o teste indicado; desfaça uma antes de fazer a próxima.

| troca na produção | teste que tem que falhar |
|---|---|
| `if gravada != assinatura:` → `if False:` | `test_razao_recusa_mcp_alterado` |
| `setdefault(str(num), ...)` → `setdefault(num, ...)` | `test_chave_do_item_e_string_no_disco_e_int_na_api` |
| `salvar` grava direto em `self.caminho`, sem temporário nem `replace` | `test_salvar_escreve_em_temporario_e_troca_de_uma_vez` e `test_gravacao_interrompida_no_meio_nao_estraga_o_razao_anterior` |
| apagar a guarda `if dados.get("versao") != VERSAO_RAZAO:` | `test_abrir_recusa_razao_de_outra_versao` |
| apagar `"versao": VERSAO_RAZAO,` do razão novo | `test_razao_sobrevive_ao_disco` e mais 3 (o campo passa a ser lido de verdade) |
| `_item_vazio()` → constante de módulo com `dict(_VAZIO)` | `test_item_novo_nasce_com_a_forma_esperada` |
| tirar o `try/except ValueError` do `json.loads` | `test_razao_ilegivel_nao_vira_comeco_do_zero[{ isso não é json]` |
| apagar a conferência `isinstance(dados, dict)` | `test_razao_ilegivel_nao_vira_comeco_do_zero[[]]` |
| apagar a conferência do mapa de itens | `test_razao_ilegivel_nao_vira_comeco_do_zero[sem itens]` |
| `concluiu` volta a usar `self.item(num)` | `test_concluiu_nao_inventa_item_no_razao` |
| `_posicao` volta a ser só `ETAPAS.index(etapa)` | `test_etapa_desconhecida_diz_qual_item_e_qual_etapa` |

- [ ] **Step 6: Commit**

```bash
cd /home/luc/DEV_Licita
git add skills/licitacao-publica/scripts/pesquisa_compras.py tests/test_pesquisa_razao.py
git commit -m "etapa 3: livro-razão da cotação, que é o que torna o ciclo reentrante"
```

---

### Task 3: Montar os itens do MCP no formato da API

**Files:**
- Modify: `skills/licitacao-publica/scripts/pesquisa_compras.py`
- Test: `tests/test_pesquisa_montagem.py`

Descrição e quantidade são recusadas com o mesmo rigor: a DESCRIÇÃO (TR) é a única que vai para a cotação — a do pedido é rastro da requisição e não serve de reserva —, e não existe quantidade padrão. Faltando qualquer uma das duas, ou vindo a quantidade zerada, negativa ou não numérica, o item para nomeando a linha do MCP, em vez de levar para um registro oficial de pesquisa de preços um texto ou um número que o usuário nunca aprovou. A unidade é a exceção deliberada: `validar_mcp` a trata como AVISO, não como ERRO, então um MCP legitimamente aprovado chega sem ela e vale "UN" — que, ao contrário da quantidade, não muda o quanto se compra. O contrato confere cada corpo em `corpos_dos_itens`, antes de qualquer envio e ainda colado ao item que o gerou.

- [ ] **Step 1: Write the failing tests**

Crie `tests/test_pesquisa_montagem.py`:

```python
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
    """
    corpo = pc.corpo_do_item(_item(un_otm=None, un=None))
    assert corpo["siglaUnidadeFornecimento"] == "UN"
    assert corpo["nomeUnidadeFornecimento"] == "UN"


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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_montagem.py -q`
Expected: 27 failures, `AttributeError: module 'pesquisa_compras' has no attribute 'corpo_do_item'`

- [ ] **Step 3: Write the implementation**

Acrescente `import math` ao topo de `pesquisa_compras.py` (junto de `json`, `os`, `sys`) e o bloco abaixo depois da classe `Razao`:

```python
# ---------------------------------------------------------------- montagem

MAX_DESCRICAO = 1000
MAX_SIGLA_UN = 7
MAX_NOME_UN = 20
TIPO_MATERIAL = "M"


def _corta(texto, limite):
    return (texto or "")[:limite] or None


def _inteiro_para_cima(valor):
    """A API só aceita quantidade inteira; para baixo compraria menos que o pedido."""
    return int(math.ceil(float(valor)))


def _quantidade_a_cotar(item):
    """
    Quantidade da cotação: a otimizada quando preenchida, senão a do pedido.

    Não existe valor padrão: quantidade inventada entraria calada num registro
    oficial de pesquisa de preços. Ausência nas duas colunas, zero nas duas,
    negativo e valor não numérico são recusados nomeando o item e a coluna —
    o erro nu do float() não diria qual linha do MCP consertar nem qual célula.
    Zero na coluna otimizada é célula não preenchida e cai para a do pedido;
    negativo é dado corrompido em qualquer uma das duas, e não cai para lugar
    nenhum: a unidade otimizada continuaria valendo, e a cotação sairia com a
    quantidade do pedido na embalagem errada.
    """
    escolhida = None
    for chave in ("qtd_otm", "qtd"):
        bruto = item.get(chave)
        if bruto is None or str(bruto).strip() == "":
            continue
        try:
            valor = float(bruto)
        except (TypeError, ValueError):
            raise ValueError(
                "item %s com quantidade inválida em %s (%r): não dá para cotar"
                % (item.get("num"), chave, bruto))
        if valor < 0:
            raise ValueError(
                "item %s com quantidade negativa em %s (%s): não dá para cotar"
                % (item.get("num"), chave, bruto))
        if valor > 0 and escolhida is None:
            escolhida = valor
    if escolhida is None:
        raise ValueError("item %s sem quantidade: não dá para cotar"
                         % item.get("num"))
    return _inteiro_para_cima(escolhida)


def _catmat_inteiro(item):
    """
    CATMAT como inteiro, ou None quando a coluna está vazia.

    A planilha devolve o código com casa decimal quando a célula é numérica
    ("150413.0"): é a mesma grafia do mesmo código e converte-se — inclusive na
    notação exponencial ("1.5e5"), que é o mesmo inteiro escrito de outro jeito.
    Fração de verdade, texto, zero e negativo são dado corrompido, e param o
    item nomeando-o: o contrato aceita 0 e -5 calado, e o ValueError nu do int()
    não diria qual linha do MCP consertar nem qual valor derrubou o ciclo.

    Célula vazia devolve None — item sem CATMAT é lícito, e a pesquisa sugere um
    depois. Só não se confunde célula vazia com o zero escrito nela: `0` e "0"
    são o mesmo código inválido, e nenhum dos dois é ausência.
    """
    bruto = item.get("catmat")
    bruto = "" if bruto is None else str(bruto).strip()
    if not bruto:
        return None
    try:
        numero = float(bruto)
    except ValueError:
        numero = None
    if numero is None or not numero.is_integer() or numero <= 0:
        raise ValueError("item %s com CATMAT inválido (%s): não dá para cotar"
                         % (item.get("num"), bruto))
    return int(numero)


def corpo_do_item(item):
    """
    NovoItemCotacaoCommand a partir de uma linha do MCP.

    A descrição é a do usuário (DESCRIÇÃO (TR)) e só ela. A do pedido é rastro
    da requisição — texto de anúncio de loja, que ninguém aprovou — e não serve
    de reserva: sem DESCRIÇÃO (TR) o item para aqui, nomeado, em vez de levar
    para um registro oficial um texto que o usuário nunca leu. O MCP aprovado
    não chega nesse estado (a validação reprova e a assinatura protege a
    coluna), mas esta função é pública e é o último ponto antes do POST.

    A quantidade e a unidade são as otimizadas quando existem — o item foi
    convertido para embalagem e a cotação tem que refletir isso. Faltando as
    duas unidades vale "UN", e isso não é inventar dado como seria inventar
    quantidade: `validar_mcp` trata unidade ausente como AVISO, não como ERRO,
    então um MCP legitimamente aprovado chega aqui sem ela, e recusá-lo no
    último passo antes do POST reprovaria o que o usuário aprovou de propósito.
    "UN" é a leitura convencional de uma contagem nua e não muda o quanto se
    compra; quantidade ausente muda, e por isso aquela para o item.
    """
    descricao = (item.get("desc_tr") or "").strip()
    if not descricao:
        raise ValueError("item %s sem descrição (TR): não dá para cotar"
                         % item.get("num"))
    unidade = item.get("un_otm") or item.get("un") or "UN"
    return {
        "codigo": _catmat_inteiro(item),
        "descricao": _corta(descricao, MAX_DESCRICAO),
        "tipo": TIPO_MATERIAL,
        "quantidade": _quantidade_a_cotar(item),
        "siglaUnidadeFornecimento": _corta(unidade, MAX_SIGLA_UN),
        "nomeUnidadeFornecimento": _corta(unidade, MAX_NOME_UN),
    }


def corpos_dos_itens(itens):
    """
    A lista inteira do MCP, na ordem do número do item — o POST recebe um
    array. Item que não monta derruba a lista toda antes de qualquer escrita:
    meia cotação é pior que nenhuma.

    Cada corpo passa pelo contrato aqui, e não no POST: aqui ainda se sabe de
    qual item veio a reclamação, enquanto lá só há um array e o mapeamento de
    volta para a linha do MCP se perde. Hoje `_corta` já limita todo campo de
    texto que o schema limita, então esta conferência não deveria reprovar
    nada — ela existe para o dia em que alguém acrescentar um campo sem corte,
    mudar um limite ou trocar o contrato versionado: não é peso morto, é o que
    transforma "conferido nos testes" em conferido antes de sair.
    """
    corpos = []
    for item in sorted(itens, key=lambda i: i["num"]):
        corpo = corpo_do_item(item)
        problemas = cs.conferir_corpo("NovoItemCotacaoCommand", corpo)
        if problemas:
            raise ValueError("item %s reprovado pelo contrato: %s"
                             % (item.get("num"), "; ".join(problemas)))
        corpos.append(corpo)
    return corpos
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_montagem.py -q`
Expected: 27 passed

- [ ] **Step 5: Verify by mutation**

Uma de cada vez, desfazendo em seguida:

| mutação | teste que tem que falhar |
|---|---|
| `descricao = item.get("desc_tr")` → `item.get("desc_tr") or item.get("desc_pedido")` | `test_sem_descricao_do_tr_o_pedido_nao_serve_de_reserva` |
| tirar o `.strip()` da descrição | `test_descricao_so_com_espacos_e_recusada` e `test_descricao_vai_sem_os_espacos_das_pontas` |
| `math.ceil` → `math.floor` | `test_quantidade_fracionada_vira_inteiro_para_cima` |
| o `raise` de quantidade ausente → `escolhida = 1` | `test_item_sem_quantidade_nenhuma_e_erro_nomeando_o_item` |
| `if valor > 0 and escolhida is None` → `if escolhida is None` | `test_quantidade_otimizada_zerada_cai_para_a_do_pedido` |
| `if valor < 0` → `if valor < -1000` | `test_quantidade_negativa_e_recusada_nomeando_o_item` |
| o `try/except` do `float(bruto)` → `valor = float(bruto)` nu | `test_quantidade_nao_numerica_e_erro_nomeando_o_item_e_a_coluna` |
| `str(bruto).strip() == ""` → `bruto == ""` | `test_quantidade_so_com_espacos_cai_para_a_do_pedido` |
| tirar `item.get("un")` da cascata da unidade | `test_sem_otimizacao_valem_unidade_e_quantidade_do_pedido` |
| `or "UN"` → `or "XX"` | `test_sem_unidade_nenhuma_vale_o_padrao_un` |
| `float(bruto)` → `float(int(bruto))` em `_catmat_inteiro` | `test_catmat_com_casa_decimal_da_planilha_vira_inteiro` |
| tirar `or numero <= 0` | `test_catmat_zero_e_erro_nas_duas_grafias` e `test_catmat_negativo_e_erro_nomeando_o_item` |
| as duas linhas do `bruto` → `bruto = str(item.get("catmat") or "").strip()` | `test_catmat_zero_e_erro_nas_duas_grafias` |
| `if numero is None or not numero.is_integer()` → `if numero is None` | `test_catmat_fracionado_e_erro_nomeando_o_item` |
| tirar a conferência do contrato de `corpos_dos_itens` | `test_lista_reprova_item_que_o_contrato_recusa` |

- [ ] **Step 6: Commit**

```bash
cd /home/luc/DEV_Licita
git add skills/licitacao-publica/scripts/pesquisa_compras.py tests/test_pesquisa_montagem.py
git commit -m "etapa 3: itens do MCP no formato da API, conferidos antes de sair"
```

---

### Task 4: Composição pelos extremos

Regra do usuário: mantém o máximo de fontes; se precisar aproximar a mediana do preço-alvo, tira **pelos extremos**, podendo ficar com 2-3 preços. No sistema isso é o checkbox "Compor" — reversível e sem justificativa. "Pelos extremos" só é verdade sobre lista ordenada por preço, e `fontes_do_item` devolve as fontes na ordem que o sistema do governo escolher: o `sorted` por preço é o que torna verdadeiro todo o resto do procedimento, e por isso tem teste próprio com os preços fora de ordem. A tolerância de 10% governa **todo** corte, não só o último degrau: mediana que já serve mantém as fontes que tem, porque sete cotações honestas em torno do alvo sustentam a pesquisa melhor do que 1% de aproximação compraria. Descer abaixo do piso preferido de 3 fontes só se admite quando a composição reduzida **entra** na tolerância do alvo, e não quando apenas se aproxima dela: largar uma fonte para levar a mediana de 4,00 a 4,50 contra um alvo de 100,00 gasta a sustentação da pesquisa por um ganho que não muda nada, e quando nem duas fontes alcançam o alvo o certo é manter tudo e deixar o `delta_pct` grande à vista de quem revisa. O corte olha um passo à frente e só um, de modo que preços repetidos no centro da distribuição travam o laço antes do melhor recorte possível — limitação conhecida e aceita, porque erra para o lado de ficar com fontes demais, nunca de menos.

**Files:**
- Modify: `skills/licitacao-publica/scripts/pesquisa_compras.py`
- Test: `tests/test_pesquisa_composicao.py`

- [ ] **Step 1: Write the failing tests**

Crie `tests/test_pesquisa_composicao.py`:

```python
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
```

Os testes afirmam números literais (`== 3`, `== 2`), nunca `pc.PISO_MINIMO` ou
`pc.PISO_PREFERIDO`: comparar com a constante que a produção usa move a trave
junto com o código, e a mutação da constante — exatamente a violação que o
teste existe para pegar — passaria despercebida.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_composicao.py -q`
Expected: 16 failures, `AttributeError: module 'pesquisa_compras' has no attribute 'escolher_composicao'`

- [ ] **Step 3: Write the implementation**

Acrescente `import statistics` ao topo de `pesquisa_compras.py` (junto de `json`, `math`, `os`, `sys`) e o bloco abaixo depois de `corpos_dos_itens`:

```python
# ---------------------------------------------------------------- composição

PISO_PREFERIDO = 3      # abaixo disso a mediana fica frágil se o processo for questionado
PISO_MINIMO = 2         # o usuário admite 2 quando é o único jeito de alcançar o alvo
TOLERANCIA_ALVO = 0.10  # 10%: dentro disso a mediana já serve, e não se corta mais


def _mediana(selecionadas):
    return statistics.median([f["preco"] for f in selecionadas])


def _distancia(selecionadas, alvo):
    return abs(_mediana(selecionadas) - alvo)


def _no_alvo(selecionadas, alvo, tolerancia=TOLERANCIA_ALVO):
    # alvo positivo é pré-condição de escolher_composicao, o único caminho até aqui
    return _distancia(selecionadas, alvo) <= alvo * tolerancia


def _cortar_ate(selecionadas, alvo, piso):
    """
    Tira pelos extremos enquanto a mediana estiver fora da tolerância do alvo,
    o corte aproximar e houver folga acima do piso. Devolve a nova seleção
    (ordenada por preço).

    A tolerância governa todo corte, não só o último degrau: mediana que já
    serve não compra fonte nenhuma. Sete cotações honestas em torno do alvo,
    com a mediana a 1% dele, ficam as sete — descartar duas para zerar esse 1%
    é gastar a sustentação da pesquisa sem levar nada em troca.

    Olha um corte à frente, e só um. Quando as duas observações centrais de uma
    seleção par são iguais, nenhum dos dois cortes move a mediana, os dois
    empatam com a distância atual e o laço para — mesmo que dois cortes do mesmo
    lado fossem aproximar bastante. A parada é deliberada: errar aqui é ficar
    com fontes demais, não com fontes de menos, e o afastamento que sobra
    aparece no `delta_pct` para quem revisa. Não é defeito a consertar.
    """
    atual = list(selecionadas)
    while len(atual) > piso and not _no_alvo(atual, alvo):
        antes = _distancia(atual, alvo)
        candidatas = [atual[1:], atual[:-1]]          # tira o menor / tira o maior
        melhor = min(candidatas, key=lambda s: _distancia(s, alvo))
        if _distancia(melhor, alvo) >= antes:
            break
        atual = melhor
    return atual


def escolher_composicao(fontes, alvo, piso=PISO_PREFERIDO, minimo=PISO_MINIMO):
    """
    Quais fontes ficam na composição da mediana.

    Mantém o máximo e vai tirando pelos extremos até a mediana chegar perto do
    alvo. Para no piso preferido.

    Descer ao mínimo é exceção, não continuação do mesmo movimento: só acontece
    quando a composição no piso preferido ficou FORA da tolerância do alvo e a
    composição reduzida entra DENTRO dela. Não basta aproximar: a fonte cortada
    tem que comprar o alvo, não centímetros de caminho até ele. Largar uma fonte
    para levar a mediana de 4,00 a 4,50 contra um alvo de 100,00 é sacrifício
    sem contrapartida — quando nem duas fontes alcançam o alvo, o certo é manter
    tudo e deixar o `delta_pct` grande à vista: o item precisa de gente, não de
    composição mais magra.

    A ordenação por preço não é apresentação: `atual[1:]` e `atual[:-1]` só são
    "os extremos" numa lista ordenada, e `fontes_do_item` devolve o que o
    sistema do governo escolheu devolver. Ordenar é o que torna verdadeiro todo
    o resto do procedimento. `dentro` e `fora` saem na mesma ordem de preço.

    Alvo tem que ser positivo. Preço-alvo nulo ou negativo é coluna não
    preenchida ou dado corrompido, nunca um preço: sem ele não há critério de
    corte, e seguir em frente produziria um `delta_pct` de fantasia.

    fontes: [{"id": int, "preco": float}]
    Devolve {"dentro": [id], "fora": [id], "mediana": float, "delta_pct": float,
             "aviso": str|None} ou None.
    """
    if not fontes or alvo is None or alvo <= 0:
        return None
    ordenadas = sorted(fontes, key=lambda f: f["preco"])
    dentro = _cortar_ate(ordenadas, alvo, piso)
    aviso = None
    if piso > minimo and len(dentro) == piso and not _no_alvo(dentro, alvo):
        tentativa = _cortar_ate(dentro, alvo, minimo)
        # entrar na tolerância já implica aproximar: `dentro` está fora dela
        if _no_alvo(tentativa, alvo):
            dentro = tentativa
            aviso = ("composição com %d fontes: com %d a mediana não chegava ao "
                     "preço-alvo" % (len(tentativa), piso))
    ids_dentro = [f["id"] for f in dentro]
    med = _mediana(dentro)
    return {"dentro": ids_dentro,
            "fora": [f["id"] for f in ordenadas if f["id"] not in set(ids_dentro)],
            "mediana": round(med, 4),
            "delta_pct": round((med / alvo - 1) * 100, 1),
            "aviso": aviso}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_composicao.py -q`
Expected: 16 passed

- [ ] **Step 5: Verify by mutation**

Uma de cada vez, desfazendo em seguida:

| mutação | teste que tem que falhar |
|---|---|
| `while len(atual) > piso and not ...` → `while len(atual) > PISO_MINIMO and not ...` | `test_nao_desce_abaixo_do_piso_minimo` |
| apagar `and not _no_alvo(atual, alvo)` do laço | `test_nao_corta_quando_a_mediana_ja_esta_dentro_da_tolerancia` |
| `if _distancia(melhor, alvo) >= antes:` → `if False:` | `test_para_de_cortar_quando_nao_aproxima_mais` |
| apagar `and not _no_alvo(dentro, alvo)` da descida | `test_nao_desce_a_duas_quando_tres_ja_estao_dentro_da_tolerancia` |
| `if _no_alvo(tentativa, alvo):` → `if _distancia(tentativa, alvo) < _distancia(dentro, alvo):` | `test_nao_sacrifica_fonte_quando_nem_duas_alcancam_o_alvo` |
| `sorted(fontes, key=lambda f: f["preco"])` → `list(fontes)` | `test_ordem_de_chegada_das_fontes_nao_muda_a_composicao` |
| ordenar por `f["id"]` em vez de `f["preco"]` | `test_ordem_de_chegada_das_fontes_nao_muda_a_composicao` |
| ordenar com `reverse=True` | `test_ordem_de_chegada_das_fontes_nao_muda_a_composicao` |
| `PISO_MINIMO = 2` → `PISO_MINIMO = 1` | `test_nao_desce_abaixo_do_piso_minimo` |
| `PISO_PREFERIDO = 3` → `PISO_PREFERIDO = 2` | `test_nao_desce_abaixo_do_piso_minimo` |
| `if not fontes or alvo is None or alvo <= 0:` → `if not fontes or not alvo:` | `test_alvo_negativo_nao_ha_composicao` |

A primeira mutação tem que usar `PISO_MINIMO`, não `minimo`: `minimo` é parâmetro de `escolher_composicao` e não existe no escopo de `_cortar_ate`, então a troca por `minimo` daria `NameError` e derrubaria quase toda a suíte — o teste falharia pelo motivo errado e a mutação não provaria nada.

Ordenar decrescente nunca muda o **conjunto** mantido (o procedimento é simétrico: inverter a lista troca "tira o menor" por "tira o maior" e o `min` escolhe o mesmo par). O que muda é a ordem de `dentro` e `fora`, e é por isso que ela é contrato declarado na docstring e verificada no teste — sem isso a mutação sobreviveria.

As duas travas de tolerância são independentes e cada uma tem o seu teste: a do laço impede cortar quem já serve, a da descida impede trocar a terceira fonte por centavos. Apagar uma não faz a outra falhar.

- [ ] **Step 6: Commit**

```bash
cd /home/luc/DEV_Licita
git add skills/licitacao-publica/scripts/pesquisa_compras.py tests/test_pesquisa_composicao.py
git commit -m "etapa 3: composição pelos extremos, com piso de 3 fontes"
```

---

### Task 5: Fonte manual — o preço de internet do MCP na cotação

O preço de loja entra como fonte `S` (Sítios Eletrônicos Especializados, IN SEGES/ME 65/2021 art. 5º III), com o link da loja em `referencia`: o inciso é como o sistema registra de onde veio o preço, e a referência é o que deixa um auditor conferi-lo. O preço lançado é o `preco_web`, nunca o `alvo` — o alvo é o preço web mais o overprice e vira o teto dos documentos do processo, e lançá-lo como cotação de mercado seria inventar preço. A quantidade e a descrição não são remontadas aqui: a fonte manual chama `_quantidade_a_cotar` e `_descricao_do_tr`, os mesmos ajudantes do corpo do item, porque as duas requisições descrevem a mesma linha do MCP no mesmo registro oficial — reimplementá-las faria a fonte aceitar a quantidade inventada e o texto de anúncio da requisição que o corpo do item já recusa, e a divergência só apareceria depois, no registro do governo. E `preco_web` zero, negativo ou não numérico para o item nomeando-o em vez de seguir para o sistema: o contrato aceita `0` e `-1,5` calado, e esse preço não ficaria só na fonte — ele entra na composição, puxa a mediana, e a mediana volta para o MCP aprovado na Task 6.

**Files:**
- Modify: `skills/licitacao-publica/scripts/pesquisa_compras.py`
- Test: `tests/test_pesquisa_montagem.py` (acrescentar ao fim)

- [ ] **Step 1: Write the failing tests**

Acrescente `import datetime` ao topo de `tests/test_pesquisa_montagem.py` (a data de hoje é o valor esperado de um dos testes) e, ao fim do arquivo:

```python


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
    assert corpo["dataCotacao"] == "15/03/2026"


def test_data_da_cotacao_e_a_da_coleta_do_preco():
    """
    Com data no MCP, é ela que vale: o preço foi coletado naquele dia, e datá-lo
    de hoje diria à pesquisa oficial que a coleta é mais recente do que foi.
    """
    assert pc.corpo_da_fonte_manual(_item(), hoje="15/03/2026")["dataCotacao"] \
        == "18/09/2026"


def test_sem_data_nenhuma_cai_no_dia_de_hoje_e_passa_no_contrato():
    """dataCotacao é obrigatória: deixá-la vazia reprovaria o corpo no contrato."""
    corpo = pc.corpo_da_fonte_manual(_item(data_web=None))
    assert corpo["dataCotacao"] == datetime.date.today().strftime("%d/%m/%Y")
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
    assert corpo["dataCotacao"] == "15/03/2026"


def test_marca_longa_e_cortada_em_80():
    """'marca' também tem limite no contrato, e o corpo inteiro é recusado se estourar."""
    corpo = pc.corpo_da_fonte_manual(_item(loja="Ferragens " * 30))
    assert len(corpo["marca"]) == 80
    assert cs.conferir_corpo("NovaCotacaoManualCommand", corpo) == []
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_montagem.py -q`
Expected: 20 falhas, todas com `AttributeError: module 'pesquisa_compras' has no attribute 'corpo_da_fonte_manual'`. Os 27 testes da Task 3 continuam passando.

- [ ] **Step 3: Write the implementation**

Acrescente `import datetime` ao topo de `pesquisa_compras.py`.

Extraia a regra da descrição de `corpo_do_item` para um ajudante — o bloco da Task 3 mostra a versão anterior, com a regra inline. Trocar aquelas quatro linhas por `descricao = _descricao_do_tr(item)` não muda comportamento nem mensagem de erro, e é o que permite a fonte manual aplicar a mesma regra sem copiá-la:

```python
def _descricao_do_tr(item):
    """
    A descrição aprovada pelo usuário, sem os espaços da célula.

    Não existe reserva: a do pedido é rastro da requisição — texto de anúncio
    de loja, que ninguém aprovou. Sem DESCRIÇÃO (TR) o item para aqui, nomeado,
    em vez de levar esse texto para o registro oficial. Vale para o item da
    cotação e para a fonte manual, que entram no mesmo lugar.
    """
    descricao = (item.get("desc_tr") or "").strip()
    if not descricao:
        raise ValueError("item %s sem descrição (TR): não dá para cotar"
                         % item.get("num"))
    return descricao
```

Depois, a seção da fonte manual, entre `corpos_dos_itens` e a composição:

```python
MAX_NOME_FONTE = 150
MAX_MARCA = 80
MAX_REFERENCIA = 500


def _preco_web_do_item(item):
    """
    O preço de loja do MCP como número positivo.

    Ausente, não numérico, zero ou negativo param o item nomeando-o. O contrato
    aceita 0 e -1,5 calado, e esse preço não ficaria só na fonte: entra na
    composição, puxa a mediana e a mediana volta para o MCP aprovado. O
    ValueError nu do float() não diria qual linha da planilha consertar.
    """
    bruto = item.get("preco_web")
    if bruto is None or str(bruto).strip() == "":
        raise ValueError("item %s sem preço de loja: não há fonte manual a lançar"
                         % item.get("num"))
    try:
        preco = float(bruto)
    except (TypeError, ValueError):
        raise ValueError("item %s com preço de loja inválido (%r): não dá para "
                         "lançar a fonte" % (item.get("num"), bruto))
    if preco <= 0:
        raise ValueError("item %s com preço de loja %r: valor não positivo não é "
                         "cotação" % (item.get("num"), bruto))
    return preco


def corpo_da_fonte_manual(item, hoje=None):
    """
    NovaCotacaoManualCommand com o preço de internet do MCP.

    Entra como fonte 'S' — Sítios Eletrônicos Especializados, IN SEGES/ME
    65/2021 art. 5º III — com o link da loja em 'referencia'. O inciso é como o
    sistema registra de onde veio o preço, e a referência é o que deixa um
    auditor conferi-lo: juntos, são o que faz o MCP e a cotação contarem a mesma
    história. 'C' não serve de substituto: é a compra homologada que o próprio
    Compras.gov insere.

    O preço lançado é o PREÇO WEB, nunca o preço-alvo: o alvo é o preço web mais
    o overprice e vira o teto dos documentos do processo; lançá-lo como cotação
    de mercado seria inventar preço.

    `hoje` é a data da execução, usada só quando o MCP não trouxe a data da
    coleta. A do MCP tem precedência: foi o dia em que aquele preço existiu, e
    datar a fonte de hoje diria à pesquisa que a coleta é mais recente do que é.
    """
    preco = _preco_web_do_item(item)
    if not (item.get("link") or "").strip():
        raise ValueError("item %s sem link da loja: fonte sem referência não se "
                         "sustenta e o contrato a exige" % item.get("num"))
    data = item.get("data_web")
    data = data.strip() if isinstance(data, str) else data
    return {
        "nome": _corta(_descricao_do_tr(item), MAX_NOME_FONTE),
        "marca": _corta(item.get("loja"), MAX_MARCA),
        "quantidade": _quantidade_a_cotar(item),
        "precoUnitario": preco,
        "dataCotacao": (data or hoje
                        or datetime.date.today().strftime("%d/%m/%Y")),
        "referencia": _corta(item.get("link").strip(), MAX_REFERENCIA),
        "fonte": cs.FONTE_INTERNET,
    }
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_montagem.py -q`
Expected: 47 passed

Depois, a suíte inteira a partir da raiz do repo: `python3 -m pytest -q` → 486 passed, 7 skipped.

- [ ] **Step 5: Verify by mutation**

Uma de cada vez, desfazendo em seguida:

| mutação | teste que tem que falhar |
|---|---|
| `"precoUnitario": preco` → `"precoUnitario": float(item["alvo"])` | `test_preco_e_o_preco_web_nao_o_alvo` |
| `"fonte": cs.FONTE_INTERNET` → `"fonte": "C"` | `test_fonte_manual_entra_como_sitio_eletronico` |
| em `_descricao_do_tr`, `item.get("desc_tr")` → `item.get("desc_tr") or item.get("desc_pedido")` | `test_nome_da_fonte_nao_usa_o_texto_do_pedido` **e** `test_sem_descricao_do_tr_o_pedido_nao_serve_de_reserva`, da Task 3 |
| apagar `or hoje` de `dataCotacao` | `test_sem_data_web_usa_a_data_da_execucao` e `test_data_web_so_com_espacos_cai_para_a_data_da_execucao` |
| `"dataCotacao": (data or hoje` → `"dataCotacao": (hoje or data` | `test_data_da_cotacao_e_a_da_coleta_do_preco` |
| `_quantidade_a_cotar(item)` → `_inteiro_para_cima(item.get("qtd_otm") or item.get("qtd") or 1)` | `test_fonte_manual_sem_quantidade_nenhuma_e_recusada` |
| `if preco <= 0:` → `if False:` | `test_preco_web_zerado_ou_negativo_e_recusado_nomeando_o_item` |
| `if not (item.get("link") or "").strip():` → `if False:` | `test_item_sem_link_nao_vira_fonte_manual` |
| `MAX_NOME_FONTE = 500`, `MAX_MARCA = 200`, `MAX_REFERENCIA = 1000` | `test_nome_longo_e_cortado_em_150`, `test_marca_longa_e_cortada_em_80` e `test_link_longo_e_cortado_em_500` |

Trocar `cs.FONTE_INTERNET` por `"C"` **não** derruba `test_fonte_manual_e_corpo_valido_do_contrato`: `"C"` está no enum de `NovaCotacaoManualCommand` e `conferir_corpo` aprova calado. O contrato sabe quais letras existem, não qual delas é o inciso daquele preço — é exatamente por isso que o teste do inciso é separado, e não redundante com o do contrato. Quem enxugar a suíte apagando-o deixa a classificação da fonte sem guarda nenhuma, e um preço de sítio eletrônico lançado como compra homologada passa despercebido até a auditoria.

O `hoje` dos testes é uma data propositalmente diferente da do dia (`15/03/2026`). Com a data de hoje na chamada, a mutação que apaga `or hoje` sobreviveria: `datetime.date.today()` devolveria justamente o valor esperado, e o teste passaria sem provar que o parâmetro é lido.

A mutação do link precisa trocar também `item.get("link").strip()` por `(item.get("link") or "").strip()` na montagem do corpo; sem isso o teste falha por `AttributeError` em vez de falhar pelo motivo que ele nomeia, e a mutação não prova nada.

A terceira mutação derruba um teste da Task 3 junto: é a prova de que o ajudante é realmente compartilhado, e não uma segunda cópia da mesma regra.

- [ ] **Step 6: Commit**

```bash
cd /home/luc/DEV_Licita
git add skills/licitacao-publica/scripts/pesquisa_compras.py tests/test_pesquisa_montagem.py
git commit -m "etapa 3: preço de internet do MCP como fonte manual (IN 65, art. 5º III)"
```

---

### Task 6: Escrever a mediana e o CATMAT de volta no MCP

Esta seção foi **regerada a partir do código commitado** (`e805c80`, mais a recomposição da OBS que veio depois em `342f3e9`). O que o plano original dizia continua valendo no essencial; o que mudou na implementação, e por quê:

- **a OBS da linha é recomposta, não sobrescrita.** A primeira versão fazia `_cel(ws, linha, IDX["obs"], r["obs"])`, que apaga a célula inteira. Mas a OBS não é da pesquisa de preços: ela carrega a conversão de embalagem — é a conta de 250 un → 25 cx que justifica a quantidade no TR — e a referência do catálogo local. Sobrescrevê-la tirava dos autos a justificativa de um número que vai ao TR. `_obs_da_cotacao` recompõe: tira a nota da rodada anterior (o ciclo é reentrante e repete o item que já cotou; nota que se somasse iria aos autos duas vezes), preserva o resto e acrescenta a desta rodada, marcada com `PREFIXO_OBS_COTACAO`. Item COTADO ainda perde a frase "alvo pela mediana de N contratação(ões) ..., sem preço de mercado", que descreve um item sem preço de mercado e deixou de ser verdade ao lado de uma mediana oficial — o mesmo rastro que `_limpar_rastro_da_pesquisa` já tirava quando o usuário digitava o preço de loja.
- **CATMAT vazio não apaga o que está na planilha.** O CATMAT é a classificação do item no catálogo e segue valendo para o TR mesmo quando a rodada não achou preço na faixa. Mediana ausente, ao contrário, é apagada: valor velho ao lado de STATUS PENDENTE afirmaria aos autos um preço que a pesquisa oficial não confirma.
- **a recusa é do lote inteiro.** Número de item que a planilha não tem para a função antes de qualquer escrita; gravar metade e estourar deixaria a planilha num estado que ninguém mandou criar, e a rodada seguinte partiria dele.
- **a escrita de volta não desaprova o MCP.** O `--continuar` relê a planilha, confere a aprovação e compara a assinatura com a gravada no razão. Se a sincronização mexesse em coluna assinada, ela mesma derrubaria a aprovação, com a cotação já aberta no Compras.gov e sem caminho de volta pelo script. Há teste para isso, e com planilha de verdade.

**Files:**
- Modify: `skills/licitacao-publica/scripts/mcp_processo.py`
- Test: `tests/test_mcp_sincronizar.py`

- [ ] **Step 1: Write the failing tests**

Crie `tests/test_mcp_sincronizar.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_mcp_sincronizar.py -q`
Expected: todas falham com `AttributeError: module 'mcp_processo' has no attribute 'sincronizar_pesquisa'`.

- [ ] **Step 3: Write the implementation**

Em `mcp_processo.py`, a constante junto das outras (depois de `STATUS_ALVO_PESQUISA`):

```python
STATUS_COTADO = "COTADO"
```

A recomposição da OBS, depois de `alvo_pela_pesquisa`:

```python
PREFIXO_OBS_COTACAO = "cotação:"


def _obs_sem_cotacao(obs):
    """OBS sem a nota escrita por uma rodada da cotação; o resto é preservado."""
    if not obs:
        return obs
    partes = [p for p in obs.split(" | ")
              if not p.strip().startswith(PREFIXO_OBS_COTACAO)]
    return " | ".join(partes) or None


def _obs_da_cotacao(obs_atual, nota, cotado):
    """
    A OBS da linha depois de a cotação oficial responder por ela.

    Recompõe em vez de sobrescrever: a OBS também carrega a conversão de
    embalagem — é ela que justifica 250 un → 25 cx no TR — e a referência do
    catálogo local, que a pesquisa de preços não tem por que apagar.

    Recompõe a partir da linha limpa, tirando a nota da rodada anterior antes de
    pôr a desta: o ciclo é reentrante e repete os itens que já cotou, e nota que
    se somasse iria aos autos repetida ou, pior, contando duas histórias sobre a
    mesma cotação.

    Item COTADO perde a frase "alvo pela mediana de ..., sem preço de mercado":
    ela descreve um item sem preço de mercado, e o item acabou de ganhar preço
    de pesquisa oficial. É o mesmo rastro que `_limpar_rastro_da_pesquisa` tira
    quando o usuário digita o preço de loja. Sem mediana a frase continua
    verdadeira e fica: é ela que explica de onde veio o preço-alvo da linha.
    """
    base = _obs_sem_cotacao(obs_atual)
    if cotado:
        base = _obs_sem_mediana(base)
    marcada = "%s %s" % (PREFIXO_OBS_COTACAO, nota) if nota else None
    return " | ".join(p for p in (base, marcada) if p) or None
```

E a função, na sequência:

```python
def sincronizar_pesquisa(caminho, resultados):
    """
    A volta do ciclo: grava no MCP o CATMAT e a mediana da cotação oficial.

    resultados: {num_do_item: {"catmat": str|None, "mediana": float|None,
                               "obs": str|None}}

    Item com mediana vira COTADO; sem mediana, PENDENTE. Sincronizar só parte
    dos itens é o caso normal — o token do Compras.gov vence no meio. Item
    ausente do dicionário fica exatamente como estava: apagá-lo ou carimbá-lo
    PENDENTE barraria a aprovação de um item que ninguém chegou a pesquisar.

    CATMAT vazio não apaga o que já está na planilha: o CATMAT é a classificação
    do item no catálogo e segue valendo para o TR mesmo quando a rodada não
    achou preço na faixa. Mediana ausente, ao contrário, é apagada — valor velho
    ao lado de STATUS PENDENTE afirmaria aos autos um preço que a pesquisa
    oficial não confirma.

    A descrição NUNCA é tocada: o CATMAT da pesquisa não reescreve o texto do
    usuário. Δ% continua fórmula viva — gravar o valor calculado congelaria a
    planilha, e é ela que mostra a distância entre a mediana e o preço-alvo (a
    OBS não repete esse número: só diz o que a planilha não calcula).

    A OBS é recomposta por `_obs_da_cotacao`, e não sobrescrita.
    """
    wb = load_workbook(caminho)
    ws = wb["ITENS"]
    por_num = {item["num"]: (linha, item) for linha, item in _linhas_de_itens(ws)}
    desconhecidos = [n for n in resultados if n not in por_num]
    if desconhecidos:
        raise ValueError("MCP não tem o item %s: a cotação e a planilha "
                         "divergiram" % ", ".join(str(n) for n in desconhecidos))
    for num, r in resultados.items():
        linha, atual = por_num[num]
        catmat = r.get("catmat")
        if catmat:
            _cel(ws, linha, IDX["catmat"], str(catmat))
        mediana = r.get("mediana")
        if mediana is None:
            _apagar(ws, linha, IDX["mediana"])
            _cel(ws, linha, IDX["status"], STATUS_PENDENTE)
        else:
            _cel(ws, linha, IDX["mediana"], round(float(mediana), 2), fmt=FMT_R)
            _cel(ws, linha, IDX["status"], STATUS_COTADO)
        obs = _obs_da_cotacao(atual["obs"], r.get("obs"), mediana is not None)
        if obs != atual["obs"]:
            if obs is None:
                _apagar(ws, linha, IDX["obs"])
            else:
                _cel(ws, linha, IDX["obs"], obs)
    _salvar(wb, caminho)
    return caminho
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_mcp_sincronizar.py -q`
Expected: 16 passed. (Eram 10 no commit `e805c80`; os 6 da OBS entraram com a Task 9.)

- [ ] **Step 5: Run the whole suite — this task touches a shared module**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest -q`
Expected: no commit `e805c80`, 496 passed, 7 skipped; nenhum teste antigo quebrado.

- [ ] **Step 6: Verify by mutation**

Uma de cada vez, desfazendo em seguida:

| mutação | teste que tem que falhar |
|---|---|
| `_apagar(ws, linha, IDX["mediana"])` → `_cel(ws, linha, IDX["mediana"], None)` | `test_item_sem_mediana_fica_pendente` |
| `desconhecidos = [n for n in resultados if n not in por_num]` → `desconhecidos = []` | `test_numero_de_item_inexistente_e_erro_e_nao_silencio` **e** `test_item_inexistente_nao_grava_nada_dos_outros` |
| `obs = _obs_da_cotacao(atual["obs"], r.get("obs"), mediana is not None)` → `obs = r.get("obs")` | `test_obs_da_cotacao_nao_apaga_o_que_ja_estava_na_linha`, `test_a_justificativa_da_conversao_sobrevive_a_cotacao`, `test_item_cotado_perde_a_obs_de_que_nao_tinha_preco_de_mercado`, `test_item_ainda_sem_mediana_mantem_a_obs_da_pesquisa` e `test_sincronizar_nao_mexe_nas_demais_colunas_do_item` |
| em `_obs_da_cotacao`, `base = _obs_sem_cotacao(obs_atual)` → `base = obs_atual` | `test_a_nota_da_rodada_anterior_da_lugar_a_desta` e `test_sincronizar_duas_vezes_e_idempotente` |
| em `_obs_da_cotacao`, `if cotado:` → `if False:` | `test_item_cotado_perde_a_obs_de_que_nao_tinha_preco_de_mercado` |
| em `_obs_da_cotacao`, `if cotado:` → `if True:` | `test_item_ainda_sem_mediana_mantem_a_obs_da_pesquisa` |
| `marcada = "%s %s" % (PREFIXO_OBS_COTACAO, nota) if nota else None` → `marcada = nota or None` | `test_a_nota_da_rodada_anterior_da_lugar_a_desta` e `test_sincronizar_duas_vezes_e_idempotente` |

**Mutação que sobreviveu**, conferida na regeração e registrada aqui em vez de escondida: trocar `if catmat:` por `if True:` não derruba teste nenhum — nenhum teste confere que CATMAT `None` **não** apaga o código já gravado na planilha (a mutação grava a string `"None"` na célula). O comportamento está na docstring e é intencional; a guarda não existe.

- [ ] **Step 7: Commit**

```bash
cd /home/luc/DEV_Licita
git add skills/licitacao-publica/scripts/mcp_processo.py tests/test_mcp_sincronizar.py
git commit -m "MCP: a cotação escreve CATMAT e mediana de volta na planilha"
```

---

### Task 7: A ida — criar a cotação e lançar os itens

Esta seção foi **regerada a partir do código commitado** (`07e24e0`, corrigido por `02419fc`). O plano original casava id com item pela **ordem da resposta do POST**, e isso nunca funcionaria contra o sistema real. Os desvios, todos por causa do que o contrato e o backend dizem:

- **o POST dos itens não devolve id nenhum.** A resposta 200 de `POST /v1/itens-cotacao/cotacao/{id}` é `PesquisaComprasRepresentation`, cuja única propriedade é `mensagemPesquisaCompras`: sem array, sem `idItemCotacao`, sem ordem. Os ids passaram a vir de `GET /v1/itens-cotacao/cotacao/{id}`, relido **depois** do envio, e reconciliados com o que foi enviado pela tripla (`descricao`, `codigo`, `quantidade`) — os mesmos campos do corpo montado, já cortados nos limites do contrato. Chaves repetidas são agrupadas, porque duas linhas do MCP podem ser idênticas e `validar_mcp` não proíbe; contagem diferente em qualquer grupo é erro nomeando os itens, e não palpite. Casar errado é pôr o CATMAT e a mediana de um item na linha de outro dentro de um MCP aprovado.
- **a leitura de volta é paginada.** A resposta é página do Spring. Parar na página 0 de uma cotação de três páginas faria os itens das outras duas parecerem não ter entrado, e o ciclo os reenviaria. O laço vai até `totalElements`/`totalPages`, tem trava de laço (`LIMITE_PAGINAS`) e confere a contagem no fim: ler menos do que o servidor diz existir é erro, não resultado parcial.
- **a cotação é lida também ANTES do POST** e os ids já existentes ficam no razão (`ids_previos`). Hoje o usuário monta cotações à mão; item que já estava lá não é deste ciclo, e reclamá-lo poria no MCP a mediana de um item que ninguém pediu — pior ainda quando o item alheio tem descrição, CATMAT e quantidade iguais aos de uma linha nossa, caso em que a chave sozinha não os distingue. Custa uma chamada a mais por lançamento, uma vez por execução e não por item.
- **`envio_em_curso` virou recuperação, e não só recusa.** Os números enviados vão para o disco antes do POST. Na retomada, quem responde se o envio entrou é a própria cotação: os itens estão lá — casa os ids e segue; não está nada lá — o POST não entrou, a marca cai e o envio recomeça. Só o caso ambíguo (a leitura falha, ou traz parte da lista, ou traz coisa que não reconcilia) para o ciclo, porque aí reenviar duplicaria a lista inteira num registro oficial. Recusa do próprio servidor (4xx, inclusive o 401 do token vencido, que é o caso normal aqui) apaga a marca: ali nada entrou e reenviar é o certo.
- **título e NUP ganharam marca própria** (`basicas_gravadas`), separada do id. O id vai para o disco assim que a cotação nasce; sem a marca, uma queda entre o POST e o PUT deixaria para sempre no registro do governo um rascunho sem título e sem o NUP que o liga ao processo.
- **`docs/apis_governo.md` §5** registra a forma dessas respostas e diz que elas vêm do contrato, não de escrita observada.

**Files:**
- Modify: `skills/licitacao-publica/scripts/pesquisa_compras.py`
- Test: `tests/test_pesquisa_ciclo.py` (criar)

- [ ] **Step 1: Write the failing tests**

Crie `tests/test_pesquisa_ciclo.py`. O cabeçalho e o dublê `SessaoFalsa` são compartilhados pelas Tasks 8, 9 e 10 — o `baixar` do dublê é da Task 10, e `valida` lê a propriedade `segundos` (em vez do atributo) para que a Task 9 possa derivar um dublê cujo token vence no meio da execução:

```python
"""
test_pesquisa_ciclo.py — a orquestração do ciclo MCP -> cotação -> MCP.

Nenhum teste toca a rede: a sessão é um dublê que registra as chamadas e
devolve respostas no mesmo formato do cliente real
({"status", "corpo", "erro"}).

O POST que lança os itens não devolve id nenhum (só
`{"mensagemPesquisaCompras": ...}`), então quase todo teste daqui precisa
também da leitura de volta — é dela que os ids vêm.
"""
import pytest

import pesquisa_compras as pc


class SessaoFalsa:
    """
    Dublê da Sessao: registra chamadas e responde por rota.

    A chave da rota é um trecho do caminho ("/v1/cotacoes") ou um trecho
    precedido do método ("GET /v1/itens-cotacao/cotacao/"), necessário porque o
    GET e o POST dos itens moram no mesmo caminho e respondem coisas
    diferentes. Vence a chave mais LONGA que casa, e não a primeira declarada:
    "/v1/cotacoes" também está dentro de "/v1/cotacoes/777/informacoes-basicas",
    e nenhum teste deveria depender da ordem em que escreveu o dicionário.

    O valor pode ser uma lista de respostas, servidas uma por chamada, na
    ordem — é como se escreve uma cotação que muda entre uma leitura e outra.
    Esgotada a lista, a última resposta se repete.
    """

    def __init__(self, respostas=None, segundos=600):
        self.chamadas = []
        self.baixados = []
        self.respostas = respostas or {}
        self._servidas = {}
        self._segundos = segundos

    @property
    def segundos(self):
        return self._segundos

    def valida(self, folga=30):
        # lê a propriedade, como a Sessao real: é o que permite a um dublê
        # derivado fazer o token vencer no meio da execução
        return self.segundos > folga

    def pedir(self, caminho, metodo="GET", params=None, corpo=None, base=None):
        self.chamadas.append((metodo, caminho, corpo))
        alvo = "%s %s" % (metodo, caminho)
        casam = [c for c in self.respostas
                 if (c in alvo if " " in c else c in caminho)]
        if not casam:
            return {"status": 200, "corpo": {}, "erro": None}
        chave = max(casam, key=len)
        resposta = self.respostas[chave]
        if isinstance(resposta, list):
            servidas = self._servidas.get(chave, 0)
            self._servidas[chave] = servidas + 1
            return resposta[min(servidas, len(resposta) - 1)]
        return resposta

    def get(self, c, params=None):
        return self.pedir(c, "GET", params=params)

    def post(self, c, corpo, params=None):
        return self.pedir(c, "POST", params=params, corpo=corpo)

    def put(self, c, corpo, params=None):
        return self.pedir(c, "PUT", params=params, corpo=corpo)

    def baixar(self, caminho, params=None):
        # os params do download ficam à parte: `chamadas` só guarda o corpo, e
        # `detalhado` é obrigatório no contrato do relatório em PDF
        self.baixados.append((caminho, params))
        return self.pedir(caminho, "GET", params=params)

    def compor_fonte(self, id_fonte, compor):
        return self.put("/v1/itens-cotacao-fonte/%s" % id_fonte, bool(compor))

    def itens_da_cotacao(self, id_cotacao, pagina=0, tamanho=50):
        return self.get("/v1/itens-cotacao/cotacao/%s" % id_cotacao,
                        {"page": pagina, "size": tamanho})


GET_ITENS = "GET /v1/itens-cotacao/cotacao/"
POST_ITENS = "POST /v1/itens-cotacao/cotacao/"

# o que o backend responde ao POST: uma mensagem, nenhum id
ACEITO = {"status": 201, "corpo": {"mensagemPesquisaCompras": "itens incluídos"},
          "erro": None}


def _pagina(itens, total=None, paginas=1):
    """Uma página do Spring, como `PageItemCotacaoListaRepresentation`."""
    return {"status": 200,
            "corpo": {"content": list(itens),
                      "totalElements": len(itens) if total is None else total,
                      "totalPages": paginas,
                      "number": 0,
                      "size": 100},
            "erro": None}


VAZIA = _pagina([])


def _na_cotacao(id_item, descricao, codigo, quantidade):
    """Um item como a cotação o devolve (`ItemCotacaoListaRepresentation`)."""
    return {"idItemCotacao": id_item, "idCotacao": 777, "descricao": descricao,
            "codigo": codigo, "quantidade": quantidade, "tipo": "M",
            "media": None, "mediana": None, "fontesCotacao": []}


PARAFUSO = _na_cotacao(11, "Parafuso sextavado M6", 150413, 100)
PORCA = _na_cotacao(12, "Porca sextavada M6", None, 50)


def _itens():
    return [
        {"num": 1, "desc_tr": "Parafuso sextavado M6", "desc_pedido": "parafuso",
         "un": "UN", "qtd": 100, "un_otm": None, "qtd_otm": None,
         "preco_web": 1.25, "loja": "XYZ", "link": "https://l.com/1",
         "data_web": "18/09/2026", "catmat": "150413", "alvo": 1.63},
        {"num": 2, "desc_tr": "Porca sextavada M6", "desc_pedido": "porca",
         "un": "UN", "qtd": 50, "un_otm": None, "qtd_otm": None,
         "preco_web": 0.80, "loja": "XYZ", "link": "https://l.com/2",
         "data_web": "18/09/2026", "catmat": None, "alvo": 1.04},
    ]


def _razao_com_cotacao(tmp_path, id_cotacao=777):
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.dados["id_cotacao"] = id_cotacao
    razao.dados["basicas_gravadas"] = True
    return razao


def _reabrir(tmp_path):
    """O --continuar é outro processo: o razão vem do disco, não da memória."""
    return pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")


def _posts(sessao):
    return [c for c in sessao.chamadas if c[0] == "POST"]


def _gets(sessao):
    return [c for c in sessao.chamadas if c[0] == "GET"]


# ------------------------------------------------------------ criar a cotação

def test_criar_cotacao_grava_o_id_no_razao(tmp_path):
    """Sem o id no razão não há retomada: é ele que amarra o razão à cotação."""
    sessao = SessaoFalsa({"/v1/cotacoes": {"status": 201, "corpo": {"idCotacao": 777},
                                           "erro": None}})
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    pc.criar_cotacao(sessao, razao, {"objeto": "carpintaria", "nup": "63000.1/2026"})
    assert razao.dados["id_cotacao"] == 777


def test_criar_cotacao_e_idempotente(tmp_path):
    """Rodar --continuar não pode abrir uma segunda cotação vazia no sistema."""
    sessao = SessaoFalsa({"/v1/cotacoes": {"status": 201, "corpo": {"idCotacao": 777},
                                           "erro": None}})
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    pc.criar_cotacao(sessao, razao, {"objeto": "x", "nup": "y"})
    antes = len(sessao.chamadas)
    assert antes, "a primeira chamada tem que ter falado com o sistema"
    retomado = _reabrir(tmp_path)
    pc.criar_cotacao(sessao, retomado, {"objeto": "x", "nup": "y"})
    assert len(sessao.chamadas) == antes
    assert retomado.dados["id_cotacao"] == 777


def test_criar_cotacao_manda_titulo_e_nup(tmp_path):
    """O NUP é o que liga a cotação ao processo; sem ele ninguém a reencontra."""
    sessao = SessaoFalsa({"/v1/cotacoes": {"status": 201, "corpo": {"idCotacao": 7},
                                           "erro": None}})
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    pc.criar_cotacao(sessao, razao, {"objeto": "carpintaria",
                                     "nup": "63000.000001/2026-11"})
    basicas = [c for c in sessao.chamadas if "informacoes-basicas" in c[1]]
    assert basicas and basicas[0][0] == "PUT"
    assert "carpintaria" in basicas[0][2]["titulo"]
    assert "63000.000001/2026-11" in basicas[0][2]["observacao"]


def test_criar_cotacao_retoma_as_informacoes_basicas(tmp_path):
    """
    Queda entre criar a cotação e gravar título e NUP: o --continuar tem que
    terminar o serviço.

    Só o id no razão não basta como marca de 'pronto' — com ele, a retomada
    devolveria o id e iria embora, e o registro do governo ficaria para sempre
    com um rascunho sem título nem NUP. E não pode abrir outra cotação.
    """
    sessao = SessaoFalsa({"/v1/cotacoes": {"status": 201, "corpo": {"idCotacao": 777},
                                           "erro": None},
                          "informacoes-basicas": {"status": 500, "corpo": None,
                                                  "erro": "Server Error"}})
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    with pytest.raises(pc.ErroDoCompras):
        pc.criar_cotacao(sessao, razao, {"objeto": "x", "nup": "63000.1/2026"})
    assert razao.dados["id_cotacao"] == 777

    sessao.respostas["informacoes-basicas"] = {"status": 200, "corpo": {}, "erro": None}
    pc.criar_cotacao(sessao, _reabrir(tmp_path), {"objeto": "x", "nup": "63000.1/2026"})
    assert len(_posts(sessao)) == 1
    assert len([c for c in sessao.chamadas if "informacoes-basicas" in c[1]]) == 2


def test_falha_ao_criar_cotacao_vira_erro_com_o_status(tmp_path):
    """Erro do backend para o ciclo com o status à vista, em vez de seguir sem id."""
    sessao = SessaoFalsa({"/v1/cotacoes": {"status": 500, "corpo": None,
                                           "erro": "Server Error"}})
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.criar_cotacao(sessao, razao, {"objeto": "x", "nup": "y"})
    assert "500" in str(e.value)


# ------------------------------------------------------------ lançar os itens

def test_lancar_itens_guarda_um_id_por_item(tmp_path):
    """
    O id do item é o endereço de tudo o que vem depois: CATMAT, fontes, mediana.

    Ele não vem do POST — que só devolve uma mensagem — e sim da leitura de
    volta, casada com o que foi enviado.
    """
    sessao = SessaoFalsa({POST_ITENS: ACEITO,
                          GET_ITENS: [VAZIA, _pagina([PARAFUSO, PORCA])]})
    razao = _razao_com_cotacao(tmp_path)
    pc.lancar_itens(sessao, razao, _itens())
    assert razao.item(1)["id_item"] == 11
    assert razao.item(2)["id_item"] == 12
    assert razao.concluiu(1, "itens") and razao.concluiu(2, "itens")


def test_lancar_itens_e_uma_chamada_so(tmp_path):
    """O POST recebe array: um item por chamada multiplicaria o custo do token."""
    sessao = SessaoFalsa({POST_ITENS: ACEITO,
                          GET_ITENS: [VAZIA, _pagina([PARAFUSO, PORCA])]})
    razao = _razao_com_cotacao(tmp_path)
    pc.lancar_itens(sessao, razao, _itens())
    assert len(_posts(sessao)) == 1
    assert isinstance(_posts(sessao)[0][2], list) and len(_posts(sessao)[0][2]) == 2


def test_lancar_itens_e_idempotente(tmp_path):
    """Retomar não pode acrescentar a lista inteira de novo à mesma cotação."""
    sessao = SessaoFalsa({POST_ITENS: ACEITO,
                          GET_ITENS: [VAZIA, _pagina([PARAFUSO, PORCA])]})
    razao = _razao_com_cotacao(tmp_path)
    pc.lancar_itens(sessao, razao, _itens())
    antes = len(sessao.chamadas)
    assert len(_posts(sessao)) == 1, "o primeiro lançamento tem que ter mandado o POST"
    pc.lancar_itens(sessao, _reabrir(tmp_path), _itens())
    assert len(sessao.chamadas) == antes, "nada a fazer não fala com o sistema"


def test_leitura_de_volta_com_menos_itens_e_erro(tmp_path):
    """
    Casar id com item exige que todo item enviado reapareça. Faltando um, o
    ciclo não sabe se ele não entrou ou se entrou com outra cara — e seguir
    poria a mediana de um item na linha do outro no MCP aprovado.
    """
    sessao = SessaoFalsa({POST_ITENS: ACEITO, GET_ITENS: [VAZIA, _pagina([PARAFUSO])]})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.lancar_itens(sessao, razao, _itens())
    assert "item(ns) 2" in str(e.value)
    assert not razao.item(1)["id_item"] and not razao.item(2)["id_item"]


def test_item_sem_id_na_leitura_de_volta_e_erro(tmp_path):
    """
    Item reconhecido mas sem idItemCotacao: o razão o marcaria como lançado sem
    endereço, o --continuar o pularia e o CATMAT dele iria para
    /v1/itens-cotacao/None. Nada é gravado: meia lista de ids é pior que nenhuma.
    """
    sem_id = dict(PORCA)
    sem_id.pop("idItemCotacao")
    sessao = SessaoFalsa({POST_ITENS: ACEITO,
                          GET_ITENS: [VAZIA, _pagina([PARAFUSO, sem_id])]})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.lancar_itens(sessao, razao, _itens())
    assert "item 2" in str(e.value)
    assert not razao.item(1)["id_item"] and not razao.item(2)["id_item"]


def test_leitura_de_volta_segue_a_paginacao(tmp_path):
    """
    A leitura de volta é página do Spring. Parar na página 0 de uma cotação de
    duas faria o item da segunda parecer não ter entrado, e o ciclo o
    reenviaria — item duplicado no registro do governo.
    """
    sessao = SessaoFalsa({POST_ITENS: ACEITO,
                          GET_ITENS: [VAZIA,
                                      _pagina([PARAFUSO], total=2, paginas=2),
                                      _pagina([PORCA], total=2, paginas=2)]})
    razao = _razao_com_cotacao(tmp_path)
    pc.lancar_itens(sessao, razao, _itens())
    assert razao.item(1)["id_item"] == 11 and razao.item(2)["id_item"] == 12
    # 1 leitura antes do POST + 2 páginas depois
    assert len(_gets(sessao)) == 3


def test_leitura_de_volta_incompleta_e_erro(tmp_path):
    """
    O servidor diz ter mais itens do que entregou: reconciliar contra uma lista
    que se sabe incompleta é fabricar a conclusão de que o resto não entrou.
    """
    sessao = SessaoFalsa({POST_ITENS: ACEITO,
                          GET_ITENS: [VAZIA,
                                      _pagina([PARAFUSO, PORCA], total=9, paginas=1)]})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.lancar_itens(sessao, razao, _itens())
    assert "9" in str(e.value)


def test_itens_que_ja_estavam_na_cotacao_nao_sao_reclamados(tmp_path):
    """
    O usuário monta cotações à mão: a que o ciclo recebe pode não estar vazia.

    Aqui o item alheio tem descrição, CATMAT e quantidade IGUAIS aos do item 1
    do MCP — a chave sozinha não os distingue. Só a leitura feita antes do POST
    separa um do outro; sem ela, o ciclo reclamaria o id alheio e escreveria a
    mediana dele na planilha aprovada.
    """
    alheio = _na_cotacao(9, "Parafuso sextavado M6", 150413, 100)
    sessao = SessaoFalsa({POST_ITENS: ACEITO,
                          GET_ITENS: [_pagina([alheio]),
                                      _pagina([alheio, PARAFUSO, PORCA])]})
    razao = _razao_com_cotacao(tmp_path)
    pc.lancar_itens(sessao, razao, _itens())
    assert razao.item(1)["id_item"] == 11, "o id 9 é de item que não é nosso"
    assert razao.item(2)["id_item"] == 12


def _itens_gemeos():
    """Duas linhas do MCP com a mesma descrição, CATMAT e quantidade."""
    dois = _itens()
    dois[1]["desc_tr"] = dois[0]["desc_tr"]
    dois[1]["catmat"] = dois[0]["catmat"]
    dois[1]["qtd"] = dois[0]["qtd"]
    return dois


def test_descricoes_repetidas_casam_em_grupo(tmp_path):
    """
    `validar_mcp` não proíbe duas linhas iguais, e o mesmo material em duas
    embalagens é pedido legítimo. Com a mesma chave dos dois lados e contagem
    igual, cada um fica com um id — os corpos são idênticos, então qualquer
    ordem dentro do grupo dá o mesmo resultado, e o que não pode é ficar sem id.
    """
    gemeo = _na_cotacao(12, "Parafuso sextavado M6", 150413, 100)
    sessao = SessaoFalsa({POST_ITENS: ACEITO,
                          GET_ITENS: [VAZIA, _pagina([PARAFUSO, gemeo])]})
    razao = _razao_com_cotacao(tmp_path)
    pc.lancar_itens(sessao, razao, _itens_gemeos())
    assert {razao.item(1)["id_item"], razao.item(2)["id_item"]} == {11, 12}


def test_grupo_repetido_incompleto_e_erro(tmp_path):
    """
    Duas linhas iguais enviadas e uma só na cotação: não há como saber qual das
    duas entrou. Adivinhar poria a mediana na linha errada do MCP; o ciclo para
    nomeando as duas.
    """
    sessao = SessaoFalsa({POST_ITENS: ACEITO, GET_ITENS: [VAZIA, _pagina([PARAFUSO])]})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.lancar_itens(sessao, razao, _itens_gemeos())
    assert "item(ns) 1, 2" in str(e.value)
    assert not razao.item(1)["id_item"] and not razao.item(2)["id_item"]


def test_recusa_do_backend_nao_trava_o_reenvio(tmp_path):
    """
    400/401 é o backend respondendo que NÃO aceitou — nada entrou na cotação, e
    o token vencido no meio do lançamento é o caso normal deste script.

    Tratar essa recusa como envio de resultado incerto mandaria o usuário
    conferir a tela e recomeçar à mão a cada token vencido; o certo é reenviar.
    """
    sessao = SessaoFalsa({POST_ITENS: {"status": 401, "corpo": None,
                                       "erro": "Unauthorized"},
                          GET_ITENS: VAZIA})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.lancar_itens(sessao, razao, _itens())
    assert "401" in str(e.value)

    sessao.respostas[POST_ITENS] = ACEITO
    sessao.respostas[GET_ITENS] = [VAZIA, _pagina([PARAFUSO, PORCA])]
    retomado = _reabrir(tmp_path)
    pc.lancar_itens(sessao, retomado, _itens())
    assert retomado.item(1)["id_item"] == 11 and retomado.item(2)["id_item"] == 12


# --------------------------------------------------- retomada com marca posta

def test_retomada_encontra_os_itens_que_ja_entraram(tmp_path):
    """
    O POST entrou e a leitura de volta caiu logo depois: o razão ficou com a
    marca do envio e sem id nenhum.

    A cotação no servidor é quem responde. Encontrando lá o que foi enviado, a
    retomada casa os ids e segue — sem mandar o POST de novo, que duplicaria a
    lista inteira no registro do governo. É para esta pergunta que a marca é
    gravada antes do envio.
    """
    sessao = SessaoFalsa({POST_ITENS: ACEITO,
                          GET_ITENS: [VAZIA,
                                      {"status": 502, "corpo": None,
                                       "erro": "Bad Gateway"},
                                      _pagina([PARAFUSO, PORCA])]})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras):
        pc.lancar_itens(sessao, razao, _itens())

    retomado = _reabrir(tmp_path)
    assert retomado.dados["envio_em_curso"] == [1, 2]
    pc.lancar_itens(sessao, retomado, _itens())
    assert retomado.item(1)["id_item"] == 11 and retomado.item(2)["id_item"] == 12
    assert not retomado.dados["envio_em_curso"]
    assert len(_posts(sessao)) == 1, "o POST não pode ser repetido"


def test_retomada_sem_nada_na_cotacao_reenvia(tmp_path):
    """
    Queda de transporte no POST (status 0): não se sabe se ele entrou, e a
    marca fica.

    A leitura de volta desempata. Cotação sem nada do que foi enviado significa
    que o POST não chegou a entrar, e aí reenviar é o certo — travar o ciclo
    pedindo conferência manual seria castigar o usuário por uma queda de rede.
    """
    sessao = SessaoFalsa({POST_ITENS: [{"status": 0, "corpo": None,
                                        "erro": "timed out"}, ACEITO],
                          GET_ITENS: [VAZIA, VAZIA, VAZIA,
                                      _pagina([PARAFUSO, PORCA])]})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras):
        pc.lancar_itens(sessao, razao, _itens())
    assert _reabrir(tmp_path).dados["envio_em_curso"] == [1, 2]

    retomado = _reabrir(tmp_path)
    pc.lancar_itens(sessao, retomado, _itens())
    assert retomado.item(1)["id_item"] == 11 and retomado.item(2)["id_item"] == 12
    assert len(_posts(sessao)) == 2, "o envio que não entrou tem que ser refeito"


def test_retomada_ambigua_nao_reenvia(tmp_path):
    """
    A cotação tem parte do que foi enviado: ou o resto não entrou, ou entrou
    diferente. Reenviar duplicaria o que já está lá.

    Este é o caso que continua sendo recusa: o ciclo para, nomeia o item e
    manda conferir na tela. E continua parando nas execuções seguintes, em vez
    de tentar de novo até dar certo.
    """
    sessao = SessaoFalsa({POST_ITENS: ACEITO, GET_ITENS: [VAZIA, _pagina([PARAFUSO])]})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras):
        pc.lancar_itens(sessao, razao, _itens())
    depois_do_envio = len(_posts(sessao))

    retomado = _reabrir(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.lancar_itens(sessao, retomado, _itens())
    assert len(_posts(sessao)) == depois_do_envio, "não pode mandar o POST de novo"
    assert "777" in str(e.value)
    assert not retomado.item(1)["id_item"] and not retomado.item(2)["id_item"]


def test_retomada_com_leitura_fora_do_ar_nao_reenvia(tmp_path):
    """
    A leitura de volta é o que responde se o envio entrou; sem ela não há
    resposta. O ciclo para com o erro da leitura em vez de chutar — chutar aqui
    é duplicar a lista numa cotação oficial.
    """
    sessao = SessaoFalsa({POST_ITENS: ACEITO,
                          GET_ITENS: [VAZIA, {"status": 500, "corpo": None,
                                              "erro": "Server Error"}]})
    razao = _razao_com_cotacao(tmp_path)
    with pytest.raises(pc.ErroDoCompras):
        pc.lancar_itens(sessao, razao, _itens())

    retomado = _reabrir(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.lancar_itens(sessao, retomado, _itens())
    assert len(_posts(sessao)) == 1
    assert "500" in str(e.value)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_ciclo.py -q`
Expected: todas falham com `AttributeError: module 'pesquisa_compras' has no attribute 'criar_cotacao'`.

- [ ] **Step 3: Write the implementation**

Acrescente ao fim de `pesquisa_compras.py`, depois da seção da composição:

```python
# ---------------------------------------------------------------- ida

TAMANHO_PAGINA = 100
LIMITE_PAGINAS = 500   # trava de laço: cotação nenhuma tem 50 mil itens


class ErroDoCompras(Exception):
    """O backend do Compras.gov recusou uma escrita."""


def _ok(resposta):
    return 200 <= resposta["status"] < 300


def _recusou(resposta):
    """
    O servidor respondeu e disse não (4xx): nada entrou, e reenviar é seguro.

    Não é o mesmo que 5xx ou status 0 (falha de transporte), onde a escrita
    pode ter sido gravada antes de a resposta se perder.
    """
    return 400 <= resposta["status"] < 500


def _falhou(rotulo, resposta):
    return ErroDoCompras("%s: HTTP %s %s" % (rotulo, resposta["status"],
                                             resposta.get("erro") or ""))


def _id_da_resposta(corpo, chave):
    """O backend às vezes devolve o objeto, às vezes só o id."""
    if isinstance(corpo, dict):
        return corpo.get(chave) or corpo.get("id")
    if isinstance(corpo, int):
        return corpo
    return None


def _gravar_basicas(sessao, razao, id_cotacao, processo):
    """
    Título e NUP da cotação, com marca própria no razão.

    A marca é separada do id de propósito: o id é gravado assim que a cotação
    nasce, e sem a marca uma retomada depois de o PUT falhar veria o id, daria
    o serviço por feito e deixaria para sempre no registro do governo um
    rascunho sem título e sem o NUP que o liga ao processo.
    """
    basicas = {"titulo": _corta("Pesquisa de preços - %s"
                                % (processo.get("objeto") or "processo"), 100),
               "observacao": _corta("NUP %s" % (processo.get("nup") or "-"), 500)}
    r = sessao.put("/v1/cotacoes/%s/informacoes-basicas" % id_cotacao, basicas)
    if not _ok(r):
        raise _falhou("gravar informações básicas", r)
    razao.dados["basicas_gravadas"] = True
    razao.salvar()


def criar_cotacao(sessao, razao, processo):
    """
    Cria a cotação e grava o título e o NUP. Idempotente pelo razão: com id
    já gravado, não abre uma segunda cotação vazia no sistema do governo.

    O id vai para o disco antes do PUT das informações básicas, e não depois:
    entre o POST e o salvamento existe uma janela em que uma queda perderia o
    número de uma cotação que já existe na conta do usuário, e o --continuar
    abriria outra.
    """
    id_cotacao = razao.dados.get("id_cotacao")
    if not id_cotacao:
        r = sessao.post("/v1/cotacoes", None)
        if not _ok(r):
            raise _falhou("criar cotação", r)
        id_cotacao = _id_da_resposta(r["corpo"], "idCotacao")
        if not id_cotacao:
            raise ErroDoCompras("cotação criada sem id na resposta: %r" % (r["corpo"],))
        razao.dados["id_cotacao"] = id_cotacao
        razao.salvar()
    if not razao.dados.get("basicas_gravadas"):
        _gravar_basicas(sessao, razao, id_cotacao, processo)
    return id_cotacao


# ------------------------------------------------- leitura de volta dos itens

def itens_lancados(sessao, id_cotacao, tamanho=TAMANHO_PAGINA):
    """
    Todos os itens que a cotação tem agora, seguindo a paginação até o fim.

    `POST /v1/itens-cotacao/cotacao/{id}` devolve `PesquisaComprasRepresentation`
    — só uma mensagem, sem id nenhum. Os ids dos itens só existem aqui, na
    leitura de volta, e é por isso que esta função é parte do caminho de
    escrita e não uma conveniência de consulta.

    A resposta é página do Spring: reconciliar contra a página 0 de uma cotação
    de três páginas faria os itens das outras duas parecerem não ter entrado, e
    o ciclo os reenviaria. O laço vai até `totalElements`/`totalPages` e confere
    a contagem no fim — ler menos do que o servidor diz existir é erro, não
    resultado parcial.
    """
    coletados = []
    pagina = 0
    total = None
    while True:
        r = sessao.itens_da_cotacao(id_cotacao, pagina, tamanho)
        if not _ok(r):
            raise _falhou("ler os itens da cotação %s" % id_cotacao, r)
        corpo = r["corpo"] if isinstance(r["corpo"], dict) else {}
        conteudo = corpo.get("content")
        conteudo = conteudo if isinstance(conteudo, list) else []
        coletados.extend(conteudo)
        if isinstance(corpo.get("totalElements"), int):
            total = corpo["totalElements"]
        paginas = corpo.get("totalPages")
        pagina += 1
        if not conteudo:
            break
        if total is not None:
            if len(coletados) >= total:
                break
        elif isinstance(paginas, int):
            if pagina >= paginas:
                break
        elif len(conteudo) < tamanho:
            break
        if pagina >= LIMITE_PAGINAS:
            raise ErroDoCompras(
                "a leitura dos itens da cotação %s passou de %d páginas: o "
                "servidor não está sinalizando o fim da lista"
                % (id_cotacao, LIMITE_PAGINAS))
    if total is not None and len(coletados) != total:
        raise ErroDoCompras(
            "a cotação %s diz ter %s itens e a leitura trouxe %d: sem a lista "
            "inteira não dá para saber o que entrou"
            % (id_cotacao, total, len(coletados)))
    return coletados


def _chave(descricao, codigo, quantidade):
    """
    Chave de reconciliação: descrição, CATMAT e quantidade, do jeito que foram
    enviados.

    Compara-se contra o corpo montado por `corpos_dos_itens`, e não contra a
    linha do MCP: quem foi para o sistema foi o corpo, já cortado no limite do
    contrato, e é ele que tem que reaparecer na leitura de volta.
    """
    texto = descricao.strip() if isinstance(descricao, str) else descricao
    return (texto, codigo, quantidade)


def _chave_enviada(corpo):
    return _chave(corpo.get("descricao"), corpo.get("codigo"), corpo.get("quantidade"))


def _chave_devolvida(item):
    return _chave(item.get("descricao"), item.get("codigo"), item.get("quantidade"))


def conciliar_itens(numeros, corpos, devolvidos):
    """
    Casa os itens enviados com os que a cotação passou a ter.

    Devolve `({num: id_item}, [problema])` e não levanta: a retomada precisa
    distinguir "não entrou nada" (reenviar é seguro) de "entrou e não bate"
    (ninguém reenvia).

    Duas linhas do MCP podem ter a mesma descrição — `validar_mcp` não proíbe,
    e o mesmo material em duas embalagens é pedido legítimo. Por isso a chave
    agrupa em vez de exigir unicidade: com N enviados e N devolvidos na mesma
    chave, casa-se pela ordem dentro do grupo, e qualquer permutação aí dá o
    mesmo resultado porque os corpos são idênticos. Com contagens diferentes
    ninguém adivinha qual é qual: o grupo inteiro vira problema, nomeando os
    itens. Errar aqui é pôr a mediana de um item na linha de outro no MCP
    aprovado — o mesmo estrago que a contagem cega faria.
    """
    enviados = {}
    for num, corpo in zip(numeros, corpos):
        enviados.setdefault(_chave_enviada(corpo), []).append(num)
    achados = {}
    for item in devolvidos:
        achados.setdefault(_chave_devolvida(item), []).append(item)
    pares, problemas = {}, []
    for chave, nums in sorted(enviados.items(), key=lambda par: par[1][0]):
        lote = achados.get(chave, [])
        if len(lote) != len(nums):
            problemas.append(
                "item(ns) %s: %d enviado(s) com descrição %r, CATMAT %r e "
                "quantidade %r, e a cotação tem %d assim"
                % (", ".join(str(n) for n in nums), len(nums),
                   chave[0], chave[1], chave[2], len(lote)))
            continue
        for num, item in zip(nums, lote):
            id_item = _id_da_resposta(item, "idItemCotacao")
            if not id_item:
                problemas.append("item %s: a cotação devolveu esse item sem "
                                 "idItemCotacao" % num)
                continue
            pares[num] = id_item
    return pares, problemas


# ------------------------------------------------------- lançamento dos itens

def _limpar_marca(razao):
    razao.dados["envio_em_curso"] = []
    razao.dados["ids_previos"] = []
    razao.salvar()


def _nao_bateu(razao, numeros, problemas):
    return ErroDoCompras(
        "a cotação %s não bate com os itens %s que este ciclo enviou: %s. O "
        "POST não devolve id nenhum — eles vêm da leitura de volta —, então "
        "sem reconciliar não dá para saber qual id é de qual item, e reenviar "
        "duplicaria a lista no registro do governo. Abra a cotação no "
        "Compras.gov, apague os itens que entraram e recomece a cotação"
        % (razao.dados.get("id_cotacao"), ", ".join(str(n) for n in numeros),
           "; ".join(problemas) or "a leitura de volta não trouxe todos"))


def _itens_novos(sessao, razao, id_cotacao):
    """
    O que há na cotação e não estava antes do envio.

    A cotação pode não estar vazia quando o ciclo começa: hoje o usuário as
    monta à mão. Item que já estava lá não é deste ciclo, e reclamá-lo poria no
    MCP a mediana de um item que ninguém pediu — pior ainda quando o item
    alheio tem descrição, CATMAT e quantidade iguais aos de uma linha nossa,
    caso em que a chave sozinha não os distingue. Por isso se lê a cotação
    ANTES do POST também, e os ids vistos ali ficam no razão: o custo é uma
    chamada a mais por lançamento, uma vez por execução e não por item.
    """
    previos = set(razao.dados.get("ids_previos") or ())
    return [i for i in itens_lancados(sessao, id_cotacao)
            if _id_da_resposta(i, "idItemCotacao") not in previos]


def _recuperar_envio(sessao, razao, itens, em_curso):
    """
    Retomada com marca de envio: quem diz se os itens entraram é a cotação.

    A marca é gravada antes do POST justamente para esta pergunta sobreviver à
    queda. Com ela, a leitura de volta responde: os itens estão lá — casa os
    ids e segue; não está nada lá — o POST não chegou a entrar, a marca cai e
    o envio recomeça. Só o caso ambíguo (a leitura falha, ou traz parte da
    lista, ou traz coisa que não reconcilia) para o ciclo, porque aí reenviar
    pode duplicar a lista inteira numa cotação oficial.
    """
    por_num = {i["num"]: i for i in itens}
    ausentes = [n for n in em_curso if n not in por_num]
    if ausentes:
        raise ErroDoCompras(
            "o razão diz que os itens %s foram enviados à cotação %s, e eles "
            "não estão mais no MCP: não dá para reconciliar o que não se sabe "
            "o que era" % (", ".join(str(n) for n in ausentes),
                           razao.dados.get("id_cotacao")))
    numeros = sorted(em_curso)
    corpos = corpos_dos_itens([por_num[n] for n in numeros])
    novos = _itens_novos(sessao, razao, razao.dados["id_cotacao"])
    if not novos:
        # o POST não chegou a entrar: reenviar é seguro, e é o que se espera
        _limpar_marca(razao)
        return
    pares, problemas = conciliar_itens(numeros, corpos, novos)
    if problemas or len(pares) != len(numeros):
        raise _nao_bateu(razao, numeros, problemas)
    for num, id_item in pares.items():
        razao.marcar(num, id_item=id_item, etapa="itens")
    _limpar_marca(razao)


def lancar_itens(sessao, razao, itens):
    """
    Manda a lista inteira do MCP numa chamada e descobre os ids relendo a
    cotação. Idempotente: item que já tem id no razão não é relançado.

    `POST /v1/itens-cotacao/cotacao/{id}` responde só
    `{"mensagemPesquisaCompras": ...}` — nenhum id, nenhuma ordem. Os ids vêm
    de `GET /v1/itens-cotacao/cotacao/{id}`, e casam com o que foi enviado pela
    tripla (descrição, CATMAT, quantidade), que é exatamente o que se mandou.
    Casar errado aqui poria o CATMAT, as fontes e a mediana de um item na linha
    de outro do MCP aprovado, então o que não reconcilia para o ciclo.

    Os números enviados e os ids que a cotação já tinha vão para o razão ANTES
    do POST. Isso é o que faz a retomada conseguir responder se o envio entrou,
    em vez de só se recusar a repeti-lo.

    O corpo de cada item já foi conferido contra o contrato em
    `corpos_dos_itens`, que nomeia o item de onde veio cada reclamação — aqui
    só existe o array, e conferir de novo daria um erro que ninguém sabe onde
    consertar.
    """
    em_curso = razao.dados.get("envio_em_curso")
    if em_curso:
        _recuperar_envio(sessao, razao, itens, em_curso)
    pendentes = [i for i in sorted(itens, key=lambda i: i["num"])
                 if not razao.item(i["num"])["id_item"]]
    if not pendentes:
        return
    numeros = [i["num"] for i in pendentes]
    corpos = corpos_dos_itens(pendentes)
    id_cotacao = razao.dados["id_cotacao"]
    razao.dados["ids_previos"] = [_id_da_resposta(i, "idItemCotacao")
                                  for i in itens_lancados(sessao, id_cotacao)]
    razao.dados["envio_em_curso"] = numeros
    razao.salvar()
    r = sessao.post("/v1/itens-cotacao/cotacao/%s" % id_cotacao, corpos)
    if not _ok(r):
        if _recusou(r):
            _limpar_marca(razao)
        raise _falhou("lançar itens", r)
    pares, problemas = conciliar_itens(numeros, corpos,
                                       _itens_novos(sessao, razao, id_cotacao))
    if problemas or len(pares) != len(numeros):
        raise _nao_bateu(razao, numeros, problemas)
    for num, id_item in pares.items():
        razao.marcar(num, id_item=id_item, etapa="itens")
    _limpar_marca(razao)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_ciclo.py -q`
Expected: 20 passed.

Depois, a suíte inteira a partir da raiz do repo: `python3 -m pytest -q` → 516 passed, 7 skipped.

- [ ] **Step 5: Verify by mutation**

Uma de cada vez, desfazendo em seguida:

| mutação | teste que tem que falhar |
|---|---|
| em `criar_cotacao`, `id_cotacao = razao.dados.get("id_cotacao")` → `id_cotacao = None` | `test_criar_cotacao_e_idempotente`, `test_criar_cotacao_retoma_as_informacoes_basicas` (e, na Task 9, `test_continuar_nao_refaz_o_que_ja_foi_feito`) |
| `if not razao.dados.get("basicas_gravadas"):` → `if False:` | `test_criar_cotacao_manda_titulo_e_nup` e `test_criar_cotacao_retoma_as_informacoes_basicas` |
| em `_gravar_basicas`, `razao.dados["basicas_gravadas"] = True` → `= False` | `test_criar_cotacao_e_idempotente` |
| apagar o `razao.salvar()` que vem logo depois de `razao.dados["id_cotacao"] = id_cotacao` | `test_criar_cotacao_retoma_as_informacoes_basicas` |
| em `criar_cotacao`, `if not _ok(r): raise _falhou("criar cotação", r)` → `if False:` | `test_falha_ao_criar_cotacao_vira_erro_com_o_status` |
| em `itens_lancados`, `if total is not None and len(coletados) != total:` → `if False and ...` | `test_leitura_de_volta_incompleta_e_erro` |
| em `itens_lancados`, trocar `if len(coletados) >= total: break` por `break` (parar na página 0) | `test_leitura_de_volta_segue_a_paginacao` |
| em `itens_lancados`, `if not _ok(r): raise _falhou("ler os itens ...")` → `if False:` | `test_retomada_com_leitura_fora_do_ar_nao_reenvia` |
| em `conciliar_itens`, `if len(lote) != len(nums):` → `if False:` | `test_leitura_de_volta_com_menos_itens_e_erro` e `test_grupo_repetido_incompleto_e_erro` |
| em `conciliar_itens`, `id_item = _id_da_resposta(item, "idItemCotacao")` → `... or 1` | `test_item_sem_id_na_leitura_de_volta_e_erro` |
| em `_itens_novos`, `previos = set(razao.dados.get("ids_previos") or ())` → `previos = set()` | `test_itens_que_ja_estavam_na_cotacao_nao_sao_reclamados` |
| em `lancar_itens`, `razao.dados["envio_em_curso"] = numeros` → `= []` | `test_retomada_encontra_os_itens_que_ja_entraram`, `test_retomada_sem_nada_na_cotacao_reenvia` e `test_retomada_ambigua_nao_reenvia` |
| em `lancar_itens`, `if _recusou(r):` → `if False:` | `test_recusa_do_backend_nao_trava_o_reenvio` |
| em `_recuperar_envio`, `if not novos:` → `if False:` | `test_retomada_sem_nada_na_cotacao_reenvia` |
| em `_recuperar_envio`, `if problemas or len(pares) != len(numeros):` → `if False:` | `test_retomada_ambigua_nao_reenvia` |
| tirar o filtro de `pendentes` (`if not razao.item(i["num"])["id_item"]`) | `test_lancar_itens_e_idempotente`, `test_retomada_encontra_os_itens_que_ja_entraram` |
| trocar o POST único por um POST por item (`for _c in corpos: sessao.post(..., [_c])`) | `test_lancar_itens_e_uma_chamada_so` (e mais quatro da retomada) |

A mutação do POST item a item derruba cinco testes de uma vez: é o sinal de que a chamada única não é economia, e sim o que a reconciliação e a marca de envio pressupõem.

- [ ] **Step 6: Commit**

```bash
cd /home/luc/DEV_Licita
git add skills/licitacao-publica/scripts/pesquisa_compras.py tests/test_pesquisa_ciclo.py docs/apis_governo.md
git commit -m "etapa 3: o POST dos itens não devolve id — os ids vêm da leitura de volta"
```

---

### Task 8: CATMAT candidato, busca de fontes e composição aplicada

Esta seção foi **regerada a partir do código commitado** (`36b93ba`). Os desvios do plano original:

- **a busca de fontes é paginada.** `GET /v1/itens-cotacao-fonte/item-cotacao/{id}` devolve `PageItemCotacaoFonteRepresentation`, página do Spring, e não array nu. Parar na página 0 comporia a mediana sobre parte dos preços do item — e é essa mediana que vira preço de referência no MCP aprovado e nos documentos do processo. A chamada é montada aqui, e não por `Sessao.fontes_do_item`, porque aquele atalho não passa `page`/`size`.
- **a conta é sempre das fontes que o candidato aceito trouxe.** Ninguém confirmou ainda se trocar o CATMAT apaga as fontes já buscadas do item (é a primeira das perguntas em aberto, em `docs/apis_governo.md`). O código foi escrito para que a resposta não importe: o que sobrou de candidato recusado sai da composição pelo checkbox "Compor" (`PUT /v1/itens-cotacao-fonte/{idFonte}` com booleano puro, reversível e sem justificativa — não a exclusão lógica, que exige motivo). Se a troca apagar, não sobra nada e nenhuma chamada é feita; se não apagar, preço de outro artigo não entra na mediana oficial.
- **recusa que não seja 404 na troca do código para o ciclo.** 404 é o backend dizendo que aquele código não serve para este item: o candidato cai e o próximo é tentado. Qualquer outra recusa — 401 do token vencido, 400, 5xx, queda de transporte — para. Tratá-las como "candidato ruim" faria o ciclo percorrer todos calado e gravar que nenhum CATMAT serve para o item: conclusão falsa que vai para o MCP aprovado como célula vazia e que o `--continuar` nem tentaria de novo.
- **o corpo do PUT de CATMAT é um array vazio `[]`.** Três fontes discordam sobre essa rota, e a escolha foi deliberada: o OpenAPI (`docs/serpro_pesqpreco_openapi.json`) a descreve como consulta ao catálogo, com `requestBody` `required: true` de `BuscaItemCatalogoUnidadeCommand`; `docs/apis_governo.md`, escrito a partir de observação do frontend ao vivo, a registra como a troca de CATMAT do item; e dois scripts antigos do repo a usam dos dois jeitos — `srp_main.py` chama sem corpo e só registra aviso quando ela reclama, `fase1_carpintaria_precos.py` manda o próprio item relido. O array vazio é o corpo válido que não restringe unidade nenhuma, e satisfaz o `required: true`. Se o backend o recusar, a recusa **para o ciclo** em vez de virar "nenhum CATMAT serve": é o primeiro uso real que resolve a divergência, e ele tem que ser barulhento. A terceira pergunta em aberto é exatamente essa.
- **o razão guarda dois códigos por item:** `catmat`, o aceito (`None` quando nenhum serviu), e `catmat_no_sistema`, o que de fato ficou no item lá. Eles divergem quando nada serviu — o item continua com o último código que o backend aceitou —, e quem revisar o rascunho precisa saber disso.
- **`delta_pct` vai para o razão** na composição aplicada. `aviso` só marca a descida a 2 fontes; o item cujos preços nunca alcançam o alvo volta com a composição inteira e sem aviso nenhum, e quem o denuncia é o Δ%.

**Files:**
- Modify: `skills/licitacao-publica/scripts/pesquisa_compras.py`
- Test: `tests/test_pesquisa_ciclo.py` (acrescentar ao fim)

- [ ] **Step 1: Write the failing tests**

Acrescente ao fim de `tests/test_pesquisa_ciclo.py`:

```python
# ------------------------------------------------------------------ item a item

GET_FONTES = "GET /v1/itens-cotacao-fonte/item-cotacao/"
POST_BUSCA = "POST /v1/itens-cotacao-fonte-compra/item-cotacao/"
PUT_CATMAT = "PUT /v1/itens-cotacao/11/"
PUT_COMPOR = "PUT /v1/itens-cotacao-fonte/"


def _linhas_fonte(*precos, inicio=900, compoe=True):
    """Fontes como o backend as devolve (`ItemCotacaoFonteRepresentation`)."""
    return [{"idItemCotacaoFonte": inicio + i, "precoUnitario": p,
             "compoeConsolidacao": compoe} for i, p in enumerate(precos)]


def _pagina_fontes(linhas, total=None, paginas=1):
    """
    Uma página de fontes do item.

    O contrato devolve `PageItemCotacaoFonteRepresentation` — página do Spring,
    não array nu: é o que `fase1_carpintaria_precos.py` e `srp_main.py` já leem
    do sistema real (`?page=&size=&sort=precoUnitario,asc` → `content`).
    """
    return {"status": 200,
            "corpo": {"content": list(linhas),
                      "totalElements": len(linhas) if total is None else total,
                      "totalPages": paginas, "number": 0, "size": 100},
            "erro": None}


def _item_parafuso(catmat="150413", alvo=1.6):
    return {"num": 1, "catmat": catmat, "desc_tr": "Parafuso M6",
            "desc_pedido": "parafuso", "alvo": alvo}


def _razao_no_item(tmp_path, etapa="itens"):
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.marcar(1, id_item=11, etapa=etapa)
    return razao


def _desligadas(sessao):
    return [c[1].rsplit("/", 1)[-1]
            for c in sessao.chamadas if c[0] == "PUT" and c[2] is False]


def _ligadas(sessao):
    return [c[1].rsplit("/", 1)[-1]
            for c in sessao.chamadas if c[0] == "PUT" and c[2] is True]


# ------------------------------------------------------- candidatos de CATMAT

def test_candidatos_comecam_pelo_catmat_do_mcp():
    """O CATMAT que o usuário já pôs na planilha é a primeira hipótese."""
    assert pc.candidatos_catmat(_item_parafuso(),
                                sugerir=lambda d: ["999999"])[0] == "150413"


def test_candidatos_seguem_com_as_sugestoes_sem_repetir():
    """
    Repetir o código do MCP na lista gastaria duas chamadas para testar duas
    vezes a mesma hipótese, dentro de uma janela de 10 min.
    """
    assert pc.candidatos_catmat(
        _item_parafuso(), sugerir=lambda d: ["150413", "222"]) == ["150413", "222"]


def test_item_sem_catmat_usa_so_as_sugestoes():
    """Item sem CATMAT é lícito no MCP: quem propõe o código é a pesquisa."""
    assert pc.candidatos_catmat(_item_parafuso(catmat=None),
                                sugerir=lambda d: ["222", "333"]) == ["222", "333"]


def test_candidatos_leem_o_dicionario_do_sugerir_catmat():
    """
    `precos_abertos.sugerir_catmat` devolve [{'catmat', 'descricao', ...}] — é a
    chave 'catmat' que traz o código. Lendo a chave errada, o candidato viraria
    a string 'None', o backend recusaria todos e o item sairia sem CATMAT sem
    que ninguém entendesse por quê.
    """
    sugeridos = [{"catmat": "222", "descricao": "PARAFUSO", "n_contratacoes": 9}]
    assert pc.candidatos_catmat(_item_parafuso(catmat=None),
                                sugerir=lambda d: sugeridos) == ["222"]


def test_candidatos_param_no_maximo_quatro():
    """
    Cada candidato custa três chamadas e o token vive 600 s. Testar a lista
    inteira do sugeridor gastaria a janela num item só.
    """
    muitos = [str(1000 + i) for i in range(8)]
    assert len(pc.candidatos_catmat(_item_parafuso(catmat=None),
                                    sugerir=lambda d: muitos)) == pc.MAX_CANDIDATOS


def test_candidato_serve_quando_ha_preco_na_faixa_do_alvo():
    """Preço perto do alvo é sinal de que o código nomeia o artigo certo."""
    assert pc.candidato_serve([{"id": 1, "preco": 1.5}], alvo=1.6) is True


def test_candidato_nao_serve_com_tudo_fora_da_faixa():
    """Preço 60x o alvo é outro item; aceitar isso arruína a mediana."""
    assert pc.candidato_serve([{"id": 1, "preco": 99.0}], alvo=1.6) is False


def test_candidato_sem_alvo_nao_serve():
    """
    Sem preço-alvo não há critério de faixa. Dar o candidato por bom seria
    aceitar qualquer preço, e é a mediana dele que volta para o MCP aprovado.
    """
    assert pc.candidato_serve([{"id": 1, "preco": 1.5}], alvo=None) is False
    assert pc.candidato_serve([{"id": 1, "preco": 1.5}], alvo=0) is False


# --------------------------------------------------------- busca das fontes

def test_aplicar_catmat_e_buscar_fontes_grava_o_escolhido(tmp_path):
    """
    O código é testado no próprio item: trocá-lo é uma chamada, e assim não se
    cria nem se exclui item para experimentar. O que ficou tem que ficar no
    razão — é ele que volta para a planilha.
    """
    sessao = SessaoFalsa({GET_FONTES: _pagina_fontes(_linhas_fonte(1.4, 1.6, 1.8))})
    razao = _razao_no_item(tmp_path)
    fontes = pc.buscar_fontes_do_item(sessao, razao, _item_parafuso(), filtro={},
                                      sugerir=lambda d: [])
    assert razao.item(1)["catmat"] == "150413"
    # o contrato exige corpo nesta rota; o array vazio de
    # BuscaItemCatalogoUnidadeCommand é o corpo válido que não restringe unidade
    assert [(c[1], c[2]) for c in sessao.chamadas if c[0] == "PUT"] == \
        [("/v1/itens-cotacao/11/150413/M", [])]
    assert len(fontes) == 3
    assert razao.concluiu(1, "fontes")


def test_fontes_trazem_o_estado_do_checkbox_compor(tmp_path):
    """
    `compoeConsolidacao` é o estado atual do checkbox "Compor". Sem lê-lo,
    `aplicar_composicao` não sabe o que já está certo e chamaria o backend para
    cada fonte — chamada à toa gasta a janela de 10 min do token.
    """
    linhas = _linhas_fonte(1.5) + _linhas_fonte(1.6, inicio=901, compoe=False)
    sessao = SessaoFalsa({GET_FONTES: _pagina_fontes(linhas)})
    fontes = pc.buscar_fontes_do_item(sessao, _razao_no_item(tmp_path),
                                      _item_parafuso(), filtro={}, sugerir=lambda d: [])
    assert [f["compoe"] for f in fontes] == [True, False]


def test_busca_de_fontes_segue_a_paginacao(tmp_path):
    """
    A lista de fontes é página do Spring. Parar na página 0 comporia a mediana
    sobre parte dos preços do item — e é essa mediana que vira preço de
    referência no MCP aprovado e nos documentos do processo.
    """
    sessao = SessaoFalsa({GET_FONTES: [
        _pagina_fontes(_linhas_fonte(1.5), total=2, paginas=2),
        _pagina_fontes(_linhas_fonte(1.6, inicio=901), total=2, paginas=2)]})
    fontes = pc.buscar_fontes_do_item(sessao, _razao_no_item(tmp_path),
                                      _item_parafuso(), filtro={}, sugerir=lambda d: [])
    assert [f["id"] for f in fontes] == [900, 901]
    assert len(_gets(sessao)) == 2


def test_leitura_de_fontes_incompleta_e_erro(tmp_path):
    """
    O servidor diz ter 9 fontes, entrega 2 e não tem mais nenhuma na página
    seguinte: compor sobre o que chegou é fabricar a mediana a partir de meia
    lista, e ela vira o preço de referência do processo.
    """
    sessao = SessaoFalsa({GET_FONTES: [
        _pagina_fontes(_linhas_fonte(1.5, 1.6), total=9, paginas=5),
        _pagina_fontes([], total=9, paginas=5)]})
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.buscar_fontes_do_item(sessao, _razao_no_item(tmp_path), _item_parafuso(),
                                 filtro={}, sugerir=lambda d: [])
    assert "9" in str(e.value)


def test_candidato_ruim_e_descartado_e_o_proximo_e_tentado(tmp_path):
    """
    CATMAT que nomeia outro artigo traz o preço daquele artigo. Fica-se com o
    primeiro código cujos preços caem na faixa do alvo, e o item termina com
    ele — não com o que trouxe preço qualquer.
    """
    sessao = SessaoFalsa({GET_FONTES: [
        _pagina_fontes(_linhas_fonte(99.0)),
        _pagina_fontes(_linhas_fonte(1.5, 1.6, inicio=950))]})
    razao = _razao_no_item(tmp_path)
    fontes = pc.buscar_fontes_do_item(sessao, razao, _item_parafuso(), filtro={},
                                      sugerir=lambda d: ["777777"])
    assert razao.item(1)["catmat"] == "777777"
    assert razao.item(1)["candidatos_testados"] == ["150413", "777777"]
    assert [c[1] for c in sessao.chamadas if PUT_CATMAT[4:] in c[1]] == \
        ["/v1/itens-cotacao/11/150413/M", "/v1/itens-cotacao/11/777777/M"]
    assert len(fontes) == 2


def test_fontes_do_candidato_anterior_nao_entram_na_conta(tmp_path):
    """
    Ninguém confirmou ainda se trocar o CATMAT apaga as fontes já buscadas. Se
    não apagar, os preços do candidato recusado continuariam na lista do item: a
    composição sairia de uma pilha acumulada, e preços de outro artigo entrariam
    na mediana oficial — que é justamente o que a recusa existe para impedir.

    A conta é sempre das fontes que o candidato aceito trouxe, e o que sobrou de
    candidato anterior sai da composição pelo checkbox "Compor".
    """
    velhas = _linhas_fonte(99.0)
    novas = _linhas_fonte(1.5, 1.6, inicio=950)
    sessao = SessaoFalsa({GET_FONTES: [_pagina_fontes(velhas),
                                       _pagina_fontes(velhas + novas)]})
    fontes = pc.buscar_fontes_do_item(sessao, _razao_no_item(tmp_path),
                                      _item_parafuso(), filtro={},
                                      sugerir=lambda d: ["777777"])
    assert [f["id"] for f in fontes] == [950, 951]
    assert _desligadas(sessao) == ["900"]


def test_nenhum_candidato_serve_deixa_o_item_sem_catmat(tmp_path):
    """
    Nenhum código trouxe preço da faixa: o item fica sem CATMAT no razão, para
    que uma pessoa o resolva. E os preços que a busca trouxe saem da composição
    — deixá-los ligados poria no registro oficial a mediana de outro artigo.
    """
    sessao = SessaoFalsa({GET_FONTES: _pagina_fontes(_linhas_fonte(500.0))})
    razao = _razao_no_item(tmp_path)
    fontes = pc.buscar_fontes_do_item(sessao, razao, _item_parafuso(), filtro={},
                                      sugerir=lambda d: [])
    assert fontes == []
    assert razao.item(1)["catmat"] is None
    assert razao.item(1)["catmat_no_sistema"] == "150413"
    assert _desligadas(sessao) == ["900"]


def test_retomada_nao_herda_as_fontes_da_tentativa_anterior(tmp_path):
    """
    Uma execução anterior parou depois de buscar compras e antes de gravar o
    razão: as fontes que ela trouxe ficaram no item, e não se sabe de qual
    candidato eram. Contá-las como do primeiro candidato desta execução
    aprovaria um código pelos preços que outro trouxe.

    O razão diz que houve tentativa anterior (`candidatos_testados` preenchido);
    é só nesse caso que se paga a leitura a mais para separar o que já estava lá.
    """
    velhas = _linhas_fonte(1.5)      # na faixa do alvo, mas não é desta busca
    sessao = SessaoFalsa({GET_FONTES: _pagina_fontes(velhas)})
    razao = _razao_no_item(tmp_path)
    razao.marcar(1, candidatos_testados=["150413"])
    fontes = pc.buscar_fontes_do_item(sessao, razao, _item_parafuso(), filtro={},
                                      sugerir=lambda d: [])
    assert fontes == []
    assert razao.item(1)["catmat"] is None


def test_item_sem_tentativa_anterior_nao_paga_leitura_a_mais(tmp_path):
    """
    O caminho normal é o item recém-lançado, sem fonte nenhuma. Ler o item antes
    de trocar o CATMAT custaria uma chamada por item dentro de uma janela de
    10 min, para responder o que o razão já responde.
    """
    sessao = SessaoFalsa({GET_FONTES: _pagina_fontes(_linhas_fonte(1.5, 1.6))})
    pc.buscar_fontes_do_item(sessao, _razao_no_item(tmp_path), _item_parafuso(),
                             filtro={}, sugerir=lambda d: [])
    assert len(_gets(sessao)) == 1


def test_catmat_desconhecido_e_so_o_candidato_descartado(tmp_path):
    """
    404 é o backend dizendo que aquele código não serve para o item. É recusa do
    candidato, não do ciclo: passa-se ao próximo sem gastar a busca de compras.
    """
    sessao = SessaoFalsa({"PUT /v1/itens-cotacao/11/150413/":
                          {"status": 404, "corpo": None, "erro": "Not Found"},
                          GET_FONTES: _pagina_fontes(_linhas_fonte(1.5, 1.6))})
    razao = _razao_no_item(tmp_path)
    fontes = pc.buscar_fontes_do_item(sessao, razao, _item_parafuso(), filtro={},
                                      sugerir=lambda d: ["777777"])
    assert razao.item(1)["catmat"] == "777777"
    assert len(fontes) == 2
    assert len(_posts(sessao)) == 1, "o candidato recusado não chega a buscar compras"


def test_erro_na_troca_de_catmat_para_o_ciclo(tmp_path):
    """
    Token vencido no meio do item responde 401 à troca do código — e este script
    é interrompido assim como regra. Tratar a recusa como "candidato ruim" faria
    o ciclo descartar todos calado e gravar no razão que nenhum CATMAT serve:
    mentira que vai para o MCP aprovado como célula vazia, e que o --continuar
    nem tentaria de novo, porque a etapa estaria dada por cumprida.
    """
    sessao = SessaoFalsa({PUT_CATMAT: {"status": 401, "corpo": None,
                                       "erro": "Unauthorized"}})
    razao = _razao_no_item(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.buscar_fontes_do_item(sessao, razao, _item_parafuso(), filtro={},
                                 sugerir=lambda d: ["777777"])
    assert "401" in str(e.value)
    assert not razao.concluiu(1, "fontes")


def test_falha_na_busca_de_compras_para_o_ciclo(tmp_path):
    """
    A busca de compras é o que traz os preços. Se ela falhar, a lista vazia não
    quer dizer "candidato ruim" — quer dizer que não se sabe. Seguir em frente
    descartaria um código bom e deixaria o item sem CATMAT por erro de rede.

    A tentativa já está no disco quando isso acontece: o item continua pendente,
    e a próxima execução sabe que as fontes que estiverem lá podem ser desta.
    """
    sessao = SessaoFalsa({POST_BUSCA: {"status": 500, "corpo": None,
                                       "erro": "Server Error"}})
    razao = _razao_no_item(tmp_path)
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.buscar_fontes_do_item(sessao, razao, _item_parafuso(), filtro={},
                                 sugerir=lambda d: [])
    assert "500" in str(e.value)
    assert not razao.concluiu(1, "fontes")
    disco = _reabrir(tmp_path)
    assert disco.item(1)["candidatos_testados"] == ["150413"]
    assert disco.item(1)["catmat_no_sistema"] == "150413"


def test_busca_sem_id_do_item_nao_vai_para_a_rede(tmp_path):
    """
    Sem idItemCotacao a troca de CATMAT iria para /v1/itens-cotacao/None: o
    ciclo escreveria em endereço nenhum e leria fontes de item nenhum.
    """
    sessao = SessaoFalsa()
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    with pytest.raises(pc.ErroDoCompras):
        pc.buscar_fontes_do_item(sessao, razao, _item_parafuso(), filtro={},
                                 sugerir=lambda d: [])
    assert sessao.chamadas == []


# ----------------------------------------------------------- composição aplicada

def _fontes_da_composicao():
    return [{"id": 901, "preco": 1.6}, {"id": 902, "preco": 1.7},
            {"id": 903, "preco": 400.0}, {"id": 904, "preco": 500.0}]


def test_aplicar_composicao_desliga_so_as_fontes_de_fora(tmp_path):
    """
    Tirar preço da composição é o checkbox "Compor", reversível — não a exclusão
    lógica, que exige motivo. Só sai o que a escolha deixou de fora.
    """
    sessao = SessaoFalsa()
    razao = _razao_no_item(tmp_path, etapa="manual")
    resultado = pc.aplicar_composicao(sessao, razao, 1, _fontes_da_composicao(),
                                      alvo=1.6)
    assert _desligadas(sessao) == ["904"]
    assert resultado["mediana"] == 1.7
    assert razao.item(1)["composicao"] == resultado["dentro"] == [901, 902, 903]
    assert razao.concluiu(1, "composto")


def test_aplicar_composicao_nao_mexe_no_que_ja_esta_certo(tmp_path):
    """Chamada à toa gasta a janela de 10 min do token."""
    sessao = SessaoFalsa()
    razao = _razao_no_item(tmp_path, etapa="manual")
    fontes = [{"id": 901, "preco": 1.5}, {"id": 902, "preco": 1.6},
              {"id": 903, "preco": 1.7}]
    pc.aplicar_composicao(sessao, razao, 1, fontes, alvo=1.6)
    assert [c for c in sessao.chamadas if c[0] == "PUT"] == []


def test_aplicar_composicao_religa_fonte_que_ficou_de_fora(tmp_path):
    """
    Numa retomada, a execução anterior pode ter desligado fontes testando outro
    candidato. Se a escolhida continuar desligada, a mediana do sistema não é a
    que o razão grava — e é a do razão que vai para o MCP aprovado.
    """
    sessao = SessaoFalsa()
    razao = _razao_no_item(tmp_path, etapa="manual")
    fontes = [{"id": 901, "preco": 1.5, "compoe": False},
              {"id": 902, "preco": 1.6, "compoe": True},
              {"id": 903, "preco": 1.7, "compoe": True}]
    pc.aplicar_composicao(sessao, razao, 1, fontes, alvo=1.6)
    assert _ligadas(sessao) == ["901"]
    assert _desligadas(sessao) == []


def test_aplicar_composicao_guarda_o_delta_para_quem_revisa(tmp_path):
    """
    Item cujos preços não alcançam o alvo volta com a composição inteira e SEM
    aviso — `aviso` só marca a descida a 2 fontes. O que denuncia o item é o
    `delta_pct`: ele tem que voltar na resposta e ficar no razão, senão o item
    passa calado e sua mediana entra no MCP aprovado como preço de referência.
    """
    sessao = SessaoFalsa()
    razao = _razao_no_item(tmp_path, etapa="manual")
    fontes = [{"id": 901, "preco": 1.0}, {"id": 902, "preco": 2.0},
              {"id": 903, "preco": 3.0}]
    resultado = pc.aplicar_composicao(sessao, razao, 1, fontes, alvo=100.0)
    assert resultado["aviso"] is None
    assert resultado["delta_pct"] == -98.0
    assert razao.item(1)["delta_pct"] == -98.0
    assert razao.item(1)["composicao"] == [901, 902, 903]


def test_sem_fontes_nao_ha_composicao_a_aplicar(tmp_path):
    """
    Item sem fonte nenhuma não tem o que compor. Marcá-lo como composto o daria
    por resolvido, e o --continuar o pularia para sempre.
    """
    sessao = SessaoFalsa()
    razao = _razao_no_item(tmp_path, etapa="manual")
    assert pc.aplicar_composicao(sessao, razao, 1, [], alvo=1.6) is None
    assert sessao.chamadas == []
    assert not razao.concluiu(1, "composto")


def test_falha_ao_desligar_fonte_para_o_ciclo(tmp_path):
    """
    O razão não pode registrar composição que o sistema do governo não tem: a
    mediana gravada iria para o MCP aprovado como preço de referência de uma
    composição que ninguém aplicou.
    """
    sessao = SessaoFalsa({PUT_COMPOR: {"status": 500, "corpo": None,
                                       "erro": "Server Error"}})
    razao = _razao_no_item(tmp_path, etapa="manual")
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.aplicar_composicao(sessao, razao, 1, _fontes_da_composicao(), alvo=1.6)
    assert "500" in str(e.value)
    assert not razao.concluiu(1, "composto")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_ciclo.py -q`
Expected: 27 falhas novas, com `AttributeError: module 'pesquisa_compras' has no attribute 'candidatos_catmat'`. Os 20 testes da Task 7 continuam passando.

- [ ] **Step 3: Write the implementation**

Acrescente ao fim de `pesquisa_compras.py`:

```python
# ---------------------------------------------------------------- item a item

MARGEM_FAIXA = 3.0   # mesma faixa de precos_abertos.compor_mediana
MAX_CANDIDATOS = 4


def _codigo_sugerido(candidato):
    """
    O código dentro de um candidato do sugeridor.

    `precos_abertos.sugerir_catmat` devolve [{'catmat', 'descricao', 'pdm', ...}]
    — é 'catmat' que traz o código. 'codigo' fica aceito porque é o nome que o
    contrato da cotação usa para o mesmo número, e um sugeridor injetado pode
    falar essa língua. Lendo a chave errada o candidato viraria a string 'None',
    o backend recusaria todos e o item sairia sem CATMAT sem explicação.
    """
    if isinstance(candidato, dict):
        bruto = candidato.get("catmat") or candidato.get("codigo")
    else:
        bruto = candidato
    return "" if bruto is None else str(bruto).strip()


def candidatos_catmat(item, sugerir=None):
    """
    CATMAT a testar, em ordem: o que o usuário já pôs no MCP primeiro, depois
    os sugeridos pela descrição. Sem repetição e no máximo MAX_CANDIDATOS — o
    token dura 10 min e cada candidato custa três chamadas.
    """
    sugerir = sugerir or pa.sugerir_catmat
    ordem = []
    if str(item.get("catmat") or "").strip():
        ordem.append(str(item["catmat"]).strip())
    for candidato in (sugerir(item.get("desc_tr") or item.get("desc_pedido") or "")
                      or []):
        codigo = _codigo_sugerido(candidato)
        if codigo and codigo not in ordem:
            ordem.append(codigo)
    return ordem[:MAX_CANDIDATOS]


def candidato_serve(fontes, alvo, margem=MARGEM_FAIXA):
    """
    O candidato presta se pelo menos um preço cai na faixa do alvo. Fora da
    faixa é outro item: aceitar isso "acerta" o alvo com preço que não
    representa o que se compra, e essa mediana volta para o MCP aprovado como
    preço de referência do processo.

    Alvo ausente ou não positivo não é critério nenhum: sem ele todo candidato
    passaria, que é o contrário do que esta função existe para fazer. É a mesma
    pré-condição de `escolher_composicao`.
    """
    if not fontes or alvo is None or alvo <= 0:
        return False
    return any(alvo / margem <= f["preco"] <= alvo * margem for f in fontes)


def _fontes_normalizadas(linhas):
    """
    [{'id', 'preco', 'compoe'}] a partir das linhas de fonte do item.

    'compoe' é o estado atual do checkbox "Compor": com ele, `aplicar_composicao`
    só chama o backend para o que precisa mudar. Campo ausente ou nulo vale
    True, que é como a fonte recém-buscada entra na tela — assumir o contrário
    faria o ciclo religar uma a uma fontes que já estavam ligadas.
    """
    saida = []
    for linha in linhas:
        preco = linha.get("precoUnitario")
        id_fonte = linha.get("idItemCotacaoFonte")
        if preco is None or id_fonte is None:
            continue
        compoe = linha.get("compoeConsolidacao")
        saida.append({"id": id_fonte, "preco": float(preco),
                      "compoe": True if compoe is None else bool(compoe)})
    return saida


def fontes_do_item(sessao, id_item, tamanho=TAMANHO_PAGINA):
    """
    Todas as fontes do item, seguindo a paginação até o fim.

    `GET /v1/itens-cotacao-fonte/item-cotacao/{id}` devolve
    `PageItemCotacaoFonteRepresentation` — página do Spring, não array nu. Parar
    na página 0 comporia a mediana sobre parte dos preços do item, e é essa
    mediana que vira preço de referência no MCP aprovado e nos documentos do
    processo: o mesmo erro que `itens_lancados` evita do outro lado do ciclo.

    A chamada é montada aqui, e não por `Sessao.fontes_do_item`, porque aquele
    atalho não passa page/size. Ler menos do que o servidor diz existir é erro,
    não resultado parcial.
    """
    coletadas = []
    pagina = 0
    total = None
    while True:
        r = sessao.get("/v1/itens-cotacao-fonte/item-cotacao/%s" % id_item,
                       {"page": pagina, "size": tamanho})
        if not _ok(r):
            raise _falhou("ler as fontes do item %s" % id_item, r)
        corpo = r["corpo"] if isinstance(r["corpo"], dict) else {}
        conteudo = corpo.get("content")
        conteudo = conteudo if isinstance(conteudo, list) else []
        coletadas.extend(conteudo)
        if isinstance(corpo.get("totalElements"), int):
            total = corpo["totalElements"]
        paginas = corpo.get("totalPages")
        pagina += 1
        if not conteudo:
            break
        if total is not None:
            if len(coletadas) >= total:
                break
        elif isinstance(paginas, int):
            if pagina >= paginas:
                break
        elif len(conteudo) < tamanho:
            break
        if pagina >= LIMITE_PAGINAS:
            raise ErroDoCompras(
                "a leitura das fontes do item %s passou de %d páginas: o "
                "servidor não está sinalizando o fim da lista"
                % (id_item, LIMITE_PAGINAS))
    if total is not None and len(coletadas) != total:
        raise ErroDoCompras(
            "o item %s diz ter %s fontes e a leitura trouxe %d: compor a "
            "mediana sobre meia lista é fabricar o preço de referência"
            % (id_item, total, len(coletadas)))
    return _fontes_normalizadas(coletadas)


def _trocar_catmat(sessao, id_item, catmat):
    """
    Põe o CATMAT candidato no próprio item; True quando o código passou.

    Trocar o código é uma chamada, então não se cria nem se exclui item para
    testar um candidato — o item só fica com o CATMAT que ficou.

    404 é o backend dizendo que aquele código não serve para este item: o
    candidato cai e o próximo é tentado. Qualquer outra recusa — 401 do token
    vencido, 400, 5xx, queda de transporte — para o ciclo. Tratá-las como
    "candidato ruim" faria percorrer todos os candidatos calado e gravar no
    razão que nenhum CATMAT serve: conclusão falsa que vai para o MCP aprovado
    como célula vazia e que o --continuar nem tentaria de novo.

    O corpo é um array vazio de `BuscaItemCatalogoUnidadeCommand`. O contrato
    exige corpo nesta rota (`required: true`) e o array vazio é o corpo válido
    que não restringe unidade nenhuma; `srp_main.py` a chama sem corpo e só
    registra aviso quando ela reclama, `fase1_carpintaria_precos.py` manda o
    próprio item relido. Se o backend recusar o array vazio, a recusa para o
    ciclo em vez de virar "nenhum CATMAT serve" — é o primeiro uso real que
    resolve a divergência, e ele tem que ser barulhento.
    """
    r = sessao.put("/v1/itens-cotacao/%s/%s/%s" % (id_item, catmat, TIPO_MATERIAL),
                   [])
    if _ok(r):
        return True
    if r["status"] == 404:
        return False
    raise _falhou("aplicar o CATMAT %s ao item %s" % (catmat, id_item), r)


def _tirar_da_composicao(sessao, fontes):
    """
    Desliga o que sobrou de candidato anterior.

    Ninguém confirmou ainda se trocar o CATMAT apaga as fontes já buscadas. Se
    não apagar, os preços do candidato recusado continuariam compondo a mediana
    oficial do item — preços de outro artigo, que é o que a recusa existe para
    impedir. Se apagar, não sobra nada e nenhuma chamada é feita.

    É o toggle "Compor", reversível e sem justificativa; não a exclusão lógica.
    """
    for f in fontes:
        if not f["compoe"]:
            continue
        r = sessao.compor_fonte(f["id"], False)
        if not _ok(r):
            raise _falhou("tirar da composição a fonte %s" % f["id"], r)
        f["compoe"] = False


def buscar_fontes_do_item(sessao, razao, item, filtro, sugerir=None):
    """
    Testa os candidatos de CATMAT no próprio item e devolve as fontes do
    primeiro que traz preço na faixa do alvo. Nenhum servindo, devolve [] e o
    item fica sem CATMAT no razão, para que uma pessoa o resolva.

    A conta é sempre das fontes que AQUELE candidato trouxe: o que já estava na
    lista antes dele fica de fora do julgamento e sai da composição. Assim a
    mediana não se forma sobre uma pilha acumulada entre candidatos, apague a
    troca de código as fontes anteriores ou não.

    O razão guarda dois códigos: `catmat`, o aceito (None quando nenhum serviu),
    e `catmat_no_sistema`, o que de fato ficou no item lá. Eles divergem quando
    nada serviu — o item continua com o último código que o backend aceitou, e
    quem revisar o rascunho precisa saber disso.

    Item sem preço-alvo não tem critério de faixa: nenhum candidato passa, e ele
    cai na mesma trilha do item que precisa de gente.
    """
    num = item["num"]
    id_item = razao.item(num)["id_item"]
    if not id_item:
        raise ErroDoCompras(
            "o item %s não tem idItemCotacao no razão: a troca de CATMAT iria "
            "para /v1/itens-cotacao/None e a busca não teria onde entrar" % num)
    vistas = {}
    if razao.item(num)["candidatos_testados"]:
        # execução anterior parou no meio da busca deste item: as fontes que já
        # estão lá são dela, e entrariam na conta do primeiro candidato desta
        vistas = {f["id"]: f for f in fontes_do_item(sessao, id_item)}
    testados = []
    # razão gravado por versão anterior não tem a chave: a leitura é com .get()
    no_sistema = razao.item(num).get("catmat_no_sistema")
    for catmat in candidatos_catmat(item, sugerir):
        testados.append(catmat)
        if not _trocar_catmat(sessao, id_item, catmat):
            continue
        no_sistema = catmat
        # o registro da tentativa vai para o disco ANTES da busca: se o ciclo
        # cair aqui, é ele que faz a próxima execução separar as fontes desta
        # tentativa das do seu próprio primeiro candidato. A etapa não avança,
        # então o item continua pendente
        razao.marcar(num, candidatos_testados=list(testados),
                     catmat_no_sistema=no_sistema)
        razao.salvar()
        r = sessao.post("/v1/itens-cotacao-fonte-compra/item-cotacao/%s" % id_item,
                        filtro or {})
        if not _ok(r):
            raise _falhou("buscar as compras do item %s com o CATMAT %s"
                          % (num, catmat), r)
        atuais = fontes_do_item(sessao, id_item)
        novas = [f for f in atuais if f["id"] not in vistas]
        for f in atuais:
            vistas.setdefault(f["id"], f)
        if candidato_serve(novas, item.get("alvo")):
            aceitas = {f["id"] for f in novas}
            _tirar_da_composicao(sessao, [f for f in vistas.values()
                                          if f["id"] not in aceitas])
            razao.marcar(num, catmat=catmat, catmat_no_sistema=no_sistema,
                         candidatos_testados=list(testados), etapa="fontes")
            razao.salvar()
            return novas
    _tirar_da_composicao(sessao, list(vistas.values()))
    razao.marcar(num, catmat=None, catmat_no_sistema=no_sistema,
                 candidatos_testados=list(testados), etapa="fontes")
    razao.salvar()
    return []


def aplicar_composicao(sessao, razao, num, fontes, alvo):
    """
    Liga/desliga fontes para que a mediana chegue perto do alvo e devolve a
    escolha — inclusive o `delta_pct`, que é o que denuncia o item cujos preços
    não alcançam o alvo: nesse caso a composição volta inteira e SEM aviso
    (`aviso` só marca a descida a 2 fontes), e sem o delta à vista o item passa
    calado. Por isso ele também fica no razão.

    Só mexe no que precisa mudar: chamada à toa gasta a janela de 10 min do
    token. Recusa do backend para o ciclo antes de marcar — razão com
    composição que o sistema do governo não tem faria a mediana de uma
    composição que ninguém aplicou virar preço de referência no MCP aprovado.
    """
    escolha = escolher_composicao(fontes, alvo)
    if not escolha:
        return None
    dentro = set(escolha["dentro"])
    for f in fontes:
        desejado = f["id"] in dentro
        if desejado == f.get("compoe", True):
            continue
        r = sessao.compor_fonte(f["id"], desejado)
        if not _ok(r):
            raise _falhou("%s a fonte %s do item %s na composição"
                          % ("ligar" if desejado else "desligar", f["id"], num), r)
        f["compoe"] = desejado
    razao.marcar(num, composicao=escolha["dentro"], mediana=escolha["mediana"],
                 delta_pct=escolha["delta_pct"], aviso=escolha["aviso"],
                 etapa="composto")
    razao.salvar()
    return escolha
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_ciclo.py -q`
Expected: 47 passed.

Depois, a suíte inteira a partir da raiz do repo: `python3 -m pytest -q` → 543 passed, 7 skipped.

- [ ] **Step 5: Verify by mutation**

Uma de cada vez, desfazendo em seguida:

| mutação | teste que tem que falhar |
|---|---|
| em `_codigo_sugerido`, `candidato.get("catmat") or candidato.get("codigo")` → só `candidato.get("codigo")` | `test_candidatos_leem_o_dicionario_do_sugerir_catmat` |
| `return ordem[:MAX_CANDIDATOS]` → `return ordem` | `test_candidatos_param_no_maximo_quatro` |
| em `candidato_serve`, `if not fontes or alvo is None or alvo <= 0:` → `if not fontes:` | `test_candidato_sem_alvo_nao_serve` |
| em `fontes_do_item`, `if total is not None and len(coletadas) != total:` → `if False and ...` | `test_leitura_de_fontes_incompleta_e_erro` |
| em `fontes_do_item`, trocar `if len(coletadas) >= total: break` por `break` (parar na página 0) | `test_busca_de_fontes_segue_a_paginacao` |
| em `_trocar_catmat`, `if r["status"] == 404:` → `if not _ok(r):` | `test_erro_na_troca_de_catmat_para_o_ciclo` |
| em `_trocar_catmat`, apagar o ramo do 404 (levantar sempre) | `test_catmat_desconhecido_e_so_o_candidato_descartado` |
| em `_trocar_catmat`, corpo `[]` → `None` | `test_aplicar_catmat_e_buscar_fontes_grava_o_escolhido` |
| em `buscar_fontes_do_item`, `novas = [f for f in atuais if f["id"] not in vistas]` → `novas = atuais` | `test_fontes_do_candidato_anterior_nao_entram_na_conta` e `test_retomada_nao_herda_as_fontes_da_tentativa_anterior` |
| `if razao.item(num)["candidatos_testados"]:` → `if False:` | `test_retomada_nao_herda_as_fontes_da_tentativa_anterior` |
| `if razao.item(num)["candidatos_testados"]:` → `if True:` | `test_item_sem_tentativa_anterior_nao_paga_leitura_a_mais` (e mais catorze, porque a leitura extra aparece na contagem de chamadas de meia suíte) |
| `id_item = razao.item(num)["id_item"]` → `... or 1` | `test_busca_sem_id_do_item_nao_vai_para_a_rede` |
| apagar o `razao.marcar(..., candidatos_testados=..., catmat_no_sistema=...)` que vai ao disco **antes** da busca | `test_falha_na_busca_de_compras_para_o_ciclo` |
| `if not _ok(r): raise _falhou("buscar as compras ...")` → `if False:` | `test_falha_na_busca_de_compras_para_o_ciclo` |
| `if candidato_serve(novas, item.get("alvo")):` → `if True:` | `test_candidato_ruim_e_descartado_e_o_proximo_e_tentado`, `test_nenhum_candidato_serve_deixa_o_item_sem_catmat` e mais três |
| em `aplicar_composicao`, `if desejado == f.get("compoe", True): continue` → `if False:` | `test_aplicar_composicao_nao_mexe_no_que_ja_esta_certo`, `test_aplicar_composicao_religa_fonte_que_ficou_de_fora` |
| em `aplicar_composicao`, `if not escolha: return None` → `if False:` | `test_sem_fontes_nao_ha_composicao_a_aplicar` |
| tirar `delta_pct=escolha["delta_pct"]` do `razao.marcar` | `test_aplicar_composicao_guarda_o_delta_para_quem_revisa` |
| `if not _ok(r): raise _falhou("%s a fonte %s do item %s na composição" ...)` → `if False:` | `test_falha_ao_desligar_fonte_para_o_ciclo` |

**Fechadas em `e315b25`.** As mutações abaixo sobreviveram à varredura de 2026-09-19 e ganharam teste depois: hoje cada uma derruba um teste quando a guarda sai. A lista fica como registro do que estava descoberto, não do que está.

**Mutações que sobreviveram**, conferidas na regeração:

- em `_fontes_normalizadas`, `"compoe": True if compoe is None else bool(compoe)` → `bool(compoe)`. O padrão "campo ausente vale True" está documentado e não tem teste: todos os dublês mandam `compoeConsolidacao` explícito.
- em `_tirar_da_composicao`, `if not f["compoe"]: continue` → `if False:`. Desligar o que já está desligado é chamada à toa dentro da janela de 600 s do token, e nenhum teste conta essas chamadas.

- [ ] **Step 6: Commit**

```bash
cd /home/luc/DEV_Licita
git add skills/licitacao-publica/scripts/pesquisa_compras.py tests/test_pesquisa_ciclo.py
git commit -m "etapa 3: candidato de CATMAT testado no próprio item e composição aplicada"
```

---

### Task 9: O ciclo completo, com token que vence no meio

Esta seção foi **regerada a partir do código commitado** (`342f3e9`). A orquestração do plano original era anterior a quase tudo o que ela orquestra; os desvios, e o motivo de cada um:

- **a sincronização acontece ANTES de levantar `SessaoAcabando`.** A interrupção é o caso normal (600 s de token, sem rota de renovação): o que já foi cotado tem que estar na planilha quando a execução termina. Adiar a escrita para o fim feliz faria o usuário recapturar o token sem sinal nenhum de progresso no MCP. Erro de verdade (`ErroDoCompras`, `McpAlterado`) continua subindo **sem** sincronizar: ali o estado do sistema do governo ficou em dúvida, e a planilha não deve afirmar nada antes de a dúvida ser resolvida — nada se perde, porque o razão guarda o que ficou pronto.
- **o item pronto numa execução anterior entra no resultado mesmo sem custar requisição.** `_resultado_do_item` lê **só do razão**, e o laço varre a lista inteira mesmo depois do ponto de parada. Sem isso, a retomada escreveria no MCP apenas o que ela própria processou, e tudo o que foi cotado antes da queda ficaria sem mediana na planilha.
- **cada etapa é guardada pelo razão porque nenhuma é idempotente sozinha.** `buscar_fontes_do_item`, repetida, testa os candidatos outra vez e trata as fontes já aceitas como sobra de tentativa anterior, desligando-as; `aplicar_composicao`, repetida sobre a lista já reduzida, cortaria mais fontes ainda.
- **a fonte manual entra na conta da mediana com o estado de "Compor" afirmado por uma chamada.** O POST devolve só o id e o contrato não diz com que estado a fonte nasce, então ela volta com `compoe=None`, que não casa com desejado nenhum: `aplicar_composicao` afirma o estado em vez de supô-lo. O sistema a conta na consolidação, e o razão tem que gravar a mediana que a cotação mostra.
- **o id da fonte manual vem em `idItemCotacaoFonteCriado`**, não em `idItemCotacaoFonte`: são schemas diferentes para escrita (`ItemCotacaoFonteManualPersistidoRepresentation`) e leitura (`ItemCotacaoFonteRepresentation`). Lendo a chave das leituras, o id volta nulo e a fonte recém-criada fica sem endereço para o PUT do "Compor".
- **o corpo da fonte manual passa pelo contrato antes do POST**, nomeando o item. `corpo_da_fonte_manual` monta, não confere, e `corpos_dos_itens` era a única montagem com essa guarda; sem ela um campo fora do contrato só apareceria como 400 do backend, sem dizer de qual linha do MCP veio.
- **`FOLGA_POR_ITEM` vai a 90 s.** O plano supunha 6 chamadas por item; hoje o item típico fica em torno de 10 e o ruim passa de 30 (até 4 candidatos × 3 chamadas, mais um PUT por fonte que sai da composição, mais a fonte manual, mais os dois PUTs do método). Errar a folga para mais custa uma retomada, que o razão resolve; errar para menos deixa meio item no registro do governo, que só uma pessoa desfaz na tela.
- **`delta_pct` chega ao resultado e vira OBS quando estoura a tolerância.** `aviso` só marca a descida a 2 fontes, e o item cujos preços não alcançam o alvo volta sem aviso nenhum. A OBS diz o que a planilha não calcula: a distância já é a coluna Δ%, então ela só vira texto quando é conclusão, e não repetição do número.
- **item que nenhum CATMAT serviu relata o código que ficou no sistema** (`catmat_no_sistema`), e é marcado `pronto` no razão para o `--continuar` não gastar de novo, em toda execução, as até 12 chamadas de uma busca cuja resposta já se sabe.
- **em `mcp_processo`, a OBS da linha passou a ser recomposta** em vez de sobrescrita — veja a Task 6, que esta task completou.

**Files:**
- Modify: `skills/licitacao-publica/scripts/pesquisa_compras.py`
- Modify: `skills/licitacao-publica/scripts/mcp_processo.py` (a recomposição da OBS, na Task 6)
- Test: `tests/test_pesquisa_ciclo.py` (acrescentar ao fim), `tests/test_mcp_sincronizar.py` (bloco "OBS da linha")

- [ ] **Step 1: Write the failing tests**

Acrescente ao fim de `tests/test_pesquisa_ciclo.py` (os testes da OBS estão na Task 6, no bloco `# --- OBS da linha` de `tests/test_mcp_sincronizar.py`):

```python
# ------------------------------------------------------------------ ciclo inteiro

POST_MANUAL = "POST /v1/itens-cotacao-fonte-manual/item-cotacao/"


def _manual(id_fonte):
    """
    O POST da fonte manual devolve `ItemCotacaoFonteManualPersistidoRepresentation`:
    o id vem em `idItemCotacaoFonteCriado`, e não em `idItemCotacaoFonte` como
    nas leituras.
    """
    return {"status": 201, "corpo": {"idItemCotacaoFonteCriado": id_fonte},
            "erro": None}


def _sugere(descricao):
    """
    O conftest deixa `sugerir_catmat` mudo. Sem candidato nenhum o item 2, que
    chega do MCP sem CATMAT, nem sairia da busca — e o ciclo seria exercitado
    com um item só.
    """
    return ["222222"]


class McpFalso:
    """
    Dublê do módulo mcp_processo: o ciclo não depende de planilha nenhuma.

    Só tem o que `rodar_ciclo` chama. Método a mais aqui é método que o dublê
    afirma existir sem ninguém exercitar.
    """

    def __init__(self, itens=None, aprovado=True):
        self.dados = {"processo": {"objeto": "carpintaria", "nup": "63000.1/2026",
                                   "status": "APROVADO"},
                      "itens": _itens() if itens is None else itens}
        self.aprovado = aprovado
        self.sincronizado = None
        self.sincronizacoes = 0

    def ler_mcp(self, caminho):
        return self.dados

    def conferir_aprovacao(self, dados):
        return (True, "") if self.aprovado else (False, "o MCP ainda não foi aprovado")

    def assinatura_itens(self, itens):
        return "assin-fixa"

    def sincronizar_pesquisa(self, caminho, resultados):
        self.sincronizado = resultados
        self.sincronizacoes += 1
        return caminho


@pytest.fixture
def mcp_falso(monkeypatch):
    falso = McpFalso()
    monkeypatch.setattr(pc, "mp", falso)
    return falso


FONTES_DO_ITEM_1 = _linhas_fonte(1.5, 1.6, 1.7)
FONTES_DO_ITEM_2 = _linhas_fonte(0.9, 1.0, 1.1, inicio=910)


def _respostas_do_ciclo(so_o_item_2=False):
    """
    Os dois itens do MCP, com fontes próprias: a lista de respostas do GET das
    fontes é servida uma por chamada, e cada item lê a sua uma vez.

    `so_o_item_2` monta a sessão de uma retomada em que o item 1 já está pronto
    e nenhuma chamada é feita por ele — sem isso o item 2 receberia, nesta
    execução, as respostas que na anterior foram do item 1.
    """
    fontes = [_pagina_fontes(FONTES_DO_ITEM_2)] if so_o_item_2 else [
        _pagina_fontes(FONTES_DO_ITEM_1), _pagina_fontes(FONTES_DO_ITEM_2)]
    return {
        "/v1/cotacoes": {"status": 201, "corpo": {"idCotacao": 777}, "erro": None},
        POST_ITENS: ACEITO,
        GET_ITENS: [VAZIA, _pagina([PARAFUSO, PORCA])],
        GET_FONTES: fontes,
        POST_MANUAL: [_manual(951)] if so_o_item_2 else [_manual(950), _manual(951)],
    }


def _sessao_do_ciclo(segundos=600, so_o_item_2=False):
    return SessaoFalsa(_respostas_do_ciclo(so_o_item_2), segundos=segundos)


class SessaoQueVence(SessaoFalsa):
    """
    Sessão cujo token vence no meio da execução: os segundos despencam assim
    que a rota-gatilho é chamada. É o caso normal deste ciclo — 600 s de token,
    sem rota de renovação.
    """

    def __init__(self, respostas, gatilho):
        super().__init__(respostas, segundos=600)
        self.gatilho = gatilho

    @property
    def segundos(self):
        return 5 if any(self.gatilho in c[1] for c in self.chamadas) else self._segundos


def _um_item(**troca):
    """Um MCP de um item só, para os casos em que o segundo item só faz ruído."""
    item = {"num": 1, "desc_tr": "Parafuso sextavado M6", "desc_pedido": "parafuso",
            "un": "UN", "qtd": 10, "un_otm": None, "qtd_otm": None,
            "preco_web": 0.80, "loja": "XYZ", "link": "https://l.com/1",
            "data_web": "18/09/2026", "catmat": "150413", "alvo": 2.5}
    item.update(troca)
    return [item]


def _sessao_de_um_item(linhas_de_fonte):
    return SessaoFalsa({
        "/v1/cotacoes": {"status": 201, "corpo": {"idCotacao": 777}, "erro": None},
        POST_ITENS: ACEITO,
        GET_ITENS: [VAZIA, _pagina([_na_cotacao(11, "Parafuso sextavado M6",
                                                150413, 10)])],
        GET_FONTES: _pagina_fontes(linhas_de_fonte),
        POST_MANUAL: _manual(950),
    })


def test_ciclo_recusa_mcp_nao_aprovado(tmp_path, monkeypatch):
    """
    A aprovação é a primeira pergunta do ciclo, antes de qualquer requisição:
    uma cotação aberta na conta do usuário a partir de um MCP não aprovado é
    escrita num registro oficial que ninguém autorizou, e não há como desfazê-la
    por aqui.
    """
    falso = McpFalso(aprovado=False)
    monkeypatch.setattr(pc, "mp", falso)
    sessao = _sessao_do_ciclo()
    with pytest.raises(pc.McpNaoAprovado):
        pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"))
    assert sessao.chamadas == []
    assert falso.sincronizado is None
    assert not pc.caminho_do_razao(tmp_path / "MCP.xlsx").exists()


def test_ciclo_completo_sincroniza_o_mcp(tmp_path, mcp_falso):
    """
    O ciclo inteiro: cria a cotação, lança os itens, acha CATMAT e fontes,
    compõe e devolve mediana e CATMAT para a planilha. Sem a sincronização no
    fim, tudo o que a pesquisa oficial produziu fica só no Compras.gov.
    """
    resumo = pc.rodar_ciclo(_sessao_do_ciclo(), str(tmp_path / "MCP.xlsx"),
                            sugerir=_sugere)
    assert resumo["id_cotacao"] == 777
    assert set(mcp_falso.sincronizado) == {1, 2}
    assert mcp_falso.sincronizado[1]["catmat"] == "150413"
    assert mcp_falso.sincronizado[1]["mediana"] == 1.55
    assert mcp_falso.sincronizado[2]["catmat"] == "222222"
    assert mcp_falso.sincronizado[2]["mediana"] == 0.95
    assert resumo["parou_em"] is None


def test_metodo_mediana_e_definido_para_cada_item(tmp_path, mcp_falso):
    """
    Sem fixar o método, o item fica com o que o sistema escolher e a mediana do
    razão deixa de ser a que a cotação mostra. O recálculo é o que faz o número
    aparecer na tela de quem vai revisar o rascunho.
    """
    sessao = _sessao_do_ciclo()
    pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"), sugerir=_sugere)
    assert [c[1] for c in sessao.chamadas if "/metodo/" in c[1]] == \
        ["/v1/itens-cotacao/11/metodo/MEDIANA", "/v1/itens-cotacao/12/metodo/MEDIANA"]
    assert [c[1] for c in sessao.chamadas if "/recalculo/" in c[1]] == \
        ["/v1/itens-cotacao/recalculo/11", "/v1/itens-cotacao/recalculo/12"]
    # nenhuma das duas rotas declara requestBody no contrato
    assert all(c[2] is None for c in sessao.chamadas
               if "/metodo/" in c[1] or "/recalculo/" in c[1])


def test_fonte_manual_do_mcp_entra_na_conta_da_mediana(tmp_path, monkeypatch):
    """
    O preço de internet do MCP é fonte da pesquisa (IN SEGES/ME 65/2021 art. 5º
    III) e o sistema o conta na consolidação do item. Deixá-lo fora da conta do
    ciclo faria o razão gravar uma mediana que a cotação não tem — e é a do
    razão que vai para o MCP aprovado como preço de referência do processo.

    Com as duas fontes de compra (1,00 e 1,05) a mediana seria 1,025; com o
    preço do MCP (0,80) ela é 1,00.
    """
    falso = McpFalso(_um_item())
    monkeypatch.setattr(pc, "mp", falso)
    sessao = _sessao_de_um_item(_linhas_fonte(1.0, 1.05))
    pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"))
    manuais = [c for c in sessao.chamadas if "fonte-manual" in c[1]]
    assert len(manuais) == 1
    assert manuais[0][2]["precoUnitario"] == 0.80
    assert manuais[0][2]["fonte"] == "S"
    assert falso.sincronizado[1]["mediana"] == 1.0


def test_fonte_manual_tem_o_estado_de_composicao_afirmado(tmp_path, monkeypatch):
    """
    O POST da fonte manual devolve só o id: o contrato não diz com que estado de
    "Compor" ela nasce. Supor que já compõe e ficar calado deixaria a mediana do
    razão diferente da do sistema justamente no preço que o MCP trouxe. O ciclo
    afirma o estado com uma chamada, em vez de supô-lo.
    """
    falso = McpFalso(_um_item())
    monkeypatch.setattr(pc, "mp", falso)
    sessao = _sessao_de_um_item(_linhas_fonte(1.0, 1.05))
    pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"))
    assert _ligadas(sessao) == ["950"]


def test_fonte_manual_fora_do_contrato_para_antes_do_post(tmp_path, monkeypatch):
    """
    `corpos_dos_itens` confere cada item contra o contrato antes de enviá-lo; a
    fonte manual não tinha guarda nenhuma. Sem ela, campo fora do contrato só
    apareceria como 400 do backend, sem dizer de qual linha do MCP veio.
    """
    falso = McpFalso(_um_item())
    monkeypatch.setattr(pc, "mp", falso)
    real = pc.cs.conferir_corpo

    def conferir(nome, corpo, *a, **k):
        if nome == "NovaCotacaoManualCommand":
            return ["referencia: campo obrigatório ausente"]
        return real(nome, corpo, *a, **k)

    monkeypatch.setattr(pc.cs, "conferir_corpo", conferir)
    sessao = _sessao_de_um_item(_linhas_fonte(1.0, 1.05))
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"))
    assert "item 1" in str(e.value) and "referencia" in str(e.value)
    assert [c for c in sessao.chamadas if "fonte-manual" in c[1]] == []


def test_item_sem_catmat_util_vai_pendente_com_o_codigo_que_ficou_no_sistema(
        tmp_path, monkeypatch):
    """
    Nenhum candidato deu preço na faixa: o item volta sem mediana, para uma
    pessoa resolver. E ele NÃO fica sem código no Compras.gov — fica com o
    último que o backend aceitou, que não é o do MCP. Quem for revisar o
    rascunho precisa ler isso na planilha, senão vai à tela procurar um item
    que não está mais classificado como pensa.
    """
    falso = McpFalso(_um_item())
    monkeypatch.setattr(pc, "mp", falso)
    sessao = _sessao_de_um_item(_linhas_fonte(900.0))
    pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"), sugerir=_sugere)
    resultado = falso.sincronizado[1]
    assert resultado["catmat"] is None
    assert resultado["mediana"] is None
    assert "faixa" in resultado["obs"]
    assert "222222" in resultado["obs"]
    assert [c for c in sessao.chamadas if "fonte-manual" in c[1]] == []


def test_delta_grande_chega_ao_resultado_mesmo_sem_aviso(tmp_path, monkeypatch):
    """
    `escolher_composicao` só põe `aviso` quando desce a 2 fontes. O item cujos
    preços não alcançam o preço-alvo volta com a composição inteira e SEM aviso:
    quem o denuncia é o `delta_pct`. Se ele não chegar ao resultado, o item
    passa calado e sua mediana entra no MCP aprovado como preço de referência.
    """
    falso = McpFalso(_um_item())
    monkeypatch.setattr(pc, "mp", falso)
    sessao = _sessao_de_um_item(_linhas_fonte(1.0, 1.0, 1.05))
    resumo = pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"))
    assert resumo["itens"][1]["delta_pct"] == -60.0
    assert falso.sincronizado[1]["delta_pct"] == -60.0
    assert "tolerância" in falso.sincronizado[1]["obs"]


def test_item_dentro_da_tolerancia_nao_leva_observacao(tmp_path, mcp_falso):
    """
    OBS existe para o que a planilha não calcula. A coluna Δ% já mostra a
    distância do alvo: repeti-la em texto em toda linha cotada faria o leitor
    parar de ler as que dizem algo.
    """
    pc.rodar_ciclo(_sessao_do_ciclo(), str(tmp_path / "MCP.xlsx"), sugerir=_sugere)
    assert mcp_falso.sincronizado[1]["obs"] is None
    assert mcp_falso.sincronizado[2]["obs"] is None


def test_token_vencendo_para_antes_de_comecar_um_item(tmp_path, mcp_falso):
    """
    Começar um item com o token no fim deixa meio item no registro do governo:
    CATMAT trocado e fontes buscadas sem composição, ou composição sem método.
    O ciclo para ANTES de começar, e o razão fica no disco para o --continuar.
    """
    sessao = _sessao_do_ciclo(segundos=5)
    with pytest.raises(pc.SessaoAcabando):
        pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"), sugerir=_sugere)
    assert pc.caminho_do_razao(tmp_path / "MCP.xlsx").exists()
    assert [c for c in sessao.chamadas if "fonte-compra" in c[1]] == []


def test_o_que_foi_cotado_vai_para_o_mcp_antes_de_o_ciclo_parar(tmp_path, mcp_falso):
    """
    O token vence no meio como regra. O que já foi cotado tem que estar na
    planilha quando a execução termina: adiar a sincronização para o fim feliz
    faria o usuário recapturar o token sem nenhum sinal de progresso, e uma
    queda depois disso deixaria o MCP mudo sobre uma cotação que existe.
    """
    sessao = SessaoQueVence(_respostas_do_ciclo(), gatilho="/metodo/")
    with pytest.raises(pc.SessaoAcabando) as e:
        pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"), sugerir=_sugere)
    assert set(mcp_falso.sincronizado) == {1}
    assert mcp_falso.sincronizado[1]["mediana"] == 1.55
    assert "item 2" in str(e.value)
    assert e.value.resumo["itens"][1]["mediana"] == 1.55
    assert e.value.resumo["parou_em"] == 2


def test_continuar_nao_refaz_o_que_ja_foi_feito(tmp_path, mcp_falso):
    """
    Retomar sobre um ciclo completo não pode custar uma requisição sequer: cada
    uma delas reescreveria no registro do governo algo que já está lá — outra
    fonte manual do mesmo preço, outra troca de CATMAT.
    """
    caminho = str(tmp_path / "MCP.xlsx")
    pc.rodar_ciclo(_sessao_do_ciclo(), caminho, sugerir=_sugere)
    segunda = _sessao_do_ciclo()
    pc.rodar_ciclo(segunda, caminho, sugerir=_sugere)
    assert segunda.chamadas == []


def test_continuar_sincroniza_tambem_os_itens_da_execucao_anterior(tmp_path, mcp_falso):
    """
    A retomada não reprocessa o item pronto — mas ele tem que chegar à planilha
    assim mesmo, lido do razão. Sincronizar só o que ESTA execução tocou deixaria
    no MCP, sem mediana, todos os itens cotados antes da queda.
    """
    caminho = str(tmp_path / "MCP.xlsx")
    sessao = SessaoQueVence(_respostas_do_ciclo(), gatilho="/metodo/")
    with pytest.raises(pc.SessaoAcabando):
        pc.rodar_ciclo(sessao, caminho, sugerir=_sugere)
    pc.rodar_ciclo(_sessao_do_ciclo(so_o_item_2=True), caminho, sugerir=_sugere)
    assert set(mcp_falso.sincronizado) == {1, 2}
    assert mcp_falso.sincronizado[1]["mediana"] == 1.55
    assert mcp_falso.sincronizado[2]["mediana"] == 0.95


def test_retomada_nao_refaz_a_busca_de_fontes_do_item(tmp_path, mcp_falso):
    """
    `buscar_fontes_do_item` não é idempotente: repetida, testa os candidatos de
    novo no item e, como a lista de fontes já tem as aceitas, trata-as como
    sobra de tentativa anterior e as DESLIGA da composição. O item terminaria
    sem CATMAT e sem mediana por ter sido processado duas vezes. Quem guarda a
    etapa é o ciclo.
    """
    caminho = str(tmp_path / "MCP.xlsx")
    primeira = _sessao_do_ciclo()
    primeira.respostas[POST_MANUAL] = {"status": 500, "corpo": None,
                                       "erro": "Server Error"}
    with pytest.raises(pc.ErroDoCompras):
        pc.rodar_ciclo(primeira, caminho, sugerir=_sugere)
    assert pc.Razao.abrir(caminho, "assin-fixa").item(1)["etapa"] == "fontes"

    segunda = _sessao_do_ciclo()
    pc.rodar_ciclo(segunda, caminho, sugerir=_sugere)
    assert [c for c in segunda.chamadas if "/11/150413/" in c[1]] == []
    assert [c for c in segunda.chamadas
            if "fonte-compra/item-cotacao/11" in c[1]] == []
    assert mcp_falso.sincronizado[1]["mediana"] == 1.55


def test_item_pronto_depois_do_ponto_de_parada_tambem_vai_para_o_mcp(
        tmp_path, mcp_falso):
    """
    O razão é a verdade sobre o que está cotado, e não a ordem em que esta
    execução varreu a lista: um item já pronto tem que chegar à planilha mesmo
    estando DEPOIS do item em que o token acabou. Parar a varredura no ponto de
    parada deixaria no MCP, sem mediana, uma cotação que existe no Compras.gov.
    """
    caminho = str(tmp_path / "MCP.xlsx")
    razao = pc.Razao.abrir(caminho, "assin-fixa")
    razao.dados["id_cotacao"] = 777
    razao.dados["basicas_gravadas"] = True
    razao.marcar(1, id_item=11, etapa="itens")
    razao.marcar(2, id_item=12, etapa="pronto", catmat="222222", mediana=0.95,
                 delta_pct=-8.7)
    razao.salvar()

    sessao = _sessao_do_ciclo(segundos=5)
    with pytest.raises(pc.SessaoAcabando):
        pc.rodar_ciclo(sessao, caminho, sugerir=_sugere)
    assert sessao.chamadas == [], "item pronto não custa requisição nenhuma"
    assert set(mcp_falso.sincronizado) == {2}
    assert mcp_falso.sincronizado[2]["mediana"] == 0.95


def test_filtro_da_busca_chega_ao_post_de_cada_item(tmp_path, mcp_falso):
    """
    O filtro é o que restringe a busca de compras (UF, período). Perdido no
    caminho, a pesquisa sai com o padrão do backend e ninguém percebe: os preços
    voltam, só não são os que o usuário pediu — e viram o preço de referência do
    processo.
    """
    sessao = _sessao_do_ciclo()
    filtro = {"uf": "RJ"}
    pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"), filtro=filtro,
                   sugerir=_sugere)
    assert [c[2] for c in sessao.chamadas if "fonte-compra" in c[1]] == \
        [filtro, filtro]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_ciclo.py -q`
Expected: 16 falhas novas, com `AttributeError: module 'pesquisa_compras' has no attribute 'rodar_ciclo'`. Os 47 testes das Tasks 7 e 8 continuam passando.

- [ ] **Step 3: Write the implementation**

Acrescente ao fim de `pesquisa_compras.py`:

```python
# ---------------------------------------------------------------- ciclo

METODO_MEDIANA = "MEDIANA"

# s de token que um item precisa ter pela frente para ser começado.
#
# Um item custa hoje, no pior caso: até 4 candidatos de CATMAT × (1 PUT do
# código + 1 POST da busca de compras + 1 GET das fontes, mais uma página) = 12;
# 1 PUT por fonte que sai da composição ao trocar de candidato — sem teto, uma
# busca traz dezenas; 1 POST da fonte manual; 1 PUT por fonte que muda de estado
# na composição; e 2 PUTs para fixar o método e recalcular. O item típico fica
# em torno de 10 chamadas e o ruim passa de 30 — o "até 6 chamadas" do plano é
# de quando o candidato de CATMAT ainda não era testado no próprio item.
#
# 90 s é folga deliberadamente larga sobre os 600 s do token. Errar para mais
# custa uma retomada a mais, que o razão resolve; errar para menos deixa meio
# item no registro do governo, que só uma pessoa desfaz na tela.
FOLGA_POR_ITEM = 90

OBS_SEM_CATMAT = ("nenhum CATMAT candidato deu preço na faixa do preço-alvo; "
                  "resolver na tela")


class McpNaoAprovado(Exception):
    """O MCP não está aprovado — nada é escrito no sistema do governo."""


class SessaoAcabando(Exception):
    """
    O token não dura mais um item. O razão está no disco e o que já foi cotado
    já foi para o MCP: `resumo` traz o mesmo dicionário que uma execução
    completa devolveria, para o chamador relatar o parcial.
    """

    def __init__(self, mensagem, resumo=None):
        super().__init__(mensagem)
        self.resumo = resumo


def _lancar_fonte_manual(sessao, razao, item):
    """
    Lança o preço de internet do MCP como fonte do item e devolve essa fonte
    para a composição (None quando não há fonte a lançar).

    O corpo passa pelo contrato aqui: `corpo_da_fonte_manual` monta, não
    confere, e `corpos_dos_itens` era a única montagem com essa guarda. Sem ela
    um campo fora do contrato só apareceria como 400 do backend, sem dizer de
    qual linha do MCP veio.

    A fonte volta com `compoe=None` de propósito: o POST devolve só o id
    (`ItemCotacaoFonteManualPersistidoRepresentation`) e o contrato não diz com
    que estado de "Compor" a fonte nasce. None não casa com desejado nenhum, de
    modo que `aplicar_composicao` AFIRMA o estado com uma chamada em vez de
    supô-lo — é o preço do MCP, e é ele que a mediana oficial do item vai
    refletir ou não.

    Item sem preço de loja ou sem link não tem fonte manual a lançar, e isso não
    é erro: a etapa avança para a retomada não tentar de novo, e o item se
    compõe só com as compras que a busca trouxe.
    """
    num = item["num"]
    if razao.concluiu(num, "manual"):
        return None
    try:
        corpo = corpo_da_fonte_manual(item)
    except ValueError:
        razao.marcar(num, etapa="manual")
        razao.salvar()
        return None
    problemas = cs.conferir_corpo("NovaCotacaoManualCommand", corpo)
    if problemas:
        raise ErroDoCompras("fonte manual do item %s reprovada pelo contrato: %s"
                            % (num, "; ".join(problemas)))
    id_item = razao.item(num)["id_item"]
    r = sessao.post("/v1/itens-cotacao-fonte-manual/item-cotacao/%s" % id_item, corpo)
    if not _ok(r):
        raise _falhou("lançar a fonte manual do item %s" % num, r)
    id_fonte = _id_da_resposta(r["corpo"], "idItemCotacaoFonteCriado")
    if not id_fonte:
        raise ErroDoCompras(
            "a fonte manual do item %s entrou sem id na resposta (%r): sem ele "
            "não dá para dizer se ela compõe a mediana" % (num, r["corpo"]))
    razao.marcar(num, id_fonte_manual=id_fonte, etapa="manual")
    razao.salvar()
    return {"id": id_fonte, "preco": corpo["precoUnitario"], "compoe": None}


def _fontes_para_compor(sessao, razao, num):
    """
    As fontes que entram na conta da mediana, relidas do sistema.

    Serve a retomada de um item que já passou da busca: `buscar_fontes_do_item`
    não pode rodar de novo, e é o sistema quem sabe quais fontes são do
    candidato aceito — depois da busca, as que compõem são exatamente elas
    (todas as outras foram desligadas ali). A fonte manual entra mesmo desligada,
    por id: ela é o preço do MCP, e quem decide se fica dentro ou fora é a
    composição desta etapa, não o estado em que a retomada a encontrou.
    """
    estado = razao.item(num)
    manual = estado.get("id_fonte_manual")
    return [f for f in fontes_do_item(sessao, estado["id_item"])
            if f["compoe"] or (manual is not None and f["id"] == manual)]


def _definir_metodo(sessao, razao, num):
    """
    Fixa a MEDIANA como método do item e manda recalcular a consolidação.

    Nenhuma das duas rotas declara `requestBody` no contrato: o PUT vai sem
    corpo. O recálculo é o que põe o número na tela de quem vai revisar o
    rascunho, e por isso a falha dele também para o ciclo — a etapa não avança,
    e a retomada refaz os dois PUTs, que são idempotentes.
    """
    id_item = razao.item(num)["id_item"]
    r = sessao.put("/v1/itens-cotacao/%s/metodo/%s" % (id_item, METODO_MEDIANA), None)
    if not _ok(r):
        raise _falhou("definir o método do item %s" % num, r)
    r = sessao.put("/v1/itens-cotacao/recalculo/%s" % id_item, None)
    if not _ok(r):
        raise _falhou("recalcular o item %s" % num, r)
    razao.marcar(num, etapa="pronto")
    razao.salvar()


def _encerrar_sem_catmat(razao, num):
    """
    Nenhum candidato serviu: o item está resolvido para o ciclo e pendente para
    uma pessoa. Marcar pronto é o que impede o --continuar de gastar de novo,
    em toda execução, as até 12 chamadas de uma busca cuja resposta já se sabe.
    """
    razao.marcar(num, etapa="pronto")
    razao.salvar()


def _processar_item(sessao, razao, item, filtro, sugerir):
    """
    Um item, do CATMAT ao método, retomável em qualquer ponto.

    Cada etapa é guardada pelo razão porque nenhuma delas é idempotente sozinha:
    `buscar_fontes_do_item`, repetida, testa os candidatos outra vez e trata as
    fontes já aceitas como sobra de tentativa anterior, desligando-as;
    `aplicar_composicao`, repetida sobre a composição já reduzida, cortaria mais
    fontes ainda, porque a lista que ela recebe passaria a ser só o que ficou
    dentro.
    """
    num = item["num"]
    if not razao.concluiu(num, "composto"):
        if razao.concluiu(num, "fontes"):
            if razao.item(num)["catmat"] is None:
                return _encerrar_sem_catmat(razao, num)
            fontes = _fontes_para_compor(sessao, razao, num)
        else:
            fontes = buscar_fontes_do_item(sessao, razao, item, filtro, sugerir)
            if not fontes:
                return _encerrar_sem_catmat(razao, num)
        manual = _lancar_fonte_manual(sessao, razao, item)
        if manual is not None:
            fontes = fontes + [manual]
        aplicar_composicao(sessao, razao, num, fontes, item.get("alvo"))
    _definir_metodo(sessao, razao, num)


def _resultado_do_item(estado):
    """
    O que vai para a planilha e para o relatório, lido SÓ do razão.

    Ler do razão, e não do que esta execução calculou, é o que faz a retomada
    sincronizar o MCP inteiro: o item pronto numa execução anterior não é
    reprocessado e mesmo assim precisa chegar à planilha. Sincronizar só o que
    esta execução tocou deixaria sem mediana, no MCP, tudo o que foi cotado
    antes da queda.

    A OBS diz o que a planilha não calcula. A distância entre a mediana e o
    preço-alvo já é a coluna Δ%, então ela só vira texto quando estoura a
    tolerância — aí a frase é a conclusão, não a repetição do número. E `aviso`
    sozinho não serve de alarme: `escolher_composicao` só o preenche ao descer a
    2 fontes, enquanto o item cujos preços não alcançam o alvo volta com a
    composição inteira, sem aviso nenhum e com `delta_pct` grande.
    """
    catmat = estado.get("catmat")
    mediana = estado.get("mediana")
    delta = estado.get("delta_pct")
    notas = []
    if catmat is None:
        notas.append(OBS_SEM_CATMAT)
        no_sistema = estado.get("catmat_no_sistema")
        if no_sistema:
            notas.append("o item ficou com o CATMAT %s no Compras.gov" % no_sistema)
    elif mediana is None:
        notas.append("CATMAT %s aceito, mas a composição não foi aplicada; "
                     "resolver na tela" % catmat)
    else:
        if estado.get("aviso"):
            notas.append(estado["aviso"])
        if delta is not None and abs(delta) > TOLERANCIA_ALVO * 100:
            notas.append("mediana fora da tolerância do preço-alvo (%+.1f%%)" % delta)
    return {"catmat": catmat, "mediana": mediana, "delta_pct": delta,
            "obs": "; ".join(notas) or None}


def rodar_ciclo(sessao, caminho_mcp, filtro=None, sugerir=None):
    """
    O ciclo inteiro, retomável: MCP aprovado → cotação no Compras.gov → MCP.

    Devolve o resumo. Levanta SessaoAcabando quando o token não dá para mais um
    item — e só DEPOIS de sincronizar o que já foi cotado: a interrupção é o
    caso normal (600 s, sem renovação), e adiar a escrita para o fim feliz faria
    o usuário recapturar o token sem sinal nenhum de progresso na planilha.

    Nada é escrito no Compras.gov com o MCP fora de aprovação, e a pergunta vem
    antes da primeira requisição: cotação aberta a partir de MCP não aprovado é
    registro oficial que ninguém autorizou, e este script não a desfaz.

    Erro de verdade (ErroDoCompras, McpAlterado) sobe sem sincronizar: ali o
    estado do sistema do governo ficou em dúvida, e a planilha não deve afirmar
    nada sobre ele antes de a dúvida ser resolvida. Nada se perde — o razão
    guarda o que ficou pronto, e a execução seguinte o leva ao MCP.

    Concluir a cotação continua sendo ato do usuário, na tela. O ciclo para no
    rascunho pronto.
    """
    dados = mp.ler_mcp(caminho_mcp)
    ok, motivo = mp.conferir_aprovacao(dados)
    if not ok:
        raise McpNaoAprovado("o MCP %s não está em condição de virar cotação: %s"
                             % (caminho_mcp, motivo))

    razao = Razao.abrir(caminho_mcp, mp.assinatura_itens(dados["itens"]))
    criar_cotacao(sessao, razao, dados["processo"])
    lancar_itens(sessao, razao, dados["itens"])

    resultados = {}
    parou_em = None
    for item in sorted(dados["itens"], key=lambda i: i["num"]):
        num = item["num"]
        if not razao.concluiu(num, "pronto"):
            if parou_em is None and not sessao.valida(folga=FOLGA_POR_ITEM):
                parou_em = num
            if parou_em is not None:
                continue      # o que não coube fica para o --continuar
            _processar_item(sessao, razao, item, filtro or {}, sugerir)
        # o laço varre a lista inteira mesmo depois de parar: o item pronto por
        # uma execução anterior não é reprocessado e ainda assim tem que chegar
        # à planilha, venha ele antes ou depois do ponto em que o token acabou
        resultados[num] = _resultado_do_item(razao.item(num))
    razao.salvar()

    resumo = {"id_cotacao": razao.dados["id_cotacao"], "itens": resultados,
              "razao": str(razao.caminho), "parou_em": parou_em}
    if resultados:
        mp.sincronizar_pesquisa(caminho_mcp, resultados)
    if parou_em is not None:
        raise SessaoAcabando(
            "o token não dura mais um item: o ciclo parou antes do item %s. O "
            "que já foi cotado está no MCP e no razão %s. Rode "
            "compras_sessao.py --capturar e depois --continuar"
            % (parou_em, razao.caminho), resumo)
    return resumo
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_ciclo.py tests/test_mcp_sincronizar.py -q`
Expected: 63 + 16 = 79 passed.

Depois, a suíte inteira a partir da raiz do repo: `python3 -m pytest -q` → 565 passed, 7 skipped.

- [ ] **Step 5: Verify by mutation**

Uma de cada vez, desfazendo em seguida:

| mutação | teste que tem que falhar |
|---|---|
| sincronizar só quando o ciclo termina: `if resultados:` → `if resultados and parou_em is None:` | `test_o_que_foi_cotado_vai_para_o_mcp_antes_de_o_ciclo_parar` e `test_item_pronto_depois_do_ponto_de_parada_tambem_vai_para_o_mcp` |
| no laço, `continue` → `break` depois de `parou_em` | `test_item_pronto_depois_do_ponto_de_parada_tambem_vai_para_o_mcp` |
| pular de vez o item já pronto (`if razao.concluiu(num, "pronto"): continue` no topo do laço) | `test_continuar_sincroniza_tambem_os_itens_da_execucao_anterior` |
| `if parou_em is None and not sessao.valida(folga=FOLGA_POR_ITEM):` → `if False:` | `test_token_vencendo_para_antes_de_comecar_um_item` (e mais três) |
| `if not ok: raise McpNaoAprovado` → `if False:` | `test_ciclo_recusa_mcp_nao_aprovado` |
| `METODO_MEDIANA = "MEDIANA"` → `"MEDIA"` | `test_metodo_mediana_e_definido_para_cada_item` |
| `_id_da_resposta(r["corpo"], "idItemCotacaoFonteCriado")` → `"idItemCotacaoFonte"` | onze testes do ciclo, entre eles `test_fonte_manual_do_mcp_entra_na_conta_da_mediana` |
| a fonte manual volta com `"compoe": True` em vez de `None` | `test_fonte_manual_tem_o_estado_de_composicao_afirmado` |
| `problemas = cs.conferir_corpo(...)` / `if problemas:` → `if False:` | `test_fonte_manual_fora_do_contrato_para_antes_do_post` |
| em `_resultado_do_item`, `if no_sistema:` → `if False:` | `test_item_sem_catmat_util_vai_pendente_com_o_codigo_que_ficou_no_sistema` |
| `if delta is not None and abs(delta) > TOLERANCIA_ALVO * 100:` → `if False:` | `test_delta_grande_chega_ao_resultado_mesmo_sem_aviso` |
| a mesma linha → `if delta is not None:` | `test_item_dentro_da_tolerancia_nao_leva_observacao` |
| `filtro or {}` → `{}` no POST da busca | `test_filtro_da_busca_chega_ao_post_de_cada_item` |
| em `_processar_item`, `if razao.concluiu(num, "fontes"):` → `if False:` | `test_retomada_nao_refaz_a_busca_de_fontes_do_item` |
| `if not fontes: return _encerrar_sem_catmat(razao, num)` → `if False:` | `test_item_sem_catmat_util_vai_pendente_com_o_codigo_que_ficou_no_sistema` |

**Fechadas em `e315b25`.** As mutações abaixo sobreviveram à varredura de 2026-09-19 e ganharam teste depois: hoje cada uma derruba um teste quando a guarda sai. A lista fica como registro do que estava descoberto, não do que está.

**Mutações que sobreviveram**, conferidas na regeração — são as guardas de reentrância que a docstring de `_processar_item` descreve e a suíte não prende:

- `if not razao.concluiu(num, "composto"):` → `if True:`: a composição refeita sobre a lista já reduzida não é pega por teste nenhum.
- em `_lancar_fonte_manual`, `if razao.concluiu(num, "manual"): return None` → `if False:`: a fonte manual relançada numa retomada também não é.
- em `_fontes_para_compor`, tirar `or (manual is not None and f["id"] == manual)`: a fonte manual encontrada desligada pela retomada sairia da conta sem que a suíte reclame.

- [ ] **Step 6: Commit**

```bash
cd /home/luc/DEV_Licita
git add skills/licitacao-publica/scripts/pesquisa_compras.py skills/licitacao-publica/scripts/mcp_processo.py tests/test_pesquisa_ciclo.py tests/test_mcp_sincronizar.py docs/apis_governo.md
git commit -m "etapa 3: o ciclo inteiro, parando antes de o token vencer no meio de um item"
```

---

### Task 10: CLI e relatório

Esta seção foi **regerada a partir do código commitado** (`6b0d7be`). A CLI do plano original era um esboço; o que a implementação acrescentou, e por quê:

- **o relatório não se contenta com a coluna de observação.** `escolher_composicao` só preenche `aviso` ao descer a 2 fontes; o item cujos preços nunca chegaram perto do preço-alvo volta com a composição inteira e sem aviso nenhum — quem o denuncia é o Δ%. Por isso a tabela ganhou a coluna e o relatório termina num bloco **A REVISAR** que nomeia os itens em três linhas separadas: sem mediana, fora da tolerância, com observação. Numa lista de 80 linhas é a única parte que vira tarefa. Lista vazia não sai como "nada a revisar": ausência de item não é item bom.
- **o fechamento lê `GET /v1/itens-cotacao/cotacao/{id}/valorTotal` e baixa `GET /v1/cotacoes/{id}/relatorio/pdf`** ao lado do MCP. Duas correções contra o contrato: `detalhado` é `required` no PDF (a spec e o plano o omitem; sem ele é 400), e o corpo vem em `application/pdf` — daí o `Sessao.baixar` novo, porque `Sessao.pedir` decodifica como UTF-8 com `replace` e o arquivo salvo não abriria. PDF que não vem é aviso, não parada: a cotação já está montada no sistema, e derrubar a execução por causa do anexo apagaria da tela o relatório por item. `possuiItemSemMetodo` é o contrário — item sem método não entra no valor total, e concluir assim entrega pesquisa pela metade, então vai para o bloco do que precisa de gente. Leitura que falha devolve `None`, e não `False`: "não li" não é "não há".
- **`--status` lê o razão do JSON cru**, sem rede e sem token, e **não** passa por `Razao.item()`, que cria a entrada ao ser lida — item fantasma no razão vira escrita no sistema do governo por item que ninguém pediu. Razão ilegível ali sai como recado, não como traceback: `--status` é justamente o comando de quem já viu algo dar errado. O bloco A REVISAR sai também aqui, e só com os itens prontos, porque o usuário volta a este comando dias depois.
- **`--continuar` sem razão para.** Seguir abriria uma cotação **nova** na conta do usuário, o contrário de retomar, e este script não desfaz registro oficial. `--criar` sobre razão existente avisa que está retomando, em vez de abrir outra.
- **item que não monta:** `corpos_dos_itens` para no primeiro e tem que parar, é o caminho da escrita. Mas oito defeitos num MCP de 80 linhas custariam oito execuções, cada uma com uma captura de token de 600 s. `itens_impedidos` relê o MCP do disco depois da parada — nenhuma rede, nenhuma escrita — e lista todos, pela **linha** da planilha, que é o que o usuário procura no Excel.
- **concluir a cotação continua sendo ato do usuário, na tela.** A CLI termina no rascunho pronto e diz isso.

**Files:**
- Modify: `skills/licitacao-publica/scripts/pesquisa_compras.py`
- Modify: `skills/licitacao-publica/scripts/compras_sessao.py` (acrescentar `Sessao.baixar`)
- Test: `tests/test_pesquisa_ciclo.py` (acrescentar ao fim), `tests/test_compras_sessao.py`

- [ ] **Step 1: Write the failing tests**

Em `tests/test_compras_sessao.py`, o dublê de resposta passa a deixar bytes passarem crus:

```python
class _Resposta:
    def __init__(self, corpo, status=200):
        # bytes passam crus: o relatório em PDF não é texto e não se codifica
        self._corpo = corpo if isinstance(corpo, bytes) else corpo.encode("utf-8")
        self.status = status
```

E, depois de `test_erro_http_vira_dado_e_nao_excecao`:

```python
def test_baixar_devolve_os_bytes_crus(monkeypatch):
    """
    O relatório da cotação vem em application/pdf. `pedir` decodifica a
    resposta como UTF-8 com 'replace' e ainda tenta lê-la como JSON: um PDF
    passado por ali volta com cada byte inválido trocado por U+FFFD, e o
    arquivo salvo não abre. `baixar` existe para não mexer no que veio.
    """
    pdf = b"%PDF-1.4\n\xff\xd8\x00\x80fim"
    vistas = _capturar_requisicao(monkeypatch, _Resposta(pdf))
    r = cs.Sessao("t").baixar("/v1/cotacoes/7/relatorio/pdf",
                              {"detalhado": "true"})
    assert r["status"] == 200
    assert r["corpo"] == pdf
    assert vistas[0].get_method() == "GET"
    assert vistas[0].get_header("Authorization") == "Bearer t"
    assert vistas[0].full_url.endswith("/v1/cotacoes/7/relatorio/pdf?detalhado=true")


def test_baixar_nao_levanta_por_http(monkeypatch):
    """
    Mesmo contrato dos outros métodos: erro é dado, não exceção. O ciclo trata
    o PDF que não veio como aviso — a cotação já está no sistema do governo, e
    derrubar a execução por causa do anexo apagaria o relatório por item que o
    usuário precisa ler.
    """
    import io

    def falso(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 500, "Server Error", {},
                                     io.BytesIO(b"falhou"))

    monkeypatch.setattr(cs.urllib.request, "urlopen", falso)
    r = cs.Sessao("t").baixar("/v1/cotacoes/7/relatorio/pdf")
    assert r["status"] == 500 and r["corpo"] is None
```

Em `tests/test_pesquisa_ciclo.py`, o dublê `SessaoFalsa` ganha o `baixar` (já mostrado na Task 7) e o arquivo recebe, ao fim:

```python
# ------------------------------------------------------------ CLI e relatório

def _resumo(itens, id_cotacao=777, razao="/tmp/MCP.cotacao.json", parou_em=None):
    return {"id_cotacao": id_cotacao, "itens": itens, "razao": razao,
            "parou_em": parou_em}


def _cotado(catmat="150413", mediana=1.6, delta_pct=-1.8, obs=None):
    return {"catmat": catmat, "mediana": mediana, "delta_pct": delta_pct,
            "obs": obs}


def _sessao_falsa_no_lugar(monkeypatch, sessao):
    """Põe um dublê no lugar do `Sessao.do_arquivo` — nenhum token é lido."""
    monkeypatch.setattr(pc.cs.Sessao, "do_arquivo",
                        classmethod(lambda cls, *a, **k: sessao))
    return sessao


def test_relatorio_mostra_item_mediana_e_delta():
    """
    O relatório por item é o que o usuário lê antes de concluir a cotação na
    tela. Sem o número da cotação ele não a reencontra; sem a linha do item
    pendente ele conclui uma pesquisa com buraco.
    """
    linhas = pc.relatorio({
        "id_cotacao": 777,
        "itens": {1: {"catmat": "150413", "mediana": 1.6, "obs": None},
                  2: {"catmat": None, "mediana": None, "obs": "sem preço na faixa"}},
        "razao": "/tmp/MCP.cotacao.json"})
    texto = "\n".join(linhas)
    assert "777" in texto
    # a linha do item, e não o texto todo: "PENDENTE" também aparece no bloco
    # do que precisa de gente, e procurá-lo solto deixaria passar uma tabela
    # que grafa o item sem mediana com um traço qualquer
    linha_1 = [l for l in linhas if l.startswith("1 ")]
    linha_2 = [l for l in linhas if l.startswith("2 ")]
    assert linha_1 and "150413" in linha_1[0] and "1.6" in linha_1[0]
    assert linha_2 and "PENDENTE" in linha_2[0]
    assert "sem preço na faixa" in linha_2[0]


def test_relatorio_junta_num_bloco_os_itens_a_revisar():
    """
    Numa tabela de 80 linhas o olho não acha os 4 itens que precisam de gente.
    O relatório termina nomeando-os: é a única parte que vira tarefa.
    """
    linhas = pc.relatorio(_resumo({
        1: _cotado(),
        2: _cotado(catmat=None, mediana=None, delta_pct=None,
                   obs=pc.OBS_SEM_CATMAT),
        3: _cotado(catmat="333333", mediana=4.2, delta_pct=-60.0,
                   obs="mediana fora da tolerância do preço-alvo (-60.0%)"),
        4: _cotado(mediana=2.0, delta_pct=3.0)}))
    texto = "\n".join(linhas)
    assert "A REVISAR" in texto
    pendentes = [l for l in linhas if "sem mediana" in l]
    fora = [l for l in linhas if "fora da tolerância" in l and "A REVISAR" not in l]
    assert pendentes and pendentes[0].strip().endswith("2")
    assert fora and fora[-1].strip().endswith("3")


def test_relatorio_denuncia_o_delta_grande_mesmo_sem_observacao():
    """
    `aviso` só é preenchido quando a composição desce a 2 fontes. O item cujos
    preços nunca chegaram perto do preço-alvo volta com a composição inteira,
    SEM aviso — quem o denuncia é o Δ%. Um relatório que só olhasse a coluna de
    observação deixaria esse item passar calado para dentro da pesquisa
    oficial.
    """
    linhas = pc.relatorio(_resumo({1: {"catmat": "1", "mediana": 4.2,
                                       "delta_pct": -60.0, "obs": None}}))
    texto = "\n".join(linhas)
    assert "A REVISAR" in texto
    assert "-60.0" in texto


def test_relatorio_sem_pendencia_diz_que_nao_ha_nada_a_revisar():
    """
    Avisar sempre é não avisar nunca: se o bloco "A REVISAR" aparecesse também
    na execução limpa, o usuário pararia de lê-lo.
    """
    texto = "\n".join(pc.relatorio(_resumo({1: _cotado(), 2: _cotado(delta_pct=5.0)})))
    assert "A REVISAR" not in texto
    assert "nada a revisar" in texto


# ------------------------------------------------------------------ fechamento

def _sessao_do_fecho(total=1234.56, sem_metodo=False, pdf=b"%PDF-1.4 relatorio",
                     status_pdf=200):
    return SessaoFalsa({
        "valorTotal": {"status": 200,
                       "corpo": {"valorTotalCotacao": total,
                                 "possuiItemSemMetodo": sem_metodo},
                       "erro": None},
        "relatorio/pdf": {"status": status_pdf,
                          "corpo": pdf if status_pdf == 200 else None,
                          "erro": None if status_pdf == 200 else "Server Error"},
    })


def test_fechar_le_o_valor_total_e_salva_o_pdf_ao_lado_do_mcp(tmp_path):
    """
    O fecho é o que o usuário anexa ao processo: o valor total confere o que
    entrou e o PDF é a peça de comprovação da pesquisa. Salvo ao lado do MCP,
    ele fica junto do mapa que o originou.
    """
    sessao = _sessao_do_fecho()
    fecho = pc.fechar(sessao, 777, str(tmp_path / "MCP.xlsx"))
    # a rota exata: o dublê casa por trecho, e "valorTotal" sozinho também
    # casaria com um caminho de outro recurso
    assert ("GET", "/v1/itens-cotacao/cotacao/777/valorTotal", None) \
        in sessao.chamadas
    assert fecho["valor_total"] == 1234.56
    assert fecho["sem_metodo"] is False
    pdf = tmp_path / "MCP.cotacao.pdf"
    assert fecho["pdf"] == pdf
    assert pdf.read_bytes() == b"%PDF-1.4 relatorio"


def test_fechar_manda_o_detalhado_que_o_contrato_exige(tmp_path):
    """
    `detalhado` é `required: true` em GET /v1/cotacoes/{id}/relatorio/pdf — o
    plano e a spec não o mencionam, e sem ele o backend responde 400. Detalhado
    é o que traz as fontes por item, que é justamente o que se precisa
    comprovar.
    """
    sessao = _sessao_do_fecho()
    pc.fechar(sessao, 777, str(tmp_path / "MCP.xlsx"))
    assert sessao.baixados == [("/v1/cotacoes/777/relatorio/pdf",
                                {"detalhado": "true"})]


def test_fechar_avisa_quando_ha_item_sem_metodo(tmp_path):
    """
    Item sem método de cálculo não entra no valor total. Concluir a pesquisa
    nesse estado entrega ao processo um valor que não cobre a lista inteira —
    é o defeito que o `possuiItemSemMetodo` existe para denunciar, e ele tem
    que chegar ao bloco do que precisa de gente.
    """
    fecho = pc.fechar(_sessao_do_fecho(sem_metodo=True), 777,
                      str(tmp_path / "MCP.xlsx"))
    assert fecho["sem_metodo"] is True
    texto = "\n".join(pc.relatorio(_resumo({1: _cotado()}), fecho))
    assert "A REVISAR" in texto
    assert "sem método" in texto


def test_pdf_que_nao_veio_nao_derruba_o_fecho(tmp_path):
    """
    A cotação já está no sistema do governo quando o PDF é pedido. Derrubar a
    execução por causa do anexo apagaria da tela o relatório por item — e o
    PDF se rebaixa de novo a qualquer hora, o rascunho não.
    """
    fecho = pc.fechar(_sessao_do_fecho(status_pdf=500), 777,
                      str(tmp_path / "MCP.xlsx"))
    assert fecho["pdf"] is None
    assert fecho["valor_total"] == 1234.56
    assert not (tmp_path / "MCP.cotacao.pdf").exists()
    assert any("PDF" in l for l in fecho["linhas"])


def test_resposta_que_nao_e_pdf_nao_vira_arquivo(tmp_path):
    """
    Um 200 com corpo vazio, JSON de erro ou zero byte gravado como .pdf vira um
    anexo que parece existir e não abre — pior que anexo nenhum, porque ninguém
    vai conferir de novo.
    """
    sessao = SessaoFalsa({"valorTotal": {"status": 200,
                                         "corpo": {"valorTotalCotacao": 10.0,
                                                   "possuiItemSemMetodo": False},
                                         "erro": None}})
    fecho = pc.fechar(sessao, 777, str(tmp_path / "MCP.xlsx"))
    assert fecho["pdf"] is None
    assert not (tmp_path / "MCP.cotacao.pdf").exists()


def test_valor_total_que_falha_nao_afirma_que_esta_tudo_certo(tmp_path):
    """
    Sem ler o valorTotal não se sabe se há item sem método. Tratar a falha como
    'não há' daria ao usuário permissão calada para concluir uma pesquisa oca:
    o desconhecido tem que aparecer como desconhecido.
    """
    sessao = SessaoFalsa({"valorTotal": {"status": 401, "corpo": None,
                                         "erro": "Unauthorized"}})
    fecho = pc.fechar(sessao, 777, str(tmp_path / "MCP.xlsx"))
    assert fecho["sem_metodo"] is None
    assert fecho["valor_total"] is None
    texto = "\n".join(pc.relatorio(_resumo({1: _cotado()}), fecho))
    assert "A REVISAR" in texto
    assert "valor total" in texto


# ------------------------------------------------------------------- a CLI

def test_cli_sem_sessao_orienta_a_captura(tmp_path, monkeypatch, capsys):
    """
    O token vive 600 s e não há rota de renovação: o usuário bate nesta parede
    em toda sessão de trabalho. A saída tem que dizer o comando, não o nome da
    exceção.
    """
    def sem_sessao(*a, **k):
        raise pc.cs.SemSessao("nenhum token guardado")

    monkeypatch.setattr(pc.cs.Sessao, "do_arquivo", classmethod(sem_sessao))
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--criar"])
    assert codigo == 1
    assert "--capturar" in capsys.readouterr().err


def test_cli_token_vencido_tambem_orienta_a_captura(tmp_path, monkeypatch, capsys):
    """
    Token guardado mas vencido é outra exceção e o mesmo conserto. Tratar só a
    ausência deixaria o caso mais comum — o token de ontem — sair como
    traceback.
    """
    def vencido(*a, **k):
        raise pc.cs.SessaoExpirada("token vencido ha 120 s")

    monkeypatch.setattr(pc.cs.Sessao, "do_arquivo", classmethod(vencido))
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--criar"])
    assert codigo == 1
    assert "--capturar" in capsys.readouterr().err


def test_cli_status_le_o_razao_sem_tocar_na_rede(tmp_path, capsys):
    """
    --status é o comando de quem acabou de ver o token vencer: ele tem que
    responder sem token e sem rede nenhuma.
    """
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.dados["id_cotacao"] = 777
    razao.marcar(1, id_item=11, etapa="pronto", mediana=1.6, catmat="150413")
    razao.salvar()
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--status"])
    saida = capsys.readouterr().out
    assert codigo == 0
    assert "777" in saida and "pronto" in saida


def test_cli_status_sem_razao_diz_que_nao_comecou(tmp_path, capsys):
    """
    Sem razão não há cotação deste MCP. Dizê-lo é o que impede o usuário de
    procurar no Compras.gov um número que não existe.
    """
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--status"])
    assert codigo == 1
    assert "não começou" in capsys.readouterr().out


def test_cli_status_nao_mexe_no_razao_nem_pede_token(tmp_path, monkeypatch, capsys):
    """
    `Razao.item()` cria a entrada ao ser lido. Um --status que passasse por ele
    e salvasse deixaria no razão itens fantasmas, que o --continuar seguinte
    trataria como trabalho pendente de verdade — chamadas de escrita no sistema
    do governo por itens que ninguém pediu.
    """
    def sem_rede(*a, **k):
        raise AssertionError("--status não pode pedir sessão")

    monkeypatch.setattr(pc.cs.Sessao, "do_arquivo", classmethod(sem_rede))
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.dados["id_cotacao"] = 777
    razao.marcar(1, id_item=11, etapa="pronto", mediana=1.6, catmat="150413")
    razao.salvar()
    antes = razao.caminho.read_bytes()
    assert pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--status"]) == 0
    assert razao.caminho.read_bytes() == antes


def test_cli_status_diz_quantos_itens_faltam(tmp_path, capsys):
    """
    A pergunta do --status é "quanto falta". Uma lista de etapas sem a conta
    obriga o usuário a somá-la à mão num razão de 80 itens.
    """
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.dados["id_cotacao"] = 777
    razao.marcar(1, id_item=11, etapa="pronto", mediana=1.6, catmat="150413")
    razao.marcar(2, id_item=12, etapa="itens")
    razao.marcar(3, id_item=13, etapa="fontes")
    razao.salvar()
    assert pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--status"]) == 0
    saida = capsys.readouterr().out
    assert "2" in saida and "--continuar" in saida


def test_cli_status_com_razao_ilegivel_nao_sai_como_traceback(tmp_path, capsys):
    """
    --status é o que se roda quando algo deu errado; um razão corrompido ali
    não pode virar traceback. E o recado não é "apague e recomece": sem o
    id_cotacao o --continuar abre outra cotação e relança todos os itens no
    registro do governo.
    """
    pc.caminho_do_razao(tmp_path / "MCP.xlsx").write_text("{lixo",
                                                          encoding="utf-8")
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--status"])
    saida = capsys.readouterr().out
    assert codigo == 1
    assert "à mão" in saida and "Traceback" not in saida


def test_cli_completo_relata_fecha_e_deixa_o_concluir_com_o_usuario(
        tmp_path, monkeypatch, capsys):
    """
    A execução feliz: tabela por item, valor total, PDF — e a frase que diz que
    concluir a cotação é ato do usuário, na tela. O script para no rascunho
    pronto; concluir por conta própria assinaria uma pesquisa que ninguém
    revisou.
    """
    arquivo = tmp_path / "MCP.xlsx"
    resumo = _resumo({1: _cotado(), 2: _cotado(catmat="222222", mediana=0.95,
                                               delta_pct=-8.7)},
                     razao=str(pc.caminho_do_razao(arquivo)))
    monkeypatch.setattr(pc, "rodar_ciclo", lambda *a, **k: resumo)
    _sessao_falsa_no_lugar(monkeypatch, _sessao_do_fecho())
    codigo = pc.main(["--arquivo", str(arquivo), "--criar"])
    saida = capsys.readouterr().out
    assert codigo == 0
    assert "777" in saida and "150413" in saida
    assert "1234.56" in saida or "1.234,56" in saida
    assert (tmp_path / "MCP.cotacao.pdf").exists()
    assert "conclua" in saida.lower()


def test_cli_interrompido_relata_o_parcial_e_manda_capturar(
        tmp_path, monkeypatch, capsys):
    """
    A interrupção é o caso normal, não a exceção: 600 s de token. O resumo vem
    dentro do SessaoAcabando justamente para ser relatado — descartá-lo faria o
    usuário recapturar o token sem saber o que entrou nem o que ficou pendente.
    E não se fecha a cotação com o token no fim: seriam duas chamadas para
    tomar 401.
    """
    arquivo = tmp_path / "MCP.xlsx"
    resumo = _resumo({1: _cotado(),
                      2: _cotado(catmat=None, mediana=None, delta_pct=None,
                                 obs=pc.OBS_SEM_CATMAT)},
                     razao=str(pc.caminho_do_razao(arquivo)), parou_em=2)

    def para(*a, **k):
        raise pc.SessaoAcabando(
            "o token não dura mais um item: o ciclo parou antes do item 2. "
            "Rode compras_sessao.py --capturar e depois --continuar", resumo)

    monkeypatch.setattr(pc, "rodar_ciclo", para)
    sessao = _sessao_falsa_no_lugar(monkeypatch, _sessao_do_fecho())
    codigo = pc.main(["--arquivo", str(arquivo), "--criar"])
    saida, erro = capsys.readouterr()
    assert codigo == 1
    assert "150413" in saida and "PENDENTE" in saida
    assert "--continuar" in erro
    assert sessao.chamadas == []


def test_cli_lista_todos_os_itens_que_nao_montam(tmp_path, monkeypatch, capsys):
    """
    `corpos_dos_itens` para no PRIMEIRO item ruim e o nomeia pelo número do
    item. Num MCP de 80 linhas com 8 defeitos são 8 execuções — e cada uma
    custa uma captura de token de 600 s — para descobrir o que já estava todo
    na planilha. A CLI relê o MCP e lista todos de uma vez, pela LINHA, que é o
    que o usuário procura no Excel.
    """
    itens = [
        {"num": 1, "linha": 8, "desc_tr": "Parafuso sextavado M6", "un": "UN",
         "qtd": 10, "un_otm": None, "qtd_otm": None, "catmat": "150413"},
        {"num": 2, "linha": 9, "desc_tr": "", "un": "UN", "qtd": 5,
         "un_otm": None, "qtd_otm": None, "catmat": None},
        {"num": 3, "linha": 10, "desc_tr": "Porca sextavada M6", "un": "UN",
         "qtd": None, "un_otm": None, "qtd_otm": None, "catmat": None},
    ]
    monkeypatch.setattr(pc, "mp", McpFalso(itens=itens))

    def ruim(*a, **k):
        raise ValueError("item 2 sem descrição (TR): não dá para cotar")

    monkeypatch.setattr(pc, "rodar_ciclo", ruim)
    _sessao_falsa_no_lugar(monkeypatch, SessaoFalsa())
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--criar"])
    erro = capsys.readouterr().err
    assert codigo == 1
    assert "linha 9" in erro and "linha 10" in erro
    assert "linha 8" not in erro


def test_cli_continuar_sem_razao_nao_abre_cotacao_nova(tmp_path, monkeypatch,
                                                       capsys):
    """
    --continuar é retomar. Sem razão não há o que retomar, e seguir em frente
    abriria uma cotação NOVA na conta do usuário — o contrário do que ele
    pediu, num registro oficial que este script não desfaz.
    """
    def nao(*a, **k):
        raise AssertionError("o ciclo não pode rodar sem razão no --continuar")

    monkeypatch.setattr(pc, "rodar_ciclo", nao)
    _sessao_falsa_no_lugar(monkeypatch, SessaoFalsa())
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--continuar"])
    assert codigo == 1
    assert "--criar" in capsys.readouterr().err


def test_cli_criar_sobre_razao_existente_avisa_que_esta_retomando(
        tmp_path, monkeypatch, capsys):
    """
    --criar sobre cotação já começada não abre outra (o razão a torna
    idempotente), mas o usuário precisa saber disso: quem digita --criar espera
    começar do zero, e calar deixaria-o achando que o número na tela é de uma
    cotação nova.
    """
    arquivo = tmp_path / "MCP.xlsx"
    razao = pc.Razao.abrir(arquivo, "a")
    razao.dados["id_cotacao"] = 777
    razao.salvar()
    monkeypatch.setattr(pc, "rodar_ciclo",
                        lambda *a, **k: _resumo({1: _cotado()},
                                                razao=str(razao.caminho)))
    _sessao_falsa_no_lugar(monkeypatch, _sessao_do_fecho())
    assert pc.main(["--arquivo", str(arquivo), "--criar"]) == 0
    assert "retomando" in capsys.readouterr().out


@pytest.mark.parametrize("erro, trecho", [
    (lambda: pc.McpNaoAprovado("o MCP não está em condição de virar cotação: "
                               "falta aprovação"), "falta aprovação"),
    (lambda: pc.McpAlterado("o MCP mudou depois que a cotação começou"),
     "o MCP mudou"),
    (lambda: pc.ErroDoCompras("lançar itens: HTTP 500 Server Error"), "HTTP 500"),
])
def test_cli_erro_do_ciclo_sai_com_recado_e_sem_traceback(
        tmp_path, monkeypatch, capsys, erro, trecho):
    """
    Toda parada do ciclo tem que virar texto em português e código 1. Exceção
    que escapa sai como traceback: o usuário não sabe se a cotação entrou, e o
    reflexo de rodar de novo é o que duplica item no registro do governo.
    """
    def levanta(*a, **k):
        raise erro()

    monkeypatch.setattr(pc, "rodar_ciclo", levanta)
    _sessao_falsa_no_lugar(monkeypatch, SessaoFalsa())
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--criar"])
    saida = capsys.readouterr()
    assert codigo == 1
    assert trecho in saida.err
    assert "Traceback" not in saida.err


@pytest.mark.parametrize("erro", [
    lambda: pc.RazaoIlegivel(pc._recado_ilegivel("/tmp/MCP.cotacao.json",
                                                 "não é JSON válido")),
    lambda: pc.EtapaDesconhecida("o item 3 do razão está na etapa desconhecida "
                                 "'meio'"),
])
def test_cli_razao_quebrado_manda_recuperar_a_mao(tmp_path, monkeypatch, capsys,
                                                  erro):
    """
    Razão ilegível ou de outra versão não se conserta apagando: sem ele o
    --continuar perde o id_cotacao, abre outra cotação e relança todos os itens
    no registro do governo. A saída tem que mandar recuperar pelo número da
    cotação, à mão.
    """
    def levanta(*a, **k):
        raise erro()

    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.dados["id_cotacao"] = 777
    razao.salvar()
    monkeypatch.setattr(pc, "rodar_ciclo", levanta)
    _sessao_falsa_no_lugar(monkeypatch, SessaoFalsa())
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--continuar"])
    erro_texto = capsys.readouterr().err
    assert codigo == 1
    assert "à mão" in erro_texto and "Traceback" not in erro_texto


def test_cli_status_aponta_o_item_a_revisar_dias_depois(tmp_path, capsys):
    """
    Quando o usuário volta, o relatório da execução que cotou já rolou para
    fora do terminal; o --status é o que ele tem. Um item PRONTO com Δ% de -60%
    tem que aparecer ali como tarefa, e não só como número numa coluna de 80
    linhas. Item ainda em andamento fica de fora: nele, falta de mediana é
    trabalho pendente, não defeito.
    """
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.dados["id_cotacao"] = 777
    razao.marcar(1, id_item=11, etapa="pronto", catmat="150413", mediana=1.6,
                 delta_pct=-1.8)
    razao.marcar(2, id_item=12, etapa="pronto", catmat="333333", mediana=4.2,
                 delta_pct=-60.0)
    razao.marcar(3, id_item=13, etapa="fontes", catmat="204561")
    razao.salvar()
    assert pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--status"]) == 0
    saida = capsys.readouterr().out
    revisar = [l for l in saida.splitlines() if "fora da tolerância" in l]
    assert revisar and revisar[-1].strip().endswith("2")
    assert "sem mediana" not in saida


def test_relatorio_de_execucao_interrompida_se_declara_parcial():
    """
    A mesma tabela sai na execução completa e na interrompida. Sem marca de
    parcial, um relatório redirigido para arquivo afirma sobre a cotação
    inteira o que vale só para o pedaço cotado — e a cotação segue no
    Compras.gov com itens que nunca foram tocados.
    """
    parcial = "\n".join(pc.relatorio(_resumo({1: _cotado()}, parou_em=5)))
    completa = "\n".join(pc.relatorio(_resumo({1: _cotado()})))
    assert "PARCIAL" in parcial and "item 5" in parcial
    assert "PARCIAL" not in completa


def test_relatorio_sem_item_nenhum_nao_diz_que_esta_tudo_certo():
    """
    "nada a revisar" sobre uma lista vazia é falso sossego: não há item bom, há
    ausência de item — e a cotação, essa, existe no Compras.gov.
    """
    texto = "\n".join(pc.relatorio(_resumo({})))
    assert "nada a revisar" not in texto
    assert "item nenhum" in texto


def test_itens_impedidos_tambem_confere_o_contrato(tmp_path, monkeypatch):
    """
    `corpos_dos_itens` reprova pelo contrato além de pela montagem, e a lista
    que a CLI mostra tem que cobrir os dois motivos: um item barrado só pelo
    contrato ficaria fora dela, e o usuário consertaria a planilha inteira sem
    entender por que o ciclo continua parando nele.
    """
    monkeypatch.setattr(pc, "mp", McpFalso(itens=[
        {"num": 1, "linha": 8, "desc_tr": "Parafuso sextavado M6", "un": "UN",
         "qtd": 10, "un_otm": None, "qtd_otm": None, "catmat": "150413"}]))
    monkeypatch.setattr(pc.cs, "conferir_corpo",
                        lambda schema, corpo: ["campo 'codigo' fora do contrato"])
    problemas = pc.itens_impedidos(str(tmp_path / "MCP.xlsx"))
    assert len(problemas) == 1
    assert "linha 8" in problemas[0] and "fora do contrato" in problemas[0]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_ciclo.py tests/test_compras_sessao.py -q`
Expected: 33 falhas novas — `AttributeError: module 'pesquisa_compras' has no attribute 'relatorio'` e `AttributeError: 'Sessao' object has no attribute 'baixar'`.

- [ ] **Step 3: Write the implementation**

Em `compras_sessao.py`, o corpo da requisição sai de `pedir` para um `_montar` comum, e entra o `baixar` (tudo antes do comentário `# atalhos`):

```python
    def _montar(self, caminho, metodo, params, corpo, base,
                aceita="application/json, text/plain, */*"):
        """A requisição autenticada, sem executá-la — comum a `pedir` e `baixar`."""
        url = (base or self.base) + caminho
        if params:
            limpos = {k: v for k, v in params.items() if v is not None and v != ""}
            if limpos:
                url += "?" + urllib.parse.urlencode(limpos)
        dados = None if corpo is None else json.dumps(corpo).encode("utf-8")
        cabecalhos = {
            "Authorization": "Bearer " + self.access,
            "Accept": aceita,
            "Origin": ORIGEM,
            "Referer": REFERER,
            "User-Agent": "dev-licita/1.0",
        }
        if dados is not None:
            cabecalhos["Content-Type"] = "application/json"
        return urllib.request.Request(url, data=dados, method=metodo,
                                      headers=cabecalhos)

    def pedir(self, caminho, metodo="GET", params=None, corpo=None, base=None):
        """
        Devolve sempre um dict {status, corpo, erro} — nunca levanta por HTTP.
        status 0 significa falha de transporte (o motivo vai em 'erro').
        """
        req = self._montar(caminho, metodo, params, corpo, base)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                texto = r.read().decode("utf-8", "replace")
                return {"status": getattr(r, "status", r.getcode()),
                        "corpo": _json_ou_texto(texto), "erro": None}
        except urllib.error.HTTPError as e:
            texto = (e.read() or b"").decode("utf-8", "replace")
            return {"status": e.code, "corpo": _json_ou_texto(texto), "erro": e.reason}
        except Exception as e:
            return {"status": 0, "corpo": None, "erro": str(e)}

    def baixar(self, caminho, params=None, base=None,
               aceita="application/pdf, application/octet-stream, */*"):
        """
        GET que devolve os BYTES da resposta, sem decodificar nem interpretar.

        `pedir` lê a resposta como UTF-8 com 'replace' e ainda tenta JSON: um
        PDF passado por ali volta com cada byte inválido trocado por U+FFFD, e
        o arquivo salvo não abre. É o caso do relatório da cotação
        (`GET /v1/cotacoes/{id}/relatorio/pdf`, 200 em application/pdf).

        Mesmo contrato dos demais métodos: {status, corpo, erro}, nunca levanta
        por HTTP. Só o 2xx traz bytes em 'corpo'; erro devolve None, porque um
        corpo de erro gravado como .pdf é anexo que parece existir e não abre.
        """
        req = self._montar(caminho, "GET", params, None, base, aceita=aceita)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                return {"status": getattr(r, "status", r.getcode()),
                        "corpo": r.read(), "erro": None}
        except urllib.error.HTTPError as e:
            e.read()
            return {"status": e.code, "corpo": None, "erro": e.reason}
        except Exception as e:
            return {"status": 0, "corpo": None, "erro": str(e)}
```

E, ao fim de `pesquisa_compras.py`:

```python
# ---------------------------------------------------------------- fechamento

PDF_DETALHADO = "true"   # `detalhado` é required no contrato; é ele que traz
                         # as fontes item a item, que é o que se comprova


def caminho_do_pdf(caminho_mcp):
    """`<mcp sem extensão>.cotacao.pdf`, ao lado da planilha e do razão."""
    p = Path(caminho_mcp)
    return p.with_name(p.stem + ".cotacao.pdf")


def _reais(valor):
    """1234.5 -> '1.234,50'. Grafia brasileira, que é a da tela do Compras.gov."""
    return "{:,.2f}".format(valor).translate(str.maketrans({",": ".", ".": ","}))


def _linha_valor(valor):
    return "valor total da cotação: R$ %s" % _reais(valor)


def fechar(sessao, id_cotacao, caminho_mcp):
    """
    O fim do ciclo: valor total da cotação e relatório em PDF ao lado do MCP.

    `GET /v1/itens-cotacao/cotacao/{id}/valorTotal` devolve
    `ValorTotalRepresentation` — `valorTotalCotacao` e `possuiItemSemMetodo`.
    A segunda é a que importa: item sem método de cálculo NÃO entra no valor
    total, e concluir a pesquisa nesse estado entrega ao processo um valor que
    não cobre a lista inteira. É o caso do item que terminou sem CATMAT, que
    este ciclo deixa de propósito para uma pessoa resolver.

    `GET /v1/cotacoes/{id}/relatorio/pdf` exige o parâmetro `detalhado`
    (`required: true` no contrato — a spec e o plano o omitem). O corpo vem em
    application/pdf, então a chamada é `Sessao.baixar`: `Sessao.pedir`
    decodifica como texto e devolveria um arquivo que não abre.

    Nada aqui levanta. Quando esta função roda, a cotação já está montada no
    sistema do governo: derrubar a execução por causa de um GET apagaria da
    tela o relatório por item, que é o que o usuário precisa ler. O que não deu
    para saber sai dito como não sabido — `sem_metodo` volta None, e não False,
    porque "não li" não é "não há".

    Devolve {"linhas", "valor_total", "sem_metodo", "pdf"}.
    """
    linhas, valor, sem_metodo = [], None, None
    r = sessao.get("/v1/itens-cotacao/cotacao/%s/valorTotal" % id_cotacao)
    corpo = r["corpo"] if isinstance(r.get("corpo"), dict) else {}
    if _ok(r) and isinstance(corpo.get("valorTotalCotacao"), (int, float)):
        valor = float(corpo["valorTotalCotacao"])
        sem_metodo = bool(corpo.get("possuiItemSemMetodo"))
        linhas.append(_linha_valor(valor))
    else:
        linhas.append("não deu para ler o valor total da cotação (HTTP %s %s)"
                      % (r.get("status"), r.get("erro") or ""))

    destino = caminho_do_pdf(caminho_mcp)
    pdf = None
    r = sessao.baixar("/v1/cotacoes/%s/relatorio/pdf" % id_cotacao,
                      {"detalhado": PDF_DETALHADO})
    if _ok(r) and isinstance(r.get("corpo"), bytes) and r["corpo"]:
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(r["corpo"])
        pdf = destino
        linhas.append("relatório em PDF: %s" % destino)
    else:
        linhas.append("o relatório em PDF não veio (HTTP %s %s); baixe-o na tela "
                      "do Compras.gov — a cotação em si está montada"
                      % (r.get("status"), r.get("erro") or ""))
    return {"linhas": linhas, "valor_total": valor, "sem_metodo": sem_metodo,
            "pdf": pdf}


# ---------------------------------------------------------------- relatório

def _ordem(num):
    """
    Ordena por número de item, com o não numérico no fim.

    `sorted` cru quebra com `int` e `str` misturados, e o relatório é a última
    coisa que pode derrubar a execução: a cotação já está no sistema.
    """
    try:
        return (0, float(num), "")
    except (TypeError, ValueError):
        return (1, 0.0, str(num))


def _texto_mediana(mediana):
    """
    Preço com duas casas, que é como preço se lê; mais casas só quando o valor
    as tem. `%g` cru põe "12" ao lado de "1.62" na mesma coluna de preço.
    """
    if mediana is None:
        return "PENDENTE"
    return "%.2f" % mediana if round(mediana, 2) == round(mediana, 4) \
        else "%g" % mediana


def _texto_delta(delta):
    return "-" if delta is None else "%+.1f" % delta


def _fora_da_tolerancia(delta):
    return delta is not None and abs(delta) > TOLERANCIA_ALVO * 100


def _a_revisar(resumo, fecho=None):
    """
    O que precisa de gente, nomeando os itens.

    Item sem mediana e item com Δ% estourado são coisas diferentes e vão em
    linhas diferentes: o primeiro não tem preço nenhum na pesquisa, o segundo
    tem preço que não se parece com o preço-alvo. Misturá-los faria o usuário
    procurar a mesma coisa nos dois.

    `obs` não serve de critério único. `escolher_composicao` só preenche
    `aviso` ao descer a 2 fontes; o item cujos preços nunca alcançaram o alvo
    volta com a composição inteira e pode voltar sem observação nenhuma —
    quem o denuncia é o Δ%.
    """
    itens = resumo.get("itens") or {}
    pendentes, fora, notados = [], [], []
    for num in sorted(itens, key=_ordem):
        r = itens[num]
        if r.get("mediana") is None:
            pendentes.append(str(num))
        elif _fora_da_tolerancia(r.get("delta_pct")):
            fora.append(str(num))
        elif r.get("obs"):
            notados.append(str(num))
    avisos = []
    if fecho and fecho.get("sem_metodo") is True:
        avisos.append("há item sem método de cálculo na cotação: ele NÃO entra "
                      "no valor total, e concluir assim entrega pesquisa pela "
                      "metade")
    if fecho and fecho.get("sem_metodo") is None:
        avisos.append("não deu para ler o valor total nem saber se há item sem "
                      "método: confira na tela antes de concluir")

    if not itens:
        # "nada a revisar" sobre lista vazia é falso sossego: não há item bom,
        # há ausência de item, e é isso que o usuário precisa ir olhar
        return ["não há item nenhum neste relatório: confira o MCP e a cotação."]
    if not (pendentes or fora or notados or avisos):
        return ["nada a revisar: os %d itens saíram com mediana dentro da "
                "tolerância do preço-alvo." % len(itens)]
    quantos = len(set(pendentes) | set(fora) | set(notados))
    linhas = ["A REVISAR — %d de %d itens:" % (quantos, len(itens))]
    if pendentes:
        linhas.append("  sem mediana (PENDENTE), resolver na tela: %s"
                      % ", ".join(pendentes))
    if fora:
        linhas.append("  mediana fora da tolerância do preço-alvo: %s"
                      % ", ".join(fora))
    if notados:
        linhas.append("  com observação na tabela acima: %s" % ", ".join(notados))
    for aviso in avisos:
        linhas.append("  " + aviso)
    return linhas


def relatorio(resumo, fecho=None):
    """
    Linhas do relatório por item — é o que o usuário lê antes de concluir.

    A tabela é o dado; o bloco final é a tarefa. Numa lista de 80 itens o olho
    não acha os quatro que precisam de gente, e por isso eles saem nomeados no
    fim, depois do valor total: é a última coisa na tela antes da frase que
    lembra que concluir a cotação é ato do usuário.
    """
    itens = resumo.get("itens") or {}
    cabecalho = "cotação %s | razão em %s" % (resumo.get("id_cotacao"),
                                              resumo.get("razao"))
    if resumo.get("parou_em") is not None:
        # a mesma tabela sai na execução completa e na interrompida; sem esta
        # marca, o relatório salvo num arquivo não diz que é parcial, e a lista
        # de itens que "não têm mediana" incluiria os que nem chegaram a ser
        # cotados
        cabecalho += " | PARCIAL: o token acabou antes do item %s" \
            % resumo["parou_em"]
    linhas = [cabecalho, "",
              "%-5s %-10s %-10s %8s  %s"
              % ("item", "CATMAT", "mediana", "Δ%", "observação")]
    for num in sorted(itens, key=_ordem):
        r = itens[num]
        linhas.append(("%-5s %-10s %-10s %8s  %s"
                       % (num, r.get("catmat") or "-",
                          _texto_mediana(r.get("mediana")),
                          _texto_delta(r.get("delta_pct")),
                          r.get("obs") or "")).rstrip())
    if fecho:
        linhas.append("")
        linhas.extend(fecho["linhas"])
    linhas.append("")
    linhas.extend(_a_revisar(resumo, fecho))
    return linhas


# ------------------------------------------------- o MCP que não dá para cotar

def itens_impedidos(caminho_mcp):
    """
    TODOS os itens do MCP que não montam, com a linha da planilha.

    `corpos_dos_itens` para no primeiro item ruim, e tem que parar: ela roda no
    caminho da escrita, onde meia cotação é pior que nenhuma. Mas um MCP de 80
    linhas com oito defeitos custaria oito execuções para revelá-los, e cada
    execução custa uma captura de token de 600 s — para descobrir o que já
    estava todo na planilha antes da primeira chamada.

    Esta função é o outro lado: roda só depois que o ciclo já parou, relê o MCP
    do disco (nenhuma rede, nenhuma escrita) e devolve a lista inteira. Nomeia
    pela LINHA além do número do item, porque é a linha que o usuário procura
    no Excel — a mensagem de `corpos_dos_itens` só tem o número.
    """
    try:
        itens = mp.ler_mcp(caminho_mcp)["itens"]
    except Exception as e:
        # captura larga de propósito: esta função só roda depois que o ciclo já
        # parou, e existe para enriquecer um recado. Deixar escapar aqui uma
        # falha de leitura da planilha trocaria o erro que o usuário precisa ver
        # por outro, que não tem nada a ver com o item que derrubou o ciclo
        return ["não deu para reler o MCP para listar os demais itens: %s" % e]
    problemas = []
    for item in sorted(itens, key=lambda i: _ordem(i.get("num"))):
        onde = "linha %s" % item.get("linha")
        try:
            corpo = corpo_do_item(item)
        except ValueError as e:
            problemas.append("%s: %s" % (onde, e))
            continue
        for p in cs.conferir_corpo("NovoItemCotacaoCommand", corpo):
            problemas.append("%s: item %s reprovado pelo contrato: %s"
                             % (onde, item.get("num"), p))
    return problemas


# ---------------------------------------------------------------------- CLI

RECADO_CAPTURA = "Rode: python3 compras_sessao.py --capturar"
RECADO_CONCLUIR = ("rascunho pronto. Concluir a cotação NÃO é deste script: "
                   "revise item a item na tela do Compras.gov e conclua você "
                   "mesmo.")


def _status(caminho_mcp, saida=None):
    """
    O razão como está no disco. Não toca na rede e não escreve nada.

    A leitura é do JSON cru, e não por `Razao.abrir`: aquela exige a assinatura
    do MCP (logo, abrir a planilha) e `Razao.item` cria a entrada ao ser lida —
    um --status que passasse por ali deixaria no razão itens fantasmas, que o
    --continuar seguinte trataria como trabalho pendente de verdade.

    Razão ilegível sai como recado, não como traceback: --status é justamente o
    comando de quem já viu algo dar errado.
    """
    # o padrão é resolvido na chamada, e não na assinatura: ligado ao sys.stdout
    # do momento em que o módulo foi importado, o --status escreveria num
    # descritor que já não é a tela de quem rodou o comando
    saida = sys.stdout if saida is None else saida
    caminho = caminho_do_razao(caminho_mcp)
    if not caminho.exists():
        print("a cotação deste MCP ainda não começou (sem %s). Rode --criar."
              % caminho.name, file=saida)
        return 1
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        if not isinstance(dados, dict) or not isinstance(dados.get("itens"), dict):
            raise ValueError("não tem a forma de um razão")
    except (ValueError, OSError) as e:
        print(_recado_ilegivel(caminho, "não pôde ser lido (%s)" % e), file=saida)
        return 1

    itens = dados.get("itens") or {}
    print("cotação %s | razão em %s | %d itens"
          % (dados.get("id_cotacao"), caminho, len(itens)), file=saida)
    print("%-5s %-10s %-10s %-10s %8s"
          % ("item", "etapa", "CATMAT", "mediana", "Δ%"), file=saida)
    faltam, prontos = [], {}
    for num in sorted(itens, key=_ordem):
        item = itens[num] or {}
        etapa = item.get("etapa") or "?"
        if etapa == ETAPAS[-1]:
            prontos[num] = _resultado_do_item(item)
        else:
            faltam.append(str(num))
        print("%-5s %-10s %-10s %-10s %8s"
              % (num, etapa, item.get("catmat") or "-",
                 _texto_mediana(item.get("mediana")),
                 _texto_delta(item.get("delta_pct"))), file=saida)
    if faltam:
        print("%s para o rascunho ficar pronto: %s. Rode --continuar com token "
              "novo." % ("falta 1 item" if len(faltam) == 1
                         else "faltam %d itens" % len(faltam),
                         ", ".join(faltam)), file=saida)
    # o bloco do que precisa de gente sai também aqui, e não só na execução que
    # cotou: o usuário volta a este comando dias depois, quando a tela daquela
    # execução já rolou para fora do terminal. Só os itens prontos entram — no
    # item ainda em andamento, falta mediana é trabalho pendente, não defeito
    if prontos:
        for linha in _a_revisar({"itens": prontos}):
            print(linha, file=saida)
    return 0


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(
        description="Ciclo MCP -> cotação no Compras.gov -> MCP.",
        epilog="O script para no rascunho pronto: concluir a cotação é ato do "
               "usuário, na tela.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--arquivo", required=True, help="caminho do .xlsx do MCP aprovado")
    # as três ações se excluem: --criar --continuar juntos não têm leitura
    # honesta, e adivinhar qual vale é adivinhar sobre registro oficial
    acao = p.add_mutually_exclusive_group()
    acao.add_argument("--criar", action="store_true",
                      help="começa a cotação no Compras.gov a partir do MCP")
    acao.add_argument("--continuar", action="store_true",
                      help="retoma de onde o razão parou (token novo)")
    acao.add_argument("--status", action="store_true",
                      help="mostra o razão; não toca na rede")
    a = p.parse_args(argv)

    if a.status or not (a.criar or a.continuar):
        return _status(a.arquivo)

    razao_existe = caminho_do_razao(a.arquivo).exists()
    if a.continuar and not razao_existe:
        # seguir aqui abriria uma cotação NOVA na conta do usuário, que é o
        # contrário de retomar — e este script não desfaz registro oficial
        print("a cotação deste MCP ainda não começou (sem %s): não há o que "
              "continuar. Rode --criar." % caminho_do_razao(a.arquivo).name,
              file=sys.stderr)
        return 1
    if a.criar and razao_existe:
        print("a cotação deste MCP já começou (%s): retomando de onde parou, "
              "sem abrir outra." % caminho_do_razao(a.arquivo).name)

    try:
        sessao = cs.Sessao.do_arquivo()
    except (cs.SemSessao, cs.SessaoExpirada) as e:
        print("%s\n%s" % (e, RECADO_CAPTURA), file=sys.stderr)
        return 1

    try:
        resumo = rodar_ciclo(sessao, a.arquivo)
    except SessaoAcabando as e:
        # o caso normal: 600 s de token. O que já foi cotado está no resumo da
        # exceção e no MCP; fechar a cotação agora só tomaria 401
        if e.resumo:
            for linha in relatorio(e.resumo):
                print(linha)
        print("\n%s\n%s" % (e, RECADO_CAPTURA), file=sys.stderr)
        return 1
    except McpNaoAprovado as e:
        print(str(e), file=sys.stderr)
        return 1
    except McpAlterado as e:
        print(str(e), file=sys.stderr)
        return 1
    except RazaoIlegivel as e:
        print(str(e), file=sys.stderr)
        return 1
    except EtapaDesconhecida as e:
        print("%s\nRecupere à mão, pelo número da cotação no Compras.gov: "
              "apagar o razão faria o --continuar abrir outra cotação e "
              "duplicar os itens no registro do governo." % e, file=sys.stderr)
        return 1
    except ErroDoCompras as e:
        print("o Compras.gov recusou: %s" % e, file=sys.stderr)
        return 1
    except ValueError as e:
        problemas = itens_impedidos(a.arquivo) or [str(e)]
        print("o MCP tem item que não dá para cotar:", file=sys.stderr)
        for problema in problemas:
            print("  %s" % problema, file=sys.stderr)
        print("Conserte essas linhas na planilha e rode --continuar: o que já "
              "entrou na cotação não é refeito.", file=sys.stderr)
        return 1

    fecho = fechar(sessao, resumo["id_cotacao"], a.arquivo)
    for linha in relatorio(resumo, fecho):
        print(linha)
    print("\n%s" % RECADO_CONCLUIR)
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_ciclo.py tests/test_compras_sessao.py -q`
Expected: 94 + 50 = 144 passed.

Depois, a suíte inteira a partir da raiz do repo: `python3 -m pytest -q` → 598 passed, 7 skipped.

- [ ] **Step 5: Verify by mutation**

Uma de cada vez, desfazendo em seguida:

| mutação | teste que tem que falhar |
|---|---|
| tirar `{"detalhado": PDF_DETALHADO}` do download do PDF | `test_fechar_manda_o_detalhado_que_o_contrato_exige` |
| trocar `sessao.baixar(...)` por `sessao.pedir(..., "GET", ...)` no download do PDF | `test_fechar_manda_o_detalhado_que_o_contrato_exige` |
| `if _ok(r) and isinstance(r.get("corpo"), bytes) and r["corpo"]:` → `if _ok(r):` | `test_resposta_que_nao_e_pdf_nao_vira_arquivo` |
| `sem_metodo = bool(corpo.get("possuiItemSemMetodo"))` → `sem_metodo = False` | `test_fechar_avisa_quando_ha_item_sem_metodo` |
| `linhas, valor, sem_metodo = [], None, None` → `..., False` | `test_valor_total_que_falha_nao_afirma_que_esta_tudo_certo` |
| levantar em vez de avisar quando o PDF não vem | `test_pdf_que_nao_veio_nao_derruba_o_fecho` (e mais dois) |
| em `_a_revisar`, `elif _fora_da_tolerancia(r.get("delta_pct")):` → `elif False:` | `test_relatorio_denuncia_o_delta_grande_mesmo_sem_observacao`, `test_relatorio_junta_num_bloco_os_itens_a_revisar` e `test_cli_status_aponta_o_item_a_revisar_dias_depois` |
| em `_a_revisar`, `if not itens:` → `if False:` | `test_relatorio_sem_item_nenhum_nao_diz_que_esta_tudo_certo` |
| em `relatorio`, `if resumo.get("parou_em") is not None:` → `if False:` | `test_relatorio_de_execucao_interrompida_se_declara_parcial` |
| em `_status`, `except (ValueError, OSError)` → `except KeyboardInterrupt` | `test_cli_status_com_razao_ilegivel_nao_sai_como_traceback` |
| em `_status`, `if not caminho.exists():` → `if False:` | `test_cli_status_sem_razao_diz_que_nao_comecou` |
| em `_status`, `if etapa == ETAPAS[-1]:` → `if True:` | `test_cli_status_diz_quantos_itens_faltam` e `test_cli_status_aponta_o_item_a_revisar_dias_depois` |
| em `_status`, `if faltam:` → `if False:` | `test_cli_status_diz_quantos_itens_faltam` |
| em `_status`, `if prontos:` → `if False:` | `test_cli_status_aponta_o_item_a_revisar_dias_depois` |
| em `main`, `if a.status or not (a.criar or a.continuar):` → `if False:` | os seis testes do `--status` |
| em `main`, `if a.continuar and not razao_existe:` → `if False:` | `test_cli_continuar_sem_razao_nao_abre_cotacao_nova` |
| em `main`, `if a.criar and razao_existe:` → `if False:` | `test_cli_criar_sobre_razao_existente_avisa_que_esta_retomando` |
| em `main`, `problemas = itens_impedidos(a.arquivo) or [str(e)]` → `[str(e)]` | `test_cli_lista_todos_os_itens_que_nao_montam` |
| em `main`, apagar o `print` do `RECADO_CONCLUIR` | `test_cli_completo_relata_fecha_e_deixa_o_concluir_com_o_usuario` |
| em `main`, `if e.resumo:` no `except SessaoAcabando` → `if False:` | `test_cli_interrompido_relata_o_parcial_e_manda_capturar` |
| em `main`, `except (cs.SemSessao, cs.SessaoExpirada)` → só `cs.SemSessao` | `test_cli_token_vencido_tambem_orienta_a_captura` |
| em `main`, não capturar `EtapaDesconhecida` | `test_cli_razao_quebrado_manda_recuperar_a_mao` |
| em `itens_impedidos`, `for p in cs.conferir_corpo("NovoItemCotacaoCommand", corpo):` → `for p in []:` | `test_itens_impedidos_tambem_confere_o_contrato` |
| em `Sessao.baixar`, decodificar o corpo (`r.read().decode(...)`) | `test_baixar_devolve_os_bytes_crus` |
| em `Sessao.baixar`, deixar o `HTTPError` subir | `test_baixar_nao_levanta_por_http` |

**Fechadas em `e315b25`.** As mutações abaixo sobreviveram à varredura de 2026-09-19 e ganharam teste depois: hoje cada uma derruba um teste quando a guarda sai. A lista fica como registro do que estava descoberto, não do que está.

**Mutações que sobreviveram**, conferidas na regeração — as três são cosméticas ou defensivas, e nenhuma toca no que vai ao registro do governo:

- em `_texto_mediana`, cair direto em `"%g" % mediana`: a coluna fica com `12` ao lado de `1.62`, e nenhum teste confere as duas casas.
- em `_ordem`, deixar o `TypeError`/`ValueError` subir: nenhum teste passa número de item não numérico pelo relatório.
- em `_status`, `saida = sys.stdout if saida is None else saida` → `saida = saida`: o padrão resolvido na chamada não tem guarda (os testes sempre passam `saida` ou usam `capsys`).

- [ ] **Step 6: Commit**

```bash
cd /home/luc/DEV_Licita
git add skills/licitacao-publica/scripts/pesquisa_compras.py skills/licitacao-publica/scripts/compras_sessao.py tests/test_pesquisa_ciclo.py tests/test_compras_sessao.py docs/apis_governo.md
git commit -m "etapa 3: CLI do ciclo e relatório por item para revisão"
```

---

### Task 11: Documentação e estado do projeto

**Files:**
- Modify: `skills/licitacao-publica/references/mcp.md`
- Modify: `CLAUDE.md`
- Modify: `.planning/STATE.md`

- [ ] **Step 1: Documentar o ciclo na referência da skill**

Acrescente ao fim de `skills/licitacao-publica/references/mcp.md`:

```markdown
## Etapa 3 — a cotação no Compras.gov

Com o MCP aprovado:

    python3 compras_sessao.py --capturar          # token do navegador, vale 10 min
    python3 pesquisa_compras.py --arquivo MCP.xlsx --criar

O token vence no meio de listas grandes; isso é esperado. Capture de novo e:

    python3 pesquisa_compras.py --arquivo MCP.xlsx --continuar

`--status` mostra o livro-razão (`<mcp>.cotacao.json`) sem tocar na rede.

O que o script faz e o que não faz:

- lança os itens, testa candidatos de CATMAT no próprio item, busca as compras,
  lança o preço de internet como fonte manual (inciso III) e compõe a mediana
  pelos extremos até chegar perto do preço-alvo;
- grava CATMAT e mediana de volta no MCP (STATUS `COTADO`, ou `PENDENTE` quando
  nenhum candidato deu preço na faixa);
- **não conclui a cotação**: isso é ato do usuário, na tela, depois de revisar o
  relatório.
```

- [ ] **Step 2: Atualizar o CLAUDE.md**

Na seção que lista os scripts da skill, acrescente:

```markdown
- `pesquisa_compras.py` — ciclo MCP → cotação no Compras.gov → MCP (etapa 3).
  Reentrante pelo livro-razão `<mcp>.cotacao.json`, porque o token vive 600 s.
- `compras_sessao.py` — sessão autenticada no Pesquisa de Preços; `--capturar`
  traz o token do navegador sem passar pelo terminal.
```

- [ ] **Step 3: Atualizar o estado do projeto**

Em `.planning/STATE.md`, atualize `stopped_at`, `last_activity` e `last_activity_desc` para refletir a etapa 3 concluída e a etapa 4 (DFD/ETP/TR a partir do MCP) como próxima.

- [ ] **Step 4: Commit**

```bash
cd /home/luc/DEV_Licita
git add skills/licitacao-publica/references/mcp.md CLAUDE.md .planning/STATE.md
git commit -m "docs: o ciclo MCP -> cotação -> MCP na referência da skill"
```

---

## Verificação final

- [ ] `cd /home/luc/DEV_Licita && python3 -m pytest -q` — suíte inteira verde
- [ ] Nenhum arquivo novo contém token, CPF ou dado de sessão
- [ ] `git status` limpo
- [ ] Teste de fumaça com o sistema real, com o usuário presente: capturar token,
      `--criar` num MCP aprovado de poucos itens, conferir na tela que a cotação
      tem os itens, o CATMAT, a fonte manual com o link e a composição esperada.
      **Responder as quatro perguntas em aberto**, todas registradas em
      `docs/apis_governo.md` § "Resta confirmar em execução" com o procedimento
      de cada uma: (1) o `PUT` de CATMAT zera as fontes já buscadas do item?
      (2) o backend devolve `descricao`, `codigo` e `quantidade` inalterados na
      leitura de volta, de que a reconciliação depende? (3) o `PUT` de CATMAT
      aceita o corpo `[]`? (4) com que estado de "Compor" nasce a fonte manual?
      Nenhuma delas bloqueia o ciclo — ele foi escrito para funcionar sem as
      respostas —, mas as quatro saem de uma única cotação pequena.
