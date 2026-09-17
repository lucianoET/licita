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
import argparse, itertools, json, sys, statistics, datetime, base64, time, urllib.parse, urllib.request, urllib.error

BASE = "https://dadosabertos.compras.gov.br"
TIMEOUT = 30
TAM = 100  # tamanhoPagina; API exige 10..500


def _get(path, params):
    params = {k: v for k, v in params.items() if v is not None and v != ""}
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "precos-abertos/1.0",
                                               "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return {"_err": e.code, "_msg": e.read().decode("utf-8", "ignore")[:200]}
    except Exception as e:
        return {"_err": str(e)}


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
        d = _get(endpoint, _params_pesquisa(catalogo, servico, pagina=pagina,
                                            estado=estado, uasg=uasg, meses=meses))
        if d.get("_err"):
            print(f"  ! erro catalogo={catalogo}: {d['_err']} {d.get('_msg','')}", file=sys.stderr)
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
    Compõe a mediana ao preço-alvo: escolhe 2-3 preços cuja mediana fique próxima e,
    de preferência, >= ao alvo. Espelha a coluna 'Compor' da cotação.
    Retorna {mediana, selecionados, n, delta_alvo_pct} ou None.
    """
    precos = _precos(fontes)
    if not precos or not alvo:
        return None
    if len(precos) == 1:
        v = precos[0]
        return {"mediana": round(v, 4), "selecionados": [v], "n": 1,
                "delta_alvo_pct": round((v / alvo - 1) * 100, 1)}
    # descarta outliers grosseiros vs alvo; limita combinatória aos 40 mais próximos
    pool = [v for v in precos if alvo / margem_outlier <= v <= alvo * margem_outlier]
    if len(pool) < 2:           # 0 ou 1 na faixa → usa todos (precisa >=2 p/ combinar)
        pool = precos
    if len(pool) > 40:
        pool = sorted(pool, key=lambda v: abs(v - alvo))[:40]
    melhor = None
    ks = (3, 2) if len(pool) >= 3 else (2,)
    for k in ks:
        for combo in itertools.combinations(pool, k):
            med = statistics.median(combo)
            ge = 0 if med >= alvo else 1          # 1º: preferir mediana >= alvo
            dist = round(abs(med - alvo), 2)       # 2º: mais próxima do alvo
            spread = max(combo) - min(combo)       # 4º: combinação mais coesa
            chave = (ge, dist, -k, spread)         # 3º: preferir 3 fontes
            if melhor is None or chave < melhor[0]:
                melhor = (chave, sorted(combo), med)
    _, sel, med = melhor
    return {"mediana": round(med, 4), "selecionados": sel, "n": len(sel),
            "delta_alvo_pct": round((med / alvo - 1) * 100, 1)}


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
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        _selftest(); return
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
