#!/usr/bin/env python3
"""
arp_coleta.py — Coleta completa de dados de execução de ARP
Uso: python3 arp_coleta.py --cnpj 00394502000144 --ano 2024 --seq 19174
              --compra-id 669924 --n-itens 241 --item-start 6518846
              [--cookie "eyJ..."]
"""

import argparse, json, re, time, urllib.request, urllib.error
from pathlib import Path

BASE_PNCP = 'https://pncp.gov.br'
BASE_CTR  = 'https://contratos.sistema.gov.br'


# ── PNCP ──────────────────────────────────────────────────────────────────────

def pncp_itens(cnpj, ano, seq):
    """Retorna todos os itens homologados da compra."""
    url = (f'{BASE_PNCP}/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}'
           f'/itens?pagina=1&tamanhoPagina=500')
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    return json.loads(urllib.request.urlopen(req, timeout=30).read())


def pncp_resultado(cnpj, ano, seq, num_item):
    """Retorna resultado (preço homologado) de um item."""
    url = (f'{BASE_PNCP}/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}'
           f'/itens/{num_item}/resultados')
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=15).read())
    except Exception:
        return []


def pncp_atas(cnpj, ano, seq):
    """Retorna todas as ATAs registradas."""
    url = (f'{BASE_PNCP}/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}'
           f'/atas?pagina=1&tamanhoPagina=50')
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        d = json.loads(urllib.request.urlopen(req, timeout=20).read())
        return d.get('data', d) if isinstance(d, dict) else d
    except Exception:
        return []


def coletar_pncp(cnpj, ano, seq):
    """Coleta completa do PNCP: itens + resultados."""
    print(f'→ PNCP: buscando itens ({cnpj}/{ano}/{seq})...')
    itens_raw = pncp_itens(cnpj, ano, seq)
    dados = []
    for item in itens_raw:
        num = item['numeroItem']
        row = {
            'item': num,
            'descricao': item.get('descricao', ''),
            'unidade': item.get('unidadeMedida', ''),
            'quantidade': item.get('quantidade', 0),
            'valor_estimado_unit': item.get('valorUnitarioEstimado', 0),
            'valor_estimado_total': item.get('valorTotal', 0),
            'situacao': item.get('situacaoCompraItemNome', ''),
            'tem_resultado': item.get('temResultado', False),
            'ncm': item.get('ncmNbsCodigo', '') or '',
            'fornecedor': '', 'cnpj_fornecedor': '',
            'valor_homologado_unit': None, 'valor_homologado_total': None,
            'qtd_homologada': None,
        }
        if item.get('temResultado'):
            res = pncp_resultado(cnpj, ano, seq, num)
            if res:
                r = res[0]
                row['fornecedor']           = r.get('nomeRazaoSocialFornecedor', '')
                row['cnpj_fornecedor']      = r.get('niFornecedor', '')
                row['valor_homologado_unit'] = r.get('valorUnitarioHomologado')
                row['qtd_homologada']       = r.get('quantidadeHomologada')
                vh = row['valor_homologado_unit'] or 0
                qh = row['qtd_homologada'] or 0
                row['valor_homologado_total'] = round(vh * qh, 2) if vh and qh else None
            time.sleep(0.05)
        dados.append(row)
        if num % 50 == 0:
            print(f'  {num}/{len(itens_raw)} itens...')
    print(f'  PNCP concluído: {len(dados)} itens.')
    return dados


# ── Contratos.gov.br ──────────────────────────────────────────────────────────

def clean(s):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', s)).strip()


def parse_item_contratos(html, item_num):
    """
    Extrai execução da página /show.
    ATENÇÃO: vlr_negociado_total = total da ATA (NÃO unitário).
    Usar vlr_unitario para calcular valor pago.
    """
    r = {
        'item_num': item_num,
        'cnpj_fornecedor': '', 'fornecedor': '',
        'qtd_autorizada': None, 'qtd_saldo': None,
        'qtd_homologada': None, 'vlr_unitario': None,
        'vlr_negociado_total': None, 'qtd_empenhada': None,
    }
    # Unidades Participantes
    ub = re.search(r'Unidades\s*Participantes.*?</table>', html, re.DOTALL | re.IGNORECASE)
    if ub:
        for row in re.findall(r'<tr[^>]*>(.*?)</tr>', ub.group(0), re.DOTALL):
            cells = [clean(c) for c in re.findall(r'<td[^>]*>(.*?)</td>', row, re.DOTALL)]
            if any('744030' in c or 'CMASM' in c.upper() for c in cells):
                nums = re.findall(r'([\d]+[,\.][\d]{5})', ' '.join(cells))
                if len(nums) >= 2:
                    r['qtd_autorizada'] = float(nums[0].replace(',', '.'))
                    r['qtd_saldo']      = float(nums[1].replace(',', '.'))
    # Fornecedores Homologados
    fb = re.search(r'Fornecedores\s*Homologados.*?</table>', html, re.DOTALL | re.IGNORECASE)
    if fb:
        for row in re.findall(r'<tr[^>]*>(.*?)</tr>', fb.group(0), re.DOTALL):
            cells = [clean(c) for c in re.findall(r'<td[^>]*>(.*?)</td>', row, re.DOTALL)]
            if len(cells) >= 5:
                cm = re.search(r'(\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2})', cells[0])
                if cm:
                    r['cnpj_fornecedor'] = cm.group(1)
                    r['fornecedor'] = re.sub(
                        r'\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\s*-?\s*', '', cells[0]
                    ).strip()
                    for i, key in enumerate(
                        ['qtd_homologada', 'vlr_unitario', 'vlr_negociado_total', 'qtd_empenhada'], 1
                    ):
                        try:
                            vs = re.sub(r'[^\d,\.]', '', cells[i])
                            r[key] = float(vs.replace(',', '.')) if vs else None
                        except Exception:
                            pass
    return r


def coletar_contratos(compra_id, item_id_start, n_itens, session_cookie):
    """Scrape item-a-item do Contratos.gov.br."""
    H = {
        'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64)',
        'Accept': 'text/html,*/*',
        'Cookie': f'contratosgovbr_session={session_cookie}',
        'Referer': f'{BASE_CTR}/compras/{compra_id}/itens',
    }
    results = []
    errors  = []
    for item_num in range(1, n_itens + 1):
        item_id = item_id_start + item_num - 1
        url = f'{BASE_CTR}/compras/{compra_id}/itens/{item_id}/show'
        sucesso = False
        for tentativa in range(3):
            try:
                req = urllib.request.Request(url, headers=H)
                res = urllib.request.urlopen(req, timeout=20)
                html = res.read().decode('utf-8', errors='replace')
                d = parse_item_contratos(html, item_num)
                results.append(d)
                sucesso = True
                break
            except urllib.error.HTTPError as e:
                if e.code == 500:
                    time.sleep(3)
                else:
                    raise
        if not sucesso:
            errors.append(item_num)
            results.append({
                'item_num': item_num, 'qtd_empenhada': None, 'qtd_saldo': None,
                'qtd_autorizada': None, 'vlr_unitario': None,
                'vlr_negociado_total': None, 'fornecedor': 'ERRO_500',
                'cnpj_fornecedor': '', 'qtd_homologada': None,
            })
        if item_num % 25 == 0:
            print(f'  {item_num}/{n_itens}...')
        time.sleep(0.10)
    if errors:
        print(f'  ⚠ Erros 500 (sem dado): itens {errors}')
    print(f'  Contratos.gov.br concluído: {len(results)} itens.')
    return results


# ── Totais ────────────────────────────────────────────────────────────────────

def calcular_kpis(pncp_data, exec_data):
    exec_map = {d['item_num']: d for d in exec_data}
    total_hom = sum(d.get('valor_homologado_total') or 0 for d in pncp_data)
    total_est = sum(d.get('valor_estimado_total')   or 0 for d in pncp_data)
    total_pago = sum(
        (exec_map.get(d['item'], {}).get('qtd_empenhada') or 0) *
        (exec_map.get(d['item'], {}).get('vlr_unitario')  or 0)
        for d in pncp_data
    )
    total_qtd_aut = sum(e.get('qtd_autorizada') or 0 for e in exec_data)
    total_qtd_emp = sum(e.get('qtd_empenhada')  or 0 for e in exec_data)
    return {
        'valor_estimado':    total_est,
        'valor_homologado':  total_hom,
        'valor_pago':        total_pago,
        'saldo':             total_hom - total_pago,
        'exec_financeira':   total_pago / total_hom  if total_hom  else 0,
        'exec_fisica':       total_qtd_emp / total_qtd_aut if total_qtd_aut else 0,
        'qtd_autorizada':    total_qtd_aut,
        'qtd_empenhada':     total_qtd_emp,
        'qtd_saldo':         sum(e.get('qtd_saldo') or 0 for e in exec_data),
        'economia_pct':      (total_est - total_hom) / total_est if total_est else 0,
    }


# ── CLI ───────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--cnpj',       default='00394502000144')
    ap.add_argument('--ano',        default='2024')
    ap.add_argument('--seq',        default='19174')
    ap.add_argument('--compra-id',  type=int, default=669924)
    ap.add_argument('--n-itens',    type=int, default=241)
    ap.add_argument('--item-start', type=int, default=6518846)
    ap.add_argument('--cookie',     default='')
    ap.add_argument('--out',        default='arp_execucao.json')
    args = ap.parse_args()

    pncp_data = coletar_pncp(args.cnpj, args.ano, args.seq)

    exec_data = []
    if args.cookie:
        exec_data = coletar_contratos(
            args.compra_id, args.item_start, args.n_itens, args.cookie
        )
    else:
        print('⚠ Cookie não fornecido. Dados de execução não coletados.')

    kpis = calcular_kpis(pncp_data, exec_data) if exec_data else {}

    output = {
        'pncp': pncp_data,
        'execucao': exec_data,
        'kpis': kpis,
    }
    Path(args.out).write_text(json.dumps(output, ensure_ascii=False, indent=2))
    print(f'\n✓ Salvo: {args.out}')

    if kpis:
        print(f'\nKPIs:')
        print(f'  Homologado: R$ {kpis["valor_homologado"]:,.2f}')
        print(f'  Pago:       R$ {kpis["valor_pago"]:,.2f}  ({kpis["exec_financeira"]*100:.1f}%)')
        print(f'  Saldo:      R$ {kpis["saldo"]:,.2f}')
        print(f'  Exec. física: {kpis["exec_fisica"]*100:.1f}%')
