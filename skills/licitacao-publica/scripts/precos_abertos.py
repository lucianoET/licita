#!/usr/bin/env python3
"""
precos_abertos.py — Pesquisa de preços homologados SEM token.

Usa a API pública Compras.gov.br Dados Abertos (sem autenticação, sem Bearer):
  modulo-pesquisa-preco → preço unitário homologado por CATMAT (material) / CATSER (serviço).

É a alternativa pública à API SERPRO/estaleiro (que exige token de 10 min). Para a pesquisa
de referência da Lei 14.133/2021, este endpoint entrega exatamente o que o TR precisa:
preço unitário, forma (SISRP/SISPP), fornecedor, data e órgão — filtrável por UF e período.

Uso:
  python3 precos_abertos.py --catmat 150413
  python3 precos_abertos.py --catmat 150413 467549 --estado RJ --meses 12 --json out.json
  python3 precos_abertos.py --catser 26programaservico --servico
  python3 precos_abertos.py --selftest      # checa a estatística sem rede

Sem dependências externas (stdlib).
"""
import argparse, json, sys, statistics, datetime, urllib.parse, urllib.request, urllib.error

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


def coletar_precos(catalogo, servico=False, estado=None, meses=12, uasg=None, max_paginas=5):
    """Coleta todas as fontes de preço de um CATMAT/CATSER. Retorna lista de dicts."""
    hoje = datetime.date.today()
    ini = (hoje - datetime.timedelta(days=int(meses * 30.5))).isoformat()
    endpoint = "/modulo-pesquisa-preco/3_consultarServico" if servico \
        else "/modulo-pesquisa-preco/1_consultarMaterial"
    chave = "codigoServico" if servico else "codigoItemCatalogo"
    fontes = []
    for pagina in range(1, max_paginas + 1):
        d = _get(endpoint, {
            "pagina": pagina, "tamanhoPagina": TAM, chave: catalogo,
            "estado": estado, "codigoUasg": uasg,
            "dataCompraInicio": ini, "dataCompraFim": hoje.isoformat(),
            "dataResultado": "true",
        })
        if d.get("_err"):
            print(f"  ! erro {chave}={catalogo}: {d['_err']} {d.get('_msg','')}", file=sys.stderr)
            break
        res = d.get("resultado") or []
        fontes += res
        if d.get("paginasRestantes", 0) <= 0 or not res:
            break
    return fontes


def estatisticas(fontes, margem_outlier=3.0):
    """Mediana/média/min/max/CV com remoção de outliers (>margem× ou <1/margem× da mediana bruta)."""
    precos = sorted(p["precoUnitario"] for p in fontes
                    if isinstance(p.get("precoUnitario"), (int, float)) and p["precoUnitario"] > 0)
    if not precos:
        return None
    bruta = statistics.median(precos)
    validos = [v for v in precos if bruta / margem_outlier <= v <= bruta * margem_outlier] or precos
    media = statistics.mean(validos)
    dp = statistics.pstdev(validos) if len(validos) > 1 else 0.0
    return {
        "n_fontes": len(precos), "n_validos": len(validos),
        "mediana": round(statistics.median(validos), 4),
        "media": round(media, 4), "minimo": validos[0], "maximo": validos[-1],
        "cv_pct": round(dp / media * 100, 1) if media else 0.0,
    }


def pesquisar(catalogos, **kw):
    saida = []
    for cat in catalogos:
        fontes = coletar_precos(cat, **kw)
        est = estatisticas(fontes)
        saida.append({"catalogo": cat, "stats": est,
                      "amostra": [{"vu": f.get("precoUnitario"), "forma": f.get("forma"),
                                   "desc": (f.get("descricaoItem") or "")[:60],
                                   "data": f.get("dataCompra"),
                                   "fornecedor": f.get("niFornecedor")}
                                  for f in fontes[:5]]})
        if est:
            print(f"CATÁLOGO {cat}: {est['n_validos']}/{est['n_fontes']} fontes | "
                  f"mediana R${est['mediana']:.2f} | média R${est['media']:.2f} | "
                  f"CV {est['cv_pct']}% | faixa R${est['minimo']:.2f}–{est['maximo']:.2f}")
        else:
            print(f"CATÁLOGO {cat}: sem preços homologados no período/UF.")
    return saida


def _selftest():
    # outlier removal + mediana — sem rede
    fontes = [{"precoUnitario": v} for v in [10, 11, 12, 12, 13, 1000, 0.01]]
    e = estatisticas(fontes)
    assert e["n_fontes"] == 7 and e["n_validos"] == 5, e          # 1000 e 0.01 fora
    assert e["mediana"] == 12, e
    assert e["minimo"] == 10 and e["maximo"] == 13, e
    assert estatisticas([{"precoUnitario": 0}]) is None
    print("selftest OK")


def main():
    ap = argparse.ArgumentParser(description="Pesquisa de preços homologados (Dados Abertos, sem token)")
    ap.add_argument("--catmat", nargs="*", default=[], help="código(s) CATMAT")
    ap.add_argument("--catser", nargs="*", default=[], help="código(s) CATSER (use com --servico)")
    ap.add_argument("--servico", action="store_true", help="consultar serviço (CATSER)")
    ap.add_argument("--estado", help="UF, ex: RJ")
    ap.add_argument("--uasg", help="código UASG")
    ap.add_argument("--meses", type=int, default=12, help="janela em meses (padrão 12)")
    ap.add_argument("--json", help="salvar resultado bruto em arquivo")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        _selftest(); return
    cats = a.catser if a.servico else a.catmat
    if not cats:
        ap.error("informe --catmat (ou --catser --servico)")
    out = pesquisar(cats, servico=a.servico, estado=a.estado, meses=a.meses, uasg=a.uasg)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        print(f"→ {a.json}")


if __name__ == "__main__":
    main()
