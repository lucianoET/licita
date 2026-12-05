<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/png/logo_horizontal_negativo.png">
  <img src="docs/assets/png/logo_horizontal.png" alt="PNCP Assistant" width="560">
</picture>

**Automação do ciclo de licitação pública — do pedido de material ao Termo de Referência.**
Pesquisa de preços por item, defensável em auditoria (IN SEGES/ME nº 65/2021), com o mínimo de trabalho manual.

![Python](https://img.shields.io/badge/Python-3.10%2B-0C2340?logo=python&logoColor=white)
![Testes](https://img.shields.io/badge/testes-688%20pytest-1A7F5A)
![Lei 14.133](https://img.shields.io/badge/Lei-14.133%2F2021-1351B4)
![IN 65](https://img.shields.io/badge/IN%20SEGES-65%2F2021-1351B4)
![PNCP](https://img.shields.io/badge/API-PNCP%20%C2%B7%20Dados%20Abertos-2BB3C0)
![Skills Claude](https://img.shields.io/badge/Claude-skills-F2A900)

[Manual de uso (PDF)](docs/manual/manual_pncp_assistant.pdf) ·
[Brochura (PDF)](docs/brochura/brochura_pncp_assistant.pdf) ·
[Metodologia de preços](docs/pncp_pesquisa_metodologia.md) ·
[APIs do governo](docs/apis_governo.md)

</div>

---

Ferramenta interna do **CMASM — UASG 744030** para processos sob a Lei nº 14.133/2021.

```
pedido → MCP → preço-alvo → pesquisa de preços → DFD · ETP · TR → [homologação] → ATAs → empenhos → execução
└──────────────────── skill: licitacao-publica ────────────────────┘                 └──── skill: analise-arp ────┘
```

## Destaques

| | |
|---|---|
| **Mapa Comparativo de Preços (MCP)** | Um `.xlsx` por processo; aprovado e travado por assinatura de conteúdo. As etapas seguintes recusam um MCP alterado depois da aprovação. |
| **CATMAT e preço-alvo** | Sugestão de CATMAT pelos itens mais comprados do PDM; alvo = mercado × overprice, ou mediana PNCP quando não há preço de loja. |
| **Mediana composta por item** | 2–3 fontes perto do alvo, ≥1 governamental, faixa alvo/3…alvo×3, outliers desabilitados com motivo — nunca excluídos. |
| **Cotação no Compras.gov.br** | Cria a cotação na conta do usuário, reentrante (token de 600 s), com painel HTML de revisão. A conclusão é sempre ato do usuário. |
| **Trilha de auditoria** | Aba FONTES + `_auditoria.json`: toda fonte consultada, parâmetros, SICAF e alertas da IN 65/2021. |
| **DFD · ETP · TR** | ETP Digital (IN 58/2022) e TR modelo AGU, validados campo a campo; texto pronto para colar e Anexo I em planilha. |
| **Execução de ARP** | Homologado × empenhado × saldo e limites de adesão do art. 86, sem token. |

## Telas

<table>
<tr>
<td width="50%"><img src="docs/assets/screenshots/painel_cotacao.png" alt="Painel de revisão da cotação"><br><sub>Painel de revisão da cotação (<code>pesquisa_compras.py --painel</code>)</sub></td>
<td width="50%"><img src="docs/assets/screenshots/srp_licitacao.png" alt="SRP Licitação"><br><sub>Ferramenta no navegador <code>tools/srp_licitacao.html</code></sub></td>
</tr>
</table>

## Início rápido

```bash
git clone https://github.com/lucianoET/DEV_Licita.git && cd DEV_Licita
python3 -m venv .venv && .venv/bin/pip install openpyxl requests pytest python-docx unidecode
.venv/bin/python -m pytest -q                       # suíte offline

# 1. pedido → MCP
python skills/licitacao-publica/scripts/mcp_processo.py --arquivo MCP.xlsx --novo examples/pedido_exemplo.txt
python skills/licitacao-publica/scripts/mcp_processo.py --arquivo MCP.xlsx --aprovar

# 2. cotação no Compras.gov.br (token capturado do navegador)
python skills/licitacao-publica/scripts/compras_sessao.py --capturar
python skills/licitacao-publica/scripts/pesquisa_compras.py --arquivo MCP.xlsx --criar
python skills/licitacao-publica/scripts/pesquisa_compras.py --arquivo MCP.xlsx --painel
```

O passo a passo completo está no [manual de uso](docs/manual/manual_pncp_assistant.pdf) ([versão HTML](docs/manual/manual_pncp_assistant.html)).

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `skills/licitacao-publica/` | **Pré-contrato.** Pedido→TR, geração de planilha, pesquisa de preços PNCP. `SKILL.md` é o playbook; `references/` carrega por etapa; `scripts/` executa. |
| `skills/analise-arp/` | **Pós-homologação.** Coleta execução de ARP (PNCP + Contratos.gov.br), KPIs de saldo/empenho. |
| `tools/` | Ferramentas standalone: `srp_licitacao.html` (principal, v6 — SERPRO + IA + import), `pesquisa_precos_cmasm.html`, `pncp_price_lookup.html`, `pncp_carona_finder.html`, `pncp_carpintaria_srp.jsx`, `cmasm_pesquisa_automatizada.user.js` (+ `instalar_automacao.html`). |
| `docs/` | Manuais PNCP, metodologia de preços, `apis_governo.md`; `docs/sinapi/` (referência de custos de construção); `docs/meta/` (contexto CMASM, def. do assistente, sync). |
| `examples/` | Pedidos de exemplo e artefatos/templates gerados (`samples/`). |
| `build.sh` | Empacota `skills/*` em `dist/*.skill` (zip distribuível). |

## Skills

**`licitacao-publica`** — recebe lista de materiais (links/modelos/descrições) e gera a planilha do
processo com CATMAT, descrição técnica padronizada, teto e mediana PNCP.

```bash
pip install openpyxl unidecode requests

# pedido → planilha (sem preços)
python skills/licitacao-publica/scripts/srp_main.py examples/pedido_exemplo.txt

# pesquisa de preços SEM token — preço homologado por CATMAT, compõe mediana ao alvo
python skills/licitacao-publica/scripts/precos_abertos.py --catmat 467549 --alvo 585 --estado RJ

# pedido → planilha com mediana composta ao preço-alvo extraído de cada link, sem token
python skills/licitacao-publica/scripts/srp_main.py examples/pedido_rede_fibra_SRP_2026.txt \
    --abertos --precos-link --estado RJ --simplificar 15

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

## Materiais e identidade visual

| Material | Arquivo |
|---|---|
| Manual de uso | [`docs/manual/`](docs/manual/) — HTML e PDF (A4) |
| Brochura de apresentação | [`docs/brochura/`](docs/brochura/) — HTML e PDF (2 páginas A4) |
| Logo e ícones | [`docs/assets/brand/`](docs/assets/brand/) — SVG (ícone, horizontal, negativo, monocromático) |
| PNG e social preview | [`docs/assets/png/`](docs/assets/png/) — 16 a 1024 px, `social_preview.png` 1280×640 |
| Variações do logo | [`docs/assets/brand/variacoes/`](docs/assets/brand/variacoes/) — A (Mediana, adotada), B (Alvo), C (Documento) |

Paleta: azul-marinho `#0C2340`, azul `#1351B4`, ciano `#2BB3C0`, âmbar `#F2A900`. O logo é próprio do
produto e não usa brasões, insígnias da Marinha nem a marca gov.br. Nos documentos oficiais (Arial 12,
só preto) use `logo_mono.svg` ou nenhum logo.

Para regerar PNG e PDF depois de editar SVG/HTML: `node docs/assets/gerar_assets.cjs` (Playwright + Chromium).
