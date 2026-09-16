#!/usr/bin/env python3
"""
Pesquisa de Preços — Cotação 1246762 — CMASM / UASG 744030
Carpintaria e Pintura — DME — 28/05/2026

FLUXO POR ITEM:
  1. POST /v1/itens-cotacao/cotacao/1246762   → cria item, obtém idItemCotacao
  2. GET + PUT /v1/itens-cotacao/{id}/{catmat}/M  → aplica CATMAT
  3. POST /v1/itens-cotacao-fonte-compra/{id}  → dispara busca preços compras.gov
  4. GET /v1/itens-cotacao/{id}               → coleta mediana

AUTH: Authorization: Bearer <TOKEN>  +  Cookie: _ga=...
(o proxy bloqueia Bearer sozinho; cookie _ga desbloqueia)

USO:
  1. Abra pesqpreco.estaleiro.serpro.gov.br → cotação 1246762
  2. F12 → Network → copie o Bearer token (qualquer request autenticado)
  3. SERPRO_TOKEN='Bearer ...' python3 fase1_carpintaria_precos.py
     (ou: python3 fase1_carpintaria_precos.py 'Bearer ...')

Item já existente na cotação:
  idItemCotacao=6244593  desc="Tábua Madeira Pinus 25cm 2cm Bruta"
  mediana=37.41  CV=201% (alto — revisar manualmente)
"""

import os, requests, json, sys
from concurrent.futures import ThreadPoolExecutor, as_completed

# pesquisa de preços token-free (Dados Abertos) — mesmo diretório
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import precos_abertos as pa

# ── CONFIGURAÇÃO ──────────────────────────────────────────────────────────────
TOKEN  = ""   # definido em main() — NUNCA colar o token neste arquivo (WR-06)


def obter_token(argv):
    """Token de SERPRO_TOKEN ou do 1º argumento; normaliza o prefixo Bearer."""
    tok = os.environ.get("SERPRO_TOKEN", "") or (argv[0] if argv else "")
    tok = tok.strip()
    if tok and not tok.startswith("Bearer "):
        tok = "Bearer " + tok
    return tok

COOKIE = "_ga=GA1.1.1851810645.1779736979;"  # cookie GA (não expira)

BASE       = "https://pesqpreco.estaleiro.serpro.gov.br/pesquisa-precos-backend"
COTACAO_ID = 1246762
MAX_WORKERS = 6

HEADERS = {
    "Authorization": "",  # preenchido em main()
    "Cookie": COOKIE,
    "Content-Type": "application/json",
    "Referer": "https://pesqpreco.estaleiro.serpro.gov.br/",
    "Accept": "application/json",
}

# Configurações de busca (tenta federal 12m primeiro, amplia se sem resultado)
CFGS_BUSCA = [
    {"esfera":["F"],         "quantidadeTempo":12,"unidadeTempo":"M","formas":["SISRP","SISPP"]},
    {"esfera":["F","E","M"], "quantidadeTempo":12,"unidadeTempo":"M","formas":["SISRP","SISPP"]},
    {"esfera":["F","E","M"], "quantidadeTempo":24,"unidadeTempo":"M","formas":["SISRP","SISPP","SITE"]},
]

# ── ITENS — 75 itens (CMASM_Lista_SRP_Carpintaria_Pintura_v4) ─────────────────
# (num_sequencial_nosso, catmat, descricao, und, teto_tr)
ITENS = [
    (1, "11152","Prancha pinus aparelhada 1\"x12\"x3m plaina 4 faces","UN", 110.50),
    (2, "13020","Compensado virola 15mm chapa 2,20x1,60m","UN", 344.50),
    (3, "08003","Rodapé MDF revestido 10cm 15mm barra 2,4m","BAR",  12.74),
    (4, "08003","Perfil U alumínio 19x19mm barra 3m","BAR",  23.40),
    (5, "05306","Dobradiça inox 3x2pol par c/ parafusos","PAR",   5.85),
    (6, "05306","Dobradiça inox 4x3pol par c/ parafusos","PAR",   9.36),
    (7, "05306","Trinco ferrolho zincado 4pol","UN",   8.45),
    (8, "05306","Fechadura interna roseta alavanca cromada","UN",  49.40),
    (9, "05306","Puxador inox quadrado distância 128mm","UN",  28.60),
    (10,"05050","Prego aço carbono galvanizado 17x21 emb 1kg","KG",  14.95),
    (11,"05050","Parafuso cabeça chata 4,5x60mm cx 100un","CX",  14.72),
    (12,"05050","Parafuso autoatarraxante 4,8x38mm cx 100un","CX",  12.42),
    (13,"05050","Bucha nylon S8 pct 100un","PCT",   9.77),
    (14,"05050","Canto metálico externo zincado 20x20mm barra 3m","BAR",  23.40),
    (15,"05306","Cadeado c/ chave simples 25mm latão","UN",  11.13),
    (16,"08020","Cola PVA para madeira frasco 1L","FR",  15.43),
    (17,"08020","Cola PVA extra forte emb 5kg","FR",  66.70),
    (18,"08020","Cola de contato neoprene lata 850g","LT",  58.50),
    (19,"08020","Massa para madeira tubo 180g","TB",  15.60),
    (20,"08020","Silicone neutro incolor cartucho 280g","CT",  14.21),
    (21,"08020","Espuma expansiva de PU 480g 500mL","UN",  15.21),
    (22,"08020","Fita dupla face espumada 25mm 10m","RL",  17.25),
    (23,"05350","Lixa folha madeira grão 80 pct 50 folhas","PCT",  32.50),
    (24,"05350","Lixa folha madeira grão 120 pct 50 folhas","PCT",  30.88),
    (25,"05350","Lixa folha madeira grão 220 pct 50 folhas","PCT",  30.88),
    (26,"05350","Lixa rolo orbital grão 120 100mm 50m","RL",  67.60),
    (27,"05350","Disco lixa orbital 125mm velcro grão 40 pct 10un","PCT",  10.40),
    (28,"05350","Disco lixa orbital 125mm velcro grão 60 pct 10un","PCT",  10.40),
    (29,"05350","Disco lixa orbital 125mm velcro grão 80 pct 10un","PCT",  10.40),
    (30,"05350","Disco lixa orbital 125mm velcro grão 100 pct 10un","PCT", 10.40),
    (31,"05350","Disco lixa orbital 125mm velcro grão 120 pct 10un","PCT", 10.40),
    (32,"05350","Disco lixa orbital 125mm velcro grão 150 pct 10un","PCT", 10.40),
    (33,"05350","Disco lixa orbital 125mm velcro grão 220 pct 10un","PCT", 10.40),
    (34,"05350","Disco lixa orbital 125mm velcro grão 320 pct 10un","PCT", 11.70),
    (35,"05350","Serra fita bimetálica 19mm 2,97m","UN",  54.00),
    (36,"05096","Lixadeira roto-orbital 5pol 180W 220V BDERO100 ou similar","UN", 270.00),
    (37,"05096","Suporte prato velcro lixadeira orbital 125mm M14","UN",  26.40),
    (38,"05096","Lixadeira orbital 180W 220V Makita BO4557 ou similar","UN",564.00),
    (39,"05096","Martelete perfurador rompedor SDS-Plus 800W 220V c/ maleta Makita HR2470 ou similar","UN",960.00),
    (40,"08010","Verniz marítimo brilhante lata 900ml","LT",  84.50),
    (41,"08010","Verniz sintético brilhante lata 3,6L","LT", 106.60),
    (42,"08010","Tinta esmalte sint brilhante branco lata 3,6L","LT",  88.40),
    (43,"08010","Tinta esmalte sint brilhante cinza lata 3,6L","LT",  88.40),
    (44,"08010","Wash primer bicomponente kit 900ml","KT", 123.50),
    (45,"08010","Aguarrás mineral lata 5L","LT",  62.67),
    (46,"08010","Thinner para esmalte sintético lata 5L","LT",  71.59),
    (47,"08010","Thinner poliéster PU 454 900ml Lazzuril ou similar","UN",  43.70),
    (48,"08010","Massa corrida PVA lata 18L","LT", 110.50),
    (49,"08010","Selador acrílico lata 18L","LT", 123.50),
    (50,"08010","Rolo de espuma cinza 15cm","UN",   5.53),
    (51,"08010","Rolo de pintura predial lã 15cm","UN",   4.95),
    (52,"08010","Coador de tinta descartável emb 10un","PCT",  25.31),
    (53,"08010","Papel kraft mascaramento rolo 90cm 200m","RL",  71.37),
    (54,"05110","Pistola HVLP gravidade bico 1,3mm caneca 600ml 25-35 PSI PDR PRO-530 ou similar","UN",264.00),
    (55,"05110","Pistola HVLP gravidade bico 1,5mm caneca 500ml 45-60 PSI PDR PRO-500 ou similar","UN",240.00),
    (56,"05110","Pistola HVLP gravidade bico 1,4mm sistema gravidade","UN", 210.00),
    (57,"05110","Pistola HVLP gravidade 3 bicos 1,2 1,5 1,8mm caneca 600ml","UN",  96.00),
    (58,"05110","Pistola HVLP gravidade 3 bicos caneca 600ml Stels 5731455 ou similar","UN",120.00),
    (59,"05110","Kit pistola HVLP 600ml 3 jogos bicos 1,4 1,7 2,0mm manômetro FortGPro FG8640 ou similar","UN",240.00),
    (60,"05110","Pistola emborrachamento sucção bico latão 1/4pol 45-120 PSI PDR PRO-522 ou similar","UN",336.00),
    (61,"08020","Fita crepe 18mm 50m","RL",   7.36),
    (62,"08020","Fita crepe 48mm 50m","RL",  10.58),
    (63,"08020","Lápis de carpinteiro cx 12un","CX",  13.80),
    (64,"08020","Linha de náilon traçante rolo 100m","RL",   9.77),
    (65,"08020","Verniz incolor em spray 400ml","LT",  25.35),
    (66,"08010","Verniz poliuretano alto brilho kit 750ml catalisador 150ml Lazzudur 6100 610 ou similar","KT",  91.00),
    (67,"08020","Estopa crua pct 500g","PCT",  13.80),
    (68,"08020","Jogo de trinchas 5 peças 1pol a 3pol","CJ",  62.40),
    (69,"08020","Rolo lã 23cm c/ cabo extensor alumínio 60cm","CJ",  36.40),
    (70,"08040","Placa acrílico cristal incolor 4mm 100x200cm","CH", 416.00),
    (71,"08040","Placa acrílico cristal incolor 10mm 100x200cm","CH",975.00),
    (72,"08020","Resina poliéster laminação 5kg c/ catalisador 50g","KT", 169.00),
    (73,"08020","Cola instantânea para MDF frasco 200ml Almasuper ou similar","FR",  48.30),
    (74,"08020","Massa epóxi bicomponente subaquática 1kg Tubolit MEP 301 ou similar","KT", 130.00),
    (75,"08020","Adesivo epóxi bicomponente seringa 16g Araldite Hobby ou similar","UN",  25.30),
]

# ── FUNÇÕES ───────────────────────────────────────────────────────────────────
def sess():
    s = requests.Session()
    s.headers.update(HEADERS)
    return s

def criar_item(session, descricao, und):
    r = session.post(
        f"{BASE}/v1/itens-cotacao/cotacao/{COTACAO_ID}",
        json=[{"descricao": descricao[:255], "siglaUnidadeFornecimento": und[:10],
               "tipo": "M", "quantidade": 1}],
        timeout=15
    )
    if r.status_code not in (200, 201):
        return None, f"POST {r.status_code}: {r.text[:150]}"
    arr = r.json()
    if isinstance(arr, list): arr = arr[0]
    return arr.get("idItemCotacao"), None

def aplicar_catmat(session, iid, catmat):
    rg = session.get(f"{BASE}/v1/itens-cotacao/{iid}", timeout=10)
    if not rg.ok: return False
    body = rg.json()
    body["codigoCatmat"] = catmat
    rp = session.put(f"{BASE}/v1/itens-cotacao/{iid}/{catmat}/M", json=body, timeout=10)
    return rp.ok

def buscar_precos(session, iid):
    for cfg in CFGS_BUSCA:
        session.post(f"{BASE}/v1/itens-cotacao-fonte-compra/item-cotacao/{iid}",
                     json=cfg, timeout=20)
        rfontes = session.get(
            f"{BASE}/v1/itens-cotacao-fonte/item-cotacao/{iid}?page=0&size=50&sort=precoUnitario,asc",
            timeout=15)
        if rfontes.ok:
            fontes = (rfontes.json().get("content") or [])
            if fontes:
                return True
    return False

def get_mediana(session, iid):
    r = session.get(f"{BASE}/v1/itens-cotacao/{iid}", timeout=10)
    if not r.ok: return None, None
    d = r.json()
    return d.get("mediana"), d.get("coeficienteVariacao")

def formatar_mediana(mediana, cv):
    """Tolera coeficienteVariacao ausente (WR-05)."""
    if not mediana:
        return "—"
    cv_str = f" CV={cv:.0f}%" if cv is not None else ""
    return f"R${mediana:.2f}{cv_str}"

def processar(args):
    num, catmat, desc, und, teto, session = args
    iid, err = criar_item(session, desc, und)
    if err:
        return num, None, f"ERRO_CREATE: {err}"
    aplicar_catmat(session, iid, catmat)
    tem_fontes = buscar_precos(session, iid)
    mediana, cv = get_mediana(session, iid)
    status = "✓" if tem_fontes else "SEM_FONTE"
    med_str = formatar_mediana(mediana, cv)
    return num, iid, f"{status} mediana={med_str}"

# ── MAIN ──────────────────────────────────────────────────────────────────────
def main():
    global TOKEN
    TOKEN = obter_token(sys.argv[1:])
    if not TOKEN:
        print("ERRO: informe o token: SERPRO_TOKEN='Bearer ...' ou 1º argumento")
        sys.exit(1)
    HEADERS["Authorization"] = TOKEN

    restante = pa.decode_jwt_exp(TOKEN)
    if restante < 30:
        print(f"ERRO: Token expirado ({abs(restante):.0f}s atrás). Obtenha um novo.")
        sys.exit(1)
    print(f"Token válido: {restante:.0f}s restantes")
    print(f"Cotação: {COTACAO_ID} | Itens a inserir: {len(ITENS)} | Workers: {MAX_WORKERS}")

    if restante < 200:
        print(f"AVISO: Token expira em {restante:.0f}s — processando {int(restante/12)} itens estimados")

    s = sess()
    # Verificar itens já existentes
    rg = s.get(f"{BASE}/v1/itens-cotacao/cotacao/{COTACAO_ID}?page=0&size=200", timeout=15)
    existentes = set()
    if rg.ok:
        data = rg.json()
        itens_api = data.get("content", data) if isinstance(data, dict) else data
        existentes = {it.get("descricao", "")[:30] for it in itens_api}
        print(f"Itens já na cotação: {len(itens_api)}")

    ok = 0; erros = []
    resultados = []

    args_list = [(n,c,d,u,t,s) for n,c,d,u,t in ITENS
                 if d[:30] not in existentes]
    print(f"Itens novos a inserir: {len(args_list)}")

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futuros = {ex.submit(processar, a): a[0] for a in args_list}
        for fut in as_completed(futuros):
            num, iid, msg = fut.result()
            resultados.append((num, iid, msg))
            if "✓" in msg:
                ok += 1
                print(f"  ✓ {num:02d} id={iid} {msg}")
            elif "SEM_FONTE" in msg:
                print(f"  ? {num:02d} id={iid} {msg}")
            else:
                erros.append((num, msg))
                print(f"  ✗ {num:02d} {msg}")

    print(f"\nRESULTADO: {ok} com fontes | {len(erros)} erros | {len(args_list)-ok-len(erros)} sem fonte")
    if erros:
        print("Erros:")
        for n,m in erros: print(f"  Item {n}: {m}")

    # Salvar log
    with open("resultado_cotacao_1246762.json","w") as f:
        json.dump(resultados, f, ensure_ascii=False, indent=2)
    print("Log salvo: resultado_cotacao_1246762.json")

if __name__ == "__main__":
    main()
