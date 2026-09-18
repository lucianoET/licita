#!/usr/bin/env python3
"""
precos_abertos.py — Pesquisa de preços homologados SEM token, com composição de mediana.

Usa a API pública Compras.gov.br Dados Abertos (sem autenticação):
  modulo-pesquisa-preco → preço unitário homologado por CATMAT (material) / CATSER (serviço).

Composição da mediana (coluna "Compor" da cotação):
  Dado um preço-alvo (teto do TR), a mediana NÃO é a de todos os preços — seleciona-se 2 ou 3
  preços cuja mediana fique próxima e, de preferência, >= ao alvo (mais seguro p/ o teto).
  Espelha o procedimento manual: desabilitar tudo, ordenar, escolher 2-3 perto do alvo.

Itens similares com alvos próximos podem compartilhar a mesma mediana (--simplificar):
  ex.: parafuso M6 e M8 com alvos próximos → mesma mediana (a maior do grupo).

Uso:
  python3 precos_abertos.py --catmat 150413 --alvo 14.00
  python3 precos_abertos.py --catmat 150413 467549 --alvo 14 585 --estado RJ
  python3 precos_abertos.py --catmat 150413 150413 --alvo 14 18 --simplificar 15
  python3 precos_abertos.py --catmat 467549              # sem alvo: só mediana bruta
  python3 precos_abertos.py --selftest                   # checa a lógica sem rede

Sem dependências externas (stdlib).
"""
import argparse, itertools, json, os, re, sys, statistics, datetime, base64, time, unicodedata
from pathlib import Path
import urllib.parse, urllib.request, urllib.error

BASE = "https://dadosabertos.compras.gov.br"
TIMEOUT = 30
TIMEOUT_PNCP = 15   # pncp.gov.br/api: contratação grande trava o /itens
BASE_PNCP = "https://pncp.gov.br"
TAM = 100  # tamanhoPagina; API exige 10..500


def _get(path, params, base=None):
    params = {k: v for k, v in (params or {}).items() if v is not None and v != ""}
    url = f"{base or BASE}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "precos-abertos/1.0",
                                               "Accept": "application/json"})
    # o PNCP tem contratações que levam minutos para listar itens: desiste antes
    tempo = TIMEOUT_PNCP if (base or BASE) == BASE_PNCP else TIMEOUT
    try:
        with urllib.request.urlopen(req, timeout=tempo) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return {"_err": e.code, "_msg": e.read().decode("utf-8", "ignore")[:200]}
    except Exception as e:
        return {"_err": str(e)}


# ─── LIMITE DE REQUISIÇÕES (HTTP 429) ────────────────────────────────────────
# A API devolve 429 "Rate limit is exceeded. Try again in N seconds". Página
# perdida = pesquisa de preços com menos fontes do que existem, sem avisar.
TENTATIVAS = 4
ESPERA_PADRAO = 10  # s, quando a API não informa o tempo
ESPERA_REDE = 2     # s, entre tentativas de erro de rede/5xx
_RE_429 = re.compile(r"try\s+again\s+in\s+(\d+)\s*second", re.I)
_FALHAS = []


def _segundos_do_429(msg):
    """Segundos de espera anunciados pela API, ou None se não for limite de taxa."""
    m = _RE_429.search(str(msg or ""))
    return int(m.group(1)) if m else None


def _e_limite(d):
    return d.get("_err") == 429 or "rate limit" in str(d.get("_msg") or "").lower()


def limpar_falhas():
    _FALHAS.clear()


def falhas():
    return list(_FALHAS)


def coleta_incompleta():
    return bool(_FALHAS)


def _registrar_falha(descricao):
    _FALHAS.append(descricao)
    print(f"  ! {descricao}", file=sys.stderr)


def _e_transitorio(d):
    """429, 5xx ou queda de conexão (o /api/search do PNCP derruba com frequência)."""
    if _e_limite(d):
        return True
    err = d.get("_err")
    return isinstance(err, str) or err in (500, 502, 503, 504)


def _e_timeout(d):
    return "timed out" in str(d.get("_err") or "").lower()


def _obter(path, params, base=None, tentativas=TENTATIVAS):
    """
    _get com repetição em 429, 5xx e queda de conexão (respeitando a espera anunciada).
    Timeout repete UMA vez só: a tentativa já custou o tempo inteiro do timeout e
    insistir deixa o pipeline parado por minutos quando a API está lenta.
    """
    d = _get(path, params, base)
    for tentativa in range(tentativas - 1):
        if not (isinstance(d, dict) and d.get("_err")) or not _e_transitorio(d):
            return d
        if _e_timeout(d) and tentativa >= 1:
            return d
        espera = _segundos_do_429(d.get("_msg"))
        if espera is None:
            espera = ESPERA_PADRAO if _e_limite(d) else ESPERA_REDE
        time.sleep(espera)
        d = _get(path, params, base)
    return d


def _endpoint(servico):
    return ("/modulo-pesquisa-preco/3_consultarServico" if servico
            else "/modulo-pesquisa-preco/1_consultarMaterial")


def _params_pesquisa(catalogo, servico=False, pagina=1, estado=None, uasg=None,
                     meses=12, tam=TAM):
    """
    Query do modulo-pesquisa-preco.

    MATERIAL (verificado em 2026-09-17): o endpoint passou a exigir
    `tipo=codigoItemCatalogo` + `codigo=<catmat>`; mandar o antigo
    `codigoItemCatalogo` devolve 404 "Resource not found".
    SERVIÇO: continua com `codigoItemCatalogo`.
    """
    hoje = datetime.date.today()
    p = {
        "pagina": pagina, "tamanhoPagina": tam,
        "estado": estado, "codigoUasg": uasg,
        "dataCompraInicio": (hoje - datetime.timedelta(days=int(meses * 30.5))).isoformat(),
        "dataCompraFim": hoje.isoformat(),
        "dataResultado": "true",
    }
    if servico:
        p["codigoItemCatalogo"] = catalogo
    else:
        p["tipo"] = "codigoItemCatalogo"
        p["codigo"] = catalogo
    return p


def coletar_precos(catalogo, servico=False, estado=None, meses=12, uasg=None, max_paginas=5):
    """Coleta todas as fontes de preço de um CATMAT/CATSER. Retorna lista de dicts."""
    endpoint = _endpoint(servico)
    fontes = []
    for pagina in range(1, max_paginas + 1):
        d = _obter(endpoint, _params_pesquisa(catalogo, servico, pagina=pagina,
                                              estado=estado, uasg=uasg, meses=meses))
        if d.get("_err"):
            _registrar_falha(f"catalogo={catalogo} pág {pagina}: {d['_err']} {d.get('_msg','')}".strip())
            break
        res = d.get("resultado") or []
        fontes += res
        if d.get("paginasRestantes", 0) <= 0 or not res:
            break
    return fontes


def _precos(fontes):
    return sorted(p for p in (f.get("precoUnitario") for f in fontes)
                  if isinstance(p, (int, float)) and p > 0)


def _parse_preco_br(s):
    """Converte string de preço para float, lidando com formato BR (1.234,56) e JSON-LD (1234.56)."""
    s = str(s).strip()
    if "," in s and "." in s:          # 1.234,56 → milhar '.' decimal ','
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:                     # 1234,56 → decimal ','
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def decode_jwt_exp(token):
    """
    Retorna segundos restantes até a expiração do JWT (negativo = expirado).

    ATENÇÃO (informativo, NÃO é validação de segurança): esta função apenas lê o
    claim `exp` do payload para avisar sobre expiração de token — ela NÃO verifica
    a assinatura do JWT. O app não controla a chave pública do provedor externo
    (SERPRO), então validar a assinatura aqui não é viável nem é o objetivo desta
    função. Não usar o retorno como controle de autenticação/autorização.
    """
    try:
        raw = token.replace("Bearer ", "").split(".")[1]
        raw += "=" * (-len(raw) % 4)
        payload = json.loads(base64.urlsafe_b64decode(raw))
        return payload.get("exp", 0) - time.time()
    except Exception:
        return -1


def estatisticas(fontes, margem_outlier=3.0):
    """Mediana/média/min/max/CV brutos com remoção de outliers (vs mediana bruta)."""
    precos = _precos(fontes)
    if not precos:
        return None
    bruta = statistics.median(precos)
    validos = [v for v in precos if bruta / margem_outlier <= v <= bruta * margem_outlier] or precos
    media = statistics.mean(validos)
    dp = statistics.pstdev(validos) if len(validos) > 1 else 0.0
    return {
        "n_fontes": len(precos), "n_validos": len(validos),
        "mediana_bruta": round(statistics.median(validos), 4),
        "media": round(media, 4), "minimo": validos[0], "maximo": validos[-1],
        "cv_pct": round(dp / media * 100, 1) if media else 0.0,
    }


def compor_mediana(fontes, alvo, margem_outlier=3.0):
    """
    Compõe a mediana ao preço-alvo: escolhe 2-3 preços cuja mediana fique o mais próxima
    possível do alvo — para cima ou para baixo, sem preferência de lado. Espelha o
    procedimento manual na cotação (ordenar por preço e habilitar/desabilitar até a
    mediana se aproximar do alvo); as fontes não escolhidas continuam no item, apenas
    desabilitadas. Critérios de desempate: mais fontes, depois combinação mais coesa.
    Retorna {mediana, selecionados, n, delta_alvo_pct} ou None.
    """
    precos = _precos(fontes)
    if not precos or not alvo:
        return None
    # descarta outliers grosseiros vs alvo; limita combinatória aos 40 mais próximos
    pool = [v for v in precos if alvo / margem_outlier <= v <= alvo * margem_outlier]
    # Sem duas fontes comparáveis não se compõe mediana: montar a partir de preços
    # fora da faixa "acerta" o alvo com fontes que não representam o item e não se
    # sustenta em auditoria. Com uma, devolve essa; com nenhuma, devolve None.
    if len(pool) == 1:
        v = pool[0]
        return {"mediana": round(v, 4), "selecionados": [v], "n": 1,
                "delta_alvo_pct": round((v / alvo - 1) * 100, 1)}
    if not pool:
        return None
    if len(pool) > 40:
        pool = sorted(pool, key=lambda v: abs(v - alvo))[:40]
    melhor = None
    ks = (3, 2) if len(pool) >= 3 else (2,)
    for k in ks:
        for combo in itertools.combinations(pool, k):
            med = statistics.median(combo)
            dist = round(abs(med - alvo), 2)       # 1º: mais próxima do alvo (qualquer lado)
            spread = max(combo) - min(combo)       # 3º: combinação mais coesa
            chave = (dist, -k, spread)             # 2º: preferir 3 fontes
            if melhor is None or chave < melhor[0]:
                melhor = (chave, sorted(combo), med)
    _, sel, med = melhor
    return {"mediana": round(med, 4), "selecionados": sel, "n": len(sel),
            "delta_alvo_pct": round((med / alvo - 1) * 100, 1)}


# ─── DESCOBRIDOR DE CATMAT (catálogo de material) ────────────────────────────
# Replica a busca manual do Compras.gov: termo simples → PDM (padrão descritivo,
# cujo nome é o substantivo do produto) → itens do PDM → ranqueados pelo número de
# contratações. O CATMAT é chave de BUSCA de preço; a especificação é a do TR
# (docs/pncp_pesquisa_metodologia.md).
END_PDM = "/modulo-material/3_consultarPdmMaterial"
END_ITENS_CATALOGO = "/modulo-material/4_consultarItemMaterial"
RUIDO = {"de", "da", "do", "das", "dos", "e", "com", "para", "em", "por", "a", "o", "as", "os",
         "un", "cx", "pct", "tipo", "nome"}
CACHE_DIAS = 30
_CACHE_PDMS = []


def _caminho_cache():
    destino = os.environ.get("CATALOGO_PDM_CACHE")
    if destino:
        return Path(destino)
    return Path.home() / ".cache" / "dev_licita" / "catalogo_pdm.json"


def limpar_cache_catalogo():
    """Esquece o catálogo carregado em memória (o arquivo de cache continua)."""
    _CACHE_PDMS.clear()


def _palavras(texto):
    """Palavras significativas, sem acento e em minúsculas."""
    return [p for p in re.findall(r"[a-z0-9]+", _sem_acento(texto).lower())
            if len(p) > 1 and p not in RUIDO]


def listar_pdms(max_paginas=40):
    """
    Todos os PDMs ativos (~15 mil). Baixa uma vez e guarda em cache no disco
    (CATALOGO_PDM_CACHE ou ~/.cache/dev_licita/catalogo_pdm.json), válido por 30 dias.
    """
    if _CACHE_PDMS:
        return _CACHE_PDMS
    cache = _caminho_cache()
    try:
        dados = json.loads(cache.read_text(encoding="utf-8"))
        idade = time.time() - dados.get("gerado_em", 0)
        if dados.get("pdms") and idade < CACHE_DIAS * 86400:
            _CACHE_PDMS.extend(dados["pdms"])
            return _CACHE_PDMS
    except (OSError, ValueError):
        pass

    for pagina in range(1, max_paginas + 1):
        d = _obter(END_PDM, {"pagina": pagina, "tamanhoPagina": 500, "statusPdm": "true"})
        res = d.get("resultado") or []
        _CACHE_PDMS.extend({"codigoPdm": i.get("codigoPdm"), "nomePdm": i.get("nomePdm"),
                            "codigoClasse": i.get("codigoClasse")} for i in res)
        if d.get("_err") or d.get("paginasRestantes", 0) <= 0 or not res:
            break
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"gerado_em": time.time(), "pdms": _CACHE_PDMS},
                                    ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return _CACHE_PDMS


def pdms_por_termo(termo, max_pdms=3):
    """PDMs cujo nome casa com o termo. A palavra principal é obrigatória."""
    palavras = _palavras(termo)
    if not palavras:
        return []
    marcados = []
    for p in listar_pdms():
        nome = _palavras(p.get("nomePdm") or "")
        if palavras[0] not in nome:
            continue
        acertos = sum(1 for w in palavras if w in nome)
        marcados.append((-acertos, len(nome), p))
    marcados.sort(key=lambda t: (t[0], t[1]))
    return [p for _, _, p in marcados[:max_pdms]]


def itens_do_pdm(pdm, termo=None, max_paginas=3):
    """Itens ativos de um PDM, com quantas palavras do termo casam na descrição."""
    palavras = _palavras(termo or "")
    itens = []
    for pagina in range(1, max_paginas + 1):
        d = _obter(END_ITENS_CATALOGO, {"pagina": pagina, "tamanhoPagina": TAM,
                                        "codigoPdm": pdm, "statusItem": "true"})
        res = d.get("resultado") or []
        for i in res:
            desc = i.get("descricaoItem") or i.get("nomePdm") or ""
            alvo = _palavras(desc)
            itens.append({"catmat": int(i.get("codigoItem")), "descricao": desc,
                          "pdm": i.get("codigoPdm") or pdm, "classe": i.get("codigoClasse"),
                          "acertos": sum(1 for w in palavras if w in alvo)})
        if d.get("_err") or d.get("paginasRestantes", 0) <= 0 or not res:
            break
    itens.sort(key=lambda i: -i["acertos"])
    return itens


def contar_precos(catalogo, servico=False, meses=12):
    """Quantas contratações com preço o CATMAT teve no período (0 = sem histórico)."""
    d = _obter(_endpoint(servico), _params_pesquisa(catalogo, servico, pagina=1, meses=meses, tam=10))
    return int(d.get("totalRegistros") or 0)


def compras_do_pdm(pdm, servico=False, meses=12, max_paginas=5):
    """
    Contagem de contratações por CATMAT dentro de um PDM, lida direto do painel de
    preços (uma consulta por página, em vez de uma por item candidato).
    {catmat: {"n": int, "descricao": str}}
    """
    tally = {}
    for pagina in range(1, max_paginas + 1):
        d = _obter(_endpoint(servico), dict(
            _params_pesquisa("", servico, pagina=pagina, meses=meses),
            tipo="codigoPdm", codigo=str(pdm)))
        res = d.get("resultado") or []
        for c in res:
            cat = c.get("codigoItemCatalogo")
            if not cat:
                continue
            reg = tally.setdefault(int(cat), {"n": 0, "descricao": c.get("descricaoItem") or ""})
            reg["n"] += 1
        if d.get("_err") or d.get("paginasRestantes", 0) <= 0 or not res:
            break
    return tally


def sugerir_catmat(termo, servico=False, pdm=None, meses=12, max_pdms=2, max_candidatos=8):
    """
    CATMATs candidatos para um termo, ordenados por número de contratações
    (mais compras = mediana mais estável e fácil de compor ao alvo).
    [{catmat, descricao, pdm, classe, n_contratacoes}]
    """
    pdms = [{"codigoPdm": pdm}] if pdm else pdms_por_termo(termo, max_pdms)
    palavras = _palavras(termo)
    saida = []
    for p in pdms[:max_pdms]:
        codigo = p["codigoPdm"]
        for cat, reg in compras_do_pdm(codigo, servico, meses).items():
            alvo = _palavras(reg["descricao"])
            acertos = sum(1 for w in palavras if w in alvo)
            saida.append({"catmat": cat, "descricao": reg["descricao"], "pdm": codigo,
                          "classe": p.get("codigoClasse"), "n_contratacoes": reg["n"],
                          "acertos": acertos})
    # termo com qualificador ("camera IP"): se algum candidato casa além da palavra
    # principal, os que só casam a principal saem (câmera fotográfica não é câmera IP)
    if len(palavras) > 1 and any(c["acertos"] > 1 for c in saida):
        saida = [c for c in saida if c["acertos"] > 1]
    saida.sort(key=lambda c: (-c["n_contratacoes"], -c["acertos"]))
    for c in saida:
        c.pop("acertos", None)
    return saida[:max_candidatos]


def conferir_catmat(catalogo, descricao_item):
    """
    A descrição oficial do CATMAT casa com o item pedido?
    (ok, descricao_oficial). ok=None quando o CATMAT não existe no catálogo.
    """
    d = _obter(END_ITENS_CATALOGO, {"pagina": 1, "tamanhoPagina": 10, "codigoItem": catalogo})
    res = d.get("resultado") or []
    if not res:
        return None, ""
    oficial = res[0].get("descricaoItem") or res[0].get("nomePdm") or ""
    palavras_item = _palavras(descricao_item)
    # compara com o SUBSTANTIVO do catálogo (trecho antes da primeira vírgula):
    # "fita" pode aparecer no meio da especificação de uma SACOLA
    substantivo = _palavras(oficial.split(",")[0])
    if not palavras_item or not substantivo:
        return None, oficial
    return (palavras_item[0] in substantivo), oficial


# ─── FONTE: CONTRATAÇÕES LEI 14.133 (modulo-contratacoes) ────────────────────
# Itens homologados de contratações sob a Lei 14.133, sem varredura no navegador.
# O endpoint de itens já traz valorUnitarioResultado + fornecedor quando
# temResultado=true, então não é preciso consultar o endpoint de resultados por item.
ENDPOINT_CONTRATACOES = "/modulo-contratacoes/2_consultarItensContratacoes_PNCP_14133"
ORIGEM_CONTRATACOES = "PNCP / contratações Lei 14.133"


MAX_DIAS_CONTRATACOES = 365   # a API recusa janela maior ("Período ... maior que 365 dias")
MIN_DIAS_JANELA = 15          # sobra menor que isso não vale uma consulta a mais


def _janelas_contratacoes(meses=12, hoje=None):
    """
    Divide o período em janelas de no máximo 365 dias (limite da API), da mais
    recente para a mais antiga. [(data_inicial, data_final), ...]
    """
    hoje = hoje or datetime.date.today()
    total = max(int(meses * 30.5), 1)
    janelas, fim = [], hoje
    while total >= MIN_DIAS_JANELA or not janelas:
        dias = min(total, MAX_DIAS_CONTRATACOES)
        ini = fim - datetime.timedelta(days=dias)
        janelas.append((ini.isoformat(), fim.isoformat()))
        total -= dias
        fim = ini
    return janelas


def _params_contratacoes(catalogo, servico=False, pagina=1, meses=12, tam=TAM,
                         uasg=None, uf=None, janela=None):
    """Query do modulo-contratacoes. tamanhoPagina fora de 10..500 = HTTP 400;
    janela de datas limitada a 365 dias."""
    ini, fim = janela or _janelas_contratacoes(meses)[0]
    return {
        "pagina": pagina,
        "tamanhoPagina": min(max(int(tam), 10), 500),
        "codItemCatalogo": catalogo,
        "materialOuServico": "S" if servico else "M",
        "temResultado": "true",
        "unidadeOrgaoCodigoUnidade": uasg,
        "unidadeOrgaoUfSigla": uf,
        "dataInclusaoPncpInicial": ini,
        "dataInclusaoPncpFinal": fim,
    }


def _normalizar_contratacao(item):
    """Item de contratação → fonte no formato comum. None se não tem preço homologado."""
    preco = item.get("valorUnitarioResultado")
    if not isinstance(preco, (int, float)) or preco <= 0:
        return None
    data = str(item.get("dataResultado") or item.get("dataInclusaoPncp") or "")[:10] or None
    return {
        "precoUnitario": float(preco),
        "quantidade": item.get("quantidadeResultado") or item.get("quantidade"),
        "dataCompra": data,
        "dataResultado": data,
        "forma": "PNCP-14133",
        "governamental": True,
        "modalidade": item.get("itemCategoriaNome"),
        "criterioJulgamento": item.get("criterioJulgamentoNome"),
        "codigoUasg": item.get("unidadeOrgaoCodigoUnidade"),
        "nomeUasg": None,
        "nomeOrgao": item.get("orgaoEntidadeCnpj"),
        "estado": item.get("unidadeOrgaoUfSigla"),
        "niFornecedor": item.get("codFornecedor"),
        "nomeFornecedor": item.get("nomeFornecedor"),
        "marca": None,
        "idCompra": item.get("idCompra"),
        "numeroItemCompra": item.get("numeroItemCompra"),
        "descricaoItem": item.get("descricaodetalhada") or item.get("descricaoResumida"),
        "siglaUnidadeFornecimento": item.get("unidadeMedida"),
        "capacidadeUnidadeFornecimento": None,
        "origem": ORIGEM_CONTRATACOES,
        "contratacao_pncp": item.get("idContratacaoPNCP"),
    }


def coletar_contratacoes(catalogo, servico=False, estado=None, meses=12, uasg=None,
                         max_paginas=5):
    """
    Preços homologados de contratações 14.133 por CATMAT/CATSER (sem token).
    Períodos acima de 365 dias viram várias consultas (limite da API).
    """
    fontes = []
    for janela in _janelas_contratacoes(meses):
        for pagina in range(1, max_paginas + 1):
            d = _obter(ENDPOINT_CONTRATACOES,
                       _params_contratacoes(catalogo, servico, pagina=pagina, meses=meses,
                                            uasg=uasg, uf=estado, janela=janela))
            if d.get("_err"):
                _registrar_falha(f"contratações catalogo={catalogo}: {d['_err']} "
                                 f"{d.get('_msg','')}".strip())
                return fontes
            res = d.get("resultado") or []
            fontes += [f for f in (_normalizar_contratacao(i) for i in res) if f]
            if d.get("paginasRestantes", 0) <= 0 or not res:
                break
    return fontes


# ─── BUSCA TEXTUAL NO PNCP (PRECO-01) ────────────────────────────────────────
# pncp.gov.br/api/search — sem token, sem documentação oficial. Contrato verificado
# ao vivo em 2026-09-18 (ver docs/apis_governo.md):
#   * `q` e `tipos_documento` são obrigatórios (sem tipos_documento → HTTP 400);
#   * filtros aceitos: ufs (maiúsculas), modalidades, status, pagina, tam_pagina;
#   * `tem_resultado` é aceito e IGNORADO — o total não muda: filtramos no cliente;
#   * parâmetro com nome errado é ignorado em silêncio e devolve TUDO — daí a lista
#     branca abaixo, que estoura em vez de mascarar a busca;
#   * a conexão cai de vez em quando: `_obter` repete.
# Serve para item sem CATMAT bom: acha a contratação pelo texto e lê o preço
# homologado (busca → itens da compra → resultados do item).
END_BUSCA_PNCP = "/api/search/"
ORIGEM_BUSCA_PNCP = "PNCP — busca textual"
TIPOS_DOC_PNCP = ("edital", "ata", "contrato")
FILTROS_BUSCA = {"ufs", "modalidades", "status", "municipios", "esferas", "poderes", "orgaos"}
MAX_COMPRAS_PNCP = 5       # compras consultadas por termo
TAM_ITENS_PNCP = 100       # página de itens da compra (500 derruba o tempo)
LIMITE_BUSCA_S = 40        # teto de tempo por termo pesquisado
MAX_ITENS_POR_COMPRA = 4   # um edital grande casa dezenas de itens: só os mais
                           # aderentes viram consulta de resultado (1 requisição cada)


def _params_busca(texto, tipos="edital", pagina=1, tam=20, **filtros):
    if tipos not in TIPOS_DOC_PNCP:
        raise ValueError(f"tipos_documento deve ser um de {TIPOS_DOC_PNCP} (recebido: {tipos!r})")
    desconhecidos = sorted(set(filtros) - FILTROS_BUSCA)
    if desconhecidos:
        raise ValueError(f"filtro(s) não suportado(s) pelo /api/search: {desconhecidos} — "
                         f"a API ignora nome errado em silêncio e devolveria tudo")
    p = {"q": texto, "tipos_documento": tipos, "pagina": pagina, "tam_pagina": tam}
    for k, v in filtros.items():
        if v not in (None, ""):
            p[k] = ",".join(str(x) for x in v) if isinstance(v, (list, tuple)) else str(v)
    return p


def _normalizar_busca(hit):
    return {
        "controle_pncp": hit.get("numero_controle_pncp"),
        "cnpj": hit.get("orgao_cnpj"),
        "ano": hit.get("ano"),
        "sequencial": hit.get("numero_sequencial"),
        "orgao": hit.get("orgao_nome"),
        "unidade": hit.get("unidade_nome"),
        "codigo_unidade": hit.get("unidade_codigo"),
        "uf": hit.get("uf"),
        "municipio": hit.get("municipio_nome"),
        "modalidade": hit.get("modalidade_licitacao_nome"),
        "modalidade_id": hit.get("modalidade_licitacao_id"),
        "data": str(hit.get("data_publicacao_pncp") or "")[:10] or None,
        "tem_resultado": bool(hit.get("tem_resultado")),
        "titulo": hit.get("title"),
        "objeto": hit.get("description"),
        "url": BASE_PNCP + (hit.get("item_url") or ""),
    }


def buscar_pncp(texto, tipos="edital", pagina=1, tam=20, com_resultado=False, **filtros):
    """
    Contratações do PNCP que casam com o texto. com_resultado filtra no cliente
    (a API aceita e ignora tem_resultado). Se o /api/search — que não tem
    documentação e já saiu do ar — falhar, cai no scan público de
    contratacoes/publicacao, que é documentado e estável.
    """
    d = _obter(END_BUSCA_PNCP, _params_busca(texto, tipos, pagina, tam, **filtros),
               base=BASE_PNCP)
    if not isinstance(d, dict) or d.get("_err"):
        achados = _scan_publicacao(texto, uf=filtros.get("ufs"), tam=tam)
        if not achados:
            _registrar_falha(f"busca PNCP {texto!r}: {d.get('_err')} {d.get('_msg', '')} "
                             "(o scan de contratacoes/publicacao também não trouxe nada)".strip())
        return achados
    achados = [_normalizar_busca(h) for h in (d.get("items") or [])]
    return [c for c in achados if c["tem_resultado"]] if com_resultado else achados


# Fallback documentado: /api/consulta/v1/contratacoes/publicacao. Exige
# `codigoModalidadeContratacao` (sem ele, HTTP 400) e datas AAAAMMDD, então varre
# uma modalidade por vez. O filtro do objeto é por QUALQUER palavra — exigir todas
# zera o resultado (mesmo erro que já derrubou a busca das ferramentas HTML).
END_SCAN_PNCP = "/api/consulta/v1/contratacoes/publicacao"
MODALIDADES_SCAN = (6, 8)     # 6 pregão eletrônico, 8 dispensa eletrônica
DIAS_SCAN = 180


def _normalizar_scan(c):
    orgao = c.get("orgaoEntidade") or {}
    unidade = c.get("unidadeOrgao") or {}
    return {
        "controle_pncp": c.get("numeroControlePNCP"),
        "cnpj": orgao.get("cnpj"),
        "ano": c.get("anoCompra"),
        "sequencial": c.get("sequencialCompra"),
        "orgao": orgao.get("razaoSocial"),
        "unidade": unidade.get("nomeUnidade"),
        "codigo_unidade": unidade.get("codigoUnidade"),
        "uf": unidade.get("ufSigla"),
        "municipio": unidade.get("municipioNome"),
        "modalidade": c.get("modalidadeNome"),
        "modalidade_id": c.get("modalidadeId"),
        "data": str(c.get("dataPublicacaoPncp") or "")[:10] or None,
        "tem_resultado": True,      # o scan não informa: quem sabe é o item
        "titulo": c.get("numeroCompra"),
        "objeto": c.get("objetoCompra"),
        "url": f"{BASE_PNCP}/app/editais/{orgao.get('cnpj')}/{c.get('anoCompra')}"
               f"/{c.get('sequencialCompra')}",
    }


def _scan_publicacao(texto, uf=None, tam=20, dias=DIAS_SCAN, modalidades=MODALIDADES_SCAN):
    """Varredura das contratações publicadas, filtrando o objeto pelo texto."""
    termos = set(_palavras(texto))
    hoje = datetime.date.today()
    inicio = (hoje - datetime.timedelta(days=dias)).strftime("%Y%m%d")
    fim = hoje.strftime("%Y%m%d")
    achados, vistos = [], set()
    for modalidade in modalidades:
        d = _obter(END_SCAN_PNCP, {"dataInicial": inicio, "dataFinal": fim,
                                   "codigoModalidadeContratacao": modalidade,
                                   "uf": uf, "pagina": 1, "tamanhoPagina": 50},
                   base=BASE_PNCP, tentativas=2)
        if not isinstance(d, dict) or d.get("_err"):
            continue
        for c in d.get("data") or []:
            chave = c.get("numeroControlePNCP")
            if chave in vistos or not _casa_palavras(c.get("objetoCompra"), termos):
                continue
            vistos.add(chave)
            achados.append(_normalizar_scan(c))
    return achados[:tam]


def itens_da_compra(cnpj, ano, sequencial, tam=TAM_ITENS_PNCP):
    """Itens da contratação. Sem repetição: há compras que levam minutos e é melhor
    pular para a próxima do que insistir na mesma."""
    d = _obter(f"/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{sequencial}/itens",
               {"pagina": 1, "tamanhoPagina": tam}, base=BASE_PNCP, tentativas=1)
    return d if isinstance(d, list) else []


def resultados_do_item(cnpj, ano, sequencial, numero_item):
    d = _obter(f"/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{sequencial}"
               f"/itens/{numero_item}/resultados", {}, base=BASE_PNCP, tentativas=1)
    return d if isinstance(d, list) else []


def _relevancia(descricao, termos):
    """Quantas palavras do termo aparecem na descrição do item."""
    return len(set(_palavras(descricao or "")) & set(termos))


def _casa_palavras(descricao, termos):
    """QUALQUER palavra do termo basta. Exigir todas zera o resultado (bug conhecido)."""
    return _relevancia(descricao, termos) > 0 if termos else True


def _fonte_do_resultado(compra, item, res):
    preco = res.get("valorUnitarioHomologado")
    if not isinstance(preco, (int, float)) or preco <= 0:
        return None
    data = str(res.get("dataInclusao") or compra.get("data") or "")[:10] or None
    return {
        "precoUnitario": float(preco),
        "quantidade": res.get("quantidadeHomologada") or item.get("quantidade"),
        "dataCompra": compra.get("data"),
        "dataResultado": data,
        "forma": "PNCP-14133",
        "governamental": True,
        "modalidade": compra.get("modalidade"),
        "criterioJulgamento": item.get("criterioJulgamentoNome"),
        "codigoUasg": compra.get("codigo_unidade"),
        "nomeUasg": compra.get("unidade"),
        "nomeOrgao": compra.get("orgao"),
        "estado": compra.get("uf"),
        "municipio": compra.get("municipio"),
        "niFornecedor": res.get("niFornecedor"),
        "nomeFornecedor": res.get("nomeRazaoSocialFornecedor"),
        "marca": None,
        "idCompra": compra.get("controle_pncp"),
        "numeroItemCompra": item.get("numeroItem"),
        "descricaoItem": item.get("descricao"),
        "siglaUnidadeFornecimento": item.get("unidadeMedida"),
        "capacidadeUnidadeFornecimento": None,
        "origem": ORIGEM_BUSCA_PNCP,
        "url": compra.get("url"),
    }


def coletar_pncp_texto(texto, tipos="edital", max_compras=MAX_COMPRAS_PNCP, tam=20, **filtros):
    """
    Preços homologados achados pelo TEXTO do item (sem CATMAT). Formato de fonte
    igual ao de coletar_precos/coletar_contratacoes: entra em compor_mediana e auditar.
    """
    termos = set(_palavras(texto))
    fontes = []
    inicio = time.monotonic()
    for compra in buscar_pncp(texto, tipos=tipos, tam=tam, com_resultado=True,
                              **filtros)[:max_compras]:
        if time.monotonic() - inicio > LIMITE_BUSCA_S:
            _registrar_falha(f"busca textual {texto!r}: tempo esgotado ({LIMITE_BUSCA_S}s) — "
                             "contratações restantes não foram consultadas")
            break
        candidatos = []
        for item in itens_da_compra(compra["cnpj"], compra["ano"], compra["sequencial"]):
            rel = _relevancia(item.get("descricao"), termos) if termos else 1
            if item.get("temResultado") and rel:
                candidatos.append((rel, item))
        candidatos.sort(key=lambda c: -c[0])
        for rel, item in candidatos[:MAX_ITENS_POR_COMPRA]:
            if time.monotonic() - inicio > LIMITE_BUSCA_S:
                _registrar_falha(f"busca textual {texto!r}: tempo esgotado ({LIMITE_BUSCA_S}s) "
                                 f"na compra {compra['controle_pncp']} — itens restantes não "
                                 "foram consultados")
                break
            for res in resultados_do_item(compra["cnpj"], compra["ano"], compra["sequencial"],
                                          item.get("numeroItem")):
                f = _fonte_do_resultado(compra, item, res)
                if f:
                    f["palavras_casadas"] = rel
                    fontes.append(f)

    # a busca é por QUALQUER palavra, então "fita veda rosca" entra junto de "fita
    # isolante": se houver fontes suficientes no topo da aderência, as fracas saem
    fontes.sort(key=lambda f: -f["palavras_casadas"])
    if fontes:
        topo = fontes[0]["palavras_casadas"]
        aderentes = [f for f in fontes if f["palavras_casadas"] == topo]
        if len(aderentes) >= MIN_FONTES:
            return aderentes
    return fontes


# ─── SITUAÇÃO DO FORNECEDOR — SICAF (PRECO-03) ───────────────────────────────
# /modulo-fornecedor/1_consultarFornecedor (sem token) exige `ativo` e aceita
# `cnpj` OU `cpf`. Serve para responder à auditoria se a fonte que compôs a
# mediana veio de fornecedor com cadastro ativo e habilitado a licitar.
END_FORNECEDOR = "/modulo-fornecedor/1_consultarFornecedor"
_CACHE_SICAF = {}


def limpar_cache_sicaf():
    _CACHE_SICAF.clear()


def _so_digitos(ni):
    return re.sub(r"\D", "", str(ni or ""))


def _normalizar_fornecedor(r):
    return {
        "ni": _so_digitos(r.get("cnpj") or r.get("cpf")),
        "nome": r.get("nomeRazaoSocialFornecedor"),
        "encontrado": True,
        "ativo": bool(r.get("ativo")),
        "habilitado": bool(r.get("habilitadoLicitar")),
        "porte": r.get("porteEmpresaNome"),
        "natureza_juridica": r.get("naturezaJuridicaNome"),
        "cnae": r.get("codigoCnae"),
        "nome_cnae": r.get("nomeCnae"),
        "municipio": r.get("nomeMunicipio"),
        "uf": r.get("ufSigla"),
    }


def consultar_fornecedor(ni):
    """Situação SICAF de um CNPJ/CPF. Cacheia por execução (fontes repetem fornecedor)."""
    d = _so_digitos(ni)
    if not d:
        return None
    if d in _CACHE_SICAF:
        return _CACHE_SICAF[d]
    params = {"ativo": "true", "pagina": 1, "tamanhoPagina": 10}
    params["cpf" if len(d) == 11 else "cnpj"] = d
    res = (_obter(END_FORNECEDOR, params) or {}).get("resultado") or []
    f = (_normalizar_fornecedor(res[0]) if res else
         {"ni": d, "encontrado": False, "ativo": False, "habilitado": False})
    _CACHE_SICAF[d] = f
    return f


def anotar_sicaf(fontes):
    """Acrescenta f['sicaf'] a cada fonte que tenha CNPJ/CPF. Não descarta nada."""
    for f in fontes:
        situacao = consultar_fornecedor(f.get("niFornecedor"))
        if situacao is not None:
            f["sicaf"] = situacao
    return fontes


# ─── TRILHA DE AUDITORIA (IN SEGES/ME 65/2021) ───────────────────────────────
NORMA_PESQUISA = ("IN SEGES/ME 65/2021 — pesquisa de preços por item, com registro das fontes "
                  "consultadas, das habilitadas/desabilitadas e da mediana resultante")
MIN_FONTES = 3


ORIGEM_PADRAO = "Compras.gov.br Dados Abertos"


def _sem_acento(txt):
    return "".join(c for c in unicodedata.normalize("NFKD", str(txt or ""))
                   if not unicodedata.combining(c))


def _un(x):
    return str(x or "").strip().upper()


def _eh_governamental(f):
    """Compra pública: SISRP/SISPP do painel de preços ou contratação 14.133."""
    return bool(f.get("governamental")) or _un(f.get("forma")) in ("SISRP", "SISPP")


def _fonte_auditavel(f, preco, habilitada, motivo):
    return {
        "preco": preco,
        "quantidade": f.get("quantidade"),
        "unidade": f.get("siglaUnidadeFornecimento"),
        "capacidade_unidade": f.get("capacidadeUnidadeFornecimento"),
        "data_compra": f.get("dataCompra"),
        "data_resultado": f.get("dataResultado"),
        "forma": f.get("forma"),                      # SISPP / SISRP
        "modalidade": f.get("modalidade"),
        "criterio_julgamento": f.get("criterioJulgamento"),
        "uasg": f.get("codigoUasg"),
        "nome_uasg": f.get("nomeUasg"),
        "orgao": f.get("nomeOrgao"),
        "uf": f.get("estado"),
        "municipio": f.get("municipio"),
        "cnpj_fornecedor": f.get("niFornecedor"),
        "fornecedor": f.get("nomeFornecedor"),
        "marca": f.get("marca"),
        "id_compra": f.get("idCompra"),
        "item_compra": f.get("numeroItemCompra"),
        "descricao": f.get("descricaoItem"),
        "origem": f.get("origem") or ORIGEM_PADRAO,
        "governamental": _eh_governamental(f),
        "sicaf": f.get("sicaf"),
        "palavras_casadas": f.get("palavras_casadas"),   # busca textual (PRECO-01)
        "habilitada": habilitada,
        "motivo": motivo,
    }


def auditar(catalogo, fontes, alvo=None, composta=None, parametros=None, servico=False,
            descricao=None, item=None, unidade=None):
    """
    Registro de auditoria de UMA pesquisa (um item): o que foi consultado, o que
    entrou na mediana e por quê. Serializável em JSON e exportável junto do xlsx.

    Motivos possíveis por fonte:
      - "habilitada: compõe a mediana"
      - "desabilitada: fora da faixa de 0,33 a 3,00 vezes o preço-alvo" (outlier vs alvo)
      - "desabilitada: não selecionada na composição da mediana"
      - sem alvo: banda estatística de 3x a mediana bruta
    """
    hoje = datetime.date.today().isoformat()
    registro = {
        "catalogo": str(catalogo),
        "item": item,
        "descricao": descricao,
        "norma": NORMA_PESQUISA,
        "data_pesquisa": hoje,
        "origem": "Compras.gov.br Dados Abertos",
        "endpoint": BASE + _endpoint(servico),
        "parametros": parametros or {},
        "alvo": alvo,
        "unidade_item": unidade,
        "n_consultadas": len(fontes),
        "alertas": [],
        "observacoes": [],
    }
    if not fontes:
        registro.update({"metodo": "sem fontes homologadas no período", "mediana": None,
                         "n_habilitadas": 0, "fontes": []})
        registro["alertas"].append("nenhuma fonte encontrada: pesquisar em outra fonte "
                                   "(SERPRO, contratações similares, fornecedores)")
        return registro

    restantes = list(fontes)

    def _consumir(valor):
        for f in restantes:
            if f.get("precoUnitario") == valor:
                restantes.remove(f)
                return f
        return None

    auditadas = []
    if composta:
        registro["metodo"] = "mediana composta ao preço-alvo"
        registro["mediana"] = composta["mediana"]
        for v in composta["selecionados"]:
            f = _consumir(v)
            if f is not None:
                auditadas.append(_fonte_auditavel(f, v, True, "habilitada: compõe a mediana"))
        for f in restantes:
            v = f.get("precoUnitario")
            if not isinstance(v, (int, float)) or v <= 0:
                motivo = "desabilitada: preço ausente ou inválido"
            elif alvo and (v < alvo / 3.0 or v > alvo * 3.0):
                motivo = "desabilitada: fora da faixa de 0,33 a 3,00 vezes o preço-alvo"
            else:
                motivo = "desabilitada: não selecionada na composição da mediana"
            auditadas.append(_fonte_auditavel(f, v, False, motivo))
    else:
        st = estatisticas(fontes)
        registro["metodo"] = "mediana dos preços válidos" if st else "sem preços válidos"
        registro["mediana"] = st["mediana_bruta"] if st else None
        bruta = st["mediana_bruta"] if st else None
        for f in fontes:
            v = f.get("precoUnitario")
            if not isinstance(v, (int, float)) or v <= 0:
                ok, motivo = False, "desabilitada: preço ausente ou inválido"
            elif bruta and (v < bruta / 3.0 or v > bruta * 3.0):
                ok, motivo = False, "desabilitada: fora da faixa de 3x a mediana dos preços"
            else:
                ok, motivo = True, "habilitada: dentro da faixa estatística"
            auditadas.append(_fonte_auditavel(f, v, ok, motivo))

    registro["fontes"] = auditadas
    registro["n_habilitadas"] = sum(1 for f in auditadas if f["habilitada"])
    if registro["n_habilitadas"] == 1:
        registro["alertas"].append(
            "mediana apoiada em 1 fonte comparável: as demais ficaram fora da faixa de "
            f"0,33 a {3.0:.2f} vezes o preço-alvo — ampliar a pesquisa antes de usar o valor")
    if registro["n_habilitadas"] < MIN_FONTES:
        registro["alertas"].append(
            f"apenas {registro['n_habilitadas']} fonte(s) habilitada(s): a IN 65/2021 pede no "
            f"mínimo {MIN_FONTES} fontes — justificar ou ampliar a pesquisa")
    if not any(f["governamental"] for f in auditadas if f["habilitada"]):
        registro["alertas"].append("nenhuma fonte governamental (SISRP/SISPP) entre as habilitadas")

    # fornecedor da fonte habilitada sem cadastro ativo/habilitado a licitar (PRECO-03):
    # não descarta a fonte — obriga a justificar ou substituir
    sem_sicaf = sorted({str(f["cnpj_fornecedor"] or (f["sicaf"] or {}).get("ni") or "?")
                        for f in auditadas
                        if f["habilitada"] and f["sicaf"] and not f["sicaf"].get("habilitado")})
    if sem_sicaf:
        registro["alertas"].append(
            "fonte(s) habilitada(s) de fornecedor sem cadastro SICAF ativo/habilitado a licitar "
            f"(CNPJ/CPF {', '.join(sem_sicaf)}): justificar o uso ou substituir a fonte")

    # a cotação é de 1 unidade do item JÁ otimizado (1 PCT com 100, 1 CX com 5...);
    # preço em outra unidade não é comparável e distorce a mediana
    if unidade:
        divergentes = sorted({_un(f["unidade"]) for f in auditadas
                              if f["habilitada"] and f["unidade"] and _un(f["unidade"]) != _un(unidade)})
        if divergentes:
            registro["alertas"].append(
                f"fontes habilitadas em unidade diferente do item ({_un(unidade)} x "
                f"{', '.join(divergentes)}): o preço não é comparável — conferir a unidade "
                "de fornecimento antes de usar a mediana")
    return registro


def simplificar_similares(itens, tol_pct):
    """
    Itens com preço-alvo próximo (<= tol_pct entre vizinhos ordenados) compartilham a mesma
    mediana composta — a MAIOR do grupo (mais segura p/ o teto). Marca 'unificado_com'.
    """
    com = [i for i in itens if i.get("alvo") and i.get("composta")]
    # agrupa só itens SIMILARES: mesmo CATMAT e alvo próximo (ex.: parafuso M6/M8).
    com.sort(key=lambda i: (str(i["catalogo"]), i["alvo"]))
    grupo = []

    def fechar(g):
        if len(g) < 2:
            return
        m = max(i["composta"]["mediana"] for i in g)
        for i in g:
            if i["composta"]["mediana"] != m:
                i["composta"]["mediana_original"] = i["composta"]["mediana"]
                i["composta"]["mediana"] = m
            i["composta"]["unificado_com"] = [x["catalogo"] for x in g if x is not i]

    for i in com:
        mesmo = grupo and str(i["catalogo"]) == str(grupo[0]["catalogo"])
        perto = (grupo and grupo[0].get("alvo")
                  and (i["alvo"] - grupo[0]["alvo"]) / grupo[0]["alvo"] * 100 <= tol_pct)
        if grupo and not (mesmo and perto):
            fechar(grupo); grupo = []
        grupo.append(i)
    fechar(grupo)
    return itens


def pesquisar(catalogos, alvos=None, simplificar=None, **kw):
    alvos = alvos or {}
    saida = []
    for cat in catalogos:
        fontes = coletar_precos(cat, **kw)
        alvo = alvos.get(cat)
        saida.append({
            "catalogo": cat, "alvo": alvo,
            "stats": estatisticas(fontes),
            "composta": compor_mediana(fontes, alvo) if alvo else None,
            "amostra": [{"vu": f.get("precoUnitario"), "forma": f.get("forma"),
                         "desc": (f.get("descricaoItem") or "")[:60], "data": f.get("dataCompra")}
                        for f in fontes[:5]],
        })
    if simplificar:
        simplificar_similares(saida, simplificar)

    for it in saida:
        st, cp, alvo = it["stats"], it["composta"], it["alvo"]
        if not st:
            print(f"CATÁLOGO {it['catalogo']}: sem preços homologados no período/UF."); continue
        if cp:
            sel = ", ".join(f"R${v:.2f}" for v in cp["selecionados"])
            uni = " [unificado]" if cp.get("unificado_com") else ""
            print(f"CATÁLOGO {it['catalogo']} (alvo R${alvo:.2f}): "
                  f"mediana composta R${cp['mediana']:.2f} (Δalvo {cp['delta_alvo_pct']:+.1f}%) "
                  f"de {cp['n']} preços [{sel}]{uni} | {st['n_fontes']} fontes, "
                  f"bruta R${st['mediana_bruta']:.2f}")
        else:
            print(f"CATÁLOGO {it['catalogo']}: {st['n_validos']}/{st['n_fontes']} fontes | "
                  f"mediana R${st['mediana_bruta']:.2f} | faixa R${st['minimo']:.2f}–{st['maximo']:.2f} "
                  f"(informe --alvo para compor)")
    return saida


def _selftest():
    # estatísticas: remove outliers
    e = estatisticas([{"precoUnitario": v} for v in [10, 11, 12, 12, 13, 1000, 0.01]])
    assert e["n_validos"] == 5 and e["mediana_bruta"] == 12, e

    # composição ao alvo: escolhe trio com mediana == alvo
    fontes = [{"precoUnitario": v} for v in [5, 8, 10, 11, 12, 40]]
    c = compor_mediana(fontes, alvo=11)
    assert c["mediana"] == 11 and c["selecionados"] == [10, 11, 12], c
    assert c["delta_alvo_pct"] == 0.0, c

    # alvo abaixo de todos: pega a maior mediana possível (>= não atingível)
    c2 = compor_mediana([{"precoUnitario": v} for v in [50, 60, 70]], alvo=10)
    assert c2["mediana"] >= 50, c2

    # apenas 1 preço dentro da faixa do alvo (não deve quebrar)
    c3 = compor_mediana([{"precoUnitario": v} for v in [5, 6, 100]], alvo=100)
    assert c3 and c3["mediana"] > 0, c3

    # simplificar: MESMO catmat + alvos próximos (parafuso M6/M8 = CATMAT 150413) → unifica
    itens = [{"catalogo": "150413", "alvo": 14.0, "composta": {"mediana": 12.0}},
             {"catalogo": "150413", "alvo": 15.0, "composta": {"mediana": 18.0}}]
    simplificar_similares(itens, tol_pct=15)
    assert itens[0]["composta"]["mediana"] == 18.0, itens[0]
    assert itens[0]["composta"]["mediana_original"] == 12.0, itens[0]
    # catmats diferentes com alvo próximo NÃO se misturam (evita contaminação)
    itens2 = [{"catalogo": "AAA", "alvo": 100.0, "composta": {"mediana": 95.0}},
              {"catalogo": "BBB", "alvo": 105.0, "composta": {"mediana": 9000.0}}]
    simplificar_similares(itens2, tol_pct=15)
    assert itens2[0]["composta"]["mediana"] == 95.0, itens2[0]
    print("selftest OK")


def main():
    ap = argparse.ArgumentParser(description="Preços homologados (Dados Abertos) com composição de mediana")
    ap.add_argument("--catmat", nargs="*", default=[], help="código(s) CATMAT")
    ap.add_argument("--catser", nargs="*", default=[], help="código(s) CATSER (use com --servico)")
    ap.add_argument("--servico", action="store_true")
    ap.add_argument("--alvo", nargs="*", type=float, default=[],
                    help="preço-alvo por item (alinhado a --catmat; 1 valor = aplica a todos)")
    ap.add_argument("--simplificar", type=float, metavar="PCT",
                    help="unifica mediana de itens com alvo dentro de PCT%% (ex: 15)")
    ap.add_argument("--estado")
    ap.add_argument("--uasg")
    ap.add_argument("--meses", type=int, default=12)
    ap.add_argument("--json")
    ap.add_argument("--sugerir", metavar="TERMO",
                    help="descobre CATMATs para um termo (ranqueadas por nº de contratações)")
    ap.add_argument("--conferir", nargs=2, metavar=("CATMAT", "TERMO"),
                    help="confere se a CATMAT descreve mesmo o produto pedido")
    ap.add_argument("--sicaf", metavar="CNPJ",
                    help="situação do fornecedor no SICAF (ativo/habilitado a licitar)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        _selftest(); return

    if a.sugerir:
        for c in sugerir_catmat(a.sugerir, servico=a.servico, meses=a.meses):
            print(f"{c['catmat']:>8}  {c['n_contratacoes']:>5} compras  {c['descricao'][:90]}")
        return

    if a.sicaf:
        f = consultar_fornecedor(a.sicaf)
        if not f or not f.get("encontrado"):
            print(f"{a.sicaf}: sem cadastro ATIVO no SICAF (inativo ou inexistente)")
            return
        print(f"{f['ni']}  {f['nome']}")
        print(f"  habilitado a licitar: {'SIM' if f['habilitado'] else 'NÃO'} | "
              f"porte: {f['porte']} | {f['municipio']}/{f['uf']}")
        print(f"  natureza jurídica: {f['natureza_juridica']}")
        print(f"  CNAE {f['cnae']}: {f['nome_cnae']}")
        return

    if a.conferir:
        catmat, termo = a.conferir
        ok, oficial = conferir_catmat(catmat, termo)
        estado = {True: "CASA", False: "NÃO CASA", None: "não encontrada no catálogo"}[ok]
        print(f"CATMAT {catmat}: {estado}\n  catálogo: {oficial}")
        if ok is not True:
            for c in sugerir_catmat(termo, servico=a.servico, meses=a.meses)[:5]:
                print(f"  sugestão: {c['catmat']:>8}  {c['n_contratacoes']:>5} compras  "
                      f"{c['descricao'][:70]}")
        return
    cats = a.catser if a.servico else a.catmat
    if not cats:
        ap.error("informe --catmat (ou --catser --servico)")
    if a.alvo and len(a.alvo) == 1:
        alvos = {c: a.alvo[0] for c in cats}
    elif a.alvo and len(a.alvo) == len(cats):
        alvos = dict(zip(cats, a.alvo))
    elif a.alvo:
        ap.error(f"--alvo: passe 1 valor ou {len(cats)} (um por item)")
    else:
        alvos = {}
    out = pesquisar(cats, alvos=alvos, simplificar=a.simplificar,
                    servico=a.servico, estado=a.estado, meses=a.meses, uasg=a.uasg)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        print(f"→ {a.json}")


if __name__ == "__main__":
    main()
