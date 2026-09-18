#!/usr/bin/env python3
"""
SRP Licitação — Script de Automação
====================================
Recebe pedido de material → analisa → otimiza embalagem →
gera planilha do processo → pesquisa preços no PNCP (API SERPRO)
→ atualiza planilha com medianas.

Uso:
    python srp_main.py pedido.txt --abertos       # pesquisa preços SEM token (Dados Abertos), compõe mediana ao teto
    python srp_main.py pedido.xlsx                 # só processa (planilha sem preços)
    python srp_main.py pedido.txt --cotacao 1187422 --token "Bearer ..."  # cotação oficial SERPRO
    python srp_main.py --relatorio 1187422        # baixa CSV do PNCP e atualiza planilha
"""

import os, sys, re, json, time, datetime, argparse, unicodedata
import urllib.request, urllib.parse, urllib.error
from pathlib import Path

# pesquisa de preços token-free (Dados Abertos) — mesmo diretório
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import precos_abertos as pa

try:
    from openpyxl import Workbook, load_workbook
    from openpyxl.styles import Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
except ImportError:
    print("Instale: pip install openpyxl"); sys.exit(1)

# ─────────────────────────────────────────────────────────────────────────────
# CONFIGURAÇÃO
# ─────────────────────────────────────────────────────────────────────────────

CONFIG = {
    "uasg": 744030,
    "om": "Centro de Mísseis e Armas Submarinas Almirante Luiz Antonio Pinto de Neves",
    "sigla": "CMASM",
    "entrega": "Ilha do Engenho, s/n° – Porto Velho – CEP 24.426-147 – São Gonçalo/RJ, seg–sex 9h–15h",
    "cotacao_id": None,       # ID da pesquisa de preços no Compras.gov.br
    "token": None,            # Bearer token (capturado do browser ou colado)
    "serpro_base": "https://pesqpreco.estaleiro.serpro.gov.br/pesquisa-precos-backend",
    "output_dir": Path("output"),
    "timeout": 20,
    "margem_teto_pct": 30,    # % acima do valor de mercado para teto TR
    "precos_link": False,     # extrair preço-alvo da página de cada link (--precos-link)
}

# ─────────────────────────────────────────────────────────────────────────────
# CATÁLOGO LOCAL — CATMAT + EMBALAGEM PADRÃO
# ─────────────────────────────────────────────────────────────────────────────

CATALOGO = {
    # keywords (lowercase, sem acento) → (catmat, un, embalagem_padrao, qtd_emb)
    "fonte chaveada":    ("322027", "UN",    "unidade",           1),
    "fonte alimentacao": ("322027", "UN",    "unidade",           1),
    "nobreak":           ("481103", "UN",    "unidade",           1),
    "no-break":          ("481103", "UN",    "unidade",           1),
    "ups":               ("481103", "UN",    "unidade",           1),
    "bateria vrla":      ("297526", "UN",    "unidade",           1),
    "bateria selada":    ("297526", "UN",    "unidade",           1),
    "camera ip":         ("322027", "UN",    "unidade",           1),
    "camera dome":       ("322027", "UN",    "unidade",           1),
    "camera bullet":     ("322027", "UN",    "unidade",           1),
    "camera ptz":        ("322027", "UN",    "unidade",           1),
    "nvr":               ("322027", "UN",    "unidade",           1),
    "dvr":               ("322027", "UN",    "unidade",           1),
    "switch":            ("455488", "UN",    "unidade",           1),
    "roteador":          ("473387", "UN",    "unidade",           1),
    "access point":      ("609339", "UN",    "unidade",           1),
    "ponto de acesso":   ("609339", "UN",    "unidade",           1),
    # conversor de mídia óptica (transceptor) — CATMAT específico com preço homologado
    "media converter":   ("443760", "UN",    "unidade",           1),
    "conversor de midia":("443760", "UN",    "unidade",           1),
    "conversor midia":   ("443760", "UN",    "unidade",           1),
    "conversor optico":  ("443760", "UN",    "unidade",           1),
    "transceptor":       ("443760", "UN",    "unidade",           1),
    # passivos de rede/fibra
    "patch panel":       ("474171", "UN",    "unidade",           1),
    "mini dio":          ("125563", "UN",    "unidade",           1),
    "distribuidor interno optico": ("125563", "UN", "unidade",    1),
    "distribuidor optico":("125563", "UN",   "unidade",           1),
    "terminacao optica": ("125563", "UN",    "unidade",           1),
    "cdoi":              ("125563", "UN",    "unidade",           1),
    "patch cord":        ("465452", "UN",    "unidade",           1),
    "cabo utp cat6":     ("467549", "UN",    "bobina com 305 m",  305),
    "cabo utp cat5":     ("467548", "UN",    "bobina com 305 m",  305),
    "cabo utp":          ("467548", "UN",    "bobina com 305 m",  305),
    "cabo de rede":      ("467549", "UN",    "bobina com 305 m",  305),
    "cabo rede":         ("467549", "UN",    "bobina com 305 m",  305),
    "fibra optic":       ("348309", "BOBINA","bobina com 1000 m", 1000),  # pega óptico/óptica
    "fibra optica drop": ("348309", "BOBINA","bobina com 1000 m", 1000),
    "fibra drop":        ("348309", "BOBINA","bobina com 1000 m", 1000),
    "fibra optica":      ("348309", "BOBINA","bobina com 1000 m", 1000),
    "parafuso":          ("150413", "CX",    "caixa com 100 unidades", 100),
    "porca":             ("150413", "CX",    "caixa com 100 unidades", 100),
    "arruela":           ("150413", "CX",    "caixa com 100 unidades", 100),
    "abraçadeira":       ("601320", "PCT",   "pacote com 100 unidades", 100),
    "abraçadeira":       ("601320", "PCT",   "pacote com 100 unidades", 100),
    "abraçadeira nylon": ("601320", "PCT",   "pacote com 100 unidades", 100),
    "fita isolante":     ("410467", "ROLO",  "rolo com 10 m",     10),
    "fita autofusao":    ("410467", "ROLO",  "rolo com 5 m",      5),
    "fita autofusão":    ("410467", "ROLO",  "rolo com 5 m",      5),
    "solda estanho":     ("404467", "UN",    "carretel com 500 g", 500),
    "alcool isopropilico":("348273","UN",    "galão com 5 L",     5),
    "álcool isopropílico":("348273","UN",    "galão com 5 L",     5),
    "bucha nylon":       ("150413", "PCT",   "pacote com 100 unidades", 100),
    "eletroduto":        ("467100", "UN",    "barra com 3 m",     3),
    "dps":               ("322027", "UN",    "unidade",           1),
    "disjuntor":         ("322027", "UN",    "unidade",           1),
    "contator":          ("322027", "UN",    "unidade",           1),
    "microfone":         ("338886", "UN",    "unidade",           1),
    "amplificador":      ("306291", "UN",    "unidade",           1),
    "corneta":           ("298558", "UN",    "unidade",           1),
    "alto-falante":      ("298558", "UN",    "unidade",           1),
}

PRECOS_REFERENCIA = {
    # keywords → preço médio de mercado (R$) — para itens genéricos sem link
    "camera ip":            450.00,
    "camera dome":          450.00,
    "camera bullet":        380.00,
    "camera ptz":          2200.00,
    "fonte chaveada 12v 3a": 34.99,
    "fonte 3a 12v": 34.99,
    "fonte 3 a 12v": 34.99,
    "fonte chaveada 12v 5a": 45.00,
    "fonte chaveada 12v 10a":75.00,
    "nobreak 720va":        320.00,
    "nobreak 1kva":         550.00,
    "nobreak 2kva":         950.00,
    "nobreak 3kva":        1500.00,
    "switch 8 portas":      150.00,
    "switch 16 portas":     280.00,
    "switch 24 portas":     450.00,
    "switch gerenciavel":   800.00,
    "nvr 8 canais":         650.00,
    "nvr 16 canais":       1100.00,
    "nvr 32 canais":       2200.00,
    "cabo utp cat6":         85.00,   # bobina 305m
    "cabo utp cat5":         65.00,   # bobina 305m
    "fibra drop":           390.00,   # bobina 1000m
    "fita isolante":          8.00,   # rolo 10m
    "fita autofusao":        22.00,   # rolo 5m
    "parafuso m6 inox":      50.00,   # cx/100
    "abraçadeira":           18.00,   # pct/100
    "solda estanho":         35.00,   # carretel 500g
    "alcool isopropilico":   65.00,   # galão 5L
    "bateria vrla 7ah":      45.00,
    "bateria vrla 12ah":     75.00,
    "bateria vrla 18ah":    110.00,
}

# ─────────────────────────────────────────────────────────────────────────────
# UTILITÁRIOS
# ─────────────────────────────────────────────────────────────────────────────

def norm(s):
    """Normaliza string: lowercase, sem acento, sem caracteres especiais."""
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^\w\s]", " ", s).strip()

def req(method, path, body=None, base=None, token=None, timeout=20, raw=False):
    """HTTP request para a API SERPRO."""
    url = (base or CONFIG["serpro_base"]) + path
    tok = token or CONFIG["token"]

    if body is False:
        data = b"false"
    elif body is True:
        data = b"true"
    elif body is not None:
        data = json.dumps(body, ensure_ascii=False).encode()
    else:
        data = None

    headers = {
        "Authorization": tok,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0",
    }
    cotacao = CONFIG.get("cotacao_id", "")
    if cotacao:
        headers["Referer"] = (
            f"https://pesqpreco.estaleiro.serpro.gov.br/"
            f"pesquisa-precos-frontend/manter-cotacao-basica/{cotacao}"
        )

    r = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            content = resp.read()
            return content if raw else (json.loads(content) if content else {})
    except urllib.error.HTTPError as e:
        msg = e.read().decode()[:300]
        return {"_err": e.code, "_msg": msg}
    except Exception as e:
        return {"_err": str(e)}

def log(msg, level="INFO"):
    ts = datetime.datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] [{level}] {msg}")

# ─────────────────────────────────────────────────────────────────────────────
# IDENTIFICAÇÃO DE PRODUTO (busca web simples)
# ─────────────────────────────────────────────────────────────────────────────

def buscar_preco_web(query):
    """Busca preço de referência via DuckDuckGo Instant Answer API."""
    try:
        params = urllib.parse.urlencode({"q": query + " preço site:mercadolivre.com.br OR site:kabum.com.br", "format": "json", "no_html": 1})
        url = f"https://api.duckduckgo.com/?{params}"
        r = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(r, timeout=10) as resp:
            data = json.loads(resp.read())
        # Extrair preço do Abstract
        texto = data.get("AbstractText", "") + " " + data.get("Answer", "")
        precos = re.findall(r"R\$\s*([\d.,]+)", texto)
        if precos:
            val = float(precos[0].replace(".", "").replace(",", "."))
            if 1 < val < 100000:
                return val
    except Exception:
        pass
    return None

_PRECO_CACHE = {}
_UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
       "Chrome/120 Safari/537.36")

def _fetch_txt(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": _UA, "Accept-Language": "pt-BR,pt;q=0.9"})
    return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "ignore")

def _precos_jsonld(data):
    """Anda recursivamente no JSON-LD (inclui @graph) coletando price/lowPrice/highPrice."""
    out = []
    def walk(o):
        if isinstance(o, dict):
            for k in ("price", "lowPrice", "highPrice"):
                if k in o:
                    v = pa._parse_preco_br(o[k])
                    if v:
                        out.append(v)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(data)
    return out

def _precos_de_html(html):
    out = []
    # 1) JSON-LD (schema.org Product/Offer, inclui @graph)
    for m in re.finditer(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', html, re.S | re.I):
        try:
            out += _precos_jsonld(json.loads(m.group(1).strip()))
        except Exception:
            pass
    # 2) microdata itemprop="price" content="..."
    out += [pa._parse_preco_br(x) for x in re.findall(
        r'itemprop=["\']price["\'][^>]*content=["\']([\d.,]+)', html, re.I)]
    out += [pa._parse_preco_br(x) for x in re.findall(
        r'content=["\']([\d.,]+)["\'][^>]*itemprop=["\']price["\']', html, re.I)]
    # 3) meta og/product price
    out += [pa._parse_preco_br(x) for x in re.findall(
        r'(?:product:price:amount|og:price:amount)["\']?\s+content=["\']([\d.,]+)', html, re.I)]
    # 4) "price": em blobs JS (__NEXT_DATA__, dataLayer, etc.)
    out += [pa._parse_preco_br(x) for x in re.findall(r'"price"\s*:\s*"?([\d.,]+)"?', html)]
    return [v for v in out if v and 1 < v < 1_000_000]

def _preco_woocommerce(url, timeout):
    """WooCommerce Store API pública: /wp-json/wc/store/products?slug=… → prices.price (centavos)."""
    m = re.search(r'/produtos?/([^/?#]+)', url)
    base = re.match(r'(https?://[^/]+)', url)
    if not (m and base):
        return None
    try:
        j = json.loads(_fetch_txt(f"{base.group(1)}/wp-json/wc/store/products?slug={m.group(1)}", timeout))
        if isinstance(j, list) and j:
            pr = j[0].get("prices", {})
            p, mu = pr.get("price"), int(pr.get("currency_minor_unit", 2))
            if p and str(p) != "0":
                return int(p) / (10 ** mu)
    except Exception:
        pass
    return None

def extrair_preco_link(url, timeout=12):
    """
    Extrai o preço do produto na página do link (preço-alvo de mercado).
    Ordem: JSON-LD/microdata/meta/blob → WooCommerce Store API → texto 'R$ x.xxx,xx'.
    Retorna o menor preço plausível (preço base, sem juros de parcela) ou None.
    Limites conhecidos: sites 100% JS (preço via AJAX) ou anti-bot (ML) não são extraíveis;
    sites B2B sem preço público retornam None.
    """
    if url in _PRECO_CACHE:
        return _PRECO_CACHE[url]
    preco = None
    try:
        html = _fetch_txt(url, timeout)
        conf = _precos_de_html(html)
        if not conf and ("woocommerce" in html.lower() or "wp-json" in html.lower()):
            w = _preco_woocommerce(url, timeout)
            if w:
                conf = [w]
        if not conf:  # fallback: 'R$ 1.234,56' no texto (mais frequente)
            from collections import Counter
            txt = [pa._parse_preco_br(x) for x in re.findall(r'R\$\s*([\d.]{1,3}(?:\.\d{3})*,\d{2})', html)]
            txt = [v for v in txt if v and 1 < v < 1_000_000]
            if txt:
                conf = [Counter(txt).most_common(1)[0][0]]
        if conf:
            preco = min(conf)
    except Exception:
        preco = None
    _PRECO_CACHE[url] = preco
    return preco

def identificar_item(entrada_raw):
    """
    Dado uma entrada (link, descrição, modelo ou texto livre),
    retorna dict com produto identificado, catmat, embalagem e preço.
    """
    entrada = str(entrada_raw).strip()
    entrada_norm = norm(entrada)

    resultado = {
        "entrada_original": entrada,
        "tipo_entrada": "TEXTO LIVRE",
        "produto": entrada[:80],
        "desc_tecnica": "",
        "catmat": "322027",
        "un": "UN",
        "embalagem": "unidade",
        "qtd_emb": 1,
        "vmerc": None,
        "alerta": False,
        "obs": "",
    }

    # Detectar tipo de entrada
    if re.match(r"https?://", entrada):
        if any(s in entrada for s in ["search", "q=", "/busca", "/pesquisa"]):
            resultado["tipo_entrada"] = "BUSCA GENÉRICA"
            # Extrair termo da busca
            match = re.search(r"[?&]q=([^&]+)", entrada)
            if match:
                termo = urllib.parse.unquote_plus(match.group(1))
                resultado["produto"] = termo
                entrada_norm = norm(termo)
            resultado["alerta"] = True
            resultado["obs"] = "⚠ Link é busca genérica — sem produto específico. Confirmar modelo."
        else:
            resultado["tipo_entrada"] = "LINK"
            resultado["obs"] = "Preço extraído do link de referência."
    elif re.match(r"[A-Z]{2,5}\s*\d{3,5}", entrada, re.I) and len(entrada.split()) <= 4:
        resultado["tipo_entrada"] = "MODELO"
        resultado["obs"] = "Identificado por modelo do fabricante."
    elif len(entrada.split()) > 5:
        resultado["tipo_entrada"] = "DESCRIÇÃO"
        resultado["obs"] = "Identificado por descrição completa."

    # Identificar CATMAT e embalagem pelo catálogo local
    for kw, (catmat, un, emb, qtd) in CATALOGO.items():
        if norm(kw) in entrada_norm:
            resultado["catmat"] = catmat
            resultado["un"] = un
            resultado["embalagem"] = emb
            resultado["qtd_emb"] = qtd
            break

    # Preço de referência — catálogo local
    for kw, preco in PRECOS_REFERENCIA.items():
        if norm(kw) in entrada_norm:
            resultado["vmerc"] = preco
            break

    # Preço-alvo do LINK do produto (mais específico que o catálogo) — vira o alvo da mediana
    if CONFIG.get("precos_link") and re.match(r"https?://", entrada) \
            and resultado["tipo_entrada"] != "BUSCA GENÉRICA":
        v = extrair_preco_link(entrada)
        if v:
            resultado["vmerc"] = v
            resultado["obs"] = (resultado["obs"] + f" Preço-alvo do link: R${v:.2f}.").strip()

    # Gerar descrição técnica básica
    resultado["desc_tecnica"] = gerar_desc_tecnica(entrada, resultado)

    return resultado

def gerar_desc_tecnica(entrada, info):
    """Gera descrição técnica padronizada para o TR."""
    entrada_norm = norm(entrada)

    # Templates por tipo de produto
    if "camera" in entrada_norm and "ip" in entrada_norm:
        tipo = "DOME" if "dome" in entrada_norm else "BULLET" if "bullet" in entrada_norm else "IP"
        mp = "4 MP (2560×1440 px)" if "4mp" in entrada_norm or "4 mp" in entrada_norm else "2 MP (1920×1080 px)"
        return (
            f"CÂMERA DE VÍDEO IP, TIPO {tipo}, RESOLUÇÃO {mp}. "
            "Lente: mínimo 2,8 mm fixo. Infravermelho: alcance mínimo 30 m. "
            "Alimentação: PoE IEEE 802.3af. Índice de proteção: IP67. "
            "Codec: H.265/H.264. Protocolo: ONVIF Perfil S. "
            "Certificação ANATEL. Manual em português. Garantia mínima: 12 meses. "
            f"Ref.: {entrada[:60]} ou equivalente/superior."
        )

    if "fonte" in entrada_norm and ("12v" in entrada_norm or "12 v" in entrada_norm):
        corrente = "3 A" if "3a" in entrada_norm or "3 a" in entrada_norm else "5 A" if "5a" in entrada_norm else "X A"
        return (
            f"FONTE DE ALIMENTAÇÃO CC 12 VDC / {corrente}, BIVOLT. "
            "Entrada: 100–240 Vca, 50/60 Hz. Saída: 12 Vcc ±5%. "
            "Plug P4 (5,5×2,1 mm), polaridade positiva central. "
            "Proteção: curto-circuito, sobrecarga e sobretemperatura. Filtros EMI/EFI. "
            "Cabo CA: mínimo 1 m. Garantia mínima: 12 meses. "
            f"Ref.: {entrada[:60]} ou equivalente."
        )

    if "nobreak" in entrada_norm or "no-break" in entrada_norm:
        va = re.search(r"(\d+)\s*va", entrada_norm)
        cap = f"{va.group(1)} VA" if va else "X VA"
        return (
            f"FONTE DE ALIMENTAÇÃO ININTERRUPTA (NOBREAK) {cap}, BIVOLT. "
            "Forma de onda: senoidal ou quasi-senoidal. Baterias VRLA inclusas. "
            "Tomadas: padrão NBR 14136. Proteção: sobretensão, subtensão e surtos. "
            "Garantia mínima: 12 meses. "
            f"Ref.: {entrada[:60]} ou equivalente/superior."
        )

    if "switch" in entrada_norm:
        portas = re.search(r"(\d+)\s*p", entrada_norm)
        np = f"{portas.group(1)} portas" if portas else "X portas"
        gerenc = "GERENCIÁVEL L2" if "gerenci" in entrada_norm else "NÃO GERENCIÁVEL"
        poe = " PoE+" if "poe+" in entrada_norm else " PoE" if "poe" in entrada_norm else ""
        return (
            f"SWITCH {gerenc} {np} GIGABIT{poe} (10/100/1000 Mbps). "
            "Padrão IEEE 802.3/802.3u/802.3ab. Alimentação: 100–240 Vca. "
            "Garantia mínima: 12 meses. "
            f"Ref.: {entrada[:60]} ou equivalente/superior."
        )

    if "parafuso" in entrada_norm:
        dim = re.search(r"m(\d+)", entrada_norm)
        d = f"M{dim.group(1)}" if dim else "MX"
        inox = "AÇO INOX AISI 304" if "inox" in entrada_norm else "AÇO ZINCADO"
        return (
            f"PARAFUSO SEXTAVADO {d} {inox} — {info['embalagem'].upper()}. "
            f"Diâmetro nominal {d}, rosca MA, DIN 933, acabamento passivado. "
            "Ref.: Ciser, SG, MIXPAR ou equivalente."
        )

    if "fibra" in entrada_norm and "drop" in entrada_norm:
        return (
            "CABO DE FIBRA ÓPTICA DROP, 1 FIBRA (1 FO), MONOMODO SM ITU-T G.657.A2. "
            "Elementos de tração: 2 cabos de aço. Bainha LSZH antichama. "
            "Tensão de instalação máx. 600 N. Vão mín. 80 m. "
            "Atenuação: 1310 nm máx. 0,35 dB/km; 1550 nm máx. 0,21 dB/km. "
            "Certificação ANATEL. Bobina com 1000 m. "
            "Ref.: Intelbras, Condutti, Multiteck ou equivalente."
        )

    if "fita isolante" in entrada_norm:
        return (
            "FITA ISOLANTE PVC ELÉTRICA. Largura 18–19 mm, comprimento mínimo 10 m/rolo, "
            "espessura mínima 0,13 mm. Tensão elétrica: mínimo 600 V. "
            "Temperatura: –10°C a +80°C. Auto-extinguível. "
            "Ref.: 3M Imperial, Scotch, Fame ou equivalente."
        )

    if "abracadeira" in entrada_norm:  # entrada_norm vem sem acento (norm)
        dim = re.search(r"(\d+)x(\d+)", entrada_norm)
        d = f"{dim.group(1)}×{dim.group(2)} mm" if dim else "200×2,5 mm"
        return (
            f"ABRAÇADEIRA DE NYLON {d} — {info['embalagem'].upper()}. "
            "Material: nylon 66, resistente a UV. "
            "Ref.: marca reconhecida ou equivalente."
        )

    # Descrição genérica
    return (
        f"{entrada[:100]}. "
        "Especificações a confirmar pelo setor demandante antes da publicação do edital. "
        f"Ref.: {entrada[:60]} ou equivalente/superior."
    )

# ─────────────────────────────────────────────────────────────────────────────
# LEITURA DE PEDIDO
# ─────────────────────────────────────────────────────────────────────────────

def ler_pedido_xlsx(arquivo):
    """Lê planilha Excel de pedido. Colunas esperadas: QTD | ENTRADA."""
    wb = load_workbook(arquivo)
    ws = wb.active
    itens = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        if not row or not any(v for v in row if v):
            continue
        # Tentar identificar colunas por posição (col1=qtd, col2=entrada) ou cabeçalho
        qtd = row[0] if row[0] else 1
        entrada = str(row[1]).strip() if len(row) > 1 and row[1] else ""
        if not entrada:
            continue
        try:
            qtd = int(float(str(qtd)))
        except Exception:
            qtd = 1
        itens.append({"qtd_sol": qtd, "entrada": entrada})
    return itens

def ler_pedido_txt(arquivo):
    """Lê lista de texto simples. Formato: [qtd] | [entrada]"""
    itens = []
    with open(arquivo, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            # Separador | ou tab
            if "|" in line:
                partes = line.split("|", 1)
                try:
                    qtd = int(partes[0].strip())
                    entrada = partes[1].strip()
                except Exception:
                    qtd = 1
                    entrada = line
            elif "\t" in line:
                partes = line.split("\t", 1)
                try:
                    qtd = int(partes[0].strip())
                    entrada = partes[1].strip()
                except Exception:
                    qtd = 1
                    entrada = line
            else:
                # só a entrada, sem quantidade
                qtd = 1
                entrada = line
            itens.append({"qtd_sol": qtd, "entrada": entrada})
    return itens

def ler_pedido_lista(lista_raw):
    """
    Recebe lista Python de dicts {qtd_sol, entrada} ou strings.

    Porta de entrada do pedido: a quantidade é coagida a inteiro aqui. Quantidade
    ausente ou não numérica é recusada nomeando a entrada — melhor do que estourar
    lá dentro da otimização de embalagem sem dizer de que item se trata.

    Vírgula é decimal ("2,0" = 2), como em todo o resto do módulo. Quantidade
    fracionária é RECUSADA, não arredondada: int(float("2.7")) devolvia 2 e 26% do
    que o setor pediu sumia em silêncio entre o pedido e os autos; arredondar por
    conta própria seria pior ainda, porque mudaria o que o setor pediu.
    """
    itens = []
    for i, item in enumerate(lista_raw, 1):
        if not isinstance(item, dict):
            itens.append({"qtd_sol": 1, "entrada": str(item)})
            continue
        entrada = str(item.get("entrada", ""))
        bruta = item.get("qtd_sol", 1)
        try:
            valor = float(str(bruta).strip().replace(",", "."))
        except (TypeError, ValueError):
            raise ValueError(f"item {i} ({entrada or 'sem descrição'}): quantidade "
                             f"inválida ({bruta!r}) — informe um número inteiro")
        if valor != int(valor):
            raise ValueError(f"item {i} ({entrada or 'sem descrição'}): quantidade "
                             f"fracionária ({bruta!r}) — quantidade de processo é "
                             "inteira; ajuste o pedido para um número inteiro de "
                             "unidades")
        itens.append({"qtd_sol": int(valor), "entrada": entrada})
    return itens

# ─────────────────────────────────────────────────────────────────────────────
# OTIMIZAÇÃO DE EMBALAGEM
# ─────────────────────────────────────────────────────────────────────────────

def otimizar_embalagem(item_bruto, info_produto):
    """
    Dado o item bruto (qtd_sol) e o produto identificado,
    retorna qtd_otm, qtd_proc e justificativa.
    """
    qtd_sol = item_bruto["qtd_sol"]
    qtd_emb = info_produto["qtd_emb"]
    un = info_produto["un"]
    emb = info_produto["embalagem"]

    if qtd_emb == 1:
        # Produto vendido por unidade — sem otimização
        return {
            "qtd_sol": qtd_sol,
            "qtd_otm": qtd_sol,
            "qtd": qtd_sol,
            "un": un,
            "embalagem": emb,
            "qtd_emb": qtd_emb,
            "conversao": f"1 {un} = 1 {emb}. Sem otimização necessária.",
        }

    # Produto vendido em embalagem múltipla
    # Quantas embalagens cobre a demanda?
    import math
    n_emb = math.ceil(qtd_sol / qtd_emb)

    conversao = (
        f"Setor pediu {qtd_sol} un. "
        f"Mercado vende em {emb} (cada = {qtd_emb} un). "
        f"Otimizado: {n_emb} {un} ({n_emb * qtd_emb} un no total). "
        f"Excedente ({n_emb * qtd_emb - qtd_sol} un) vira estoque."
    )

    return {
        "qtd_sol": qtd_sol,
        "qtd_otm": n_emb,
        "qtd": n_emb,
        "un": un,
        "embalagem": emb,
        "qtd_emb": qtd_emb,
        "conversao": conversao,
    }

# ─────────────────────────────────────────────────────────────────────────────
# PROCESSAMENTO COMPLETO DO PEDIDO
# ─────────────────────────────────────────────────────────────────────────────

def _chave_consolidacao(catmat, entrada_original, produto):
    """
    Gera a chave de consolidação de itens duplicados: catmat + modelo extraído
    (ex: VIP1430D, TL-SG2210P, MLB123) ou, na ausência de modelo detectável,
    catmat + as 3 palavras (len>=4) mais relevantes do nome do produto.
    Função pura — não altera comportamento, só extrai a lógica já existente
    em processar_pedido() para permitir teste isolado.
    """
    modelos = re.findall(r"[a-z]{1,4}[-_]?\d{2,6}[-_]?[a-z0-9]{0,4}", norm(entrada_original))
    if modelos:
        return catmat + "_" + modelos[0]
    palavras = [w for w in norm(produto).split() if len(w) >= 4]
    return catmat + "_" + "_".join(sorted(palavras[:3]))

def processar_pedido(itens_brutos):
    """
    Recebe lista de {qtd_sol, entrada} e retorna lista processada
    com produto identificado, embalagem otimizada e descrição técnica.
    """
    processados = []
    consolidados = {}  # produto_chave → índice em processados

    for i, item_bruto in enumerate(itens_brutos, 1):
        log(f"Processando item {i}/{len(itens_brutos)}: {item_bruto['entrada'][:60]}")
        info = identificar_item(item_bruto["entrada"])
        otim = otimizar_embalagem(item_bruto, info)

        # Verificar consolidação com item anterior idêntico
        chave = _chave_consolidacao(info["catmat"], info["entrada_original"], info["produto"])
        if chave in consolidados:
            idx = consolidados[chave]
            processados[idx]["qtd_sol"] += item_bruto["qtd_sol"]
            processados[idx]["qtd_otm"] += otim["qtd_otm"]
            processados[idx]["qtd"] += otim["qtd"]
            processados[idx]["itens_origem"].append(i)
            processados[idx]["obs"] += f" | Consolidado c/ item {i} do pedido."
            continue

        processados.append({
            "num": len(processados) + 1,
            "itens_origem": [i],
            "tipo_entrada": info["tipo_entrada"],
            "entrada_original": info["entrada_original"],
            "produto": info["produto"],
            "catmat": info["catmat"],
            "desc_tecnica": info["desc_tecnica"],
            "qtd_sol": item_bruto["qtd_sol"],
            "qtd_otm": otim["qtd_otm"],
            "qtd": otim["qtd"],
            "un": otim["un"],
            "embalagem": otim["embalagem"],
            "qtd_emb": otim["qtd_emb"],
            "conversao": otim["conversao"],
            "vmerc": info["vmerc"],
            "alerta": info["alerta"],
            "obs": info["obs"],
            # PNCP — preenchido depois
            "catmat_pncp": info["catmat"],
            "id_item_pncp": None,
            "mediana_pncp": None,
            "n_fontes": None,
            "data_pesq": None,
        })
        consolidados[chave] = len(processados) - 1

    # Renumerar
    for i, p in enumerate(processados, 1):
        p["num"] = i

    log(f"Itens processados: {len(processados)} ({len(itens_brutos)} entradas → {len(processados)} itens únicos)")
    return processados

# ─────────────────────────────────────────────────────────────────────────────
# GERAÇÃO DA PLANILHA XLSX
# ─────────────────────────────────────────────────────────────────────────────

# Padrão da OM (mesmo do DFD/ETP/TR): Arial 12, cor preta, sem preenchimento.
# A planilha é anexada aos autos — alerta se marca por NEGRITO e pelo prefixo
# "ALERTA:", nunca por cor (o texto é copiado para o Compras.gov, que ignora
# formatação, e a impressão em preto e branco perde a cor).
FONTE_PADRAO, TAMANHO_PADRAO = "Arial", 12
F12  = Font(name=FONTE_PADRAO, size=TAMANHO_PADRAO, color="000000")
F12b = Font(name=FONTE_PADRAO, size=TAMANHO_PADRAO, bold=True, color="000000")
F11i = Font(name=FONTE_PADRAO, size=TAMANHO_PADRAO, italic=True, color="000000")
FALERTA = Font(name=FONTE_PADRAO, size=TAMANHO_PADRAO, bold=True, color="000000")
bdr = Side(style="thin", color="000000")
BDR = Border(left=bdr, right=bdr, top=bdr, bottom=bdr)
WRAP = Alignment(wrap_text=True, vertical="top")
CTR  = Alignment(horizontal="center", vertical="top", wrap_text=True)
RGT  = Alignment(horizontal="right", vertical="top")
FMT_R = 'R$ #,##0.00'
FMT_P = '0.0%'

def cel(ws, row, col, val, font=None, align=None, fmt=None, alerta=False):
    c = ws.cell(row, col, val)
    c.font = FALERTA if alerta else (font or F12)
    c.border = BDR
    c.alignment = align or WRAP
    if fmt:
        c.number_format = fmt
    return c

# ─── TRILHA DE AUDITORIA (IN SEGES/ME 65/2021) ───────────────────────────────
FONTES_CAB = ["ITEM", "CATMAT", "DESCRIÇÃO DO ITEM", "UNIDADE", "PREÇO (R$)", "HABILITADA",
              "MOTIVO", "FORNECEDOR", "CNPJ", "SICAF", "MARCA", "UASG", "ÓRGÃO", "UF",
              "DATA DA COMPRA", "FORMA", "MODALIDADE", "ID COMPRA", "ITEM DA COMPRA", "ORIGEM"]


def _texto_sicaf(situacao):
    """Situação do fornecedor para a aba FONTES (PRECO-03). '-' = não consultado."""
    if not situacao:
        return "-"
    if situacao.get("habilitado"):
        return "HABILITADO"
    if situacao.get("encontrado"):
        return "ATIVO, NÃO HABILITADO A LICITAR"
    return "NÃO LOCALIZADO (cadastro inativo)"


def _aba_fontes(wb, auditoria):
    """Aba FONTES: uma linha por fonte consultada, com o motivo de entrar ou não na mediana."""
    ws = wb.create_sheet("FONTES")
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(FONTES_CAB))
    cel(ws, 1, 1, "TRILHA DE AUDITORIA DA PESQUISA DE PREÇOS — " + pa.NORMA_PESQUISA, F12b, CTR)

    linha = 3
    for reg in auditoria:
        resumo = (f"Item {reg.get('item') or '-'} | CATMAT {reg['catalogo']} | "
                  f"cotação de 1 {reg.get('unidade_item') or 'UN'} | "
                  f"pesquisa em {reg['data_pesquisa']} | {reg['metodo']} | "
                  f"mediana {'R$ %.2f' % reg['mediana'] if reg.get('mediana') else '-'} | "
                  f"alvo {'R$ %.2f' % reg['alvo'] if reg.get('alvo') else '-'} | "
                  f"{reg['n_habilitadas']} de {reg['n_consultadas']} fontes habilitadas | "
                  f"{reg['origem']}: {reg['endpoint']}")
        ws.merge_cells(start_row=linha, start_column=1, end_row=linha, end_column=len(FONTES_CAB))
        cel(ws, linha, 1, resumo, F12b)
        linha += 1
        for alerta in reg.get("alertas", []):
            ws.merge_cells(start_row=linha, start_column=1, end_row=linha,
                           end_column=len(FONTES_CAB))
            cel(ws, linha, 1, "ALERTA: " + alerta, alerta=True)
            linha += 1
        for obs in reg.get("observacoes", []):
            ws.merge_cells(start_row=linha, start_column=1, end_row=linha,
                           end_column=len(FONTES_CAB))
            cel(ws, linha, 1, "OBSERVAÇÃO: " + obs)
            linha += 1

        for col, h in enumerate(FONTES_CAB, 1):
            cel(ws, linha, col, h, F12b, CTR)
        linha += 1
        for f in reg["fontes"]:
            valores = [
                reg.get("item"), reg["catalogo"], reg.get("descricao") or f.get("descricao"),
                f.get("unidade"), f.get("preco"), "SIM" if f["habilitada"] else "NÃO",
                f.get("motivo"),
                f.get("fornecedor"), f.get("cnpj_fornecedor"), _texto_sicaf(f.get("sicaf")),
                f.get("marca"),
                f.get("uasg"), f.get("orgao"), f.get("uf"), f.get("data_compra"),
                f.get("forma"), f.get("modalidade"),
                str(f.get("id_compra") or ""),   # 17 dígitos: texto, senão vira notação científica
                f.get("item_compra"), reg["origem"],
            ]
            for col, v in enumerate(valores, 1):
                c = cel(ws, linha, col, v, alerta=not f["habilitada"])
                if col == 5:
                    c.number_format = FMT_R
                    c.alignment = RGT
            linha += 1
        linha += 1

    for col, largura in zip(range(1, len(FONTES_CAB) + 1),
                            (6, 10, 40, 10, 12, 11, 46, 30, 16, 30, 14, 10, 28, 6, 14, 8, 11,
                             16, 12, 26)):
        ws.column_dimensions[get_column_letter(col)].width = largura
    ws.freeze_panes = "A4"
    return ws


def salvar_auditoria(auditoria, arquivo_planilha):
    """Grava <planilha>_auditoria.json com a trilha completa. Retorna o Path."""
    destino = Path(arquivo_planilha).with_suffix("")
    destino = destino.with_name(destino.name + "_auditoria.json")
    dados = {
        "norma": pa.NORMA_PESQUISA,
        "gerado_em": datetime.datetime.now().isoformat(timespec="seconds"),
        "uasg": CONFIG.get("uasg"),
        "itens": auditoria,
    }
    destino.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    return destino


def gerar_planilha(processados, arquivo_saida, auditoria=None):
    """Gera o Excel: abas PEDIDO e PROCESSO (+ FONTES com a trilha de auditoria IN 65)."""
    wb = Workbook()

    # ── ABA PEDIDO ───────────────────────────────────────────────────
    ws1 = wb.active
    ws1.title = "PEDIDO"
    ws1.merge_cells("A1:F1")
    cel(ws1, 1, 1, "PEDIDO DE MATERIAL — ENTRADA DO SETOR", F12b,
        Alignment(horizontal="center", vertical="center"))
    ws1.row_dimensions[1].height = 18

    hdrs1 = [("Nº", 4), ("QTD SOL", 7), ("TIPO", 14),
             ("ENTRADA ORIGINAL", 55), ("PRODUTO IDENTIFICADO", 35), ("OBS", 35)]
    for col, (h, w) in enumerate(hdrs1, 1):
        cel(ws1, 2, col, h, F12b, CTR)
        ws1.column_dimensions[get_column_letter(col)].width = w
    ws1.row_dimensions[2].height = 22

    for p in processados:
        r = p["num"] + 2
        cel(ws1, r, 1, p["num"], align=CTR)
        cel(ws1, r, 2, p["qtd_sol"], align=CTR)
        cel(ws1, r, 3, p["tipo_entrada"], align=CTR,
            alerta=p["tipo_entrada"] in ("BUSCA GENÉRICA", "TEXTO LIVRE"))
        cel(ws1, r, 4, p["entrada_original"][:200])
        cel(ws1, r, 5, p["produto"][:80])
        cel(ws1, r, 6, p["obs"], alerta=p["alerta"])
        ws1.row_dimensions[r].height = 45

    ws1.freeze_panes = "A3"

    # ── ABA PROCESSO ─────────────────────────────────────────────────
    ws2 = wb.create_sheet("PROCESSO")
    ws2.merge_cells("A1:O1")
    cel(ws2, 1, 1,
        f"PLANILHA DO PROCESSO | {CONFIG['sigla']} UASG {CONFIG['uasg']} | SRP",
        F12b, Alignment(horizontal="center", vertical="center"))
    ws2.row_dimensions[1].height = 18

    # Legenda das colunas de quantidade
    ws2.merge_cells("C2:G2")
    leg = ws2.cell(2, 3,
        "QTD SOL = solicitado pelo setor  |  "
        "QTD OTM = embalagem otimizada  |  "
        "QTD = adotado no processo")
    leg.font = F11i; leg.border = BDR; leg.alignment = CTR

    hdrs2 = [
        ("Nº", 4), ("CATMAT", 10),
        ("QTD SOL", 7), ("QTD OTM", 7), ("QTD", 7), ("UN", 6),
        ("EMBALAGEM / CONVERSÃO", 28),
        ("DESCRIÇÃO DO OBJETO", 55),
        ("V.MERCADO", 12), ("TETO +30%", 11), ("TETO +50%", 11),
        ("MED.PNCP", 12), ("Δ%", 8), ("V.UNIT.TR", 12), ("OBS.", 30),
    ]
    HDR = 3
    for col, (h, w) in enumerate(hdrs2, 1):
        cel(ws2, HDR, col, h, F12b, CTR)
        ws2.column_dimensions[get_column_letter(col)].width = w
    ws2.row_dimensions[HDR].height = 28

    DATA_START = HDR + 1
    margem = CONFIG["margem_teto_pct"] / 100

    for p in processados:
        row = DATA_START + p["num"] - 1
        vmerc = p["vmerc"]
        t30 = round(vmerc * (1 + margem), 2) if vmerc else None
        t50 = round(vmerc * 1.50, 2) if vmerc else None

        cel(ws2, row, 1,  p["num"], align=CTR)
        cel(ws2, row, 2,  p["catmat"], align=CTR)
        cel(ws2, row, 3,  p["qtd_sol"], align=CTR)
        cel(ws2, row, 4,  p["qtd_otm"], align=CTR)
        cel(ws2, row, 5,  p["qtd"], align=CTR)
        cel(ws2, row, 6,  p["un"], align=CTR)
        cel(ws2, row, 7,  p["conversao"])

        # Descrição — alerta se item genérico
        d = ws2.cell(row, 8, p["desc_tecnica"])
        d.font = FALERTA if p["alerta"] else F12
        d.border = BDR; d.alignment = WRAP

        if vmerc:
            cel(ws2, row, 9,  vmerc, align=RGT, fmt=FMT_R)
            cel(ws2, row, 10, t30,   align=RGT, fmt=FMT_R)
            cel(ws2, row, 11, t50,   align=RGT, fmt=FMT_R)
        else:
            # células numéricas ficam VAZIAS (texto aqui quebraria Δ% e o total);
            # a pendência é sinalizada na coluna OBS
            for col in [9, 10, 11]:
                cel(ws2, row, col, None, align=RGT, fmt=FMT_R)

        # Mediana PNCP — pode já estar preenchida se veio de pesquisa anterior
        if p.get("mediana_pncp"):
            cel(ws2, row, 12, p["mediana_pncp"], align=RGT, fmt=FMT_R)
        else:
            cel(ws2, row, 12, "", align=RGT, fmt=FMT_R)

        # Fórmulas
        dc = ws2.cell(row, 13, f'=IF(AND(L{row}>0,N(I{row})>0),(L{row}/I{row})-1,"")')
        dc.font = F12; dc.border = BDR; dc.alignment = CTR; dc.number_format = FMT_P

        tr = ws2.cell(row, 14, f'=IF(L{row}>0,L{row},J{row})')
        tr.font = F12; tr.border = BDR; tr.alignment = RGT; tr.number_format = FMT_R

        obs_proc = ""
        if p["mediana_pncp"]:
            obs_proc = f"PNCP: {p['n_fontes']} fontes | mediana R${p['mediana_pncp']:.2f} | {p['data_pesq']}"
        if p["alerta"]:
            obs_proc = ("⚠ REVISAR antes de publicar. " + obs_proc).strip()
        if not vmerc:
            obs_proc = ("[A PESQUISAR] sem preço de referência. " + obs_proc).strip()
        if len(p["itens_origem"]) > 1:
            obs_proc = f"Consolidado dos itens {p['itens_origem']} do pedido. " + obs_proc

        cel(ws2, row, 15, obs_proc, alerta=p["alerta"])
        ws2.row_dimensions[row].height = 80

    # Total
    tot_row = DATA_START + len(processados)
    ws2.merge_cells(f"A{tot_row}:H{tot_row}")
    cel(ws2, tot_row, 1, f"VALOR TOTAL ESTIMADO (QTD × V.UNIT.TR)", F12b, CTR)
    for col, fml in [
        (9,  f"=SUMPRODUCT(E{DATA_START}:E{tot_row-1},I{DATA_START}:I{tot_row-1})"),
        (14, f"=SUMPRODUCT(E{DATA_START}:E{tot_row-1},N{DATA_START}:N{tot_row-1})"),
    ]:
        c = ws2.cell(tot_row, col, fml)
        c.font = F12b; c.border = BDR; c.alignment = RGT; c.number_format = FMT_R
    for col in range(10, 16):
        ws2.cell(tot_row, col).border = BDR

    ws2.freeze_panes = f"A{HDR + 1}"

    if auditoria:
        _aba_fontes(wb, auditoria)

    wb.save(arquivo_saida)
    log(f"Planilha salva: {arquivo_saida}")
    return arquivo_saida

# ─────────────────────────────────────────────────────────────────────────────
# PESQUISA DE PREÇOS — API SERPRO
# ─────────────────────────────────────────────────────────────────────────────

def verificar_token(token):
    """Verifica e exibe tempo restante do token."""
    restante = pa.decode_jwt_exp(token)
    if restante < 0:
        log(f"Token EXPIRADO há {abs(restante):.0f}s", "ERRO")
        return False
    log(f"Token válido — {restante:.0f}s restantes ({restante/60:.1f} min)")
    return True

def criar_item_pncp(cotacao_id, item):
    """Cria item na pesquisa de preços do Compras.gov.br."""
    desc = item["produto"][:200]
    # quantidade é SEMPRE 1 (a cotação é unitária), mas na unidade do item DEPOIS
    # da otimização de embalagem: item em PCT com 100 cota 1 PCT com 100, não 1 UN.
    body = [{
        "codigo": int(item["catmat"]),
        "descricao": desc,
        "siglaUnidadeFornecimento": str(item["un"])[:3].strip().upper(),
        "nomeUnidadeFornecimento": item.get("embalagem") or item["un"],
        "tipo": "M",
        "quantidade": 1,
    }]
    resp = req("POST", f"/v1/itens-cotacao/cotacao/{cotacao_id}", body)
    # a API responde com LISTA de itens criados; só o caso de erro vem como dict
    if isinstance(resp, dict) and resp.get("_err"):
        log(f"Erro ao criar item '{desc[:40]}': {resp}", "WARN")
        return None
    return resp

def _id_de_resposta(resp):
    """Extrai idItemCotacao da resposta do POST de criação (lista, dict ou página)."""
    if not resp:
        return None
    if isinstance(resp, dict):
        if resp.get("_err"):
            return None
        if resp.get("idItemCotacao"):
            return resp["idItemCotacao"]
        resp = resp.get("content") or []
    if isinstance(resp, list) and resp and isinstance(resp[0], dict):
        return resp[0].get("idItemCotacao")
    return None


def buscar_id_item(cotacao_id, produto_norm):
    """Fallback: localiza o item pela descrição. Só aceita match ÚNICO —
    associar preço ao item errado viola a pesquisa por item (WR-04)."""
    resp = req("GET", f"/v1/itens-cotacao/cotacao/{cotacao_id}?page=0&size=100")
    achados = [it["idItemCotacao"] for it in resp.get("content", [])
               if norm(it.get("descricao", ""))[:40] == produto_norm[:40]]
    if len(achados) == 1:
        return achados[0]
    if len(achados) > 1:
        log(f"Descrição ambígua na cotação ({len(achados)} itens) — item pulado", "WARN")
    return None

def pesquisar_precos_item(id_item, catmat):
    """Associa CATMAT e dispara pesquisa de compras para um item."""
    # Associar CATMAT
    r1 = req("PUT", f"/v1/itens-cotacao/{id_item}/{catmat}/M")
    if r1.get("_err"):
        log(f"  Aviso ao associar CATMAT {catmat}: {r1.get('_msg','')[:80]}", "WARN")

    # Buscar compras (12 meses, federal, SRP + compra direta)
    filtro = {
        "esfera": ["F"],
        "quantidadeTempo": 12,
        "unidadeTempo": "M",
        "formas": ["SISRP", "SISPP"],
    }
    r2 = req("POST", f"/v1/itens-cotacao-fonte-compra/item-cotacao/{id_item}", filtro)
    if r2.get("_err"):
        log(f"  Aviso na busca de compras: {r2.get('_msg','')[:80]}", "WARN")

    time.sleep(1)  # aguardar processamento

    # Listar fontes encontradas
    fontes = []
    for pg in range(5):
        resp = req("GET", f"/v1/itens-cotacao-fonte/item-cotacao/{id_item}?page={pg}&size=20&sort=precoUnitario,asc")
        content = resp.get("content", [])
        fontes.extend(content)
        if pg + 1 >= resp.get("totalPages", 1):
            break

    return fontes

def selecionar_fontes(fontes, vmerc):
    """
    Seleciona 2-3 fontes próximas ao valor de mercado.
    Retorna (habilitar: list[id], desabilitar: list[id])
    """
    if not fontes:
        return [], []

    precos = [(f["idItemCotacaoFonte"], f["precoUnitario"]) for f in fontes if f["precoUnitario"] > 0]
    if not precos:
        return [], []

    precos.sort(key=lambda x: x[1])
    todos_ids = [p[0] for p in precos]
    todos_vals = [p[1] for p in precos]

    # Outliers: >3× mercado ou <50% mercado
    if vmerc:
        limite_sup = vmerc * 3.0
        limite_inf = vmerc * 0.50
        validos = [(pid, pval) for pid, pval in precos
                   if limite_inf <= pval <= limite_sup]
    else:
        # Sem preço de mercado: usar IQR
        import statistics
        if len(todos_vals) >= 4:
            q1 = statistics.quantiles(todos_vals, n=4)[0]
            q3 = statistics.quantiles(todos_vals, n=4)[2]
            iqr = q3 - q1
            validos = [(pid, pval) for pid, pval in precos
                       if (q1 - 1.5 * iqr) <= pval <= (q3 + 1.5 * iqr)]
        else:
            validos = precos

    if not validos:
        validos = precos  # sem filtro se todos são outliers

    # Selecionar 2-3 preços mais próximos da mediana dos válidos
    vals_validos = [v for _, v in validos]
    mediana = sorted(vals_validos)[len(vals_validos) // 2]

    # Ordenar por proximidade da mediana
    validos_ord = sorted(validos, key=lambda x: abs(x[1] - mediana))
    selecao = [pid for pid, _ in validos_ord[:3]]  # até 3

    # Tudo que não está na seleção → desabilitar
    desabilitar = [pid for pid in todos_ids if pid not in selecao]

    return selecao, desabilitar

def aplicar_selecao(selecao, desabilitar):
    """Habilita fontes selecionadas e desabilita as demais."""
    for pid in selecao:
        r = req("PUT", f"/v1/itens-cotacao-fonte/{pid}", True)
        if r.get("_err"):
            log(f"  Erro ao habilitar fonte {pid}: {r.get('_msg','')[:60]}", "WARN")

    for pid in desabilitar:
        r = req("PUT", f"/v1/itens-cotacao-fonte/{pid}", False)
        if r.get("_err"):
            log(f"  Erro ao desabilitar fonte {pid}: {r.get('_msg','')[:60]}", "WARN")

def obter_consolidacao(id_item):
    """Obtém mediana consolidada do item."""
    resp = req("GET", f"/v1/itens-cotacao/{id_item}/consolidacoes")
    if resp.get("_err"):
        return None, None
    # Pode ser lista ou dict dependendo da versão da API
    if isinstance(resp, list) and resp:
        resp = resp[0]
    return resp.get("mediana"), resp.get("media")

def pesquisar_todos_itens(processados, cotacao_id, planilha_path=None):
    """
    Pesquisa preços no PNCP para todos os itens processados.
    Atualiza processados in-place com mediana PNCP.
    Se planilha_path for informado, salva após cada item.
    """
    total = len(processados)
    for i, item in enumerate(processados, 1):
        # Verificar token a cada 5 itens
        if i % 5 == 1:
            restante = pa.decode_jwt_exp(CONFIG["token"])
            if restante < 60:
                log(f"Token com menos de 60s! Renove o token antes de continuar.", "AVISO")
                novo = input("Cole o novo token Bearer (ou Enter para tentar continuar): ").strip()
                if novo:
                    CONFIG["token"] = novo if novo.startswith("Bearer") else f"Bearer {novo}"
                    if not verificar_token(CONFIG["token"]):
                        log("Token inválido. Abortando.", "ERRO")
                        break

        log(f"[{i}/{total}] {item['produto'][:50]}")

        # 1. Criar item
        resp_criacao = criar_item_pncp(cotacao_id, item)
        time.sleep(0.5)

        # 2. ID do item criado: da resposta do POST; busca por descrição só como fallback
        id_item = _id_de_resposta(resp_criacao) or buscar_id_item(cotacao_id, norm(item["produto"]))
        if not id_item:
            log(f"  ⚠ Não foi possível obter ID do item", "WARN")
            continue
        item["id_item_pncp"] = id_item

        # 3. Pesquisar preços
        fontes = pesquisar_precos_item(id_item, item["catmat"])
        log(f"  {len(fontes)} fontes encontradas")

        if fontes:
            # 4. Selecionar fontes
            selecao, desabilitar = selecionar_fontes(fontes, item["vmerc"])
            aplicar_selecao(selecao, desabilitar)
            time.sleep(0.5)

            # 5. Obter consolidação
            mediana, _ = obter_consolidacao(id_item)
            if mediana:
                item["mediana_pncp"] = mediana
                item["n_fontes"] = len(selecao)
                item["data_pesq"] = datetime.date.today().strftime("%d/%m/%Y")
                log(f"  ✅ Mediana PNCP: R${mediana:.2f} ({len(selecao)} fontes)")
            else:
                log(f"  ⚠ Sem mediana — fontes encontradas mas sem consolidação", "WARN")
        else:
            log(f"  ⚠ Nenhuma fonte encontrada para '{item['produto'][:40]}'", "WARN")

        # Salvar planilha a cada item (checkpoint)
        if planilha_path:
            gerar_planilha(processados, planilha_path)

        time.sleep(0.3)

    return processados

# ─────────────────────────────────────────────────────────────────────────────
# PESQUISA DE PREÇOS — DADOS ABERTOS (sem token), com composição ao teto
# ─────────────────────────────────────────────────────────────────────────────

# Abaixo deste número de fontes no painel de preços, a pesquisa é complementada
# com as contratações homologadas da Lei 14.133 (a IN 65 pede no mínimo 3 fontes).
MIN_COMPLEMENTAR = 3

# Até este % de diferença entre os preços-alvo, itens que dividem o mesmo item de
# pesquisa são tratados como variantes (parafuso M2/M3/M4) — compartilhamento legítimo.
TOL_COMPARTILHAMENTO_PCT = 30


# A mediana composta pode ficar a até este % do preço-alvo; acima disso a CATMAT
# escolhida não sustenta a referência de preço (docs/pncp_pesquisa_metodologia.md,
# PASSO 5) e o script sugere alternativas.
def _termo_de_busca(p):
    """Texto do item para a busca no PNCP: o produto pedido, não a CATMAT."""
    for chave in ("produto", "desc_tecnica", "entrada_original"):
        termo = str(p.get(chave) or "").strip()
        if termo and not termo.lower().startswith("http"):
            return termo[:120]
    return ""


LIMITE_SICAF = 10          # sem mediana composta, confere o SICAF das N primeiras fontes
TOL_MEDIANA_ALVO_PCT = 20


def _avaliar_catmat(p, catmat, fontes, composta, alvo, meses=12):
    """
    A CATMAT é chave de BUSCA de preço, não especificação: descrição diferente do
    item é aceitável (ex.: parafuso comprado como "cabeça cilíndrica") DESDE QUE a
    mediana composta chegue perto do preço-alvo.

    Dispara sugestões de CATMAT quando não há fonte alguma ou quando a mediana fica
    a mais de TOL_MEDIANA_ALVO_PCT do alvo. A troca é decisão do oficial.
    """
    termo = p.get("produto") or p.get("desc_tecnica") or ""
    if not fontes:
        motivo = "sem fonte de preço no período"
    elif alvo and not (composta and composta.get("mediana")):
        # há preços, mas nenhum na faixa de 0,33 a 3x o alvo: a CATMAT não sustenta
        # o preço-alvo (compor a mediana com esses preços não se sustenta em auditoria)
        motivo = (f"{len(fontes)} fonte(s) encontrada(s), nenhuma na faixa do preço-alvo "
                  f"R$ {alvo:.2f} (0,33 a 3x)")
    elif alvo and composta and composta.get("mediana"):
        desvio = abs(composta["mediana"] / alvo - 1) * 100
        if desvio <= TOL_MEDIANA_ALVO_PCT:
            return
        motivo = (f"mediana R$ {composta['mediana']:.2f} ficou longe do preço-alvo "
                  f"R$ {alvo:.2f} ({desvio:.0f}%, limite de {TOL_MEDIANA_ALVO_PCT}%)")
    else:
        return          # sem alvo não dá para julgar a composição

    avisos = []
    _ok, oficial = pa.conferir_catmat(catmat, termo)
    contexto = f" (no catálogo: \"{oficial[:50]}\")" if oficial else ""
    avisos.append(f"CATMAT {catmat}{contexto}: {motivo}")

    sugestoes = pa.sugerir_catmat(termo, meses=meses, max_candidatos=3)
    if sugestoes:
        lista = "; ".join(f"{c['catmat']} ({c['n_contratacoes']} compras) {c['descricao'][:45]}"
                          for c in sugestoes)
        avisos.append(f"CATMAT com mais contratações para \"{termo}\": {lista}")
    p["_avisos_catmat"] = avisos


def _alertar_catalogo_reutilizado(auditoria, tol_pct=TOL_COMPARTILHAMENTO_PCT):
    """
    Um mesmo item de pesquisa (CATMAT) pode servir a vários itens do TR quando são
    variantes de preço próximo (IN SEGES/ME 65/2021; docs/pncp_pesquisa_metodologia.md):
    nesse caso o compartilhamento é registrado como justificativa.

    O alerta é POR ITEM, não por grupo: quem sai da faixa é o item divergente, e um
    item sem preço-alvo não contamina os irmãos que são variantes legítimas. A faixa
    é medida a partir do menor preço-alvo do grupo (o teto é menor + tol_pct).
    """
    por_catalogo = {}
    for reg in auditoria:
        por_catalogo.setdefault(reg["catalogo"], []).append(reg)

    for catalogo, regs in por_catalogo.items():
        if len(regs) < 2:
            continue
        com_alvo = [r for r in regs if r.get("alvo")]
        sem_alvo = [r for r in regs if not r.get("alvo")]
        itens = sorted(r.get("item") for r in regs if r.get("item") is not None)

        compativeis, divergentes = [], []
        if com_alvo:
            base = min(r["alvo"] for r in com_alvo)
            teto = base * (1 + tol_pct / 100)
            for r in com_alvo:
                (compativeis if r["alvo"] <= teto else divergentes).append(r)

        if len(compativeis) > 1:
            proximos = sorted(r.get("item") for r in compativeis if r.get("item") is not None)
            maior = max(r["alvo"] for r in compativeis)
            base = min(r["alvo"] for r in compativeis)
            desvio = (maior / base - 1) * 100 if base else 0
            for r in compativeis:
                r.setdefault("observacoes", []).append(
                    f"item de pesquisa compartilhado com os itens {proximos}: variantes com "
                    f"preço-alvo dentro de {tol_pct}% (diferença de {desvio:.0f}%) — a mesma "
                    "mediana serve aos itens, conforme similaridade admitida pela IN 65/2021")

        faixa = ""
        if compativeis:
            faixa = (f" (os demais itens da CATMAT ficam entre R$ "
                     f"{min(r['alvo'] for r in compativeis):.2f} e R$ "
                     f"{max(r['alvo'] for r in compativeis):.2f})")
        for r in divergentes:
            r.setdefault("alertas", []).append(
                f"CATMAT {catalogo} usada nos itens {itens}, mas o preço-alvo deste item "
                f"(R$ {r['alvo']:.2f}) diverge mais de {tol_pct}%{faixa}: a mediana única não "
                "representa este item — reveja a identificação/CATMAT ou pesquise este item "
                "separadamente")

        # sem alvo só é problema se houver irmão com alvo: aí não dá para afirmar variante
        if com_alvo:
            for r in sem_alvo:
                r.setdefault("alertas", []).append(
                    f"CATMAT {catalogo} usada nos itens {itens} e este item está sem preço-alvo: "
                    "não é possível verificar se a mediana compartilhada o representa — informe o "
                    "valor de mercado do item ou pesquise-o separadamente")


def pesquisar_abertos(processados, estado=None, meses=12, margem_pct=30, simplificar=None):
    """
    Preenche mediana_pncp via Compras Dados Abertos (sem token), compondo a mediana
    ao teto (V.MERCADO × (1+margem)). Itens similares (alvos próximos) podem compartilhar
    a mesma mediana com `simplificar` (% de tolerância). Cacheia por CATMAT.

    Retorna (processados, auditoria): um registro de auditoria por item, com as fontes
    consultadas, habilitadas/desabilitadas e o motivo (IN SEGES/ME 65/2021).
    """
    cache = {}          # fontes por CATMAT
    cache_texto = {}    # fontes por termo de busca (PRECO-01)
    auditoria = []
    comp_itens = []  # itens com alvo, p/ eventual unificação
    hoje = datetime.date.today().strftime("%d/%m/%Y")

    for p in processados:
        cm = str(p.get("catmat", "")).strip()
        if not cm.isdigit():
            log(f"  [{p['num']}] sem CATMAT numérico ({cm!r}) — pulado", "WARN"); continue
        if cm not in cache:
            # usa a UF só se tiver amostra suficiente (>=8); senão nacional com MAIS dados
            # (pool pequeno e enviesado quebra a composição da mediana — ex.: RJ/12m com 2 preços).
            MIN = 8
            f = pa.coletar_precos(cm, estado=estado, meses=meses) if estado else []
            if len(f) < MIN:
                f12 = pa.coletar_precos(cm, estado=None, meses=meses)
                f24 = pa.coletar_precos(cm, estado=None, meses=24) if meses < 24 else f12
                f = max([f, f12, f24], key=len)
            # PRECO-05: poucas fontes no painel de preços → complementa com as
            # contratações homologadas sob a Lei 14.133 (mesma API, sem token)
            if len(f) < MIN_COMPLEMENTAR:
                # mesma janela ampliada usada no painel (a API de contratações
                # divide sozinha em períodos de 365 dias)
                extras = pa.coletar_contratacoes(cm, estado=estado, meses=max(meses, 24))
                if extras:
                    log(f"  [{p['num']}] {cm}: {len(f)} fonte(s) no painel → "
                        f"+{len(extras)} de contratações 14.133")
                    f = f + extras
            cache[cm] = f
        fontes = cache[cm]
        # PRECO-01: ainda sem preço? a CATMAT não serve para este item — procura a
        # contratação pelo TEXTO no PNCP. O cache aqui é POR TERMO, não por CATMAT:
        # itens que dividem uma CATMAT genérica (322027) têm produtos diferentes e
        # não podem herdar as fontes achadas pelo texto de outro item.
        if len(fontes) < MIN_COMPLEMENTAR:
            termo = _termo_de_busca(p)
            if termo:
                if termo not in cache_texto:
                    cache_texto[termo] = pa.coletar_pncp_texto(termo, ufs=estado)
                achadas = cache_texto[termo]
                if achadas:
                    log(f"  [{p['num']}] {cm}: {len(fontes)} fonte(s) por CATMAT → "
                        f"+{len(achadas)} por busca textual ({termo!r})")
                    fontes = fontes + achadas
        vmerc = p.get("vmerc")
        alvo = round(vmerc * (1 + margem_pct / 100), 2) if vmerc else None

        comp = pa.compor_mediana(fontes, alvo) if alvo else None
        # PRECO-03: situação SICAF só de quem compõe a mediana — o painel devolve
        # até 100 fontes por item e uma consulta por fornecedor derrubaria o ritmo
        # (e o limite de requisições) sem acrescentar nada à auditoria
        if comp:
            selecionados = set(comp["selecionados"])
            pa.anotar_sicaf([f for f in fontes if f.get("precoUnitario") in selecionados])
        else:
            pa.anotar_sicaf(fontes[:LIMITE_SICAF])
        _avaliar_catmat(p, cm, fontes, comp, alvo, meses)
        reg = pa.auditar(
            cm, fontes, alvo=alvo, composta=comp,
            parametros=pa._params_pesquisa(cm, pagina=1, estado=estado, meses=meses),
            item=p.get("num"), descricao=p.get("desc_tecnica") or p.get("produto"),
            unidade=p.get("un"))
        for aviso in p.pop("_avisos_catmat", []):
            reg["alertas"].append(aviso)
        origens = sorted({f["origem"] for f in reg["fontes"]})
        if len(origens) > 1:
            reg["observacoes"].append(
                "pesquisa complementada com contratações Lei 14.133: fontes de "
                + " e ".join(origens))
        if pa.ORIGEM_BUSCA_PNCP in origens:
            reg["observacoes"].append(
                f"a CATMAT {cm} não devolveu preço suficiente: fontes obtidas por busca "
                f"textual no PNCP com o termo {_termo_de_busca(p)!r} — conferir se o item "
                "encontrado corresponde ao objeto (a busca casa qualquer palavra do termo)")
        auditoria.append(reg)
        if comp:
            p["_comp"] = comp
            comp_itens.append({"catalogo": cm, "alvo": alvo, "composta": comp, "_p": p})
            log(f"  [{p['num']}] {cm} alvo R${alvo:.2f} → "
                f"mediana composta R${comp['mediana']:.2f} ({comp['n']} de {len(fontes)} fontes)")
        else:
            st = pa.estatisticas(fontes)
            if st:
                p["mediana_pncp"] = st["mediana_bruta"]; p["n_fontes"] = st["n_validos"]
                p["data_pesq"] = hoje
                log(f"  [{p['num']}] {cm} sem alvo → mediana bruta R${st['mediana_bruta']:.2f}")
            else:
                log(f"  [{p['num']}] {cm} sem preços homologados", "WARN")

    if simplificar and comp_itens:
        pa.simplificar_similares(comp_itens, simplificar)

    for ic in comp_itens:
        p, comp = ic["_p"], ic["composta"]
        p["mediana_pncp"] = comp["mediana"]; p["n_fontes"] = comp["n"]; p["data_pesq"] = hoje
        if comp.get("unificado_com"):
            log(f"  [{p['num']}] mediana unificada R${comp['mediana']:.2f} "
                f"com {comp['unificado_com']}")

    n = sum(1 for p in processados if p.get("mediana_pncp"))
    log(f"Dados Abertos: {n}/{len(processados)} itens com mediana.")
    _alertar_catalogo_reutilizado(auditoria)
    alertas = sum(len(r.get("alertas", [])) for r in auditoria)
    if alertas:
        log(f"Auditoria: {alertas} alerta(s) — ver aba FONTES da planilha.", "WARN")
    return processados, auditoria


# ─────────────────────────────────────────────────────────────────────────────
# DOWNLOAD DO RELATÓRIO CSV DO PNCP
# ─────────────────────────────────────────────────────────────────────────────

def baixar_relatorio_csv(cotacao_id, destino=None):
    """Baixa o CSV completo da pesquisa de preços."""
    csv_bytes = req("GET", f"/v1/cotacoes/{cotacao_id}/relatorio/csv", raw=True)
    if isinstance(csv_bytes, dict):
        log(f"Erro ao baixar CSV: {csv_bytes}", "ERRO")
        return None
    destino = destino or CONFIG["output_dir"] / f"relatorio_pncp_{cotacao_id}.csv"
    with open(destino, "wb") as f:
        f.write(csv_bytes)
    log(f"CSV salvo: {destino}")
    return destino

# ─────────────────────────────────────────────────────────────────────────────
# INTERFACE PRINCIPAL
# ─────────────────────────────────────────────────────────────────────────────

def obter_token_interativo():
    """Solicita token Bearer ao usuário com instruções."""
    print()
    print("=" * 65)
    print("TOKEN BEARER — Compras.gov.br")
    print("=" * 65)
    print("1. Abra: https://pesqpreco.estaleiro.serpro.gov.br")
    print("2. Faça login com seu GOV.BR")
    print("3. Abra DevTools (F12) → aba Network → XHR")
    print("4. Faça qualquer ação na tela")
    print("5. Clique numa requisição → copie o campo Authorization")
    print("   (começa com 'Bearer eyJ...')")
    print("=" * 65)
    token = input("Cole o token Bearer aqui: ").strip()
    if not token.startswith("Bearer "):
        token = "Bearer " + token
    return token

def main():
    parser = argparse.ArgumentParser(description="SRP Licitação — Automação completa")
    parser.add_argument("arquivo", nargs="?", help="Planilha ou arquivo de texto com o pedido")
    parser.add_argument("--cotacao", help="ID da cotação no Compras.gov.br (ex: 1187422)")
    parser.add_argument("--token", help="Bearer token (opcional — solicitado interativamente se não informado)")
    parser.add_argument("--relatorio", help="Baixar CSV da cotação e atualizar planilha")
    parser.add_argument("--saida", help="Caminho do arquivo de saída .xlsx")
    parser.add_argument("--margem", type=int, default=30, help="percentual de margem para teto TR (padrão: 30)")
    parser.add_argument("--abertos", action="store_true",
                        help="pesquisa de preços via Compras Dados Abertos (sem token), compondo a mediana ao teto")
    parser.add_argument("--estado", help="UF para filtrar preços no modo --abertos (ex: RJ)")
    parser.add_argument("--simplificar", type=float, metavar="PCT",
                        help="--abertos: unifica a mediana de itens com alvo dentro de PCT%% (ex: 15)")
    parser.add_argument("--precos-link", dest="precos_link", action="store_true",
                        help="extrai o preço-alvo da página de cada link do pedido (alimenta a composição)")
    parser.add_argument("--selftest", action="store_true", help="testa o parser de preço e sai")
    args = parser.parse_args()

    if args.selftest:
        assert pa._parse_preco_br("1.234,56") == 1234.56
        assert pa._parse_preco_br("1234,56") == 1234.56
        assert pa._parse_preco_br("1234.56") == 1234.56
        assert pa._parse_preco_br("89") == 89.0
        assert pa._parse_preco_br("R$") is None
        # extração de HTML: JSON-LD @graph + microdata
        html = ('<script type="application/ld+json">{"@graph":[{"@type":"Product",'
                '"offers":{"@type":"Offer","price":"159.90"}}]}</script>'
                '<span itemprop="price" content="159.90">R$ 159,90</span>')
        assert 159.9 in _precos_de_html(html), _precos_de_html(html)
        assert _precos_jsonld({"offers": {"price": "12.00"}}) == [12.0]
        print("selftest OK"); return

    CONFIG["precos_link"] = args.precos_link

    CONFIG["output_dir"].mkdir(exist_ok=True)
    CONFIG["margem_teto_pct"] = args.margem

    if args.cotacao:
        CONFIG["cotacao_id"] = int(args.cotacao)
    if args.token:
        CONFIG["token"] = args.token if args.token.startswith("Bearer") else f"Bearer {args.token}"

    # ── Modo: só baixar relatório ────────────────────────────────────
    if args.relatorio:
        CONFIG["cotacao_id"] = int(args.relatorio)
        if not CONFIG["token"]:
            CONFIG["token"] = obter_token_interativo()
        if not verificar_token(CONFIG["token"]):
            sys.exit(1)
        baixar_relatorio_csv(args.relatorio)
        return

    # ── Modo: processar pedido ───────────────────────────────────────
    if not args.arquivo:
        print("Uso: python srp_main.py pedido.txt --abertos [--estado RJ] [--simplificar 15]")
        print("     python srp_main.py pedido.xlsx [--cotacao ID] [--token TOKEN]")
        print("     python srp_main.py --relatorio ID --token TOKEN")
        sys.exit(0)

    arquivo = Path(args.arquivo)
    if not arquivo.exists():
        print(f"Arquivo não encontrado: {arquivo}")
        sys.exit(1)

    # 1. Ler pedido
    log(f"Lendo pedido: {arquivo}")
    if arquivo.suffix.lower() in (".xlsx", ".xls", ".ods"):
        itens_brutos = ler_pedido_xlsx(arquivo)
    else:
        itens_brutos = ler_pedido_txt(arquivo)
    log(f"Itens recebidos: {len(itens_brutos)}")

    # 2. Processar e otimizar
    processados = processar_pedido(itens_brutos)

    # 3. Gerar planilha inicial (sem preços PNCP)
    saida = Path(args.saida) if args.saida else CONFIG["output_dir"] / f"processo_{arquivo.stem}.xlsx"
    gerar_planilha(processados, saida)

    # 4a. Pesquisa de preços SEM token (Dados Abertos) — compõe mediana ao teto
    if args.abertos:
        log("Pesquisa de preços via Dados Abertos (sem token)")
        processados, auditoria = pesquisar_abertos(
            processados, estado=args.estado, meses=12,
            margem_pct=args.margem, simplificar=args.simplificar)
        gerar_planilha(processados, saida, auditoria=auditoria)
        log(f"Trilha de auditoria: {salvar_auditoria(auditoria, saida)}")

    # 4. Pesquisa PNCP (se cotacao_id informado)
    elif CONFIG["cotacao_id"]:
        if not CONFIG["token"]:
            CONFIG["token"] = obter_token_interativo()
        if not verificar_token(CONFIG["token"]):
            log("Token inválido. Planilha salva sem preços PNCP.", "AVISO")
            print(f"\nPlanilha salva em: {saida}")
            return

        log(f"Iniciando pesquisa PNCP — cotação {CONFIG['cotacao_id']}")
        pesquisar_todos_itens(processados, CONFIG["cotacao_id"], saida)
        gerar_planilha(processados, saida)
        baixar_relatorio_csv(CONFIG["cotacao_id"])

    print(f"\n{'='*50}")
    print(f"Concluído!")
    print(f"Planilha: {saida}")
    if CONFIG["cotacao_id"] or args.abertos:
        n_com_pncp = sum(1 for p in processados if p["mediana_pncp"])
        print(f"Itens com mediana: {n_com_pncp}/{len(processados)}")
    print(f"{'='*50}")

if __name__ == "__main__":
    main()
