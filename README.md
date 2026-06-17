# Ferramentas para Processos Licitatórios — CMASM

Automação de licitações públicas brasileiras (Lei 14.133/2021) para o **CMASM — UASG 744030**.
Cobre o ciclo completo, do pedido de material ao monitoramento de execução das atas.

```
pedido → DFD → ETP → TR → planilha → pesquisa PNCP → [homologação] → ATAs → empenhos → execução
└──────────────── skill: licitacao-publica ───────────────┘          └──── skill: analise-arp ────┘
```

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `skills/licitacao-publica/` | **Pré-contrato.** Pedido→TR, geração de planilha, pesquisa de preços PNCP. `SKILL.md` é o playbook; `references/` carrega por etapa; `scripts/` executa. |
| `skills/analise-arp/` | **Pós-homologação.** Coleta execução de ARP (PNCP + Contratos.gov.br), KPIs de saldo/empenho. |
| `tools/` | Ferramentas HTML standalone (abrir no navegador, sem servidor). |
| `docs/` | Manuais da API PNCP, metodologia de pesquisa de preços, guia de uso. |
| `examples/` | Pedidos de exemplo e artefatos gerados (`samples/`). |
| `build.sh` | Empacota `skills/*` em `dist/*.skill` (zip distribuível). |

## Skills

**`licitacao-publica`** — recebe lista de materiais (links/modelos/descrições) e gera a planilha do
processo com CATMAT, descrição técnica padronizada, teto e mediana PNCP.

```bash
pip install openpyxl unidecode requests

# pedido → planilha (sem preços)
python skills/licitacao-publica/scripts/srp_main.py examples/pedido_exemplo.txt

# pesquisa de preços SEM token — preço homologado por CATMAT (Dados Abertos)
python skills/licitacao-publica/scripts/precos_abertos.py --catmat 467549 --estado RJ --meses 12

# pedido → planilha + cotação oficial PNCP (token Bearer do Compras.gov.br, ~10 min)
python skills/licitacao-publica/scripts/srp_main.py examples/pedido_exemplo.txt --cotacao 1187422 --token "Bearer eyJ..."
```

**`analise-arp`** — coleta o que foi efetivamente comprado/empenhado a partir de uma ata.

```bash
# execução de ARP SEM cookie — homologado/empenhado/saldo via Dados Abertos
python skills/analise-arp/scripts/arp_abertos.py --uasg 744030 --ano 2024 --json execucao.json
```
> Predecessores mantidos como referência: `arp_coleta.py` (PNCP + Contratos, parametrizável) e
> `scraper_execucao_pregao90028.py` (um pregão, hardcoded). Prefira `arp_abertos.py` — sem auth.

## APIs do governo

`docs/apis_governo.md` mapeia os endpoints públicos usados (PNCP, Compras Dados Abertos,
Portal da Transparência, BrasilAPI) e a regra de CORS: **ferramentas de navegador → PNCP**
(CORS aberto); **scripts Python → Dados Abertos** (mais rico, por CATMAT, sem token).

## Regra crítica de pesquisa de preços

Pesquisa é **por item**, nunca por bloco: cada item recebe CATMAT específico, busca e seleção de
fontes próprias. CATMAT genérico para todos puxa o pool inteiro → mediana inútil. Quantidade na
cotação PNCP é **sempre 1**. Fonte nunca é deletada, só desabilitada. Detalhes em
`docs/pncp_pesquisa_metodologia.md`.

## Empacotar skills

```bash
./build.sh        # → dist/licitacao-publica.skill, dist/analise-arp.skill
```
