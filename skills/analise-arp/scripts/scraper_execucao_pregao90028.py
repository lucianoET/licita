#!/usr/bin/env python3
"""
Scraper — Execução do Pregão 90028/2024 (CMASM / UASG 744030)
Contratos.gov.br · contratos.sistema.gov.br/compras/669924/itens

Uso:
  1. Instale dependências:  pip install requests lxml openpyxl
  2. Rode com cookie de sessão (veja instrução abaixo) ou com Firefox aberto.
  3. Para pegar o cookie no Firefox:
       F12 → Storage → Cookies → contratos.sistema.gov.br
       Copie o valor do cookie  "contratos_sistema_session"
  4. Cole o valor na variável SESSION_COOKIE abaixo.
  5. python3 scraper_execucao_pregao90028.py
"""

import requests
import json
import time
import re
from pathlib import Path

# ─── CONFIGURAÇÃO ─────────────────────────────────────────────────────────────
COMPRA_ID   = 669924
BASE_URL    = "https://contratos.sistema.gov.br"
ITEM_ID_INICIO = 6518846   # ID do item 1 (Alicate Bico) — confirmado em screenshot

# Cole o valor do cookie de sessão do Firefox aqui:
SESSION_COOKIE = ""  # ex: "eyJpdiI6Im5qd..."

# Ou forneça o arquivo de cookies do Firefox (sqlite3 db)
FIREFOX_COOKIES_DB = ""  # ex: "/home/usuario/.mozilla/firefox/XXXXX.default/cookies.sqlite"

OUTPUT_JSON  = "execucao_pregao90028.json"
OUTPUT_XLSX  = "pregao_90028_2024_execucao_FINAL.xlsx"
# ──────────────────────────────────────────────────────────────────────────────

def get_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
        "Accept": "text/html,application/xhtml+xml,*/*",
        "Accept-Language": "pt-BR,pt;q=0.9",
        "Referer": BASE_URL,
    })

    if SESSION_COOKIE:
        s.cookies.set("contratos_sistema_session", SESSION_COOKIE,
                      domain="contratos.sistema.gov.br")
        print("✓ Usando cookie de sessão fornecido.")
        return s

    if FIREFOX_COOKIES_DB:
        try:
            import sqlite3, shutil, tempfile
            tmp = tempfile.mktemp(suffix=".sqlite")
            shutil.copy2(FIREFOX_COOKIES_DB, tmp)   # cópia (Firefox bloqueia o original)
            conn = sqlite3.connect(tmp)
            rows = conn.execute(
                "SELECT name, value FROM moz_cookies WHERE host LIKE '%contratos.sistema.gov.br%'"
            ).fetchall()
            for name, value in rows:
                s.cookies.set(name, value, domain="contratos.sistema.gov.br")
            conn.close()
            print(f"✓ {len(rows)} cookies carregados do Firefox.")
            return s
        except Exception as e:
            print(f"⚠ Erro ao ler cookies do Firefox: {e}")

    print("⚠ Nenhum cookie fornecido. Tentando sem autenticação (pode falhar).")
    return s


def parse_item_page(html: str) -> dict:
    """Extrai Qtd. Empenhada, Saldo e dados do fornecedor da página do item."""
    result = {
        "qtd_autorizada": None,
        "qtd_empenhada": None,
        "qtd_saldo": None,
        "qtd_homologada_1vig": None,
        "qtd_renovada_2vig": None,
        "fornecedor": "",
        "cnpj_fornecedor": "",
        "vlr_unitario": None,
        "vlr_negociado": None,
    }

    def clean(s):
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)).strip()

    # Qtd. Autorizada e Saldo (tabela unidades participantes)
    m = re.search(r"Qtd\.\s*autorizada.*?([\d,\.]+).*?Qtd\.\s*Saldo.*?([\d,\.]+)", html,
                  re.DOTALL | re.IGNORECASE)
    if m:
        result["qtd_autorizada"] = float(m.group(1).replace(",", "."))
        result["qtd_saldo"] = float(m.group(2).replace(",", "."))

    # Detalhamento de quantidades (modal)
    m2 = re.search(r"Quantidade Autorizada.*?([\d,\.]+).*?"
                   r"Quantidade Homologada.*?([\d,\.]+).*?"
                   r"Quantidade Renovada.*?([\d,\.]+).*?"
                   r"Quantidade Empenhada.*?([\d,\.]+)", html, re.DOTALL | re.IGNORECASE)
    if m2:
        result["qtd_autorizada"]     = float(m2.group(1).replace(",", "."))
        result["qtd_homologada_1vig"] = float(m2.group(2).replace(",", "."))
        result["qtd_renovada_2vig"]  = float(m2.group(3).replace(",", "."))
        result["qtd_empenhada"]      = float(m2.group(4).replace(",", "."))

    # Fornecedores homologados — linha com Qtd. Empenhada
    forn_block = re.search(r"Fornecedores\s*Homologados.*?</table>", html, re.DOTALL | re.IGNORECASE)
    if forn_block:
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", forn_block.group(0), re.DOTALL)
        for row in rows:
            cells = [clean(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.DOTALL)]
            if len(cells) >= 5:
                cnpj_nome = cells[0]
                # ex: "44.883.034/0001-47 - MARCELO SOUSA GONCALVES"
                cnpj_m = re.search(r"(\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2})", cnpj_nome)
                if cnpj_m:
                    result["cnpj_fornecedor"] = cnpj_m.group(1)
                    result["fornecedor"] = cnpj_nome.replace(cnpj_m.group(1), "").strip(" -")
                # Qtd. Homologada, Vlr. Unitário, Vlr. Negociado, Qtd. Empenhada
                try:
                    result["qtd_homologada_1vig"] = float(cells[1].replace(",", "."))
                    result["vlr_unitario"]  = float(cells[2].replace(",", "."))
                    result["vlr_negociado"] = float(cells[3].replace(",", "."))
                    result["qtd_empenhada"] = float(cells[4].replace(",", "."))
                except Exception:
                    pass

    return result


def fetch_all_items(session: requests.Session) -> list:
    """Busca os dados de todos os 241 itens."""

    # Primeiro: pegar a lista de itens para obter os IDs corretos
    print(f"\n→ Buscando lista de itens...")
    url_list = f"{BASE_URL}/compras/{COMPRA_ID}/itens"
    resp = session.get(url_list, timeout=30)

    if resp.status_code == 401 or "loginPortal" in resp.text:
        print("❌ Não autenticado! Forneça SESSION_COOKIE ou FIREFOX_COOKIES_DB.")
        return []

    print(f"  Lista: {resp.status_code} | {len(resp.text)} bytes")

    # Extrair IDs dos itens da página de lista
    item_ids = re.findall(r"/compras/\d+/itens/(\d+)/show", resp.text)
    item_ids = list(dict.fromkeys(item_ids))  # deduplicar mantendo ordem

    if not item_ids:
        print("  Nenhum ID encontrado na lista. Usando estimativa sequencial.")
        # Fallback: usar IDs sequenciais a partir de 6518846
        item_ids = [str(ITEM_ID_INICIO + i) for i in range(241)]

    print(f"  {len(item_ids)} itens encontrados.")

    results = []
    for idx, item_id in enumerate(item_ids):
        url_item = f"{BASE_URL}/compras/{COMPRA_ID}/itens/{item_id}/show"
        try:
            r = session.get(url_item, timeout=20)
            if r.status_code != 200:
                print(f"  Item {idx+1:3d} (ID {item_id}): HTTP {r.status_code}")
                results.append({"item_num": idx + 1, "item_id": item_id, "error": r.status_code})
                continue

            data = parse_item_page(r.text)
            data["item_num"] = idx + 1
            data["item_id"] = item_id
            results.append(data)

            emp = data.get("qtd_empenhada", "?")
            sal = data.get("qtd_saldo", "?")
            print(f"  Item {idx+1:3d} | Empenhada={emp:>8} | Saldo={sal:>8}")

        except Exception as e:
            print(f"  Item {idx+1:3d} ERRO: {e}")
            results.append({"item_num": idx + 1, "item_id": item_id, "error": str(e)})

        time.sleep(0.15)   # gentileza com o servidor

    return results


def build_xlsx(execucao: list):
    """Integra os dados de execução com os dados do PNCP e gera planilha final."""
    try:
        from openpyxl import load_workbook
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    except ImportError:
        print("openpyxl não instalado. Instale com: pip install openpyxl")
        return

    XLSX_BASE = "pregao_90028_2024_v2_execucao.xlsx"
    if not Path(XLSX_BASE).exists():
        print(f"Arquivo base '{XLSX_BASE}' não encontrado. Gere-o primeiro com o Claude.")
        return

    wb = load_workbook(XLSX_BASE)
    ws = wb["Itens Homologados"]

    # Mapa item_num → dados de execução
    exec_map = {d["item_num"]: d for d in execucao}
    FMT_BRL = "R$ #,##0.00"
    GREEN = "D6F0D6"; ORANGE = "FFF3CD"; RED_BG = "FAE0E0"

    def bdr():
        s = Side(style="thin", color="C0C8D8")
        return Border(left=s, right=s, top=s, bottom=s)

    for row_idx in range(4, ws.max_row):
        item_num = ws.cell(row_idx, 1).value
        if not isinstance(item_num, int):
            break
        d = exec_map.get(item_num, {})
        emp = d.get("qtd_empenhada")
        vlr_unit = d.get("vlr_unitario")
        bg = ws.cell(row_idx, 2).fill.start_color.rgb or "FFFFFF"

        # Col G — Qtd. Comprada
        c7 = ws.cell(row_idx, 7, emp if emp is not None else None)
        c7.font = Font(name="Arial", size=9, bold=emp is not None)
        c7.fill = PatternFill("solid", start_color=GREEN if emp else ORANGE)
        c7.alignment = Alignment(horizontal="center", vertical="center")
        c7.border = bdr()
        c7.number_format = "#,##0.00"

        # Col H — Vlr. Unit. Pago
        c8 = ws.cell(row_idx, 8, vlr_unit)
        c8.font = Font(name="Arial", size=9)
        c8.fill = PatternFill("solid", start_color=GREEN if vlr_unit else ORANGE)
        c8.alignment = Alignment(horizontal="right", vertical="center")
        c8.border = bdr()
        c8.number_format = FMT_BRL

        # Col I — Total Pago (fórmula)
        ws.cell(row_idx, 9, f"=G{row_idx}*H{row_idx}").number_format = FMT_BRL

    wb.save(OUTPUT_XLSX)
    print(f"\n✓ Planilha salva: {OUTPUT_XLSX}")


if __name__ == "__main__":
    print("=" * 60)
    print("  Scraper Pregão 90028/2024 — Contratos.gov.br")
    print("=" * 60)

    session = get_session()

    # Verificar autenticação
    test = session.get(f"{BASE_URL}/compras/{COMPRA_ID}/itens", timeout=20)
    if test.status_code == 401 or "loginPortal" in test.text:
        print("\n❌ SESSÃO INVÁLIDA. Siga as instruções no cabeçalho do script.")
        print("   Para pegar o cookie no Firefox:")
        print("   1. Acesse contratos.sistema.gov.br logado")
        print("   2. F12 → Storage → Cookies → contratos.sistema.gov.br")
        print("   3. Copie o valor de 'contratos_sistema_session'")
        print("   4. Cole na variável SESSION_COOKIE deste script")
        exit(1)

    print(f"\n✓ Autenticado. Iniciando coleta de {241} itens...\n")
    execucao = fetch_all_items(session)

    # Salvar JSON intermediário
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(execucao, f, ensure_ascii=False, indent=2)
    print(f"\n✓ JSON salvo: {OUTPUT_JSON}")

    # Estatísticas
    com_dado  = [d for d in execucao if d.get("qtd_empenhada") is not None]
    total_emp = sum(
        (d.get("qtd_empenhada") or 0) * (d.get("vlr_unitario") or 0) for d in com_dado
    )
    total_aut = sum(d.get("qtd_autorizada") or 0 for d in execucao)
    total_sal = sum(d.get("qtd_saldo") or 0 for d in execucao)

    print(f"\n{'─'*50}")
    print(f"  Itens com dado de execução : {len(com_dado)}/241")
    print(f"  Total qtd autorizada       : {total_aut:.0f}")
    print(f"  Total qtd saldo            : {total_sal:.0f}")
    print(f"  Total qtd empenhada        : {total_aut - total_sal:.0f}")
    print(f"  Valor total pago (est.)    : R$ {total_emp:,.2f}")
    print(f"{'─'*50}")

    # Gerar planilha final
    build_xlsx(execucao)
    print("\n✓ Concluído.")
