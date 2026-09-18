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
import argparse, json, re, sys, time, datetime, urllib.parse, urllib.request, urllib.error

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


# ─── LIMITE DE REQUISIÇÕES (HTTP 429) ────────────────────────────────────────
# A API devolve 429 "Rate limit is exceeded. Try again in N seconds". Sem tratar,
# a página perdida virava relatório PARCIAL com cara de completo. Regra: repetir
# respeitando a espera informada e, se não recuperar, marcar a coleta incompleta.
TENTATIVAS = 4
ESPERA_PADRAO = 10  # s, quando a API não informa o tempo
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


def _obter(path, params):
    """_get com repetição em 429 (respeita a espera anunciada)."""
    d = _get(path, params)
    for tentativa in range(TENTATIVAS - 1):
        if not (isinstance(d, dict) and d.get("_err")) or not _e_limite(d):
            return d
        espera = _segundos_do_429(d.get("_msg"))
        time.sleep(espera if espera is not None else ESPERA_PADRAO)
        d = _get(path, params)
    return d


def _paginar(path, params, max_paginas=20):
    out = []
    for pagina in range(1, max_paginas + 1):
        d = _obter(path, {**params, "pagina": pagina, "tamanhoPagina": 500})
        if d.get("_err"):
            _registrar_falha(f"{path} pág {pagina}: {d['_err']} {d.get('_msg','')}".strip())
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


# ─── ADESÕES / CARONAS POR ITEM (PRECO-04) ───────────────────────────────────
# Lei 14.133/2021, art. 86:
#   §4º cada órgão aderente pode aderir a até 50% do quantitativo registrado do item
#   §5º o total das adesões não pode exceder o dobro (200%) do quantitativo do item
END_ADESOES = "/modulo-arp/5_consultarAdesoesItem"
LIMITE_ORGAO_PCT = 50
LIMITE_TOTAL_PCT = 200


def _normalizar_adesao(a):
    """Registro de adesão → dict achatado ('781402 - ERMRJ' vira código + nome)."""
    bruto = str(a.get("unidadeNaoParticipante") or "")
    codigo, _, nome = bruto.partition(" - ")
    return {
        "uasg_aderente": codigo.strip(),
        "orgao_aderente": nome.strip(),
        "unidade": bruto,
        "data": str(a.get("dataAprovacaoAnalise") or "")[:10] or None,
        "quantidade": _f(a.get("quantidadeAprovadaAdesao")),
    }


def coletar_adesoes(uasg, linhas, max_paginas=3):
    """
    Adesões por item — uma consulta por item (a API exige ata + item).
    {(ata, item_int): {qtd_aderida, n_adesoes, orgaos, por_orgao, adesoes}}
    """
    mapa = {}
    for l in linhas:
        ata, item = l.get("ata"), l.get("item")
        chave = (ata, _item_key(item))
        if chave in mapa:
            continue
        registros = _paginar(END_ADESOES, {"numeroAta": ata, "unidadeGerenciadora": uasg,
                                           "numeroItem": item}, max_paginas=max_paginas)
        adesoes = [_normalizar_adesao(a) for a in registros]
        por_orgao = {}
        for a in adesoes:
            por_orgao[a["unidade"]] = por_orgao.get(a["unidade"], 0.0) + a["quantidade"]
        mapa[chave] = {
            "qtd_aderida": round(sum(a["quantidade"] for a in adesoes), 4),
            "n_adesoes": len(adesoes),
            "orgaos": sorted(por_orgao),
            "por_orgao": por_orgao,
            "adesoes": adesoes,
        }
    return mapa


def _alertas_adesao(registrada, dados):
    """Limites do art. 86 da Lei 14.133 conferidos sobre o quantitativo registrado."""
    if not registrada:
        return []
    alertas = []
    for unidade, qtd in sorted(dados["por_orgao"].items()):
        pct = qtd / registrada * 100
        if pct > LIMITE_ORGAO_PCT:
            alertas.append(f"{unidade} aderiu a {pct:.0f}% do quantitativo registrado "
                           f"(limite de {LIMITE_ORGAO_PCT}% por órgão — Lei 14.133, art. 86, §4º)")
    total_pct = dados["qtd_aderida"] / registrada * 100
    if total_pct > LIMITE_TOTAL_PCT:
        alertas.append(f"adesões somam {total_pct:.0f}% do quantitativo registrado: acima do "
                       f"dobro permitido (Lei 14.133, art. 86, §5º)")
    return alertas


def aplicar_adesoes(linhas, mapa):
    """Acrescenta as adesões a cada linha de item (qtd, valor, saldo e alertas)."""
    for l in linhas:
        dados = mapa.get((l.get("ata"), _item_key(l.get("item"))))
        if dados is None:
            continue
        registrada = _f(l.get("qtd_homologada"))
        qtd = dados["qtd_aderida"]
        l["qtd_aderida"] = qtd
        l["n_adesoes"] = dados["n_adesoes"]
        l["orgaos_aderentes"] = dados["orgaos"]
        l["valor_aderido"] = round(qtd * _f(l.get("valor_unit")), 2)
        l["saldo_apos_adesoes"] = round(_f(l.get("saldo")) - qtd, 4)
        l["pct_aderido"] = round(qtd / registrada * 100, 1) if registrada else 0.0
        l["alertas_adesao"] = _alertas_adesao(registrada, dados)
    return linhas


def coletar(uasg, vig_min, vig_max, adesoes=False):
    """
    Coleta itens de ARP (endpoint 2) e junta com empenho/saldo real (endpoint 4).
    Com adesoes=True, acrescenta as caronas por item (endpoint 5 — uma consulta por item).
    """
    limpar_falhas()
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
    if adesoes:
        aplicar_adesoes(linhas, coletar_adesoes(uasg, linhas))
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
        "valor_aderido_total": round(sum(_f(l.get("valor_aderido")) for l in linhas), 2),
        "itens_com_adesao": sum(1 for l in linhas if _f(l.get("qtd_aderida")) > 0),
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
    ap.add_argument("--adesoes", action="store_true",
                    help="incluir caronas por item (1 consulta por item; confere os limites "
                         "de 50%% por órgão e do dobro no total — Lei 14.133, art. 86)")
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

    linhas = coletar(a.uasg, vmin, vmax, adesoes=a.adesoes)
    k = kpis(linhas)
    print(f"UASG {a.uasg} | vigência {vmin}..{vmax}")
    if coleta_incompleta():
        print("  !! COLETA INCOMPLETA — os números abaixo NÃO representam a execução total:",
              file=sys.stderr)
        for f in falhas():
            print(f"     - {f}", file=sys.stderr)
    print(f"  atas: {k['atas']} | itens: {k['itens']} | sem empenho: {k['itens_sem_empenho']}")
    print(f"  homologado: R${k['valor_homologado_total']:,.2f} | "
          f"empenhado: R${k['valor_empenhado_total']:,.2f} | "
          f"executado: {k['pct_executado_financeiro']}% | "
          f"saldo: R${k['saldo_financeiro']:,.2f}")
    if a.adesoes:
        print(f"  adesões: {k['itens_com_adesao']} item(ns) com carona | "
              f"valor aderido: R${k['valor_aderido_total']:,.2f}")
        for l in linhas:
            for alerta in l.get("alertas_adesao") or []:
                print(f"  ! ata {l['ata']} item {l['item']}: {alerta}")

    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump({"kpi": k, "itens": linhas, "coleta_incompleta": coleta_incompleta(),
                   "falhas": falhas()}, f, ensure_ascii=False, indent=2)
        print(f"→ {a.json}")


if __name__ == "__main__":
    main()
