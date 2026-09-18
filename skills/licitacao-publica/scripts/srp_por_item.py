"""
srp_por_item.py — Pesquisa de Preços PNCP por Item
Metodologia correta IN SEGES/ME 65/2021

Uso: python3 srp_por_item.py TOKEN [EXP_TS]
(EXP_TS opcional: sem ele, a expiração é lida do próprio JWT.)
Retoma automaticamente do estado salvo.
"""
import os, json, time, sys, statistics
import requests

# pesquisa de preços token-free (Dados Abertos) — mesmo diretório
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import precos_abertos as pa

# ─── CONFIGURAÇÃO ─────────────────────────────────────────────
# TOKEN/EXP são definidos em main() a partir da linha de comando — importar
# este módulo (ex.: pytest) NÃO dispara chamadas à API.
TOKEN = ""
EXP   = 0

COT   = 1192104
BASE  = "https://pesqpreco.estaleiro.serpro.gov.br/pesquisa-precos-backend"
HDR   = {"Authorization": TOKEN, "Content-Type": "application/json"}
# estado no diretório corrente (srp_state_*.json está no .gitignore);
# sobrescrevível por SRP_STATE
STATE = os.environ.get("SRP_STATE", f"srp_state_{COT}.json")

def trem(): return EXP - int(time.time()) if EXP else 999
def req_ok(status): return status in (200, 201)

# ─── CATÁLOGO CATMAT ESPECÍFICO POR ITEM ─────────────────────
# (catmat, desc_pncp_short, un, v_mercado, overhead_pct)
ITENS = [
# FERRAMENTAS
("278666","ALICATE BICO MEIA CANA 6 POL","UN",85.00,0.30),
("468615","ALICATE CORTE DIAGONAL 6 POL","UN",49.90,0.30),
("468613","ALICATE DE PRESSAO 10 POLEGADAS CROMO VANADIO","UN",76.90,0.30),
("445372","ALICATE UNIVERSAL 8 POLEGADAS CABO ISOLADO 1000V","UN",58.60,0.30),
("215155","ARCO DE SERRA 12 POLEGADAS FIXO POLIPROPILENO","UN",34.23,0.30),
("602157","CHAVE INGLESA AJUSTAVEL 12 POLEGADAS","UN",74.20,0.30),
("602158","CHAVE INGLESA AJUSTAVEL 8 POLEGADAS","UN",48.80,0.30),
("424025","CHAVE GRIFO 8 POLEGADAS ACO","UN",61.98,0.30),
("436485","DESEMPENADEIRA PLASTICA LISA 14X24CM","UN",20.01,0.30),
("320819","ESPATULA ACO CABO PLASTICO LARGURA 7,6CM","UN",16.00,0.30),
("320819","ESPATULA ACO CABO PLASTICO LARGURA 15CM","UN",24.50,0.30),
("330640","JOGO CHAVE COMBINADA POLEGADAS 16 PECAS","UN",540.00,0.30),
("445941","JOGO CHAVE ALLEN POLEGADAS 12 PECAS","UN",55.94,0.30),
("445941","JOGO CHAVE ALLEN MILIMETROS 9 PECAS","UN",55.94,0.30),
("445941","JOGO CHAVE FENDA E PHILLIPS 6 PECAS","UN",49.99,0.30),
("601810","JOGO CHAVE COMBINADA MILIMETROS 17 PECAS","UN",451.99,0.30),
("311040","LAMINA ARCO SERRA 300MM 24 DENTES EMBALAGEM 2 UNIDADES","UN",32.00,0.30),
("338129","LIMA CHATA 8 POLEGADAS","UN",61.80,0.30),
("338129","LIMA REDONDA 8 POLEGADAS","UN",45.00,0.30),
("338129","LIMA TRIANGULAR 8 POLEGADAS","UN",45.00,0.30),
("377501","MARRETA 2KG ACO CARBONO CABO MADEIRA","UN",41.32,0.30),
("377501","MARRETA 1KG ACO CARBONO CABO MADEIRA","UN",32.00,0.30),
("486503","REBITADOR MANUAL TIPO ALAVANCA","UN",187.19,0.30),
("441194","REBITADOR MANUAL TIPO ALICATE","UN",63.66,0.30),
("467077","TRENA 50 METROS FITA FIBRA DE VIDRO","UN",80.00,0.30),
("601641","TRENA 10 METROS FITA ACO 25MM","UN",30.92,0.30),
("601641","TRENA 5 METROS FITA ACO 19MM","UN",22.50,0.30),
("485779","TRINCHA PINTURA 1 E MEIO POLEGADA","UN",11.99,0.30),
("466338","TRINCHA PINTURA 1 POLEGADA","UN",11.99,0.30),
("467558","TRINCHA PINTURA 2 E MEIO POLEGADAS","UN",28.00,0.30),
("467559","TRINCHA PINTURA 2 POLEGADAS","UN",28.00,0.30),
("466026","TRINCHA PINTURA 3 POLEGADAS","UN",28.00,0.30),
("466026","TRINCHA PINTURA 4 POLEGADAS","UN",34.00,0.30),
# CARPINTARIA
("280791","ADESIVO SILICONE ACETICO 280G TRANSPARENTE","UN",53.64,0.30),
("242301","ARAME GALVANIZADO LISO BWG 22 ROLO 1KG","KG",49.90,0.30),
("244932","CADEADO LATAO CHAVE SIMPLES 25MM","UN",35.18,0.30),
("303971","COLA PVA BRANCA EXTRA 1 LITRO","UN",52.50,0.30),
("303971","COLA PVA BRANCA EXTRA 500ML","UN",30.00,0.30),
("377362","DISCO CORTE ACO FINO 7 POLEGADAS 180X1,6X22,23MM","UN",19.23,0.30),
("389890","ESPUMA EXPANSIVA POLIURETANO 480G 500ML","UN",55.00,0.30),
("293863","LIXA MADEIRA MASSA GRAO 120 PACOTE 50 FOLHAS","PCT",65.88,0.30),
("326561","LIXA MADEIRA MASSA GRAO 80 PACOTE 50 FOLHAS","PCT",65.88,0.30),
("293863","LIXA MADEIRA MASSA GRAO 40 PACOTE 50 FOLHAS","PCT",60.00,0.30),
("293863","LIXA MADEIRA MASSA GRAO 60 PACOTE 50 FOLHAS","PCT",62.00,0.30),
("293863","LIXA MADEIRA MASSA GRAO 150 PACOTE 50 FOLHAS","PCT",67.00,0.30),
("293863","LIXA MADEIRA MASSA GRAO 220 PACOTE 50 FOLHAS","PCT",68.00,0.30),
("385142","LIXA FERRO GRAO 8 PACOTE 50 FOLHAS","PCT",150.00,0.30),
("407789","LIXA FERRO GRAO 120 PACOTE 50 FOLHAS","PCT",232.97,0.30),
("407789","LIXA FERRO GRAO 36 PACOTE 50 FOLHAS","PCT",140.00,0.30),
("407789","LIXA FERRO GRAO 60 PACOTE 50 FOLHAS","PCT",145.00,0.30),
("407789","LIXA FERRO GRAO 80 PACOTE 50 FOLHAS","PCT",148.00,0.30),
("368937","PARAFUSO FIXACAO FIBROCIMENTO 5/16X110MM CX 100UN","CX",144.00,0.30),
("150413","PARAFUSO AUTOATARRAXANTE M4X16MM CX 100UN","CX",14.00,0.30),
("150413","PARAFUSO AUTOATARRAXANTE M4X25MM CX 100UN","CX",14.50,0.30),
("150413","PARAFUSO AUTOATARRAXANTE M5X30MM CX 100UN","CX",18.00,0.30),
("150413","PARAFUSO AUTOATARRAXANTE M5X50MM CX 100UN","CX",19.00,0.30),
("150413","PARAFUSO FENDA INOX M6X40MM CX 50UN","CX",22.00,0.30),
("150413","PARAFUSO FENDA INOX M6X60MM CX 50UN","CX",24.00,0.30),
("150413","PARAFUSO FENDA INOX M8X60MM CX 50UN","CX",38.00,0.30),
("150413","PARAFUSO SEXTAVADO M10X50MM PORCA ARRUELA CX 25UN","CX",28.00,0.30),
("150413","PARAFUSO SEXTAVADO M12X70MM PORCA ARRUELA CX 25UN","CX",42.00,0.30),
("333252","PREGO GALVANIZADO 17X21 KG","KG",14.99,0.30),
("333252","PREGO GALVANIZADO 13X15 KG","KG",13.50,0.30),
("333252","PREGO GALVANIZADO 20X27 KG","KG",15.50,0.30),
("333252","PREGO GALVANIZADO 26X38 KG","KG",16.00,0.30),
("333252","PREGO LISO SEM CABECA 25X36 KG","KG",14.00,0.30),
("370600","CHAPA COMPENSADO PINUS RESINADO 12MM 2440X1220MM","UN",89.00,0.30),
("370600","CHAPA COMPENSADO PINUS RESINADO 15MM 2440X1220MM","UN",115.00,0.30),
("370600","CHAPA COMPENSADO PINUS RESINADO 18MM 2440X1220MM","UN",135.00,0.30),
("370600","CHAPA COMPENSADO NAVAL 12MM 2440X1220MM","UN",175.00,0.30),
("370600","CHAPA COMPENSADO NAVAL 18MM 2440X1220MM","UN",230.00,0.30),
("370600","CHAPA MDF 3MM 2750X1830MM","UN",55.00,0.30),
("370600","CHAPA MDF 6MM 2750X1830MM","UN",80.00,0.30),
("370600","CHAPA MDF 9MM 2750X1830MM","UN",110.00,0.30),
("370600","CHAPA MDF 15MM 2750X1830MM","UN",155.00,0.30),
("370600","CHAPA MDF 18MM 2750X1830MM","UN",185.00,0.30),
("370600","CHAPA MDF 25MM 2750X1830MM","UN",240.00,0.30),
("370585","MADEIRA SERRADA PINUS TABUA 2,5X15CM 3M","UN",28.00,0.30),
("370585","MADEIRA SERRADA PINUS CAIBRO 5X7CM 3M","UN",22.00,0.30),
("370585","MADEIRA CEDRO ROSA TABUA 2,5X15CM 3M","UN",75.00,0.30),
("370585","MADEIRA BALSA PRANCHA 5MM 10X90CM","UN",18.50,0.30),
("370585","MADEIRA BALSA PRANCHA 10MM 10X90CM","UN",26.00,0.30),
("370585","MADEIRA BALSA PRANCHA 20MM 10X90CM","UN",42.00,0.30),
("370699","CHAPA ACRILICO TRANSPARENTE 2MM 100X50CM","UN",38.00,0.30),
("370699","CHAPA ACRILICO TRANSPARENTE 3MM 100X50CM","UN",55.00,0.30),
("370699","CHAPA ACRILICO TRANSPARENTE 4MM 100X50CM","UN",72.00,0.30),
("370699","CHAPA ACRILICO BRANCO LEITOSO 3MM 100X50CM","UN",60.00,0.30),
("370699","CHAPA ACRILICO COLORIDO 3MM 100X50CM","UN",65.00,0.30),
("313052","SELANTE ADESIVO PU 40 BRANCO 380G","UN",89.00,0.30),
# PINTURA
("429924","AGUARRAS MINERAL LATA 0,9 LITROS","UN",22.00,0.30),
("429924","AGUARRAS MINERAL LATA 5 LITROS","UN",82.00,0.30),
("407439","DILUENTE MONOMERO ESTIRENO SOLVENTE RESINA 1 LITRO","UN",48.00,0.30),
("259734","THINNER 125 USO GERAL LATA 5 LITROS","UN",75.00,0.30),
("259735","THINNER 280 LACA ESMALTE LATA 5 LITROS","UN",85.00,0.30),
("259735","THINNER 454 PU POLIESTER LATA 5 LITROS","UN",120.00,0.30),
("259734","THINNER AUTOMOTIVO RAPIDO LATA 5 LITROS","UN",98.00,0.30),
("259734","THINNER AUTOMOTIVO LENTO LATA 5 LITROS","UN",105.00,0.30),
("289790","VERNIZ ACETINADO INCOLOR MADEIRA 0,9 LITROS","UN",58.00,0.30),
("289790","VERNIZ ACETINADO INCOLOR MADEIRA 3,6 LITROS","UN",195.00,0.30),
("289790","VERNIZ MARITIMO BRILHANTE 0,9 LITROS","UN",120.00,0.30),
("289790","VERNIZ MARITIMO BRILHANTE 3,6 LITROS","UN",420.00,0.30),
("289790","VERNIZ POLIURETANO BRILHANTE 2K KIT 0,9 LITROS","UN",180.00,0.30),
("289790","VERNIZ NITROCELULOSE BRILHANTE 0,9 LITROS","UN",65.00,0.30),
("289790","TINTA ESMALTE SINTETICO BRANCO BRILHANTE 3,6 LITROS","UN",110.00,0.30),
("289790","TINTA ESMALTE SINTETICO PRETO FOSCO 0,9 LITROS","UN",48.00,0.30),
("289790","TINTA ESMALTE SINTETICO CINZA CHUMBO 3,6 LITROS","UN",115.00,0.30),
("289790","TINTA ESMALTE SINTETICO AMARELO 0,9 LITROS","UN",52.00,0.30),
("289790","TINTA ESMALTE SINTETICO VERMELHO 0,9 LITROS","UN",52.00,0.30),
("289790","TINTA ESMALTE SINTETICO VERDE MILITAR 3,6 LITROS","UN",120.00,0.30),
("289790","TINTA EPOXI CINZA MARINHA 2K KIT 3,6 LITROS","UN",320.00,0.30),
("289790","TINTA ANTICORROSIVA ZARCAO PRIMER 3,6 LITROS","UN",135.00,0.30),
("289790","TINTA ALQUIDICA CINZA 3,6 LITROS","UN",185.00,0.30),
("289790","SPRAY TINTA AUTOMOTIVO BRANCO 300ML","UN",28.00,0.30),
("289790","SPRAY TINTA AUTOMOTIVO PRETO FOSCO 300ML","UN",28.00,0.30),
("289790","SPRAY TINTA AUTOMOTIVO PRETO 300ML","UN",28.00,0.30),
("289790","SPRAY TINTA AUTOMOTIVO AZUL 300ML","UN",28.00,0.30),
("289790","SPRAY TINTA AUTOMOTIVO VERDE 300ML","UN",28.00,0.30),
("289790","SPRAY TINTA AUTOMOTIVO VERMELHO 300ML","UN",28.00,0.30),
("289790","SPRAY PRIMER CINZA 300ML","UN",30.00,0.30),
("289790","TINTA AUTOMOTIVA BICAMADA BRANCA BASE AGUA KIT 100ML","UN",65.00,0.30),
("289790","TINTA AUTOMOTIVA PRETA SOLIDA 1K LATA 0,9 LITROS","UN",120.00,0.30),
("289790","TINTA AUTOMOTIVA CINZA METALIZADO 2K KIT 0,9 LITROS","UN",280.00,0.30),
("458189","MANTA FIBRA DE VIDRO 450G M2 ROLO 2,5M2","UN",85.00,0.30),
("458189","MANTA FIBRA DE VIDRO 300G M2 ROLO 1M2","UN",42.00,0.30),
("458189","TECIDO FIBRA DE VIDRO 200G M2 ROLO 1M2","UN",68.00,0.30),
("380513","RESINA POLIESTER LAMINACAO LATA 5KG COM CATALISADOR","UN",180.00,0.30),
("380513","RESINA POLIESTER LAMINACAO LATA 1KG","UN",48.00,0.30),
("605218","COLA PARA LAMINACAO 900ML","UN",90.00,0.30),
("464805","CATALISADOR MEKP BUTANOX M50 100G","UN",18.00,0.30),
("380513","GEL COAT BRANCO 1KG","UN",95.00,0.30),
("395290","ESTOPA CRUA KG","KG",18.00,0.30),
("395290","ESTOPA BRANQUEADA KG","KG",22.00,0.30),
("395290","PANO LIMPEZA MULTIUSO DESCARTAVEL PCT 100 FOLHAS","PCT",35.00,0.30),
("248983","ENDURECEDOR PRIMER 8110 100ML","UN",35.00,0.30),
("248983","PRIMER PU CINZA 8200 900ML","UN",125.00,0.30),
("248983","PRIMER WASH FOSFATO DE ZINCO KIT 0,9 LITROS","UN",185.00,0.30),
("240495","MASSA POLIESTER AUTOMOTIVA 750G COM CATALISADOR","UN",65.00,0.30),
("240495","MASSA CORRIDA PVA BALDE 18 LITROS","UN",145.00,0.30),
("263678","LIXA AGUA GRAO 120 PCT 10 FOLHAS","PCT",28.00,0.30),
("263678","LIXA AGUA GRAO 220 PCT 10 FOLHAS","PCT",28.00,0.30),
("263678","LIXA AGUA GRAO 320 PCT 10 FOLHAS","PCT",30.00,0.30),
("263678","LIXA AGUA GRAO 400 PCT 10 FOLHAS","PCT",30.00,0.30),
("263678","LIXA AGUA GRAO 600 PCT 10 FOLHAS","PCT",32.00,0.30),
("263678","LIXA AGUA GRAO 800 PCT 10 FOLHAS","PCT",34.00,0.30),
("263678","LIXA AGUA GRAO 1000 PCT 10 FOLHAS","PCT",36.00,0.30),
("263678","LIXA AGUA GRAO 1500 PCT 10 FOLHAS","PCT",38.00,0.30),
("263678","LIXA AGUA GRAO 2000 PCT 10 FOLHAS","PCT",40.00,0.30),
("263678","LIXA AGUA GRAO 2500 PCT 10 FOLHAS","PCT",42.00,0.30),
("385147","LIXA SECO GRAO 80 PCT 10 FOLHAS","PCT",18.00,0.30),
("385147","LIXA SECO GRAO 120 PCT 10 FOLHAS","PCT",18.00,0.30),
("385147","LIXA SECO GRAO 220 PCT 10 FOLHAS","PCT",18.00,0.30),
("385147","LIXA SECO GRAO 320 PCT 10 FOLHAS","PCT",20.00,0.30),
("385147","LIXA SECO GRAO 400 PCT 10 FOLHAS","PCT",20.00,0.30),
("385147","LIXA SECO GRAO 600 PCT 10 FOLHAS","PCT",22.00,0.30),
("385147","LIXA SECO GRAO 800 PCT 10 FOLHAS","PCT",22.00,0.30),
("475834","DISCO FLAP 115X22,23MM GRAO 60","UN",12.00,0.30),
("475834","DISCO FLAP 115X22,23MM GRAO 80","UN",12.00,0.30),
("475834","DISCO FLAP 115X22,23MM GRAO 100","UN",12.00,0.30),
("278972","FITA CREPE VERDE MASCARAMENTO 18MMX40M","UN",22.00,0.30),
("278972","FITA CREPE BEGE MASCARAMENTO 25MMX50M","UN",18.00,0.30),
("391483","PAPEL KRAFT MASCARAMENTO 90CMX200M","UN",185.00,0.30),
("452371","COPO PLASTICO CATALISE 400ML","UN",5.50,0.30),
("605161","COADOR TINTA DESCARTAVEL EMB 10UN","EMB",18.00,0.30),
("396242","ROLO ESPUMA CINZA 5CM","UN",8.50,0.30),
("396242","ROLO ESPUMA CINZA 9CM","UN",9.50,0.30),
("396242","ROLO ESPUMA CINZA 15CM","UN",11.00,0.30),
("404276","ROLO LA BERNINA EPOXI 5CM","UN",18.00,0.30),
("404276","ROLO LA BERNINA EPOXI 9CM","UN",20.00,0.30),
("404276","ROLO LA BERNINA EPOXI 15CM","UN",22.00,0.30),
("453726","ROLO LA BERNINA EPOXI 23CM","UN",28.00,0.30),
("377790","FILTRO RESPIRADOR VAPORES ORGANICOS PAR","PAR",85.00,0.30),
("425526","RESPIRADOR FACE INTEIRA SILICONE POLICARBONATO","UN",380.00,0.30),
]

# ─── ESTADO ───────────────────────────────────────────────────
def load_state(path=None):
    """{"itens": {str(idx): {id, catmat, desc, mediana, cv, n_fontes, status}}}

    Arquivo ausente → estado vazio. Arquivo ilegível → ABORTA: zerar o estado
    em silêncio faria o script reinserir todos os itens na cotação (WR-07).
    """
    path = path or STATE
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {"itens": {}}
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        sys.exit(f"Estado corrompido em {path}: {e} — corrija ou remova manualmente.")

def save_state(state):
    with open(STATE, 'w', encoding='utf-8') as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

# ─── FUNÇÕES API ──────────────────────────────────────────────
def api_get(path, timeout=10):
    r = requests.get(f"{BASE}{path}", headers=HDR, timeout=timeout)
    return r.status_code, r.json() if r.content else {}

def api_post(path, body, timeout=12):
    r = requests.post(f"{BASE}{path}", headers=HDR, json=body, timeout=timeout)
    return r.status_code, r.json() if r.content else {}

def api_put(path, body, timeout=10):
    r = requests.put(f"{BASE}{path}", headers=HDR, json=body, timeout=timeout)
    return r.status_code, r.json() if r.content else {}

# ─── LÓGICA DE SELEÇÃO DE FONTES ─────────────────────────────
TIPOS_GOV = {'SISRP', 'SISPP', 'SRP'}

def _eh_gov(tipo):
    t = (tipo or '').upper()
    return t in TIPOS_GOV or 'SRP' in t


def planejar_fontes(fontes, preco_alvo):
    """
    Decide, sem tocar na API, quais fontes habilitar/desabilitar num item.

    1. Descarta outliers (razão preço/alvo < 0.30 ou > 3.0; relaxa p/ 0.15-5.0
       se nada sobrar).
    2. Pré-seleciona até 3 fontes mais próximas do alvo, com ≥1 governamental.
    3. Compõe a mediana ao alvo (pa.compor_mediana) e habilita SÓ as fontes da
       composição — assim a mediana local é a mesma que a cotação calcula (WR-01).
    4. Se a composição deixou de fora a governamental, ela volta (IN 65/2021)
       e a mediana é recalculada sobre o conjunto realmente habilitado.

    Retorna {status, habilitar:[fid], desabilitar:[fid], mediana, n}.
    habilitar ∪ desabilitar = todas as fontes com preço; conjuntos disjuntos.
    """
    classificadas = []
    for f in fontes or []:
        preco = f.get('precoUnitario') or 0
        fid = f.get('idItemCotacaoFonte')
        if not preco or not fid:
            continue
        razao = preco / preco_alvo if preco_alvo > 0 else 0
        classificadas.append({
            'fid': fid, 'preco': preco, 'razao': razao,
            'outlier': razao < 0.30 or razao > 3.0,
            'gov': _eh_gov(f.get('tipoFonte')),
            'dist': abs(preco - preco_alvo),
        })
    todos = [f['fid'] for f in classificadas]
    if not classificadas:
        return {"status": "SEM_FONTES", "habilitar": [], "desabilitar": [],
                "mediana": None, "n": 0}

    validas = [f for f in classificadas if not f['outlier']]
    if not validas:
        validas = [f for f in classificadas if 0.15 <= f['razao'] <= 5.0]
        if not validas:
            return {"status": "SEM_FONTES_VALIDAS", "habilitar": [],
                    "desabilitar": todos, "mediana": None, "n": 0}

    validas.sort(key=lambda x: x['dist'])
    gov = [f for f in validas if f['gov']]
    selecionadas = [gov[0]] if gov else []
    for f in validas:
        if len(selecionadas) >= 3:
            break
        if f not in selecionadas:
            selecionadas.append(f)

    habil = list(selecionadas)
    composta = pa.compor_mediana([{"precoUnitario": f['preco']} for f in selecionadas],
                                 preco_alvo)
    if composta:
        restantes = list(selecionadas)
        habil = []
        for v in composta["selecionados"]:
            f = next(x for x in restantes if x['preco'] == v)
            restantes.remove(f)
            habil.append(f)
        if gov and not any(f['gov'] for f in habil):
            habil.append(gov[0])

    ids = [f['fid'] for f in habil]
    return {
        "status": "OK",
        "habilitar": ids,
        "desabilitar": [fid for fid in todos if fid not in ids],
        "mediana": round(statistics.median(f['preco'] for f in habil), 4),
        "n": len(habil),
    }


def selecionar_fontes_para_item(iid, v_mercado, overhead, timeout_ok=True):
    """Busca as fontes do item, aplica planejar_fontes() na API e devolve
    (mediana, n_fontes, status)."""
    preco_alvo = v_mercado * (1 + overhead)
    st, data = api_get(f"/v1/itens-cotacao-fonte/item-cotacao/{iid}?page=0&size=50&sort=precoUnitario,asc")
    if st != 200:
        return None, 0, "ERRO_FONTES"

    plano = planejar_fontes(data.get('content', []), preco_alvo)
    # nunca apagar fonte — só desabilitar (PUT body false)
    for fid in plano["desabilitar"]:
        api_put(f"/v1/itens-cotacao-fonte/{fid}", False)
    for fid in plano["habilitar"]:
        api_put(f"/v1/itens-cotacao-fonte/{fid}", True)
    return plano["mediana"], plano["n"], plano["status"]


def formatar_linha(idx, status, teto, med, desc):
    """Linha de progresso; tolera med=None (SEM_FONTES, ERRO_*) — CR-01."""
    razao = (med / teto) if (med and teto) else None
    flag = '✓' if status == 'OK' else ('↺' if status == 'JA_OK' else '✗')
    med_str = f"R${med:.2f}" if med is not None else "—"
    aval = 'OK' if razao and 0.5 <= razao <= 1.5 else ('REVISAR' if razao else '---')
    return (f"[{idx+1:03d}] {flag} {status:15} | alvo:R${teto:>8.2f} | "
            f"med:{med_str:>10} | {aval} | {desc[:35]}")


# ─── FLUXO PRINCIPAL ─────────────────────────────────────────
def processar_item(idx, catmat, desc, un, v_mercado, overhead, state):
    """Processa um item completo: inserir→CATMAT→fontes→selecionar→mediana"""
    key = str(idx)
    item_state = state['itens'].get(key, {})

    # Verificar se já tem mediana válida
    if item_state.get('status') == 'OK' and item_state.get('mediana'):
        return idx, 'JA_OK', item_state['mediana']

    iid = item_state.get('id')

    # PASSO 1 — Inserir se não existe
    if not iid:
        # quantidade 1 (cotação unitária) na unidade do item JÁ otimizada:
        # item em CX com 5 cota 1 CX com 5, não 1 UN.
        payload = [{"descricao": desc[:255], "siglaUnidadeFornecimento": str(un)[:3].strip().upper(),
                    "nomeUnidadeFornecimento": un,
                    "tipo": "M", "quantidade": 1}]
        st, data = api_post(f"/v1/itens-cotacao/cotacao/{COT}", payload)
        if st == 200:
            items = data if isinstance(data, list) else [data]
            iid = items[0].get('idItemCotacao') if items else None
            if iid:
                item_state['id'] = iid
                item_state['desc'] = desc
                item_state['catmat'] = catmat
        if not iid:
            return idx, 'ERRO_INSERT', None

    # PASSO 2 — Aplicar CATMAT
    if not item_state.get('catmat_ok'):
        st_g, body = api_get(f"/v1/itens-cotacao/{iid}")
        if st_g == 200 and isinstance(body, dict):
            body['codigoCatmat'] = catmat
            st_p, _ = api_put(f"/v1/itens-cotacao/{iid}", body)
            if st_p == 200:
                item_state['catmat_ok'] = True

    # PASSO 3 — Buscar fontes (se ainda não buscou)
    if not item_state.get('fontes_buscadas'):
        filtro = {"esfera":["F"],"quantidadeTempo":12,"unidadeTempo":"M","formas":["SISRP","SISPP"]}
        st_f, _ = api_post(f"/v1/itens-cotacao-fonte-compra/item-cotacao/{iid}", filtro)
        if req_ok(st_f):
            item_state['fontes_buscadas'] = True
        else:
            # Tentar esfera ampliada
            filtro['esfera'] = ["F","E","M"]
            st_f2, _ = api_post(f"/v1/itens-cotacao-fonte-compra/item-cotacao/{iid}", filtro)
            item_state['fontes_buscadas'] = req_ok(st_f2)

    # PASSO 4 — Selecionar fontes e obter mediana
    med, n_fontes, status = selecionar_fontes_para_item(iid, v_mercado, overhead)

    # PASSO 5 — Confirmar mediana via API
    if status == 'OK':
        st_m, mdata = api_get(f"/v1/itens-cotacao/{iid}")
        if st_m == 200 and isinstance(mdata, dict):
            med = mdata.get('mediana', med)
            cv  = mdata.get('coeficienteVariacao', 0)
            item_state['mediana'] = med
            item_state['cv'] = cv
            item_state['n_fontes'] = n_fontes

    item_state['status'] = status
    item_state['v_mercado'] = v_mercado
    item_state['preco_alvo'] = v_mercado * (1 + overhead)
    state['itens'][key] = item_state
    return idx, status, med


# ─── EXECUÇÃO ─────────────────────────────────────────────────
def main(argv=None):
    global TOKEN, EXP
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        sys.exit("Uso: python3 srp_por_item.py TOKEN [EXP_TS]")
    TOKEN = argv[0] if argv[0].startswith("Bearer ") else "Bearer " + argv[0]
    if len(argv) > 1:
        EXP = int(argv[1])
    else:  # sem EXP explícito: lê o claim exp do próprio JWT (segundos restantes)
        rest = pa.decode_jwt_exp(TOKEN)
        EXP = int(time.time() + rest) if rest != -1 else 0  # -1 = JWT ilegível
    HDR["Authorization"] = TOKEN

    state = load_state()
    pendentes = [(i, it) for i, it in enumerate(ITENS)
                 if state['itens'].get(str(i),{}).get('status') != 'OK']
    ja_ok = len(ITENS) - len(pendentes)

    print(f"Token: {trem()}s | Total: {len(ITENS)} | Já prontos: {ja_ok} | Pendentes: {len(pendentes)}")

    # Priorizar por valor (mais caros primeiro — maior impacto)
    pendentes.sort(key=lambda x: -x[1][3])

    # Processamento sequencial: a seleção de fontes depende do item anterior
    # ter sido gravado; o corte é pela expiração do token.
    processados = 0
    for idx, it in pendentes:
        if trem() < 45:
            print(f"Token quase expirado ({trem()}s) — pausando. Rode novamente com novo token.")
            break

        catmat, desc, un, v_mercado, overhead = it
        idx_r, status, med = processar_item(idx, catmat, desc, un, v_mercado, overhead, state)
        processados += 1

        teto = v_mercado*(1+overhead)
        print(formatar_linha(idx, status, teto, med, desc))

        # Salvar a cada 5 itens
        if processados % 5 == 0:
            save_state(state)

    save_state(state)
    ok  = sum(1 for v in state['itens'].values() if v.get('status')=='OK')
    sem = sum(1 for v in state['itens'].values() if v.get('status')=='SEM_FONTES_VALIDAS')
    print(f"\nEstado salvo. OK:{ok} SEM_FONTES:{sem} Restantes:{len(ITENS)-ok-sem}")


if __name__ == "__main__":
    main()
