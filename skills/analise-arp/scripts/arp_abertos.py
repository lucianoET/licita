#!/usr/bin/env python3
"""
arp_abertos.py — Execução de Atas de Registro de Preços SEM cookie/scraping.

Usa a API pública Compras.gov.br Dados Abertos (sem autenticação). Junta duas fontes:
  modulo-arp/2_consultarARPItem        → valor unitário, descrição, fornecedor, qtd homologada
  modulo-arp/4_consultarEmpenhosSaldoItem → qtd empenhada e saldo REAIS (por ata)

(O campo quantidadeEmpenhada do endpoint 2 vem sempre zerado; o empenho real está no 4.)
Substitui o scraper de HTML do Contratos.gov.br (que exigia cookie de sessão).

  saldo = quantidadeRegistrada − quantidadeEmpenhada      (físico, do endpoint 4)
  valor_empenhado = quantidadeEmpenhada × valorUnitario   (financeiro)

Uso:
  python3 arp_abertos.py --uasg 744030 --ano 2024
  python3 arp_abertos.py --uasg 744030 --ano 2024 --json execucao.json
  python3 arp_abertos.py --selftest

Sem dependências externas (stdlib).
"""
import argparse, json, sys, datetime, urllib.parse, urllib.request, urllib.error

BASE = "https://dadosabertos.compras.gov.br"
TIMEOUT = 30


def _get(path, params):
    params = {k: v for k, v in params.items() if v not in (None, "")}
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "arp-abertos/1.0",
                                               "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return {"_err": e.code, "_msg": e.read().decode("utf-8", "ignore")[:200]}
    except Exception as e:
        return {"_err": str(e)}


def _paginar(path, params, max_paginas=20):
    out = []
    for pagina in range(1, max_paginas + 1):
        d = _get(path, {**params, "pagina": pagina, "tamanhoPagina": 500})
        if d.get("_err"):
            print(f"  ! {path} pág {pagina}: {d['_err']} {d.get('_msg','')}", file=sys.stderr)
            break
        res = d.get("resultado") or []
        out += res
        if d.get("paginasRestantes", 0) <= 0 or not res:
            break
    return out


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def _item_key(n):
    """Normaliza numeroItem ('00026' / '26' / 26) para int p/ join entre endpoints."""
    try:
        return int(str(n).strip())
    except (TypeError, ValueError):
        return n


def coletar(uasg, vig_min, vig_max):
    """Coleta itens de ARP (endpoint 2) e junta com empenho/saldo real (endpoint 4)."""
    base = [i for i in _paginar("/modulo-arp/2_consultarARPItem", {
        "codigoUnidadeGerenciadora": uasg,
        "dataVigenciaInicialMin": vig_min, "dataVigenciaInicialMax": vig_max,
    }) if not i.get("itemExcluido")]

    # empenho real, uma chamada por ata
    empenho = {}  # (ata, item_int) → {empenhada, registrada, saldo}
    for ata in sorted({i.get("numeroAtaRegistroPreco") for i in base}):
        for e in _paginar("/modulo-arp/4_consultarEmpenhosSaldoItem",
                          {"numeroAta": ata, "unidadeGerenciadora": uasg}, max_paginas=5):
            empenho[(ata, _item_key(e.get("numeroItem")))] = {
                "empenhada": _f(e.get("quantidadeEmpenhada")),
                "registrada": _f(e.get("quantidadeRegistrada")),
                "saldo": _f(e.get("saldoEmpenho")),
            }

    linhas = []
    for it in base:
        ata = it.get("numeroAtaRegistroPreco")
        emp = empenho.get((ata, _item_key(it.get("numeroItem"))), {})
        hom = _f(it.get("quantidadeHomologadaItem")) or emp.get("registrada", 0.0)
        qemp = emp.get("empenhada", 0.0)
        vu = _f(it.get("valorUnitario"))
        linhas.append({
            "ata": ata, "item": it.get("numeroItem"), "catmat": it.get("codigoItem"),
            "desc": (it.get("descricaoItem") or "")[:60],
            "fornecedor": it.get("nomeRazaoSocialFornecedor"),
            "qtd_homologada": hom, "qtd_empenhada": qemp,
            "saldo": emp.get("saldo", hom - qemp),
            "valor_unit": vu, "valor_empenhado": round(qemp * vu, 2),
            "pct_executado": round(qemp / hom * 100, 1) if hom else 0.0,
        })
    return linhas


def kpis(linhas):
    tot_hom = sum(l["qtd_homologada"] * l["valor_unit"] for l in linhas)
    tot_emp = sum(l["valor_empenhado"] for l in linhas)
    return {
        "itens": len(linhas),
        "atas": len({l["ata"] for l in linhas}),
        "valor_homologado_total": round(tot_hom, 2),
        "valor_empenhado_total": round(tot_emp, 2),
        "saldo_financeiro": round(tot_hom - tot_emp, 2),
        "pct_executado_financeiro": round(tot_emp / tot_hom * 100, 1) if tot_hom else 0.0,
        "itens_sem_empenho": sum(1 for l in linhas if l["qtd_empenhada"] == 0),
    }


def _selftest():
    linhas = [
        {"ata": "1/24", "qtd_homologada": 100.0, "qtd_empenhada": 40.0, "valor_unit": 10.0},
        {"ata": "1/24", "qtd_homologada": 50.0, "qtd_empenhada": 0.0, "valor_unit": 20.0},
    ]
    for l in linhas:
        l["valor_empenhado"] = round(l["qtd_empenhada"] * l["valor_unit"], 2)
    k = kpis(linhas)
    assert k["valor_homologado_total"] == 2000.0, k
    assert k["valor_empenhado_total"] == 400.0, k
    assert k["pct_executado_financeiro"] == 20.0, k
    assert k["itens_sem_empenho"] == 1 and k["atas"] == 1, k
    print("selftest OK")


def main():
    ap = argparse.ArgumentParser(description="Execução de ARP via Dados Abertos (sem cookie)")
    ap.add_argument("--uasg", help="código da unidade gerenciadora, ex: 744030")
    ap.add_argument("--ano", type=int, help="ano de início de vigência (atalho p/ o período)")
    ap.add_argument("--vig-min", help="data início vigência mínima AAAA-MM-DD")
    ap.add_argument("--vig-max", help="data início vigência máxima AAAA-MM-DD")
    ap.add_argument("--json", help="salvar detalhamento por item")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        _selftest(); return
    if not a.uasg:
        ap.error("informe --uasg")
    vmin = a.vig_min or (f"{a.ano}-01-01" if a.ano else None)
    vmax = a.vig_max or (f"{a.ano}-12-31" if a.ano else datetime.date.today().isoformat())
    if not vmin:
        ap.error("informe --ano ou --vig-min/--vig-max")

    linhas = coletar(a.uasg, vmin, vmax)
    k = kpis(linhas)
    print(f"UASG {a.uasg} | vigência {vmin}..{vmax}")
    print(f"  atas: {k['atas']} | itens: {k['itens']} | sem empenho: {k['itens_sem_empenho']}")
    print(f"  homologado: R${k['valor_homologado_total']:,.2f} | "
          f"empenhado: R${k['valor_empenhado_total']:,.2f} | "
          f"executado: {k['pct_executado_financeiro']}% | "
          f"saldo: R${k['saldo_financeiro']:,.2f}")
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump({"kpi": k, "itens": linhas}, f, ensure_ascii=False, indent=2)
        print(f"→ {a.json}")


if __name__ == "__main__":
    main()
