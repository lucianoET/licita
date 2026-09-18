# MCP e preço-alvo — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Criar o módulo que monta, relê, valida e aprova o Mapa Comparativo de Preços (`.xlsx` por processo) com preço de internet, descrição de licitação, overprice por item e preço-alvo.

**Architecture:** Um módulo novo, `mcp_processo.py`, ao lado dos demais scripts da skill. Ele **escreve e relê** um xlsx de três abas (ITENS, PROCESSO, FONTES), reaproveitando `srp_main.processar_pedido` (normalização, consolidação e otimização de embalagem), `precos_abertos.coletar_pncp_texto` (alvo pela pesquisa quando não há preço de loja) e `docs_processo._checar_texto` (marca sem "ou equivalente"). A coleta de preço na internet é feita pelo Claude no navegador do usuário e entregue ao módulo como dados — o módulo **não** acessa a rede para isso.

**Tech Stack:** Python 3 + openpyxl (já no venv), pytest. Sem dependência nova.

**Spec:** `docs/superpowers/specs/2026-09-18-mcp-preco-alvo-design.md`

## Estrutura de arquivos

- Criar: `skills/licitacao-publica/scripts/mcp_processo.py` — esquema das abas, escrita, leitura, validação, carimbo e CLI.
- Criar: `tests/test_mcp_esquema.py` — criação do arquivo, colunas, linhas de grupo, formatação.
- Criar: `tests/test_mcp_leitura.py` — ida e volta da planilha, célula em texto, preço-alvo em fórmula.
- Criar: `tests/test_mcp_precos.py` — preços de loja, cascata para a pesquisa, PENDENTE.
- Criar: `tests/test_mcp_aprovacao.py` — bloqueios, carimbo e alteração posterior.
- Criar: `skills/licitacao-publica/references/mcp.md` — como o MCP é preenchido e aprovado.
- Modificar: `skills/licitacao-publica/SKILL.md` — etapa do MCP no playbook.
- Modificar: `CLAUDE.md` — parágrafo do `mcp_processo.py`.

**Decisão de esquema que a spec deixou em aberto:** a categoria é uma **linha de grupo** (`▶ EQUIPAMENTO`), como no `SRP_MAPA_v2.xlsx` do usuário, e não uma coluna. Na leitura, a linha de grupo é ignorada como item e o nome corrente é carregado para cada item seguinte.

**Gotcha que decide o desenho da leitura:** openpyxl com `data_only=True` devolve `None` para célula de fórmula que nunca foi aberta no Excel/LibreOffice. Por isso o preço-alvo **é recalculado na leitura** (`preco_web × (1 + overprice/100)`) e a assinatura do carimbo usa o valor bruto da célula (fórmula ou literal), nunca o valor calculado.

---

### Task 1: Esquema e criação do arquivo

**Files:**
- Create: `skills/licitacao-publica/scripts/mcp_processo.py`
- Test: `tests/test_mcp_esquema.py`

- [ ] **Step 1: Escrever o teste que falha**

```python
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
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `.venv/bin/python -m pytest tests/test_mcp_esquema.py -q`
Esperado: FAIL — `ModuleNotFoundError: No module named 'mcp_processo'`

- [ ] **Step 3: Implementação mínima**

```python
#!/usr/bin/env python3
"""
mcp_processo.py — Mapa Comparativo de Preços (MCP) de um processo.

Um .xlsx por processo, três abas:
  ITENS    — o mapa que o usuário edita e aprova
  PROCESSO — NUP, CPF, objeto, datas e o estado (RASCUNHO/APROVADO/PESQUISADO)
  FONTES   — trilha de auditoria da IN 65/2021 (preenchida na etapa da pesquisa)

Regra que o módulo existe para garantir: a DESCRIÇÃO (TR) é do usuário; a etapa da
pesquisa só escreve CATMAT, MEDIANA e a aba FONTES. Ver
docs/superpowers/specs/2026-09-18-mcp-preco-alvo-design.md
"""
import argparse, datetime, hashlib, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import srp_main as sm                                   # noqa: E402
import precos_abertos as pa                             # noqa: E402

from openpyxl import Workbook, load_workbook            # noqa: E402
from openpyxl.styles import Alignment, Border, Font, Side  # noqa: E402
from openpyxl.utils import get_column_letter            # noqa: E402

FONTE_PADRAO, TAMANHO_PADRAO = "Arial", 12
F = Font(name=FONTE_PADRAO, size=TAMANHO_PADRAO, color="000000")
FB = Font(name=FONTE_PADRAO, size=TAMANHO_PADRAO, bold=True, color="000000")
_b = Side(style="thin", color="000000")
BORDA = Border(left=_b, right=_b, top=_b, bottom=_b)
QUEBRA = Alignment(wrap_text=True, vertical="top")
FMT_R = 'R$ #,##0.00'
FMT_P = '0.0%'
MARCA_GRUPO = "▶"

# (chave, título, largura, formato)
COLUNAS = [
    ("num", "Nº", 6, None),
    ("desc_pedido", "DESCRIÇÃO (PEDIDO)", 38, None),
    ("desc_tr", "DESCRIÇÃO (TR)", 50, None),
    ("un", "UN", 8, None),
    ("qtd", "QTD", 8, None),
    ("preco_web", "PREÇO WEB (R$)", 14, FMT_R),
    ("loja", "LOJA", 18, None),
    ("link", "LINK", 40, None),
    ("data_web", "DATA WEB", 12, None),
    ("overprice", "OVERPRICE (%)", 13, None),
    ("motivo", "MOTIVO", 24, None),
    ("alvo", "PREÇO-ALVO (R$)", 15, FMT_R),
    ("un_otm", "UN OTIM.", 10, None),
    ("qtd_otm", "QTD OTIM.", 10, None),
    ("catmat", "CATMAT", 10, None),
    ("mediana", "MEDIANA (R$)", 14, FMT_R),
    ("delta", "Δ% ALVO", 10, FMT_P),
    ("status", "STATUS", 16, None),
    ("obs", "OBS", 30, None),
]
IDX = {chave: i + 1 for i, (chave, *_r) in enumerate(COLUNAS)}
LINHA_CABECALHO = 1
OVERPRICE_PADRAO = 30


def _cel(ws, linha, col, valor, negrito=False, fmt=None):
    c = ws.cell(linha, col, valor)
    c.font = FB if negrito else F
    c.border = BORDA
    c.alignment = QUEBRA
    if fmt:
        c.number_format = fmt
    return c


def _aba_itens(wb, processados):
    ws = wb.create_sheet("ITENS")
    for chave, titulo, largura, _fmt in COLUNAS:
        _cel(ws, LINHA_CABECALHO, IDX[chave], titulo, negrito=True)
        ws.column_dimensions[get_column_letter(IDX[chave])].width = largura
    linha = LINHA_CABECALHO + 1
    for p in processados:
        _escrever_item(ws, linha, p)
        linha += 1
    ws.freeze_panes = f"A{LINHA_CABECALHO + 1}"
    return ws


def _escrever_item(ws, linha, p):
    valores = {
        "num": p["num"],
        "desc_pedido": p.get("entrada_original") or p.get("produto"),
        "desc_tr": p.get("desc_tecnica"),
        "un": _un_do_pedido(p),          # unidade do pedido, não a otimizada
        "qtd": p.get("qtd_sol"),         # o que o setor pediu
        "overprice": OVERPRICE_PADRAO,
        "un_otm": p.get("un"),
        "qtd_otm": p.get("qtd_otm"),
        "obs": _obs_do_item(p),          # conversão da embalagem + pista de preço
    }
    for chave, _titulo, _largura, fmt in COLUNAS:
        _cel(ws, linha, IDX[chave], valores.get(chave), fmt=fmt)
    _formula_alvo(ws, linha)
    _formula_delta(ws, linha)


def _formula_alvo(ws, linha):
    """Alvo = preço web x (1 + overprice%). Fórmula viva: mexeu no overprice, recalcula."""
    web = f"{get_column_letter(IDX['preco_web'])}{linha}"
    over = f"{get_column_letter(IDX['overprice'])}{linha}"
    c = ws.cell(linha, IDX["alvo"])
    c.value = f'=IF({web}="","",{web}*(1+{over}/100))'
    c.number_format = FMT_R


def _formula_delta(ws, linha):
    alvo = f"{get_column_letter(IDX['alvo'])}{linha}"
    med = f"{get_column_letter(IDX['mediana'])}{linha}"
    c = ws.cell(linha, IDX["delta"])
    c.value = f'=IF(OR({med}="",{alvo}=""),"",{med}/{alvo}-1)'
    c.number_format = FMT_P


def criar_mcp(caminho, itens_brutos, processo=None):
    """Cria o MCP a partir do pedido. itens_brutos: [{qtd_sol, entrada}]."""
    processados = sm.processar_pedido(sm.ler_pedido_lista(itens_brutos))
    wb = Workbook()
    wb.remove(wb.active)
    _aba_itens(wb, processados)
    _aba_processo(wb, processo or {})
    wb.create_sheet("FONTES")
    wb.save(caminho)
    return caminho
```

> **Corrigido depois da revisão desta task:** PREÇO WEB **não** é semeado com `p["vmerc"]` (preço da
> tabela fixa `PRECOS_REFERENCIA`). Preço sem loja e sem link é chute, e a spec proíbe: o valor de
> catálogo vai para OBS como pista ("referência do catálogo local: R$ 8,00 — confirmar na internet")
> e a coluna nasce vazia. Da mesma forma, QTD guarda a quantidade **solicitada** e QTD OTIM. a
> otimizada — no `srp_main`, `qtd` e `qtd_otm` são sempre o mesmo número, e usar os dois fazia os 250
> un que o setor pediu desaparecerem da planilha.

- [ ] **Step 4: Rodar e ver passar**

Run: `.venv/bin/python -m pytest tests/test_mcp_esquema.py -q`
Esperado: FAIL ainda — `_aba_processo` não existe. Implemente-a na Task 2 e só então esta suíte fecha. Se preferir ver verde agora, crie o stub `def _aba_processo(wb, processo): wb.create_sheet("PROCESSO")` e substitua na Task 2.

- [ ] **Step 5: Commit**

```bash
git add skills/licitacao-publica/scripts/mcp_processo.py tests/test_mcp_esquema.py
git commit -m "MCP: esquema das abas e criação do arquivo"
```

---

### Task 2: Aba PROCESSO com os padrões do CMASM

**Files:**
- Modify: `skills/licitacao-publica/scripts/mcp_processo.py`
- Test: `tests/test_mcp_esquema.py`

- [ ] **Step 1: Escrever o teste que falha**

```python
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
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `.venv/bin/python -m pytest tests/test_mcp_esquema.py -q`
Esperado: FAIL — `KeyError: 'NUP'`

- [ ] **Step 3: Implementação**

```python
# campos da aba PROCESSO: (rótulo, chave, valor padrão)
CAMPOS_PROCESSO = [
    ("NUP", "nup", ""),
    ("OBJETO", "objeto", ""),
    ("TIPO", "tipo", "SRP"),
    ("MODALIDADE", "modalidade", "Pregão eletrônico"),
    ("SETOR REQUISITANTE", "setor", ""),
    ("RESPONSÁVEL", "responsavel", ""),
    ("CPF COMPARTILHAMENTO", "cpf", ""),
    ("ITEM DO PCA", "item_pca", ""),
    ("OM", "om", None),                 # None = vem do CMASM
    ("UASG", "uasg", None),
    ("LOCAL DE ENTREGA", "local_entrega", None),
    ("FORO", "foro", None),
    ("STATUS", "status", "RASCUNHO"),
    ("APROVADO EM", "aprovado_em", ""),
    ("ASSINATURA ITENS", "assinatura_itens", ""),
]
PADROES_OM = {"om": "Centro de Mísseis e Armas Submarinas Almirante Luiz Antonio Pinto de Neves",
              "uasg": "744030",
              "local_entrega": "Ilha do Engenho, s/nº, Porto Velho, São Gonçalo/RJ, "
                               "de segunda a sexta-feira, das 9h às 15h",
              "foro": "Justiça Federal, Seção Judiciária do Rio de Janeiro"}


def _aba_processo(wb, processo):
    ws = wb.create_sheet("PROCESSO")
    ws.column_dimensions["A"].width = 26
    ws.column_dimensions["B"].width = 70
    for i, (rotulo, chave, padrao) in enumerate(CAMPOS_PROCESSO, 1):
        valor = processo.get(chave)
        if valor in (None, ""):
            valor = PADROES_OM.get(chave, padrao if padrao is not None else "")
        _cel(ws, i, 1, rotulo, negrito=True)
        _cel(ws, i, 2, valor)
    return ws
```

- [ ] **Step 4: Rodar e ver passar**

Run: `.venv/bin/python -m pytest tests/test_mcp_esquema.py -q`
Esperado: PASS (todos os testes do arquivo)

- [ ] **Step 5: Commit**

```bash
git add skills/licitacao-publica/scripts/mcp_processo.py tests/test_mcp_esquema.py
git commit -m "MCP: aba PROCESSO com padrões do CMASM e estado RASCUNHO"
```

---

### Task 3: Ler a planilha de volta

**Files:**
- Modify: `skills/licitacao-publica/scripts/mcp_processo.py`
- Test: `tests/test_mcp_leitura.py`

- [ ] **Step 1: Escrever o teste que falha**

```python
"""Ida e volta: o usuário edita a planilha e o script relê sem distorcer."""
import pytest

openpyxl = pytest.importorskip("openpyxl")

import mcp_processo as mp


@pytest.fixture
def arquivo(tmp_path):
    arq = tmp_path / "MCP.xlsx"
    mp.criar_mcp(str(arq), [{"qtd_sol": 2, "entrada": "fita isolante"},
                            {"qtd_sol": 5, "entrada": "parafuso m6 inox"}],
                 processo={"nup": "63125.000484/2026-48"})
    return str(arq)


def _editar(arq, linha, chave, valor):
    wb = openpyxl.load_workbook(arq)
    ws = wb["ITENS"]
    ws.cell(linha, mp.IDX[chave], valor)
    wb.save(arq)


def test_le_itens_e_processo(arquivo):
    dados = mp.ler_mcp(arquivo)
    assert dados["processo"]["nup"] == "63125.000484/2026-48"
    assert [i["num"] for i in dados["itens"]] == [1, 2]


def test_edicao_do_usuario_volta_na_leitura(arquivo):
    _editar(arquivo, 2, "qtd", 7)
    _editar(arquivo, 2, "desc_tr", "FITA ISOLANTE 19MM X 20M, ANTICHAMA, CLASSE A")
    assert mp.ler_mcp(arquivo)["itens"][0]["qtd"] == 7
    assert "ANTICHAMA" in mp.ler_mcp(arquivo)["itens"][0]["desc_tr"]


def test_preco_em_texto_no_formato_brasileiro(arquivo):
    _editar(arquivo, 2, "preco_web", "R$ 1.234,56")
    assert mp.ler_mcp(arquivo)["itens"][0]["preco_web"] == 1234.56


def test_alvo_e_recalculado_na_leitura_nao_lido_da_formula(arquivo):
    """openpyxl devolve None para fórmula nunca aberta no Excel: o alvo é calculado."""
    _editar(arquivo, 2, "preco_web", 10.0)
    _editar(arquivo, 2, "overprice", 50)
    assert mp.ler_mcp(arquivo)["itens"][0]["alvo"] == 15.0


def test_alvo_literal_sem_preco_web_e_preservado(arquivo):
    wb = openpyxl.load_workbook(arquivo)
    ws = wb["ITENS"]
    ws.cell(2, mp.IDX["preco_web"], None)
    ws.cell(2, mp.IDX["alvo"], 42.0)
    wb.save(arquivo)
    assert mp.ler_mcp(arquivo)["itens"][0]["alvo"] == 42.0


def test_linha_de_grupo_nao_vira_item(arquivo):
    wb = openpyxl.load_workbook(arquivo)
    ws = wb["ITENS"]
    ws.insert_rows(2)
    ws.cell(2, 1, "▶ MATERIAL ELÉTRICO")
    wb.save(arquivo)
    itens = mp.ler_mcp(arquivo)["itens"]
    assert len(itens) == 2
    assert itens[0]["grupo"] == "MATERIAL ELÉTRICO"


def test_linha_em_branco_no_meio_e_ignorada(arquivo):
    wb = openpyxl.load_workbook(arquivo)
    ws = wb["ITENS"]
    ws.insert_rows(3)
    wb.save(arquivo)
    assert len(mp.ler_mcp(arquivo)["itens"]) == 2
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `.venv/bin/python -m pytest tests/test_mcp_leitura.py -q`
Esperado: FAIL — `AttributeError: module 'mcp_processo' has no attribute 'ler_mcp'`

- [ ] **Step 3: Implementação**

```python
def _num(valor):
    """Número a partir de célula: aceita float, '1.234,56' e 'R$ 12,50'. None se vazio."""
    if valor is None or str(valor).strip() == "":
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    texto = str(valor).replace("R$", "").strip()
    try:
        return pa._parse_preco_br(texto)
    except (ValueError, AttributeError):
        return None


def _texto(valor):
    return None if valor is None else str(valor).strip() or None


def ler_mcp(caminho):
    """{'processo': {...}, 'itens': [...]} — o que está na planilha agora."""
    wb = load_workbook(caminho)          # data_only=False: fórmula vem como texto
    ws = wb["ITENS"]
    itens, grupo = [], None
    for linha in range(LINHA_CABECALHO + 1, ws.max_row + 1):
        primeira = _texto(ws.cell(linha, 1).value)
        if primeira and primeira.startswith(MARCA_GRUPO):
            grupo = primeira.lstrip(MARCA_GRUPO).strip()
            continue
        item = {chave: ws.cell(linha, IDX[chave]).value for chave, *_r in COLUNAS}
        if all(v is None or str(v).strip() == "" for v in item.values()):
            continue
        itens.append(_normalizar_item(item, grupo, linha))
    return {"processo": _ler_processo(wb), "itens": itens}


def _normalizar_item(bruto, grupo, linha):
    item = {
        "linha": linha,
        "grupo": grupo,
        "num": int(_num(bruto["num"]) or 0),
        "desc_pedido": _texto(bruto["desc_pedido"]),
        "desc_tr": _texto(bruto["desc_tr"]),
        "un": _texto(bruto["un"]),
        "qtd": _num(bruto["qtd"]),
        "preco_web": _num(bruto["preco_web"]),
        "loja": _texto(bruto["loja"]),
        "link": _texto(bruto["link"]),
        "data_web": _texto(bruto["data_web"]),
        "overprice": _num(bruto["overprice"]),
        "motivo": _texto(bruto["motivo"]),
        "un_otm": _texto(bruto["un_otm"]),
        "qtd_otm": _num(bruto["qtd_otm"]),
        "catmat": _texto(bruto["catmat"]),
        "mediana": _num(bruto["mediana"]),
        "status": _texto(bruto["status"]),
        "obs": _texto(bruto["obs"]),
        "_alvo_bruto": bruto["alvo"],        # fórmula ou literal: entra na assinatura
    }
    item["alvo"] = _calcular_alvo(item, bruto["alvo"])
    return item


def _calcular_alvo(item, bruto_alvo):
    """
    Com preço web, o alvo é recalculado (a fórmula da planilha pode não ter valor
    em cache). Sem preço web, vale o literal gravado pela cascata da pesquisa.
    """
    if item["preco_web"] is not None:
        over = item["overprice"] if item["overprice"] is not None else OVERPRICE_PADRAO
        return round(item["preco_web"] * (1 + over / 100), 2)
    valor = _num(bruto_alvo)
    return valor if valor is not None else None


def _ler_processo(wb):
    ws = wb["PROCESSO"]
    por_rotulo = {_texto(ws.cell(l, 1).value): ws.cell(l, 2).value
                  for l in range(1, ws.max_row + 1)}
    return {chave: _texto(por_rotulo.get(rotulo))
            for rotulo, chave, _padrao in CAMPOS_PROCESSO}
```

- [ ] **Step 4: Rodar e ver passar**

Run: `.venv/bin/python -m pytest tests/test_mcp_leitura.py -q`
Esperado: PASS — 7 testes

- [ ] **Step 5: Commit**

```bash
git add skills/licitacao-publica/scripts/mcp_processo.py tests/test_mcp_leitura.py
git commit -m "MCP: leitura de volta (edição do usuário, preço em texto, linha de grupo)"
```

---

### Task 4: Gravar os preços de loja

**Files:**
- Modify: `skills/licitacao-publica/scripts/mcp_processo.py`
- Test: `tests/test_mcp_precos.py`

- [ ] **Step 1: Escrever o teste que falha**

```python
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
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `.venv/bin/python -m pytest tests/test_mcp_precos.py -q`
Esperado: FAIL — `AttributeError: module 'mcp_processo' has no attribute 'aplicar_precos_web'`

- [ ] **Step 3: Implementação**

```python
STATUS_PENDENTE = "PENDENTE"
STATUS_ALVO_PESQUISA = "ALVO DA PESQUISA"


def aplicar_precos_web(caminho, precos):
    """
    Grava o que o Claude colheu no navegador. `precos`: {num: {preco, loja, link, data?}}.
    Sem link não grava: fonte de preço sem origem verificável não serve.
    """
    for num, dado in precos.items():
        if not dado.get("link"):
            raise ValueError(f"item {num}: preço de loja exige o link do anúncio")
    hoje = datetime.date.today().strftime("%d/%m/%Y")
    wb = load_workbook(caminho)
    ws = wb["ITENS"]
    for linha, item in _linhas_de_itens(ws):
        dado = precos.get(item["num"])
        if dado:
            _cel(ws, linha, IDX["preco_web"], float(dado["preco"]), fmt=FMT_R)
            _cel(ws, linha, IDX["loja"], dado.get("loja"))
            _cel(ws, linha, IDX["link"], dado.get("link"))
            _cel(ws, linha, IDX["data_web"], dado.get("data") or hoje)
            _formula_alvo(ws, linha)
            _cel(ws, linha, IDX["status"], None)
        elif item["preco_web"] is None and item["alvo"] is None:
            _cel(ws, linha, IDX["status"], STATUS_PENDENTE)
    wb.save(caminho)
    return caminho


def _linhas_de_itens(ws):
    """[(linha, item normalizado)] — pula cabeçalho, grupo e linha vazia."""
    saida, grupo = [], None
    for linha in range(LINHA_CABECALHO + 1, ws.max_row + 1):
        primeira = _texto(ws.cell(linha, 1).value)
        if primeira and primeira.startswith(MARCA_GRUPO):
            grupo = primeira.lstrip(MARCA_GRUPO).strip()
            continue
        bruto = {chave: ws.cell(linha, IDX[chave]).value for chave, *_r in COLUNAS}
        if all(v is None or str(v).strip() == "" for v in bruto.values()):
            continue
        saida.append((linha, _normalizar_item(bruto, grupo, linha)))
    return saida
```

Refatore `ler_mcp` para usar `_linhas_de_itens` e evitar as duas varreduras:

```python
def ler_mcp(caminho):
    wb = load_workbook(caminho)
    itens = [item for _linha, item in _linhas_de_itens(wb["ITENS"])]
    return {"processo": _ler_processo(wb), "itens": itens}
```

- [ ] **Step 4: Rodar e ver passar**

Run: `.venv/bin/python -m pytest tests/test_mcp_precos.py tests/test_mcp_leitura.py -q`
Esperado: PASS

- [ ] **Step 5: Commit**

```bash
git add skills/licitacao-publica/scripts/mcp_processo.py tests/test_mcp_precos.py
git commit -m "MCP: gravação dos preços de loja com link obrigatório"
```

---

### Task 5: Cascata — alvo pela pesquisa quando não há preço de loja

**Files:**
- Modify: `skills/licitacao-publica/scripts/mcp_processo.py`
- Test: `tests/test_mcp_precos.py`

- [ ] **Step 1: Escrever o teste que falha**

```python
def test_sem_preco_web_a_mediana_vira_o_alvo_sem_overprice(arquivo):
    def buscador(texto, **kwargs):
        return [{"precoUnitario": p, "forma": "SISRP"} for p in (9.0, 10.0, 11.0)]

    mp.alvo_pela_pesquisa(arquivo, buscador=buscador)
    item = mp.ler_mcp(arquivo)["itens"][0]
    assert item["alvo"] == 10.0                    # mediana, sem os 30%
    assert item["status"] == mp.STATUS_ALVO_PESQUISA
    assert item["preco_web"] is None


def test_busca_usa_a_descricao_do_tr(arquivo):
    vistos = []

    def buscador(texto, **kwargs):
        vistos.append(texto)
        return []

    mp.alvo_pela_pesquisa(arquivo, buscador=buscador)
    assert any("fita" in t.lower() for t in vistos)


def test_sem_mediana_o_item_fica_pendente(arquivo):
    mp.alvo_pela_pesquisa(arquivo, buscador=lambda texto, **k: [])
    assert mp.ler_mcp(arquivo)["itens"][0]["status"] == mp.STATUS_PENDENTE


def test_item_com_preco_web_nao_e_pesquisado(arquivo):
    mp.aplicar_precos_web(arquivo, {1: {"preco": 10.0, "loja": "L", "link": "https://l/1"}})
    vistos = []
    mp.alvo_pela_pesquisa(arquivo, buscador=lambda texto, **k: vistos.append(texto) or [])
    assert all("fita" not in t.lower() for t in vistos)
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `.venv/bin/python -m pytest tests/test_mcp_precos.py -q`
Esperado: FAIL — `AttributeError: module 'mcp_processo' has no attribute 'alvo_pela_pesquisa'`

- [ ] **Step 3: Implementação**

```python
def alvo_pela_pesquisa(caminho, buscador=None, uf=None):
    """
    Item sem preço de loja: procura a contratação pelo TEXTO no PNCP (PRECO-01) e usa
    a mediana como preço-alvo, SEM overprice — mediana é preço público praticado, já
    com frete e margem do fornecedor. Sem mediana, o item fica PENDENTE.
    """
    buscar = buscador or pa.coletar_pncp_texto
    wb = load_workbook(caminho)
    ws = wb["ITENS"]
    for linha, item in _linhas_de_itens(ws):
        if item["preco_web"] is not None or item["alvo"] is not None:
            continue
        termo = item["desc_tr"] or item["desc_pedido"] or ""
        fontes = buscar(termo[:120], ufs=uf) if termo else []
        est = pa.estatisticas(fontes) if fontes else None
        if est and est.get("mediana_bruta"):
            _cel(ws, linha, IDX["alvo"], round(est["mediana_bruta"], 2), fmt=FMT_R)
            _cel(ws, linha, IDX["status"], STATUS_ALVO_PESQUISA)
            _cel(ws, linha, IDX["obs"],
                 (item["obs"] + " | " if item["obs"] else "")
                 + f"alvo pela mediana de {len(fontes)} contratação(ões) do PNCP, "
                   "sem preço de mercado")
        else:
            _cel(ws, linha, IDX["status"], STATUS_PENDENTE)
    wb.save(caminho)
    return caminho
```

- [ ] **Step 4: Rodar e ver passar**

Run: `.venv/bin/python -m pytest tests/test_mcp_precos.py -q`
Esperado: PASS — 8 testes

- [ ] **Step 5: Commit**

```bash
git add skills/licitacao-publica/scripts/mcp_processo.py tests/test_mcp_precos.py
git commit -m "MCP: alvo pela mediana do PNCP quando não há preço de loja"
```

---

### Task 6: Validação e bloqueios da aprovação

**Files:**
- Modify: `skills/licitacao-publica/scripts/mcp_processo.py`
- Test: `tests/test_mcp_aprovacao.py`

- [ ] **Step 1: Escrever o teste que falha**

```python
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
    wb = openpyxl.load_workbook(arq)
    wb["ITENS"].cell(linha, mp.IDX[chave], valor)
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
    _editar(pronto, 2, "desc_tr", "Fita isolante Scotch 33+ de 19mm")
    erros = [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"]
    assert any("equivalente" in p["msg"] for p in erros)


def test_marca_com_ou_equivalente_passa(pronto):
    _editar(pronto, 2, "desc_tr", "Fita isolante Scotch 33+ de 19mm ou equivalente")
    assert [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"] == []


def test_quantidade_invalida_bloqueia(pronto):
    _editar(pronto, 2, "qtd", "algumas")
    erros = [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"]
    assert any("quantidade" in p["msg"].lower() for p in erros)


def test_descricao_do_tr_vazia_bloqueia(pronto):
    _editar(pronto, 2, "desc_tr", None)
    erros = [p for p in mp.validar_mcp(mp.ler_mcp(pronto)) if p["nivel"] == "ERRO"]
    assert any("descrição" in p["msg"].lower() for p in erros)
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `.venv/bin/python -m pytest tests/test_mcp_aprovacao.py -q`
Esperado: FAIL — `AttributeError: module 'mcp_processo' has no attribute 'validar_mcp'`

- [ ] **Step 3: Implementação**

```python
import docs_processo as dp        # no topo do arquivo, junto dos demais imports


def _pendencia(nivel, item, msg):
    return {"nivel": nivel, "item": item, "msg": msg}


def validar_mcp(dados):
    """Pendências do MCP. ERRO impede a aprovação; AVISO só informa."""
    pend = []
    for item in dados["itens"]:
        n = item["num"]
        if item["status"] == STATUS_PENDENTE:
            pend.append(_pendencia("ERRO", n, f"item {n} está PENDENTE: sem preço de loja "
                                              "e sem mediana na pesquisa"))
        if item["alvo"] is None:
            pend.append(_pendencia("ERRO", n, f"item {n} sem preço-alvo"))
        if not item["desc_tr"]:
            pend.append(_pendencia("ERRO", n, f"item {n} sem descrição para o TR"))
        else:
            for p in dp._checar_texto("tr", "desc_tr", item["desc_tr"], False):
                if p["nivel"] == "ERRO":
                    pend.append(_pendencia("ERRO", n, f"item {n}: {p['msg']}"))
        if item["qtd"] is None or item["qtd"] <= 0:
            pend.append(_pendencia("ERRO", n, f"item {n} com quantidade ausente ou inválida"))
        if not item["un"]:
            pend.append(_pendencia("AVISO", n, f"item {n} sem unidade"))
        if item["preco_web"] is not None and not item["link"]:
            pend.append(_pendencia("AVISO", n, f"item {n} com preço de loja sem link"))
    if not dados["itens"]:
        pend.append(_pendencia("ERRO", None, "MCP sem itens"))
    return pend
```

- [ ] **Step 4: Rodar e ver passar**

Run: `.venv/bin/python -m pytest tests/test_mcp_aprovacao.py -q`
Esperado: PASS — 7 testes

- [ ] **Step 5: Commit**

```bash
git add skills/licitacao-publica/scripts/mcp_processo.py tests/test_mcp_aprovacao.py
git commit -m "MCP: validação (pendente, sem alvo, marca sem equivalente, qtd inválida)"
```

---

### Task 7: Carimbo de aprovação e detecção de alteração

**Files:**
- Modify: `skills/licitacao-publica/scripts/mcp_processo.py`
- Test: `tests/test_mcp_aprovacao.py`

- [ ] **Step 1: Escrever o teste que falha**

```python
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


def test_mcp_nao_aprovado_e_recusado(pronto):
    ok, msg = mp.conferir_aprovacao(mp.ler_mcp(pronto))
    assert ok is False and "não foi aprovado" in msg.lower()
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `.venv/bin/python -m pytest tests/test_mcp_aprovacao.py -q`
Esperado: FAIL — `AttributeError: module 'mcp_processo' has no attribute 'aprovar'`

- [ ] **Step 3: Implementação**

```python
# colunas que mudam o resultado do processo; OBS, MOTIVO e GRUPO ficam de fora
CAMPOS_ASSINADOS = ("desc_tr", "un", "qtd", "preco_web", "overprice", "_alvo_bruto")


def assinatura_itens(itens):
    """Impressão digital do conteúdo que importa. 16 hex bastam para detectar edição."""
    linhas = []
    for item in sorted(itens, key=lambda i: i["num"]):
        linhas.append("|".join(str(item.get(c) if item.get(c) is not None else "")
                               for c in CAMPOS_ASSINADOS))
    return hashlib.sha256("\n".join(linhas).encode("utf-8")).hexdigest()[:16]


def _gravar_processo(caminho, valores):
    wb = load_workbook(caminho)
    ws = wb["PROCESSO"]
    por_rotulo = {rotulo: i for i, (rotulo, _c, _p) in enumerate(CAMPOS_PROCESSO, 1)}
    chave_para_rotulo = {chave: rotulo for rotulo, chave, _p in CAMPOS_PROCESSO}
    for chave, valor in valores.items():
        _cel(ws, por_rotulo[chave_para_rotulo[chave]], 2, valor)
    wb.save(caminho)


def aprovar(caminho):
    """Valida e carimba. ValueError com a lista de erros se não puder aprovar."""
    dados = ler_mcp(caminho)
    erros = [p for p in validar_mcp(dados) if p["nivel"] == "ERRO"]
    if erros:
        raise ValueError("MCP não pode ser aprovado:\n  - "
                         + "\n  - ".join(p["msg"] for p in erros))
    _gravar_processo(caminho, {
        "status": "APROVADO",
        "aprovado_em": datetime.datetime.now().strftime("%d/%m/%Y %H:%M"),
        "assinatura_itens": assinatura_itens(dados["itens"]),
    })
    return caminho


def conferir_aprovacao(dados):
    """(ok, motivo) — usado pelas etapas seguintes antes de tocar no processo."""
    proc = dados["processo"]
    if (proc.get("status") or "").upper() != "APROVADO":
        return False, "o MCP ainda não foi aprovado"
    if proc.get("assinatura_itens") != assinatura_itens(dados["itens"]):
        return False, ("o MCP foi alterado depois de aprovado em "
                       f"{proc.get('aprovado_em')}: aprove novamente antes de seguir")
    return True, ""
```

- [ ] **Step 4: Rodar e ver passar**

Run: `.venv/bin/python -m pytest tests/test_mcp_aprovacao.py -q`
Esperado: PASS — 13 testes

- [ ] **Step 5: Commit**

```bash
git add skills/licitacao-publica/scripts/mcp_processo.py tests/test_mcp_aprovacao.py
git commit -m "MCP: carimbo de aprovação e detecção de alteração posterior"
```

---

### Task 8: CLI

**Files:**
- Modify: `skills/licitacao-publica/scripts/mcp_processo.py`
- Test: `tests/test_mcp_aprovacao.py`

- [ ] **Step 1: Escrever o teste que falha**

```python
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
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `.venv/bin/python -m pytest tests/test_mcp_aprovacao.py -q`
Esperado: FAIL — `AttributeError: module 'mcp_processo' has no attribute 'main'`

- [ ] **Step 3: Implementação**

```python
def main():
    ap = argparse.ArgumentParser(description="Mapa Comparativo de Preços de um processo")
    ap.add_argument("--arquivo", required=True, help="caminho do .xlsx do MCP")
    ap.add_argument("--novo", metavar="PEDIDO", help="cria o MCP a partir de um pedido .txt")
    ap.add_argument("--pesquisa", action="store_true",
                    help="busca alvo no PNCP para os itens sem preço de loja")
    ap.add_argument("--aprovar", action="store_true")
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args()

    if a.novo:
        criar_mcp(a.arquivo, sm.ler_pedido_txt(a.novo))
        print(f"MCP criado: {a.arquivo}")
        return
    if a.pesquisa:
        alvo_pela_pesquisa(a.arquivo)
        print("alvos pela pesquisa gravados")
    if a.aprovar:
        try:
            aprovar(a.arquivo)
        except ValueError as e:
            print(e, file=sys.stderr)
            raise SystemExit(1)
        print(f"APROVADO em {ler_mcp(a.arquivo)['processo']['aprovado_em']}")
        return

    dados = ler_mcp(a.arquivo)
    proc = dados["processo"]
    print(f"{a.arquivo} | status {proc['status']} | {len(dados['itens'])} itens")
    pendentes = [i for i in dados["itens"] if i["status"] == STATUS_PENDENTE]
    if pendentes:
        print(f"  PENDENTES: {[i['num'] for i in pendentes]}")
    for p in validar_mcp(dados):
        print(f"  {p['nivel']}: {p['msg']}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Rodar a suíte inteira**

Run: `.venv/bin/python -m pytest -q`
Esperado: PASS — os 286 testes que já existiam mais os novos

- [ ] **Step 5: Commit**

```bash
git add skills/licitacao-publica/scripts/mcp_processo.py tests/test_mcp_aprovacao.py
git commit -m "MCP: CLI (--novo, --pesquisa, --aprovar, --status)"
```

---

### Task 9: Verificação com arquivo real

**Files:**
- Test: manual, sem alterar código

- [ ] **Step 1: Criar um MCP do pedido de exemplo**

```bash
cd /tmp && rm -rf mcp && mkdir mcp && cd mcp
/home/luc/DEV_Licita/.venv/bin/python \
  /home/luc/DEV_Licita/skills/licitacao-publica/scripts/mcp_processo.py \
  --arquivo MCP_teste_2026.xlsx --novo /home/luc/DEV_Licita/examples/pedido_exemplo.txt
```
Esperado: `MCP criado: MCP_teste_2026.xlsx`

- [ ] **Step 2: Conferir o estado inicial**

```bash
/home/luc/DEV_Licita/.venv/bin/python \
  /home/luc/DEV_Licita/skills/licitacao-publica/scripts/mcp_processo.py \
  --arquivo MCP_teste_2026.xlsx --status
```
Esperado: `status RASCUNHO | 7 itens`, com ERRO de preço-alvo nos itens sem `vmerc`.

- [ ] **Step 3: Rodar a cascata da pesquisa (acessa o PNCP de verdade)**

```bash
/home/luc/DEV_Licita/.venv/bin/python \
  /home/luc/DEV_Licita/skills/licitacao-publica/scripts/mcp_processo.py \
  --arquivo MCP_teste_2026.xlsx --pesquisa
```
Esperado: itens sem preço recebem alvo com `ALVO DA PESQUISA`, ou `PENDENTE` quando a busca não achar nada. Leva alguns minutos (teto de 40 s por termo).

- [ ] **Step 4: Abrir a planilha e conferir a olho**

```bash
libreoffice --calc /tmp/mcp/MCP_teste_2026.xlsx
```
Conferir: Arial 12 preto, sem cor; a coluna PREÇO-ALVO calculando ao mudar o OVERPRICE; a aba PROCESSO com os padrões do CMASM; nenhuma coluna cortada.

- [ ] **Step 5: Anotar o que destoar**

Se algo estiver diferente do previsto, abra uma tarefa antes de seguir para a etapa 3 — não conserte no olho.

---

### Task 10: Documentação

**Files:**
- Create: `skills/licitacao-publica/references/mcp.md`
- Modify: `skills/licitacao-publica/SKILL.md`
- Modify: `CLAUDE.md`

- [ ] **Step 1: Escrever a referência**

`skills/licitacao-publica/references/mcp.md` com: para que serve o MCP, as três abas e suas colunas, a cascata de preço (loja → mediana do PNCP → PENDENTE), o que bloqueia a aprovação, o carimbo, e a regra de ouro — a DESCRIÇÃO (TR) é do usuário, a etapa da pesquisa só escreve CATMAT, MEDIANA e FONTES.

- [ ] **Step 2: Citar o MCP no playbook da skill**

Em `SKILL.md`, antes da etapa de pesquisa de preços: o MCP é o ponto de partida, e a pesquisa só roda com o MCP aprovado.

- [ ] **Step 3: Parágrafo no CLAUDE.md**

```markdown
**`mcp_processo.py`** — Mapa Comparativo de Preços: one `.xlsx` per process (ITENS/PROCESSO/FONTES).
Builds from `srp_main.processar_pedido`, takes store prices as data (the browser work is Claude's,
not the script's), falls back to `pa.coletar_pncp_texto` for a target when there is no store price
(median becomes the target, **no overprice** — it is already a public price), and marks `PENDENTE`
when neither works. The target is a **live formula**; `ler_mcp` recomputes it instead of trusting
openpyxl's cached value, which is `None` for a file never opened in Excel. `aprovar()` validates and
stamps status/date/`assinatura_itens`; `conferir_aprovacao()` is what later stages call to refuse an
MCP that changed after approval. The TR description belongs to the user — the price stage writes only
CATMAT, MEDIANA and the FONTES sheet.
```

- [ ] **Step 4: Rodar a suíte**

Run: `.venv/bin/python -m pytest -q`
Esperado: PASS (o teste `test_docs_cli.py::test_skill_usa_arial_e_docs_processo` lê o SKILL.md)

- [ ] **Step 5: Commit**

```bash
git add skills/licitacao-publica/references/mcp.md skills/licitacao-publica/SKILL.md CLAUDE.md
git commit -m "docs: referência do MCP e menção no playbook"
```

---

## Autorrevisão do plano

**Cobertura da spec** — arquivo e abas (Tasks 1-2), cascata de preço (4-5), overprice e alvo em fórmula (1, 3), descrição do TR validada (6), bloqueios (6), carimbo e alteração posterior (7), formatação Arial (1), erros previstos de leitura (3), testes sem rede (todas), CLI (8), verificação real (9), documentação (10). Sem lacuna.

**Fora do escopo, confirmado:** etapas 3 e 4 e a correção do `compor_mediana` — esta última é tarefa independente, já registrada, e não depende deste plano.

**Consistência de nomes** — `IDX`, `COLUNAS`, `CAMPOS_PROCESSO`, `STATUS_PENDENTE`, `STATUS_ALVO_PESQUISA`, `_cel`, `_num`, `_texto`, `_linhas_de_itens`, `_normalizar_item`, `_calcular_alvo`, `_formula_alvo`, `_formula_delta`, `criar_mcp`, `ler_mcp`, `aplicar_precos_web`, `alvo_pela_pesquisa`, `validar_mcp`, `assinatura_itens`, `aprovar`, `conferir_aprovacao`, `main` — usados com a mesma grafia em todas as tasks.

**Pontos de atenção para quem executar:**

1. A Task 1 deixa a suíte vermelha de propósito até a Task 2 (ou use o stub indicado). As duas formam uma unidade.
2. `_linhas_de_itens` nasce na Task 4 e a `ler_mcp` da Task 3 é refatorada para usá-la — o plano mostra as duas versões; não deixe a primeira para trás.
3. `CAMPOS_ASSINADOS` inclui `_alvo_bruto` (a fórmula ou o literal), nunca o alvo calculado.
4. `conftest.py` bloqueia a rede: nenhum teste novo pode chamar `pa.coletar_pncp_texto` de verdade — sempre injete `buscador`.
