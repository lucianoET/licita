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
import docs_processo as dp                              # noqa: E402
import srp_main as sm                                   # noqa: E402
import precos_abertos as pa                             # noqa: E402

from openpyxl import Workbook, load_workbook            # noqa: E402
from openpyxl.utils import get_column_letter            # noqa: E402

# Formatação da OM (Arial 12, preto, borda fina, quebra de linha): uma fonte só,
# a do srp_main — o MCP vai aos mesmos autos que as demais planilhas.
FMT_R = sm.FMT_R
FMT_P = sm.FMT_P
FMT_INT = '0'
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
    ("overprice", "OVERPRICE (%)", 13, FMT_INT),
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
STATUS_PENDENTE = "PENDENTE"
STATUS_ALVO_PESQUISA = "ALVO DA PESQUISA"
STATUS_COTADO = "COTADO"


def _cel(ws, linha, col, valor, negrito=False, fmt=None):
    return sm.cel(ws, linha, col, valor, font=sm.F12b if negrito else sm.F12, fmt=fmt)


def _apagar(ws, linha, col):
    """
    Esvazia a célula. Existe porque `_cel(ws, l, c, None)` NÃO apaga nada: o
    ws.cell(row, col, value=None) do openpyxl ignora o None e mantém o conteúdo
    anterior. Para limpar coluna de linha já gravada, use esta função — nunca _cel.
    """
    ws.cell(linha, col).value = None


def _salvar(wb, caminho):
    """
    Único ponto de gravação do módulo. O usuário deixa o MCP aberto no LibreOffice
    para conferir e manda o script gravar: o openpyxl estoura
    `PermissionError: [Errno 13]`, que não diz nem qual arquivo nem o que fazer.
    Traduzido para ValueError, a mensagem chega ao usuário pela mesma porta das
    demais recusas do módulo — inclusive no CLI, que já a imprime e sai com 1.
    """
    try:
        wb.save(caminho)
    except PermissionError:
        raise ValueError(f"o arquivo está aberto em outro programa: feche a planilha "
                         f"{os.path.basename(caminho)} no LibreOffice/Excel e repita "
                         "o comando")
    return caminho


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


def _reais(valor):
    return "R$ " + f"{valor:,.2f}".replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def _obs_do_item(p):
    """
    OBS reúne o que explica o item sem afirmar preço: a nota da identificação, a
    conversão de embalagem (é ela que justifica 250 un → 25 cx) e, quando existe,
    a referência do catálogo local — pista para a pesquisa, nunca preço de loja.
    """
    partes = [p.get("obs"), p.get("conversao")]
    if p.get("vmerc"):
        partes.append(f"referência do catálogo local: {_reais(p['vmerc'])} "
                      "— confirmar na internet")
    return " | ".join(x.strip() for x in partes if x and str(x).strip()) or None


def _un_do_pedido(p):
    """UN da coluna QTD é a unidade em que o setor pediu: 'UN' quando houve otimização."""
    return p.get("un") if p.get("qtd_emb") == 1 else "UN"


def _escrever_item(ws, linha, p):
    # PREÇO WEB, LOJA, LINK e DATA WEB nascem vazios: quem os preenche é a etapa
    # da pesquisa, sempre com link (spec: "Nada de chute").
    valores = {
        "num": p["num"],
        "desc_pedido": p.get("entrada_original") or p.get("produto"),
        "desc_tr": p.get("desc_tecnica"),
        "un": _un_do_pedido(p),
        "qtd": p.get("qtd_sol"),
        "overprice": OVERPRICE_PADRAO,
        "un_otm": p.get("un"),
        "qtd_otm": p.get("qtd_otm"),
        "obs": _obs_do_item(p),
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


def _restaurar_overprice_padrao(ws, linha, item):
    """
    Linha que teve o alvo pela mediana ficou sem OVERPRICE. Chegando o preço de loja,
    o alvo volta a ser preço x (1 + overprice%): sem overprice a fórmula calcularia
    preço x (1 + vazio) = preço, enquanto ler_mcp aplica os 30% do padrão — planilha
    e autos afirmariam números diferentes. Devolve o padrão; True se mexeu.
    """
    if item["overprice"] is not None:
        return False
    _cel(ws, linha, IDX["overprice"], OVERPRICE_PADRAO, fmt=FMT_INT)
    return True


def _formula_delta(ws, linha):
    alvo = f"{get_column_letter(IDX['alvo'])}{linha}"
    med = f"{get_column_letter(IDX['mediana'])}{linha}"
    c = ws.cell(linha, IDX["delta"])
    c.value = f'=IFERROR(IF(OR({med}="",{alvo}=""),"",{med}/{alvo}-1),"")'
    c.number_format = FMT_P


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
    ("OM", "om", None),                 # None = vem de docs_processo.CMASM
    ("UASG", "uasg", None),
    ("LOCAL DE ENTREGA", "local_entrega", None),
    ("FORO", "foro", None),
    ("STATUS", "status", "RASCUNHO"),
    ("APROVADO EM", "aprovado_em", ""),
    ("ASSINATURA ITENS", "assinatura_itens", ""),
]


def _aba_processo(wb, processo):
    ws = wb.create_sheet("PROCESSO")
    ws.column_dimensions["A"].width = 26
    ws.column_dimensions["B"].width = 70
    for i, (rotulo, chave, padrao) in enumerate(CAMPOS_PROCESSO, 1):
        valor = processo.get(chave)
        if valor in (None, ""):
            valor = dp.CMASM.get(chave, padrao if padrao is not None else "")
        _cel(ws, i, 1, rotulo, negrito=True)
        _cel(ws, i, 2, valor)
    return ws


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


def _conferir_cabecalho(ws):
    """
    A aba ITENS é lida e escrita por POSIÇÃO de coluna (IDX). Uma coluna inserida
    no LibreOffice desloca tudo em silêncio: o preço vira texto da loja, a loja
    vira o link, e o MCP segue como se nada fosse. Antes de ler qualquer linha,
    confere-se a linha 1 contra COLUNAS e recusa-se o arquivo deslocado.
    """
    for chave, titulo, _largura, _fmt in COLUNAS:
        achado = _texto(ws.cell(LINHA_CABECALHO, IDX[chave]).value)
        if (achado or "").upper() != titulo.upper():
            raise ValueError(
                f"a aba ITENS não tem o cabeçalho esperado na coluna {IDX[chave]}: "
                f"esperado '{titulo}', encontrado '{achado or '(vazio)'}' — não insira "
                "nem reordene colunas da aba ITENS; desfaça a alteração e repita")


def _linhas_de_itens(ws):
    """[(linha, item normalizado)] — pula cabeçalho, linha de grupo e linha vazia."""
    _conferir_cabecalho(ws)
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


def ler_mcp(caminho):
    """{'processo': {...}, 'itens': [...]} — o que está na planilha agora."""
    wb = load_workbook(caminho)          # data_only=False: fórmula vem como texto
    itens = [item for _linha, item in _linhas_de_itens(wb["ITENS"])]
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
    por_rotulo = {_texto(ws.cell(lin, 1).value): ws.cell(lin, 2).value
                  for lin in range(1, ws.max_row + 1)}
    return {chave: _texto(por_rotulo.get(rotulo))
            for rotulo, chave, _padrao in CAMPOS_PROCESSO}


def aplicar_precos_web(caminho, precos):
    """
    Grava o que o Claude colheu no navegador. `precos`: {num: {preco, loja, link, data?}}.
    Sem link não grava: fonte de preço sem origem verificável não vai aos autos.
    Item que continua sem preço nem alvo fica PENDENTE.
    """
    for num, dado in precos.items():
        if not dado.get("link"):
            raise ValueError(f"item {num}: preço de loja exige o link do anúncio")
    hoje = datetime.date.today().strftime("%d/%m/%Y")
    wb = load_workbook(caminho)
    ws = wb["ITENS"]
    linhas = _linhas_de_itens(ws)
    repetidos = _numeros_repetidos([item for _linha, item in linhas])
    for num in precos:
        if num in repetidos:
            raise ValueError(
                f"o Nº {num} aparece em mais de uma linha da aba ITENS "
                f"(linhas {', '.join(str(l) for l in repetidos[num])}): gravar o preço "
                "aqui o poria nas duas e um item iria aos autos com o preço do outro. "
                "Renumere os itens antes de gravar preços")
    for linha, item in linhas:
        dado = precos.get(item["num"])
        if dado:
            _cel(ws, linha, IDX["preco_web"], float(dado["preco"]), fmt=FMT_R)
            if dado.get("loja"):
                _cel(ws, linha, IDX["loja"], dado["loja"])
            else:
                _apagar(ws, linha, IDX["loja"])     # loja velha ao lado do preço novo mente
            _cel(ws, linha, IDX["link"], dado.get("link"))
            _cel(ws, linha, IDX["data_web"], dado.get("data") or hoje)
            _restaurar_overprice_padrao(ws, linha, item)
            _formula_alvo(ws, linha)
            # Mesma limpeza da reconciliação de aprovar(): STATUS de falta e o trecho
            # "alvo pela mediana ..." na OBS deixam de ser verdade no instante em que
            # o preço de loja entra. Uma via só, para as duas não discordarem.
            _limpar_rastro_da_pesquisa(ws, linha, item)
        elif item["preco_web"] is None and item["alvo"] is None:
            _cel(ws, linha, IDX["status"], STATUS_PENDENTE)
    _salvar(wb, caminho)
    return caminho


PREFIXO_OBS_MEDIANA = "alvo pela mediana de"


def _obs_mediana(n_fontes):
    return (f"{PREFIXO_OBS_MEDIANA} {n_fontes} contratação(ões) do PNCP, "
            "sem preço de mercado")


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
            # A mediana é o alvo inteiro: OVERPRICE e MOTIVO nesta linha não entram em
            # conta nenhuma e mentem para quem lê as colunas visíveis. Saem da linha.
            _apagar(ws, linha, IDX["overprice"])
            _apagar(ws, linha, IDX["motivo"])
            _cel(ws, linha, IDX["status"], STATUS_ALVO_PESQUISA)
            _cel(ws, linha, IDX["obs"],
                 (item["obs"] + " | " if item["obs"] else "") + _obs_mediana(len(fontes)))
        else:
            _cel(ws, linha, IDX["status"], STATUS_PENDENTE)
    _salvar(wb, caminho)
    return caminho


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


def _numeros_repetidos(itens):
    """{num: [linhas]} dos Nº que aparecem em mais de uma linha. Nº vazio fica fora."""
    linhas_por_num = {}
    for item in itens:
        if item["num"]:
            linhas_por_num.setdefault(item["num"], []).append(item["linha"])
    return {num: linhas for num, linhas in linhas_por_num.items() if len(linhas) > 1}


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
    for num, linhas in sorted(_numeros_repetidos(dados["itens"]).items()):
        pend.append(_pendencia("ERRO", num,
                               f"Nº {num} repetido nas linhas "
                               f"{', '.join(str(l) for l in linhas)}: cada item tem um "
                               "número só — renumere antes de aprovar"))
    if not dados["itens"]:
        pend.append(_pendencia("ERRO", None, "MCP sem itens"))
    return pend


# Colunas que mudam o resultado do processo; OBS, MOTIVO e GRUPO ficam de fora.
# LOJA e LINK entram porque a IN 65/2021 é feita de rastreabilidade: o link é a
# fonte auditável do preço, e trocar o anúncio depois do carimbo troca a origem
# do número que foi assinado.
#
# UN OTIM. e QTD OTIM. entram porque são elas que mandam: `corpo_do_item`, em
# pesquisa_compras, lhes dá PRECEDÊNCIA sobre UN e QTD ao montar o que é POSTado
# no Compras.gov. Fora da assinatura, editá-las depois do carimbo mudava a
# quantidade e a embalagem que iam para o registro do governo sem invalidar a
# aprovação e sem levantar McpAlterado — o mapa aprovado dizia uma coisa e a
# cotação saía outra.
CAMPOS_ASSINADOS = ("desc_tr", "un", "qtd", "un_otm", "qtd_otm", "preco_web",
                    "loja", "link", "overprice", "_alvo_bruto")


def assinatura_itens(itens):
    """Impressão digital do conteúdo que importa. 16 hex bastam para detectar edição."""
    linhas = []
    for item in sorted(itens, key=lambda i: i["num"]):
        linhas.append("|".join(str(item.get(c) if item.get(c) is not None else "")
                               for c in CAMPOS_ASSINADOS))
    return hashlib.sha256("\n".join(linhas).encode("utf-8")).hexdigest()[:16]


def _gravar_processo(caminho, valores):
    """
    Grava na aba PROCESSO procurando o RÓTULO na coluna A — nunca pela posição do
    campo em CAMPOS_PROCESSO. O usuário insere linhas na aba (um título no topo,
    por exemplo) e a posição deixa de valer, enquanto a leitura sempre foi por
    rótulo: gravar por posição escrevia o carimbo um campo acima, apagando em
    silêncio o FORO, que vai para o TR. Rótulo ausente é erro, não chute.
    """
    wb = load_workbook(caminho)
    ws = wb["PROCESSO"]
    linha_do_rotulo = {_texto(ws.cell(lin, 1).value): lin
                       for lin in range(1, ws.max_row + 1)}
    chave_para_rotulo = {chave: rotulo for rotulo, chave, _p in CAMPOS_PROCESSO}
    for chave, valor in valores.items():
        rotulo = chave_para_rotulo[chave]
        linha = linha_do_rotulo.get(rotulo)
        if linha is None:
            raise ValueError(f"aba PROCESSO sem o campo '{rotulo}': restaure o rótulo "
                             "na coluna A antes de aprovar")
        _cel(ws, linha, 2, valor)
    _salvar(wb, caminho)


def _obs_sem_mediana(obs):
    """OBS sem o trecho da mediana; o resto (conversão, catálogo) é preservado."""
    if not obs:
        return obs
    partes = [p for p in obs.split(" | ") if not p.strip().startswith(PREFIXO_OBS_MEDIANA)]
    return " | ".join(partes) or None


def _limpar_rastro_da_pesquisa(ws, linha, item):
    """
    STATUS "ALVO DA PESQUISA", STATUS "PENDENTE" e a OBS "alvo pela mediana ..., sem
    preço de mercado" descrevem um item sem preço de mercado. Digitado o preço de
    loja, passam a afirmar aos autos algo que deixou de ser verdade — e o PENDENTE
    ainda barrava a aprovação de uma linha que tem preço. A regra é simples de
    explicar ao usuário: linha com preço não tem status de falta.

    Preço digitado à mão no LibreOffice costuma vir sem LINK. Isso não impede
    aprovar (o link pode chegar depois); a validação segue emitindo o AVISO
    "preço de loja sem link", que é o que faz o usuário notar a fonte faltando.
    """
    mudou = False
    if item["status"] in (STATUS_ALVO_PESQUISA, STATUS_PENDENTE):
        _apagar(ws, linha, IDX["status"])
        mudou = True
    obs = _obs_sem_mediana(item["obs"])
    if obs != item["obs"]:
        if obs is None:
            _apagar(ws, linha, IDX["obs"])
        else:
            _cel(ws, linha, IDX["obs"], obs)
        mudou = True
    return mudou


def _reconciliar_linhas_com_preco_web(caminho):
    """
    A cascata da pesquisa grava o alvo como literal e carimba STATUS e OBS dizendo
    que o alvo veio da mediana. Se depois o usuário digitar o PREÇO WEB à mão, aquele
    literal não recalcula: a planilha continua mostrando a mediana antiga enquanto
    ler_mcp já devolve o alvo novo, e STATUS e OBS seguem contando a história errada.
    Antes de validar e carimbar, toda linha com preço de loja volta à fórmula viva e
    perde o rastro da pesquisa — o que o usuário vê na planilha, o que a assinatura
    cobre e o que os autos afirmam passam a ser a mesma coisa.
    """
    wb = load_workbook(caminho)
    ws = wb["ITENS"]
    mudou = False
    for linha, item in _linhas_de_itens(ws):
        if item["preco_web"] is None:
            continue
        atual = ws.cell(linha, IDX["alvo"]).value
        if not (isinstance(atual, str) and atual.startswith("=")):
            _formula_alvo(ws, linha)
            mudou = True
        mudou = _restaurar_overprice_padrao(ws, linha, item) or mudou
        mudou = _limpar_rastro_da_pesquisa(ws, linha, item) or mudou
    if mudou:
        _salvar(wb, caminho)


def aprovar(caminho):
    """Valida e carimba. ValueError com a lista de erros se não puder aprovar."""
    _reconciliar_linhas_com_preco_web(caminho)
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


def criar_mcp(caminho, itens_brutos, processo=None, forcar=False):
    """
    Cria o MCP a partir do pedido. itens_brutos: [{qtd_sol, entrada}].

    Arquivo existente é recusado: criar por cima apagaria o NUP, as descrições
    trabalhadas, os preços com link e o carimbo de aprovação — e o comando sairia
    com sucesso, sem sinal nenhum. Recriar de propósito exige forcar=True.
    """
    if os.path.exists(caminho) and not forcar:
        raise ValueError(f"já existe um MCP em {caminho}: criar por cima apagaria as "
                         "edições, o NUP e o carimbo de aprovação. Escolha outro nome "
                         "de arquivo ou repita com --forcar para recriar do zero")
    processados = sm.processar_pedido(sm.ler_pedido_lista(itens_brutos))
    wb = Workbook()
    wb.remove(wb.active)
    _aba_itens(wb, processados)
    _aba_processo(wb, processo or {})
    wb.create_sheet("FONTES")
    _salvar(wb, caminho)
    return caminho


def main():
    ap = argparse.ArgumentParser(description="Mapa Comparativo de Preços de um processo")
    ap.add_argument("--arquivo", required=True, help="caminho do .xlsx do MCP")
    ap.add_argument("--novo", metavar="PEDIDO", help="cria o MCP a partir de um pedido .txt")
    ap.add_argument("--pesquisa", action="store_true",
                    help="busca alvo no PNCP para os itens sem preço de loja")
    ap.add_argument("--forcar", action="store_true",
                    help="com --novo, recria mesmo havendo arquivo (apaga o MCP atual)")
    ap.add_argument("--aprovar", action="store_true", help="valida e carimba a aprovação")
    ap.add_argument("--status", action="store_true",
                    help="estado, itens pendentes e pendências; é o que sai por padrão "
                         "quando nenhuma outra ação é pedida, e com a flag sai também "
                         "depois de --novo e de --aprovar")
    a = ap.parse_args()

    if a.novo:
        try:
            criar_mcp(a.arquivo, sm.ler_pedido_txt(a.novo), forcar=a.forcar)
        except ValueError as e:
            print(e, file=sys.stderr)
            raise SystemExit(1)
        print(f"MCP criado: {a.arquivo}")
        if not a.status:
            return
    if a.pesquisa:
        try:
            alvo_pela_pesquisa(a.arquivo)
        except ValueError as e:
            print(e, file=sys.stderr)
            raise SystemExit(1)
        print("alvos pela pesquisa gravados")
    if a.aprovar:
        try:
            aprovar(a.arquivo)
        except ValueError as e:
            print(e, file=sys.stderr)
            raise SystemExit(1)
        print(f"APROVADO em {ler_mcp(a.arquivo)['processo']['aprovado_em']}")
        if not a.status:
            return
    try:
        _relatar(a.arquivo)
    except ValueError as e:                # cabeçalho deslocado, aba faltando…
        print(e, file=sys.stderr)
        raise SystemExit(1)


def _relatar(caminho):
    """Estado, itens pendentes e pendências — o que sai por padrão e com --status."""
    dados = ler_mcp(caminho)
    proc = dados["processo"]
    print(f"{caminho} | status {proc['status']} | {len(dados['itens'])} itens")
    pendentes = [i for i in dados["itens"] if i["status"] == STATUS_PENDENTE]
    if pendentes:
        print(f"  PENDENTES: {[i['num'] for i in pendentes]}")
    for p in validar_mcp(dados):
        print(f"  {p['nivel']}: {p['msg']}")


if __name__ == "__main__":
    main()
