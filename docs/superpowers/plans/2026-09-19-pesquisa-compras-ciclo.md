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


def test_sincronizar_grava_catmat_e_mediana(mcp):
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42}})
    item = [i for i in mp.ler_mcp(mcp)["itens"] if i["num"] == 1][0]
    assert item["catmat"] == "150413"
    assert item["mediana"] == 1.42


def test_sincronizar_nao_toca_na_descricao_do_usuario(mcp):
    """O CATMAT da pesquisa nunca reescreve a descrição — regra do processo."""
    antes = [i for i in mp.ler_mcp(mcp)["itens"] if i["num"] == 1][0]["desc_tr"]
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "999999", "mediana": 9.99}})
    depois = [i for i in mp.ler_mcp(mcp)["itens"] if i["num"] == 1][0]["desc_tr"]
    assert depois == antes


def test_item_cotado_recebe_status_cotado(mcp):
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42}})
    item = [i for i in mp.ler_mcp(mcp)["itens"] if i["num"] == 1][0]
    assert item["status"] == mp.STATUS_COTADO


def test_item_sem_mediana_fica_pendente(mcp):
    """
    Parte de uma mediana já gravada: `_cel(..., None)` do openpyxl NÃO apaga
    célula, e sem esse passo o teste passaria sem exercitar o apagamento.
    """
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 7.77}})
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": None, "mediana": None,
                                      "obs": "nenhum CATMAT deu preço na faixa"}})
    item = [i for i in mp.ler_mcp(mcp)["itens"] if i["num"] == 1][0]
    assert item["mediana"] is None
    assert item["status"] == mp.STATUS_PENDENTE
    assert "faixa" in (item["obs"] or "")


def test_item_fora_do_resultado_fica_como_estava(mcp):
    """Sincronizar parcialmente é o caso normal: o token venceu no meio."""
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42}})
    item2 = [i for i in mp.ler_mcp(mcp)["itens"] if i["num"] == 2][0]
    assert item2["mediana"] is None
    assert item2["status"] != mp.STATUS_COTADO


def test_delta_continua_formula_viva(mcp):
    """Δ% é fórmula: gravar valor calculado congelaria a planilha."""
    mp.sincronizar_pesquisa(mcp, {1: {"catmat": "150413", "mediana": 1.42}})
    wb = openpyxl.load_workbook(mcp)
    ws = wb["ITENS"]
    linha = [i for i in mp.ler_mcp(mcp)["itens"] if i["num"] == 1][0]["linha"]
    assert str(ws.cell(linha, mp.IDX["delta"]).value).startswith("=")


def test_numero_de_item_inexistente_e_erro_e_nao_silencio(mcp):
    with pytest.raises(ValueError) as e:
        mp.sincronizar_pesquisa(mcp, {99: {"catmat": "1", "mediana": 1.0}})
    assert "99" in str(e.value)


def test_sincronizar_duas_vezes_e_idempotente(mcp):
    resultado = {1: {"catmat": "150413", "mediana": 1.42}}
    mp.sincronizar_pesquisa(mcp, resultado)
    mp.sincronizar_pesquisa(mcp, resultado)
    item = [i for i in mp.ler_mcp(mcp)["itens"] if i["num"] == 1][0]
    assert item["mediana"] == 1.42 and item["catmat"] == "150413"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_mcp_sincronizar.py -q`
Expected: 8 failures, `AttributeError: module 'mcp_processo' has no attribute 'sincronizar_pesquisa'`

- [ ] **Step 3: Write the implementation**

Em `mcp_processo.py`, acrescente a constante junto das outras (perto de `STATUS_ALVO_PESQUISA`, linha ~57):

```python
STATUS_COTADO = "COTADO"
```

E a função, depois de `alvo_pela_pesquisa`:

```python
def sincronizar_pesquisa(caminho, resultados):
    """
    A volta do ciclo: grava no MCP o CATMAT e a mediana da cotação oficial.

    resultados: {num_do_item: {"catmat": str|None, "mediana": float|None,
                               "obs": str|None}}

    Item com mediana vira COTADO; sem mediana, PENDENTE. Sincronizar só parte
    dos itens é o caso normal — o token do Compras.gov vence no meio. Item
    ausente do dicionário fica exatamente como estava.

    A descrição NUNCA é tocada: o CATMAT da pesquisa não reescreve o texto do
    usuário. Δ% continua fórmula viva — gravar o valor calculado congelaria a
    planilha.
    """
    wb = load_workbook(caminho)
    ws = wb["ITENS"]
    por_num = {item["num"]: linha for linha, item in _linhas_de_itens(ws)}
    desconhecidos = [n for n in resultados if n not in por_num]
    if desconhecidos:
        raise ValueError("MCP não tem o item %s: a cotação e a planilha "
                         "divergiram" % ", ".join(str(n) for n in desconhecidos))
    for num, r in resultados.items():
        linha = por_num[num]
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
        if r.get("obs"):
            _cel(ws, linha, IDX["obs"], r["obs"])
    _salvar(wb, caminho)
    return caminho
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_mcp_sincronizar.py -q`
Expected: 8 passed

- [ ] **Step 5: Run the whole suite — this task touches a shared module**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest -q`
Expected: tudo passa; nenhum teste antigo quebrado

- [ ] **Step 6: Verify by mutation**

Troque `_apagar(ws, linha, IDX["mediana"])` por `_cel(ws, linha, IDX["mediana"], None)` — `test_item_sem_mediana_fica_pendente` tem que falhar (é a armadilha do openpyxl que o repo já documenta: `_cel` com None não apaga nada). Troque o `raise ValueError` por `continue` — `test_numero_de_item_inexistente_e_erro_e_nao_silencio` tem que falhar. Desfaça as duas.

- [ ] **Step 7: Commit**

```bash
cd /home/luc/DEV_Licita
git add skills/licitacao-publica/scripts/mcp_processo.py tests/test_mcp_sincronizar.py
git commit -m "MCP: a cotação escreve CATMAT e mediana de volta na planilha"
```

---

### Task 7: A ida — criar a cotação e lançar os itens

**Files:**
- Modify: `skills/licitacao-publica/scripts/pesquisa_compras.py`
- Test: `tests/test_pesquisa_ciclo.py`

- [ ] **Step 1: Write the failing tests**

Crie `tests/test_pesquisa_ciclo.py`:

```python
"""
test_pesquisa_ciclo.py — a orquestração do ciclo MCP -> cotação -> MCP.

Nenhum teste toca a rede: a sessão é um dublê que registra as chamadas e
devolve respostas no mesmo formato do cliente real
({"status", "corpo", "erro"}).
"""
import pytest

import pesquisa_compras as pc


class SessaoFalsa:
    """Dublê da Sessao: registra chamadas e responde por rota."""

    def __init__(self, respostas=None, segundos=600):
        self.chamadas = []
        self.respostas = respostas or {}
        self._segundos = segundos

    @property
    def segundos(self):
        return self._segundos

    def valida(self, folga=30):
        return self._segundos > folga

    def pedir(self, caminho, metodo="GET", params=None, corpo=None, base=None):
        self.chamadas.append((metodo, caminho, corpo))
        for chave, resposta in self.respostas.items():
            if chave in caminho:
                return resposta
        return {"status": 200, "corpo": {}, "erro": None}

    def get(self, c, params=None):
        return self.pedir(c, "GET", params=params)

    def post(self, c, corpo, params=None):
        return self.pedir(c, "POST", params=params, corpo=corpo)

    def put(self, c, corpo, params=None):
        return self.pedir(c, "PUT", params=params, corpo=corpo)

    def compor_fonte(self, id_fonte, compor):
        return self.put("/v1/itens-cotacao-fonte/%s" % id_fonte, bool(compor))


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


def test_criar_cotacao_grava_o_id_no_razao(tmp_path):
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
    pc.criar_cotacao(sessao, razao, {"objeto": "x", "nup": "y"})
    assert len(sessao.chamadas) == antes
    assert razao.dados["id_cotacao"] == 777


def test_criar_cotacao_manda_titulo_e_nup(tmp_path):
    sessao = SessaoFalsa({"/v1/cotacoes": {"status": 201, "corpo": {"idCotacao": 7},
                                           "erro": None}})
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    pc.criar_cotacao(sessao, razao, {"objeto": "carpintaria",
                                     "nup": "63000.000001/2026-11"})
    basicas = [c for c in sessao.chamadas if "informacoes-basicas" in c[1]]
    assert basicas and basicas[0][0] == "PUT"
    assert "carpintaria" in basicas[0][2]["titulo"]
    assert "63000.000001/2026-11" in basicas[0][2]["observacao"]


def test_falha_ao_criar_cotacao_vira_erro_com_o_status(tmp_path):
    sessao = SessaoFalsa({"/v1/cotacoes": {"status": 500, "corpo": None,
                                           "erro": "Server Error"}})
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.criar_cotacao(sessao, razao, {"objeto": "x", "nup": "y"})
    assert "500" in str(e.value)


def test_lancar_itens_guarda_um_id_por_item(tmp_path):
    sessao = SessaoFalsa({"/v1/itens-cotacao/cotacao/": {
        "status": 201,
        "corpo": [{"idItemCotacao": 11}, {"idItemCotacao": 12}], "erro": None}})
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.dados["id_cotacao"] = 777
    pc.lancar_itens(sessao, razao, _itens())
    assert razao.item(1)["id_item"] == 11
    assert razao.item(2)["id_item"] == 12
    assert razao.concluiu(1, "itens") and razao.concluiu(2, "itens")


def test_lancar_itens_e_uma_chamada_so(tmp_path):
    """O POST recebe array: um item por chamada multiplicaria o custo do token."""
    sessao = SessaoFalsa({"/v1/itens-cotacao/cotacao/": {
        "status": 201,
        "corpo": [{"idItemCotacao": 11}, {"idItemCotacao": 12}], "erro": None}})
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.dados["id_cotacao"] = 777
    pc.lancar_itens(sessao, razao, _itens())
    posts = [c for c in sessao.chamadas if c[0] == "POST"]
    assert len(posts) == 1
    assert isinstance(posts[0][2], list) and len(posts[0][2]) == 2


def test_lancar_itens_e_idempotente(tmp_path):
    sessao = SessaoFalsa({"/v1/itens-cotacao/cotacao/": {
        "status": 201,
        "corpo": [{"idItemCotacao": 11}, {"idItemCotacao": 12}], "erro": None}})
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.dados["id_cotacao"] = 777
    pc.lancar_itens(sessao, razao, _itens())
    antes = len(sessao.chamadas)
    pc.lancar_itens(sessao, razao, _itens())
    assert len(sessao.chamadas) == antes


def test_resposta_com_menos_ids_que_itens_e_erro(tmp_path):
    """Casar id com item pela ordem exige que a contagem bata; senão troca item."""
    sessao = SessaoFalsa({"/v1/itens-cotacao/cotacao/": {
        "status": 201, "corpo": [{"idItemCotacao": 11}], "erro": None}})
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.dados["id_cotacao"] = 777
    with pytest.raises(pc.ErroDoCompras) as e:
        pc.lancar_itens(sessao, razao, _itens())
    assert "2" in str(e.value) and "1" in str(e.value)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_ciclo.py -q`
Expected: 8 failures, `has no attribute 'criar_cotacao'`

- [ ] **Step 3: Write the implementation**

Acrescente a `pesquisa_compras.py`:

```python
# ---------------------------------------------------------------- ida


class ErroDoCompras(Exception):
    """O backend do Compras.gov recusou uma escrita."""


def _ok(resposta):
    return 200 <= resposta["status"] < 300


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


def criar_cotacao(sessao, razao, processo):
    """
    Cria a cotação e grava o título e o NUP. Idempotente pelo razão: com id
    já gravado, não abre uma segunda cotação vazia no sistema do governo.
    """
    if razao.dados.get("id_cotacao"):
        return razao.dados["id_cotacao"]
    r = sessao.post("/v1/cotacoes", None)
    if not _ok(r):
        raise _falhou("criar cotação", r)
    id_cotacao = _id_da_resposta(r["corpo"], "idCotacao")
    if not id_cotacao:
        raise ErroDoCompras("cotação criada sem id na resposta: %r" % (r["corpo"],))
    razao.dados["id_cotacao"] = id_cotacao
    razao.salvar()
    basicas = {"titulo": _corta("Pesquisa de preços - %s"
                                % (processo.get("objeto") or "processo"), 100),
               "observacao": _corta("NUP %s" % (processo.get("nup") or "-"), 500)}
    r = sessao.put("/v1/cotacoes/%s/informacoes-basicas" % id_cotacao, basicas)
    if not _ok(r):
        raise _falhou("gravar informações básicas", r)
    return id_cotacao


def lancar_itens(sessao, razao, itens):
    """
    Manda a lista inteira do MCP numa chamada e casa os ids devolvidos com os
    itens pela ordem. Idempotente: item que já tem id no razão não é relançado.
    """
    pendentes = [i for i in sorted(itens, key=lambda i: i["num"])
                 if not razao.item(i["num"])["id_item"]]
    if not pendentes:
        return
    corpos = corpos_dos_itens(pendentes)
    r = sessao.post("/v1/itens-cotacao/cotacao/%s" % razao.dados["id_cotacao"], corpos)
    if not _ok(r):
        raise _falhou("lançar itens", r)
    devolvidos = r["corpo"] if isinstance(r["corpo"], list) else []
    if len(devolvidos) != len(pendentes):
        raise ErroDoCompras(
            "o Compras.gov devolveu %d ids para %d itens enviados: sem contagem "
            "igual não dá para casar id com item pela ordem — confira a cotação "
            "na tela antes de continuar" % (len(devolvidos), len(pendentes)))
    for item, devolvido in zip(pendentes, devolvidos):
        razao.marcar(item["num"],
                     id_item=_id_da_resposta(devolvido, "idItemCotacao"),
                     etapa="itens")
    razao.salvar()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_ciclo.py -q`
Expected: 8 passed

- [ ] **Step 5: Verify by mutation**

Troque `if razao.dados.get("id_cotacao"): return ...` por `pass` — `test_criar_cotacao_e_idempotente` tem que falhar. Troque `if len(devolvidos) != len(pendentes):` por `if False:` — `test_resposta_com_menos_ids_que_itens_e_erro` tem que falhar. Desfaça.

- [ ] **Step 6: Commit**

```bash
cd /home/luc/DEV_Licita
git add skills/licitacao-publica/scripts/pesquisa_compras.py tests/test_pesquisa_ciclo.py
git commit -m "etapa 3: cria a cotação e lança a lista de itens numa chamada só"
```

---

### Task 8: CATMAT candidato, busca de fontes e composição aplicada

**Files:**
- Modify: `skills/licitacao-publica/scripts/pesquisa_compras.py`
- Test: `tests/test_pesquisa_ciclo.py` (acrescentar ao fim)

- [ ] **Step 1: Write the failing tests**

Acrescente ao fim de `tests/test_pesquisa_ciclo.py`:

```python


# ------------------------------------------------------------------ item a item

def _fontes_resposta(*precos):
    return {"status": 200,
            "corpo": [{"idItemCotacaoFonte": 900 + i, "precoUnitario": p,
                       "compoeConsolidacao": True}
                      for i, p in enumerate(precos)],
            "erro": None}


def test_candidatos_comecam_pelo_catmat_do_mcp():
    """O CATMAT que o usuário já pôs na planilha é a primeira hipótese."""
    item = {"num": 1, "catmat": "150413", "desc_tr": "Parafuso M6", "alvo": 1.6}
    assert pc.candidatos_catmat(item, sugerir=lambda d: ["999999"])[0] == "150413"


def test_candidatos_seguem_com_as_sugestoes_sem_repetir():
    item = {"num": 1, "catmat": "150413", "desc_tr": "Parafuso M6", "alvo": 1.6}
    assert pc.candidatos_catmat(
        item, sugerir=lambda d: ["150413", "222"]) == ["150413", "222"]


def test_item_sem_catmat_usa_so_as_sugestoes():
    item = {"num": 1, "catmat": None, "desc_tr": "Parafuso M6", "alvo": 1.6}
    assert pc.candidatos_catmat(item, sugerir=lambda d: ["222", "333"]) == ["222", "333"]


def test_candidato_serve_quando_ha_preco_na_faixa_do_alvo():
    assert pc.candidato_serve([{"id": 1, "preco": 1.5}], alvo=1.6) is True


def test_candidato_nao_serve_com_tudo_fora_da_faixa():
    """Preço 60x o alvo é outro item; aceitar isso arruína a mediana."""
    assert pc.candidato_serve([{"id": 1, "preco": 99.0}], alvo=1.6) is False


def test_aplicar_catmat_e_buscar_fontes_grava_o_escolhido(tmp_path):
    sessao = SessaoFalsa({"/v1/itens-cotacao-fonte/item-cotacao/":
                          _fontes_resposta(1.4, 1.6, 1.8)})
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.marcar(1, id_item=11, etapa="itens")
    item = {"num": 1, "catmat": "150413", "desc_tr": "Parafuso M6", "alvo": 1.6}
    fontes = pc.buscar_fontes_do_item(sessao, razao, item, filtro={},
                                      sugerir=lambda d: [])
    assert razao.item(1)["catmat"] == "150413"
    assert len(fontes) == 3
    assert razao.concluiu(1, "fontes")


def test_candidato_ruim_e_descartado_e_o_proximo_e_tentado(tmp_path):
    chamadas_catmat = []

    class Sessao2(SessaoFalsa):
        def pedir(self, caminho, metodo="GET", params=None, corpo=None, base=None):
            self.chamadas.append((metodo, caminho, corpo))
            if "/v1/itens-cotacao/11/" in caminho:
                chamadas_catmat.append(caminho)
                return {"status": 200, "corpo": {}, "erro": None}
            if "itens-cotacao-fonte/item-cotacao/" in caminho:
                # o primeiro candidato traz preço absurdo; o segundo, na faixa
                precos = (99.0,) if len(chamadas_catmat) == 1 else (1.5, 1.6)
                return _fontes_resposta(*precos)
            return {"status": 200, "corpo": {}, "erro": None}

    sessao = Sessao2()
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.marcar(1, id_item=11, etapa="itens")
    item = {"num": 1, "catmat": "150413", "desc_tr": "Parafuso M6", "alvo": 1.6}
    fontes = pc.buscar_fontes_do_item(sessao, razao, item, filtro={},
                                      sugerir=lambda d: ["777777"])
    assert razao.item(1)["catmat"] == "777777"
    assert razao.item(1)["candidatos_testados"] == ["150413", "777777"]
    assert len(fontes) == 2


def test_nenhum_candidato_serve_deixa_o_item_sem_catmat(tmp_path):
    sessao = SessaoFalsa({"/v1/itens-cotacao-fonte/item-cotacao/":
                          _fontes_resposta(500.0)})
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.marcar(1, id_item=11, etapa="itens")
    item = {"num": 1, "catmat": "150413", "desc_tr": "Parafuso M6", "alvo": 1.6}
    fontes = pc.buscar_fontes_do_item(sessao, razao, item, filtro={},
                                      sugerir=lambda d: [])
    assert fontes == []
    assert razao.item(1)["catmat"] is None


def test_aplicar_composicao_desliga_so_as_fontes_de_fora(tmp_path):
    sessao = SessaoFalsa()
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.marcar(1, id_item=11, etapa="manual")
    fontes = [{"id": 901, "preco": 1.0}, {"id": 902, "preco": 1.6},
              {"id": 903, "preco": 1.7}, {"id": 904, "preco": 400.0}]
    resultado = pc.aplicar_composicao(sessao, razao, 1, fontes, alvo=1.6)
    desligadas = [c for c in sessao.chamadas if c[0] == "PUT" and c[2] is False]
    assert [c[1].rsplit("/", 1)[-1] for c in desligadas] == ["904"]
    assert resultado["mediana"] == 1.6
    assert razao.item(1)["composicao"] == resultado["dentro"]
    assert razao.concluiu(1, "composto")


def test_aplicar_composicao_nao_mexe_no_que_ja_esta_certo(tmp_path):
    """Chamada à toa gasta a janela de 10 min do token."""
    sessao = SessaoFalsa()
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.marcar(1, id_item=11, etapa="manual")
    fontes = [{"id": 901, "preco": 1.5}, {"id": 902, "preco": 1.6},
              {"id": 903, "preco": 1.7}]
    pc.aplicar_composicao(sessao, razao, 1, fontes, alvo=1.6)
    assert [c for c in sessao.chamadas if c[0] == "PUT"] == []
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_ciclo.py -q`
Expected: 10 novas falhas, `has no attribute 'candidatos_catmat'`

- [ ] **Step 3: Write the implementation**

Acrescente a `pesquisa_compras.py`:

```python
# ---------------------------------------------------------------- item a item

MARGEM_FAIXA = 3.0   # mesma faixa de precos_abertos.compor_mediana
MAX_CANDIDATOS = 4


def candidatos_catmat(item, sugerir=None):
    """
    CATMAT a testar, em ordem: o que o usuário já pôs no MCP primeiro, depois
    os sugeridos pela descrição. Sem repetição e no máximo MAX_CANDIDATOS — o
    token dura 10 min e cada candidato custa duas chamadas.
    """
    sugerir = sugerir or pa.sugerir_catmat
    ordem = []
    if (item.get("catmat") or "").strip():
        ordem.append(str(item["catmat"]).strip())
    for c in (sugerir(item.get("desc_tr") or item.get("desc_pedido") or "") or []):
        codigo = str(c.get("codigo") if isinstance(c, dict) else c).strip()
        if codigo and codigo not in ordem:
            ordem.append(codigo)
    return ordem[:MAX_CANDIDATOS]


def candidato_serve(fontes, alvo, margem=MARGEM_FAIXA):
    """
    O candidato presta se pelo menos um preço cai na faixa do alvo. Fora da
    faixa é outro item: aceitar isso "acerta" o alvo com preço que não
    representa o que se compra.
    """
    if not fontes or not alvo:
        return False
    return any(alvo / margem <= f["preco"] <= alvo * margem for f in fontes)


def _fontes_normalizadas(corpo):
    """[{'id', 'preco'}] a partir da resposta de fontes do item."""
    linhas = corpo if isinstance(corpo, list) else (corpo or {}).get("content") or []
    saida = []
    for linha in linhas:
        preco = linha.get("precoUnitario")
        id_fonte = linha.get("idItemCotacaoFonte")
        if preco is not None and id_fonte is not None:
            # 'compoe' é o estado atual do checkbox: com ele, aplicar_composicao
            # só chama o backend para o que precisa mudar
            saida.append({"id": id_fonte, "preco": float(preco),
                          "compoe": bool(linha.get("compoeConsolidacao", True))})
    return saida


def buscar_fontes_do_item(sessao, razao, item, filtro, sugerir=None):
    """
    Testa os candidatos de CATMAT no próprio item — trocar o código é uma
    chamada, então não se cria nem se exclui item para testar. Para no
    primeiro candidato que traz preço na faixa do alvo; devolve as fontes.
    Nenhum servindo, devolve [] e o item fica sem CATMAT no razão.
    """
    id_item = razao.item(item["num"])["id_item"]
    testados = []
    for catmat in candidatos_catmat(item, sugerir):
        testados.append(catmat)
        r = sessao.put("/v1/itens-cotacao/%s/%s/%s" % (id_item, catmat, TIPO_MATERIAL),
                       None)
        if not _ok(r):
            continue
        r = sessao.post("/v1/itens-cotacao-fonte-compra/item-cotacao/%s" % id_item,
                        filtro or {})
        if not _ok(r):
            continue
        r = sessao.get("/v1/itens-cotacao-fonte/item-cotacao/%s" % id_item)
        if not _ok(r):
            continue
        fontes = _fontes_normalizadas(r["corpo"])
        if candidato_serve(fontes, item.get("alvo")):
            razao.marcar(item["num"], catmat=catmat, candidatos_testados=testados,
                         etapa="fontes")
            razao.salvar()
            return fontes
    razao.marcar(item["num"], catmat=None, candidatos_testados=testados,
                 etapa="fontes")
    razao.salvar()
    return []


def aplicar_composicao(sessao, razao, num, fontes, alvo):
    """
    Liga/desliga fontes para que a mediana chegue perto do alvo. Só mexe no
    que precisa mudar: chamada à toa gasta a janela de 10 min do token.
    """
    escolha = escolher_composicao(fontes, alvo)
    if not escolha:
        return None
    fora = set(escolha["fora"])
    dentro = set(escolha["dentro"])
    for f in fontes:
        desejado = f["id"] in dentro
        atual = f.get("compoe", True)
        if desejado != atual:
            sessao.compor_fonte(f["id"], desejado)
    razao.marcar(num, composicao=escolha["dentro"], mediana=escolha["mediana"],
                 etapa="composto")
    razao.salvar()
    return escolha
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_ciclo.py -q`
Expected: 18 passed

- [ ] **Step 5: Verify by mutation**

Troque `if desejado != atual:` por `if True:` — `test_aplicar_composicao_nao_mexe_no_que_ja_esta_certo` tem que falhar. Troque `if candidato_serve(fontes, item.get("alvo")):` por `if True:` — `test_candidato_ruim_e_descartado_e_o_proximo_e_tentado` tem que falhar. Desfaça.

- [ ] **Step 6: Commit**

```bash
cd /home/luc/DEV_Licita
git add skills/licitacao-publica/scripts/pesquisa_compras.py tests/test_pesquisa_ciclo.py
git commit -m "etapa 3: candidato de CATMAT testado no próprio item e composição aplicada"
```

---

### Task 9: O ciclo completo, com token que vence no meio

**Files:**
- Modify: `skills/licitacao-publica/scripts/pesquisa_compras.py`
- Test: `tests/test_pesquisa_ciclo.py` (acrescentar ao fim)

- [ ] **Step 1: Write the failing tests**

Acrescente ao fim de `tests/test_pesquisa_ciclo.py`:

```python


# ------------------------------------------------------------------ ciclo inteiro

class McpFalso:
    """Dublê do módulo mcp_processo, para o ciclo não depender de planilha."""

    def __init__(self, itens, aprovado=True):
        self.dados = {"processo": {"objeto": "carpintaria", "nup": "63000.1/2026",
                                   "status": "APROVADO"},
                      "itens": itens}
        self.aprovado = aprovado
        self.sincronizado = None

    def ler_mcp(self, caminho):
        return self.dados

    def conferir_aprovacao(self, dados):
        return (True, "") if self.aprovado else (False, "o MCP ainda não foi aprovado")

    def assinatura_itens(self, itens):
        return "assin-fixa"

    def sincronizar_pesquisa(self, caminho, resultados):
        self.sincronizado = resultados
        return caminho


@pytest.fixture
def mcp_falso(monkeypatch):
    falso = McpFalso(_itens())
    monkeypatch.setattr(pc, "mp", falso)
    return falso


def _sessao_do_ciclo(segundos=600):
    return SessaoFalsa({
        "/v1/cotacoes": {"status": 201, "corpo": {"idCotacao": 777}, "erro": None},
        "/v1/itens-cotacao/cotacao/777": {
            "status": 201,
            "corpo": [{"idItemCotacao": 11}, {"idItemCotacao": 12}], "erro": None},
        "/v1/itens-cotacao-fonte/item-cotacao/": _fontes_resposta(1.5, 1.6, 1.7),
        "/v1/itens-cotacao-fonte-manual/item-cotacao/": {
            "status": 201, "corpo": {"idItemCotacaoFonte": 950}, "erro": None},
    }, segundos=segundos)


def test_ciclo_recusa_mcp_nao_aprovado(tmp_path, monkeypatch):
    falso = McpFalso(_itens(), aprovado=False)
    monkeypatch.setattr(pc, "mp", falso)
    with pytest.raises(pc.McpNaoAprovado):
        pc.rodar_ciclo(_sessao_do_ciclo(), str(tmp_path / "MCP.xlsx"))
    assert falso.sincronizado is None


def test_ciclo_completo_sincroniza_o_mcp(tmp_path, mcp_falso):
    resumo = pc.rodar_ciclo(_sessao_do_ciclo(), str(tmp_path / "MCP.xlsx"))
    assert resumo["id_cotacao"] == 777
    assert set(mcp_falso.sincronizado) == {1, 2}
    assert mcp_falso.sincronizado[1]["mediana"] == 1.6


def test_token_vencendo_para_antes_de_escrever_e_guarda_o_razao(tmp_path, mcp_falso):
    """
    Começar um item com 5 s de token deixa a cotação pela metade sem registro.
    Parar antes e guardar o razão é o que permite --continuar.
    """
    sessao = _sessao_do_ciclo(segundos=5)
    with pytest.raises(pc.SessaoAcabando):
        pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"))
    assert pc.caminho_do_razao(tmp_path / "MCP.xlsx").exists()


def test_continuar_nao_refaz_o_que_ja_foi_feito(tmp_path, mcp_falso):
    caminho = str(tmp_path / "MCP.xlsx")
    pc.rodar_ciclo(_sessao_do_ciclo(), caminho)
    sessao2 = _sessao_do_ciclo()
    pc.rodar_ciclo(sessao2, caminho)
    posts_de_item = [c for c in sessao2.chamadas
                     if c[0] == "POST" and "/v1/itens-cotacao/cotacao/" in c[1]]
    assert posts_de_item == []


def test_item_sem_catmat_util_vai_pendente_para_o_mcp(tmp_path, monkeypatch):
    falso = McpFalso(_itens())
    monkeypatch.setattr(pc, "mp", falso)
    sessao = _sessao_do_ciclo()
    sessao.respostas["/v1/itens-cotacao-fonte/item-cotacao/"] = _fontes_resposta(900.0)
    pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"))
    assert falso.sincronizado[1]["mediana"] is None
    assert "faixa" in falso.sincronizado[1]["obs"]


def test_metodo_mediana_e_definido_para_cada_item(tmp_path, mcp_falso):
    sessao = _sessao_do_ciclo()
    pc.rodar_ciclo(sessao, str(tmp_path / "MCP.xlsx"))
    metodos = [c for c in sessao.chamadas if "/metodo/MEDIANA" in c[1]]
    assert len(metodos) == 2
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_ciclo.py -q`
Expected: 6 novas falhas, `has no attribute 'rodar_ciclo'`

- [ ] **Step 3: Write the implementation**

Acrescente a `pesquisa_compras.py`:

```python
# ---------------------------------------------------------------- ciclo

FOLGA_POR_ITEM = 45   # s: um item custa até 6 chamadas; começar sem folga deixa lixo


class McpNaoAprovado(Exception):
    """O MCP não está aprovado — nada é escrito no sistema do governo."""


class SessaoAcabando(Exception):
    """O token não dura mais um item; o razão foi guardado."""


def _lancar_fonte_manual(sessao, razao, item):
    if razao.concluiu(item["num"], "manual"):
        return
    try:
        corpo = corpo_da_fonte_manual(item)
    except ValueError:
        razao.marcar(item["num"], etapa="manual")   # sem preço de loja: segue sem ela
        return
    problemas = cs.conferir_corpo("NovaCotacaoManualCommand", corpo)
    if problemas:
        raise ErroDoCompras("fonte manual do item %s: %s"
                            % (item["num"], "; ".join(problemas)))
    id_item = razao.item(item["num"])["id_item"]
    r = sessao.post("/v1/itens-cotacao-fonte-manual/item-cotacao/%s" % id_item, corpo)
    if not _ok(r):
        raise _falhou("lançar fonte manual do item %s" % item["num"], r)
    razao.marcar(item["num"], id_fonte_manual=_id_da_resposta(r["corpo"],
                                                              "idItemCotacaoFonte"),
                 etapa="manual")
    razao.salvar()


def _definir_metodo(sessao, razao, num):
    id_item = razao.item(num)["id_item"]
    r = sessao.put("/v1/itens-cotacao/%s/metodo/MEDIANA" % id_item, None)
    if not _ok(r):
        raise _falhou("definir método do item %s" % num, r)
    sessao.put("/v1/itens-cotacao/recalculo/%s" % id_item, None)
    razao.marcar(num, etapa="pronto")
    razao.salvar()


def rodar_ciclo(sessao, caminho_mcp, filtro=None, sugerir=None):
    """
    O ciclo inteiro, retomável. Devolve o resumo; levanta SessaoAcabando quando
    o token não dá para mais um item (o razão fica guardado para --continuar).

    Nada é escrito no Compras.gov com o MCP fora de aprovação.
    """
    dados = mp.ler_mcp(caminho_mcp)
    ok, motivo = mp.conferir_aprovacao(dados)
    if not ok:
        raise McpNaoAprovado(motivo)

    razao = Razao.abrir(caminho_mcp, mp.assinatura_itens(dados["itens"]))
    criar_cotacao(sessao, razao, dados["processo"])
    lancar_itens(sessao, razao, dados["itens"])

    resultados = {}
    for item in sorted(dados["itens"], key=lambda i: i["num"]):
        num = item["num"]
        if razao.concluiu(num, "pronto"):
            estado = razao.item(num)
            resultados[num] = {"catmat": estado["catmat"],
                               "mediana": estado["mediana"], "obs": None}
            continue
        if not sessao.valida(folga=FOLGA_POR_ITEM):
            razao.salvar()
            raise SessaoAcabando(
                "o token não dura mais um item (parou antes do item %s). "
                "Rode: compras_sessao.py --capturar e depois --continuar" % num)

        fontes = buscar_fontes_do_item(sessao, razao, item, filtro or {}, sugerir)
        if not fontes:
            resultados[num] = {"catmat": None, "mediana": None,
                               "obs": "nenhum CATMAT candidato deu preço na faixa "
                                      "do preço-alvo; resolver na tela"}
            razao.marcar(num, etapa="pronto")
            razao.salvar()
            continue

        _lancar_fonte_manual(sessao, razao, item)
        escolha = aplicar_composicao(sessao, razao, num, fontes, item.get("alvo"))
        _definir_metodo(sessao, razao, num)
        resultados[num] = {"catmat": razao.item(num)["catmat"],
                           "mediana": escolha["mediana"] if escolha else None,
                           "obs": escolha.get("aviso") if escolha else None}

    mp.sincronizar_pesquisa(caminho_mcp, resultados)
    return {"id_cotacao": razao.dados["id_cotacao"], "itens": resultados,
            "razao": str(razao.caminho)}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_ciclo.py -q`
Expected: 24 passed

- [ ] **Step 5: Run the whole suite**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest -q`
Expected: tudo passa

- [ ] **Step 6: Verify by mutation**

Troque `if not ok: raise McpNaoAprovado(motivo)` por `pass` — `test_ciclo_recusa_mcp_nao_aprovado` tem que falhar. Troque `if not sessao.valida(folga=FOLGA_POR_ITEM):` por `if False:` — `test_token_vencendo_para_antes_de_escrever_e_guarda_o_razao` tem que falhar. Desfaça.

- [ ] **Step 7: Commit**

```bash
cd /home/luc/DEV_Licita
git add skills/licitacao-publica/scripts/pesquisa_compras.py tests/test_pesquisa_ciclo.py
git commit -m "etapa 3: o ciclo inteiro, parando antes de o token vencer no meio de um item"
```

---

### Task 10: CLI e relatório

**Files:**
- Modify: `skills/licitacao-publica/scripts/pesquisa_compras.py`
- Test: `tests/test_pesquisa_ciclo.py` (acrescentar ao fim)

- [ ] **Step 1: Write the failing tests**

Acrescente ao fim de `tests/test_pesquisa_ciclo.py`:

```python


# ------------------------------------------------------------------ CLI e relatório

def test_relatorio_mostra_item_mediana_e_delta():
    linhas = pc.relatorio({
        "id_cotacao": 777,
        "itens": {1: {"catmat": "150413", "mediana": 1.6, "obs": None},
                  2: {"catmat": None, "mediana": None, "obs": "sem preço na faixa"}},
        "razao": "/tmp/MCP.cotacao.json"})
    texto = "\n".join(linhas)
    assert "777" in texto
    assert "150413" in texto and "1.6" in texto
    assert "PENDENTE" in texto and "sem preço na faixa" in texto


def test_cli_sem_sessao_orienta_a_captura(tmp_path, monkeypatch, capsys):
    def sem_sessao(*a, **k):
        raise pc.cs.SemSessao("nenhum token guardado")

    monkeypatch.setattr(pc.cs.Sessao, "do_arquivo", classmethod(sem_sessao))
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--criar"])
    assert codigo == 1
    assert "--capturar" in capsys.readouterr().err


def test_cli_status_le_o_razao_sem_tocar_na_rede(tmp_path, capsys):
    razao = pc.Razao.abrir(tmp_path / "MCP.xlsx", "a")
    razao.dados["id_cotacao"] = 777
    razao.marcar(1, id_item=11, etapa="pronto", mediana=1.6, catmat="150413")
    razao.salvar()
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--status"])
    saida = capsys.readouterr().out
    assert codigo == 0
    assert "777" in saida and "pronto" in saida


def test_cli_status_sem_razao_diz_que_nao_comecou(tmp_path, capsys):
    codigo = pc.main(["--arquivo", str(tmp_path / "MCP.xlsx"), "--status"])
    assert codigo == 1
    assert "não começou" in capsys.readouterr().out
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_ciclo.py -q -k "relatorio or cli"`
Expected: 4 failures

- [ ] **Step 3: Write the implementation**

Acrescente ao fim de `pesquisa_compras.py`:

```python
# ---------------------------------------------------------------- relatório e CLI


def relatorio(resumo):
    """Linhas do relatório por item — é o que o usuário lê antes de concluir."""
    linhas = ["cotação %s | razão em %s" % (resumo["id_cotacao"], resumo["razao"]),
              "%-5s %-10s %-12s %s" % ("item", "CATMAT", "mediana", "observação")]
    for num in sorted(resumo["itens"]):
        r = resumo["itens"][num]
        if r["mediana"] is None:
            linhas.append("%-5s %-10s %-12s %s"
                          % (num, r["catmat"] or "-", "PENDENTE", r["obs"] or ""))
        else:
            linhas.append("%-5s %-10s %-12s %s"
                          % (num, r["catmat"] or "-", r["mediana"], r["obs"] or ""))
    return linhas


def _status(caminho_mcp, saida=sys.stdout):
    caminho = caminho_do_razao(caminho_mcp)
    if not caminho.exists():
        print("a cotação deste MCP ainda não começou (sem %s)" % caminho.name,
              file=saida)
        return 1
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    print("cotação %s | %d itens no razão"
          % (dados.get("id_cotacao"), len(dados.get("itens", {}))), file=saida)
    for num in sorted(dados.get("itens", {}), key=int):
        item = dados["itens"][num]
        print("  item %-4s etapa %-10s CATMAT %-10s mediana %s"
              % (num, item["etapa"], item["catmat"] or "-",
                 item["mediana"] if item["mediana"] is not None else "-"), file=saida)
    return 0


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--arquivo", required=True, help="caminho do .xlsx do MCP aprovado")
    p.add_argument("--criar", action="store_true",
                   help="começa a cotação no Compras.gov a partir do MCP")
    p.add_argument("--continuar", action="store_true",
                   help="retoma de onde o razão parou (token novo)")
    p.add_argument("--status", action="store_true",
                   help="mostra o razão; não toca na rede")
    a = p.parse_args(argv)

    if a.status or not (a.criar or a.continuar):
        return _status(a.arquivo)

    try:
        sessao = cs.Sessao.do_arquivo()
    except (cs.SemSessao, cs.SessaoExpirada) as e:
        print("%s\nRode: compras_sessao.py --capturar" % e, file=sys.stderr)
        return 1

    try:
        resumo = rodar_ciclo(sessao, a.arquivo)
    except (McpNaoAprovado, McpAlterado) as e:
        print(str(e), file=sys.stderr)
        return 1
    except SessaoAcabando as e:
        print(str(e), file=sys.stderr)
        return 1
    except ErroDoCompras as e:
        print("o Compras.gov recusou: %s" % e, file=sys.stderr)
        return 1

    for linha in relatorio(resumo):
        print(linha)
    print("\nrascunho pronto. Revise na tela e conclua a cotação você mesmo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/luc/DEV_Licita && python3 -m pytest tests/test_pesquisa_ciclo.py -q`
Expected: 28 passed

- [ ] **Step 5: Run the whole suite and check the CLI by hand**

```bash
cd /home/luc/DEV_Licita
python3 -m pytest -q
python3 skills/licitacao-publica/scripts/pesquisa_compras.py --help
```
Expected: suíte verde; o `--help` mostra as quatro opções sem stack trace.

- [ ] **Step 6: Commit**

```bash
cd /home/luc/DEV_Licita
git add skills/licitacao-publica/scripts/pesquisa_compras.py tests/test_pesquisa_ciclo.py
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
      **Responder a pergunta em aberto:** o `PUT` de CATMAT zera as fontes já
      buscadas do item? Se zerar, `buscar_fontes_do_item` já está correto (busca
      depois de trocar); se não zerar, as fontes do candidato anterior ficam
      somadas e é preciso limpá-las antes de aceitar o candidato.
