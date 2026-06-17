# SINAPI — Pesquisa Profunda para Integração em Sistema de Gestão (CMASM.ERP)

## TL;DR
- **SINAPI é a referência oficial obrigatória** de custos para obras e serviços de engenharia executados com recursos federais (Decreto 7.983/2013, art. 3º; Lei 14.133/2021, art. 23, §2º, I), mantida pela CAIXA com pesquisa de preços do IBGE, publicada mensalmente em arquivos ZIP/XLSX/PDF por UF, em versões "Desonerada" e "Não Desonerada" — **não existe API REST oficial da CAIXA**; o acesso programático depende de scrapers/parsers próprios ou de wrappers comerciais/open-source de terceiros (AutoSINAPI, mundoaec.com, orcamentador.com, sinapi.app).
- **Não há integração formal entre SINAPI e PNCP**: a API de Consulta do PNCP classifica itens por CNBS/CATMAT/CATSER (categorias 1–8, com "Obras" e "Serviços de Engenharia"), mas **nenhum campo da API carrega código SINAPI**. SINAPI entra no PNCP apenas indiretamente, como anexo do edital/termo de referência, na fase de pesquisa de preço (Lei 14.133/2021, art. 23 §2º I).
- **Para um ERP de manutenção predial em órgão militar (CMASM.ERP)**, SINAPI é diretamente aplicável: jurisprudência consolidada do TCU (Acórdãos 1238/2016, 1381/2018, 2622/2013, 1708/2019-Plenário) admite SINAPI como referencial de preço para contratos de manutenção predial sob demanda e até para aquisição de materiais de construção, com pregão por "maior desconto sobre tabela SINAPI" — funcionalidade que deve ser priorizada na integração.

---

## Key Findings

1. **SINAPI é o "sistema referencial primário" da União para obras/serviços de engenharia** — base legal: art. 3º do Decreto 7.983/2013 (mantido pela CAIXA com pesquisa do IBGE) e art. 23, §2º, I da Lei 14.133/2021 (que exige composições ≤ mediana SINAPI). A IN SEGES/ME 91/2022 estende o Decreto 7.983/2013 a contratações diretas no âmbito da Lei 14.133/2021.

2. **A CAIXA NÃO publica API REST oficial.** O canal oficial é o portal `caixa.gov.br/sinapi`, que entrega ZIPs mensais por UF (aproximadamente 20 MB cada) contendo planilhas XLSX e relatórios PDF. Existem dois conjuntos por UF/mês: "Desonerado" e "Não Desonerado". O IBGE oferece, à parte, a API SIDRA (`api.sidra.ibge.gov.br`, tabela 2296) — mas com índices/custos agregados (custo do m²), **não** com composições e insumos detalhados.

3. **O ecossistema open-source brasileiro para SINAPI é pequeno mas funcional**: o repositório mais maduro é `LAMP-LUCAS/AutoSINAPI` (Python, ETL/Docker → PostgreSQL) acompanhado de `LAMP-LUCAS/autoSINAPI_API` (FastAPI + Kong + endpoints de BOM, Curva ABC, série histórica). Existem também `yorikvanhavre/priceAPI` (Python, multi-fonte incluindo SINAPI), `vjucosky/sinapi-calculator` (Django/Python), `viviangiulia/sinapi_plus` (Streamlit), `cesarep/sumario-sinapi` (índice HTML das publicações) e `augustogoncalves/sinapi` (POC Revit/C#). Verificação ao vivo em `github.com/topics/sinapi` (maio/2026): *"Here are 5 public repositories matching this topic..."* — confirmando que o tópico oficial é enxuto. APIs comerciais wrapper: mundoaec.com (`autosinapi`), orcamentador.com, apisinapi.com.br.

4. **PNCP e SINAPI são sistemas paralelos e não acoplados.** A API do PNCP (Swagger em `https://pncp.gov.br/api/pncp/swagger-ui/index.html`, manual em `https://www.gov.br/pncp/pt-br/pncp/manuais`) usa o **CNBS (Catálogo Nacional de Bens e Serviços)** e códigos PDM/CATMAT/CATSER nos itens de PCA (Plano de Contratações Anual) e de contratação. Nenhum dos campos `codigoItem`, `descricaoItem`, `pdmCodigo`, `classificacaoSuperiorCodigo`, `catalogoId` referencia SINAPI. A categoria "Obras e Serviços de Engenharia" (código 8) apenas marca a natureza do item; a planilha SINAPI subjacente vira anexo PDF/XLSX do edital.

5. **Compras.gov.br também não carrega SINAPI como catálogo nativo.** O catálogo do Compras é CATMAT/CATSER, vinculado ao CNBS. Em pregões de obras/serviços de engenharia sob Lei 14.133/2021, SINAPI entra como referência de preço unitária na planilha orçamentária anexada ao processo, e o resultado da licitação é depois publicado no PNCP.

6. **TCU consolidou jurisprudência específica para manutenção predial usando SINAPI** (Acórdãos 1238/2016, 1381/2018, 1708/2019, 2622/2013 — todos Plenário). Para o caso CMASM.ERP, três entendimentos são críticos:
   (a) admite-se contratação conjunta de serviço + material para manutenção predial usando SINAPI como referência (Ac. 1238/2016);
   (b) o critério de julgamento "menor preço por maior desconto sobre tabela SINAPI" é válido, **desde que os pagamentos durante a ata de RP usem a tabela SINAPI da data da licitação**, e não a do mês da execução (Ac. 1381/2018);
   (c) é vedado em manutenção predial executar "obras" disfarçadas, e os custos diretos devem vir analiticamente das composições SINAPI (Ac. 2622/2013).

7. **O BDI deve ser calculado fora do SINAPI** (a tabela SINAPI fornece **apenas custos diretos**: materiais, mão de obra com encargos sociais, equipamentos). O TCU fixou faixas no Acórdão 2622/2013-Plenário, com limite até 20,86% para serviços de conservação/manutenção e vedação de IRPJ/CSLL no BDI.

8. **Cobertura SINAPI é limitada** — exclui projetos, licenças, seguros, terreno, transporte, instalações provisórias, depreciação. O próprio livro "Metodologias e Conceitos" da CAIXA reconhece: *"O SINAPI não contém referências para todos os serviços necessários aos diversos tipos de obras realizadas com recursos públicos"*, e o art. 5º do Decreto 7.983/2013 autoriza o órgão a desenvolver sistemas próprios complementares.

---

## Details

### 1. Estrutura dos dados SINAPI

**Entidades centrais:**
- **Insumos** — material, mão de obra (com encargos sociais incidentes) e equipamento. Cada insumo: código (8 dígitos), descrição técnica, unidade de medida (m³, m², h, kg, un.), origem do preço (C = coletado pelo IBGE, AS = atribuído por estado), preço médio mensal por UF.
- **Composições** — agrupamento de insumos representando um serviço completo (ex.: "Alvenaria de vedação de blocos vazados de concreto 14x19x39 cm — código 87449"). Cada composição: código, descrição, unidade do serviço, lista de itens (insumos + sub-composições) com coeficiente de produtividade/consumo, custo unitário.
- **Composições paramétricas** (desde 2022) — para análise de viabilidade em fase anterior ao projeto básico.

**Classificação (grupos/cadernos):** CANT (canteiro), COBE (cobertura), ESQV (esquadrias), FUES (fundações/estruturas), IMPE (impermeabilizações), PARE (paredes/painéis), PAVI (pavimentação), PINT (pinturas), PISO (pisos), REVE (revestimentos), SERP (serviços preliminares), SERT (serviços técnicos), INEL (instalações elétricas), INES (instalações especiais), INHI (instalações hidrossanitárias), SEDI (serviços diversos), ASTU (assentamento de tubos), CHOR (custos horários equipamentos), DROP (drenagem), ESCO (escoramento), LIPR (ligações prediais), MOVT (movimento de terra), SEEM (serviços empreitados), TRAN (transportes), URBA (urbanização), EQUI (equipamentos).

**Periodicidade:** mensal. Publicação ocorre com 1 a 2 meses de defasagem em relação ao mês corrente. Há retificações e atualizações extraordinárias publicadas em "Notas SINAPI".

**Cobertura geográfica:** 26 UFs + DF (preços por estado, coletados pelo IBGE nas capitais).

**Desonerada vs. Não Desonerada:**
- *Não desonerada* — INSS de 20% sobre folha de pagamento incide no insumo de mão de obra (encargos completos).
- *Desonerada* — contribuição previdenciária patronal sobre receita bruta (CPRB, Lei 12.546/2011), valores unitários de mão de obra menores. Escolha depende do regime tributário do executor.

**Arquivos disponibilizados (por UF/mês):**
- ZIP XLSX: Relatório de Famílias e Coeficientes; Relatório de Manutenções; Percentual de Mão de Obra em Composições; Insumos e Composições (todas UF) — abas ISD, ICD, ISE, CSD, CCD, CSE, Analítico, Analítico com Custo;
- ZIP PDF: Relatório Analítico de Composições; Relatório de Custos de Composições; Relatório de Preços de Insumos;
- Documentação técnica: livros "Metodologias e Conceitos", "Cálculos e Parâmetros", Cadernos Técnicos, Fichas de Especificações Técnicas, Catálogo de Composições, Histórico de Encargos Sociais.

### 2. Acesso e API

**Portal oficial CAIXA:**
- `https://www.caixa.gov.br/poder-publico/modernizacao-gestao/sinapi/Paginas/default.aspx`
- Sumário de Publicações: `https://www.caixa.gov.br/poder-publico/modernizacao-gestao/sinapi/referencias-precos-insumos/Paginas/default.aspx`
- Padrão de URL histórica observado (sujeito a reorganização): `https://www.caixa.gov.br/Downloads/sinapi-a-partir-jul-2014-{UF}/SINAPI_ref_Insumos_Composicoes_{UF}_{MMYYYY}_{Desonerado|NaoDesonerado}.zip`
- SIPCI (consulta web pública): `https://www.sipci.caixa.gov.br/SIPCI/servlet/TopController?processo=insumos&acao=LoginInternetPublicoI`

**Portal IBGE:**
- `https://www.ibge.gov.br/estatisticas/economicas/precos-e-custos/9270-sistema-nacional-de-pesquisa-de-custos-e-indices-da-construcao-civil.html`
- API SIDRA (formato REST/JSON): `http://api.sidra.ibge.gov.br/values/t/2296/...?formato=json` — entrega o índice nacional e custo do m² com variações mensais, **não** composições.

**Portal Brasileiro de Dados Abertos:** `https://dados.gov.br/dataset/si-sistema-nacional-de-pesquisa-de-custos-da-construcao-civil-sinapi` — recursos JSON/XML/ODS/HTML apontando para SIDRA tabela 2296.

**Não existe API REST oficial CAIXA para consulta de composições/insumos.** Caminhos práticos:
- *Scraping/ETL próprio*: baixar ZIP da CAIXA por UF/mês e parsear XLSX (estratégia adotada por AutoSINAPI e priceAPI).
- *Wrappers de terceiros*:
  - **mundoaec.com / AutoSINAPI** (`https://api.mundoaec.com/autosinapi/v1/insumos`) — REST autenticado por Bearer Token, plano free.
  - **orcamentador.com** (`https://orcamentador.com.br/api/docs`) — endpoints `composicao_explode`, `orcamento`, `previsao`, `webhook`, SDK em PHP.
  - **apisinapi.com.br** — base de dados por estado, atualização recorrente.
  - **api.orcafascio.com** — wrapper privado com criação/atualização de composições modelo SINAPI/SICRO.

### 3. Repositórios open source (foco brasileiro)

| Repositório | Autor | Linguagem | Descrição |
|---|---|---|---|
| `LAMP-LUCAS/AutoSINAPI` | LAMP-LUCAS | Python | Toolkit ETL modular: downloader, processor, database (PostgreSQL). Docker compose. |
| `LAMP-LUCAS/autoSINAPI_API` | LAMP-LUCAS | Python (FastAPI) + Kong | API REST sobre o banco AutoSINAPI: BOM, Curva ABC, Otimizador, Série Histórica. Gateway com API-key. |
| `yorikvanhavre/priceAPI` | Yorik van Havre (BlenderBIM) | Python | Wrapper multi-fonte (SINAPI-SP, SEINFRA-CE, FDE-SP, PMSP). |
| `vjucosky/sinapi-calculator` | vjucosky | Python (Django + HTMX + MySQL) | "Ferramenta em desenvolvimento para facilitar a busca e cálculo de insumos utilizando a base SINAPI". |
| `viviangiulia/sinapi_plus` | viviangiulia | Python (Streamlit) | Simulação de custos com SINAPI+ para Minha Casa Minha Vida. |
| `burhan0308/sinapi_plus` | burhan0308 | Python (Streamlit) | Fork/derivativo do anterior. |
| `cesarep/sumario-sinapi` | cesarep | HTML/JS (GitHub Pages) | Índice navegável das publicações SINAPI (renderizado em `cesarep.github.io/sumario-sinapi`). |
| `augustogoncalves/sinapi` | Augusto Gonçalves (Autodesk) | C# (Revit 2018 add-in) | POC integração SINAPI ↔ Revit, exportação CSV. |

*Observação: a busca ao vivo em `github.com/topics/sinapi` em maio/2026 retorna o cabeçalho **"Here are 5 public repositories matching this topic..."** — o tópico oficial é enxuto e há espaço para novos projetos.*

### 4. Aplicações comerciais existentes

**ERPs/SaaS de construção civil com SINAPI integrado:**
- **Sienge Plataforma + Sienge eCustos** (Softplan) — ERP líder no setor, integração nativa com SINAPI das 27 UFs, IA para orçamento paramétrico.
- **TOTVS Construção Obras e Projetos + Base SINAPI by OrceCerto** — assinatura, importação automática mensal. Per página oficial de produto TOTVS (`produtos.totvs.com/ficha-tecnica/base-de-dados-sinapi-by-orcecerto/`): *"A Base de Dados SINAPI by OrceCerto garante o maior índice de precisão possível para seus orçamentos, com a aplicação correta dos mais de 5,3 mil insumos e 6,5 mil composições de serviços utilizadas pela Caixa."*
- **Volare 20 Pro** — compatibilidade TCPO + SINAPI, BIM (ABNT NBR 15.965).
- **OrçaFascio** — pagamento por estado, integração SINAPI/SICRO, API REST privada.
- **Arquimedes (MULTIPLUS)** — importação de bases `.cyp` SINAPI por UF/mês.
- **Vobi** — orçamento integrado SINAPI para arquitetura/construção.
- **OrcaCerto, OrcaTec, i9Orçamentos, Orcamentador, BuscadorSinapi** — orçamentistas SaaS focados em pequenas/médias.
- **Mobuss Construção, ObraFit, Gestor Obras** — gestão de obras com tabela SINAPI integrada.

**Específicos de gestão pública/licitação:** RadarLicita (monitora PNCP) e SBC (Sistema Brasileiro de Custos da editora Pini, alternativo aceito em Ac. 2595/2021) são adjacentes mas operam em escopo diferente.

### 5. Integração com PNCP

O PNCP, criado pela Lei 14.133/2021, é mantido pelo MGI (Ministério da Gestão e Inovação). A API REST é documentada em:
- Manual de Integração (envio): `https://github.com/pncpgovbr/manual-integracao-pncp` (repositório oficial)
- Manual das APIs de Consulta: `https://www.gov.br/pncp/pt-br/pncp/manuais`
- Swagger UI: `https://pncp.gov.br/api/pncp/swagger-ui/index.html`
- Autenticação: JWT via `POST /v1/usuarios/login` (token expira em 1h).

**Achado crítico (apurado por inspeção do "Manual das APIs de Consultas PNCP Versão 1.0" e notas de release v.2.2.9, 12/02/25): nenhum endpoint, campo ou modelo de dados do PNCP referencia códigos SINAPI.** Os itens de PCA e de contratação são classificados por:
- `catalogoId` (genérico)
- `pdmCodigo` (Padrão Descritivo de Material — CNBS)
- `classificacaoSuperiorCodigo` (Classe do material ou Grupo do serviço)
- `categoriaItemPca` (1=Material, 2=Serviço, 3=Obras, 4=Serviços de Engenharia, 5=Soluções de TIC, 6=Locação, 7=Alienação, 8=Obras e Serviços de Engenharia)

O glossário menciona apenas o CNBS (`gov.br/compras/pt-br/sistemas/conheca-o-compras/catalogo`). O relatório **"Recomendações e desafios técnicos PNCP: Qualidade de dados — Dezembro/2024"** publicado pela Transparência Brasil (`transparencia.org.br/downloads/publicacoes/qualidade_dados_portal_nacional_de_contratacoes_publicas.pdf`) confirma a desconexão de modelos: *"Para cada item do PCA há um campo que indica o código da futura contratação (grupoContratacaoCodigo), porém não foi encontrada nenhuma ligação entre este código e algum campo do endpoint de contratações."* SINAPI entra como **anexo documental** (planilha orçamentária PDF/XLSX) no edital publicado, sem extração estruturada.

**Implicação prática:** se quiser cruzar PNCP↔SINAPI, isso só ocorre manualmente, parseando edital ou via convenção interna de descrição.

### 6. Integração com Compras.gov.br

Compras.gov.br opera com o catálogo CATMAT (materiais) e CATSER (serviços), agrupados pelo CNBS — sem código SINAPI nativo. A Lei 14.133/2021 (art. 19, II) prevê o **catálogo eletrônico de padronização** para julgamento por menor preço/maior desconto, e o Compras é onde isso é instanciado.

Para licitações de obras e serviços de engenharia sob Lei 14.133/2021:
- A planilha orçamentária com composições SINAPI vai como **anexo documental** ao edital;
- O pregão eletrônico (para serviços comuns de engenharia, art. 29 parágrafo único) ou a concorrência (para obras e serviços especiais) é instaurado no Compras.gov.br;
- Pode-se usar critério "menor preço" sobre o orçamento referenciado em SINAPI **ou** "maior desconto" linear sobre a tabela SINAPI (modalidade admitida pelo TCU em manutenção predial — Ac. 1381/2018).

### 7. Uso em licitações públicas

**Base legal aplicável:**
- **Lei 14.133/2021, art. 23, §2º, I**: "composição de custos unitários menores ou iguais à mediana do item correspondente do Sistema de Custos Referenciais de Obras (Sicro), para serviços e obras de infraestrutura de transportes, ou do Sistema Nacional de Pesquisa de Custos e Índices de Construção Civil (Sinapi), para as demais obras e serviços de engenharia". A ordem dos incisos I→IV é **estrita**.
- **Decreto 7.983/2013, art. 3º**: mesma regra (mediana SINAPI) para recursos federais; ainda em vigor.
- **IN SEGES/ME 91/2022**: autoriza aplicação do Dec. 7.983/2013 também em contratações diretas (dispensa/inexigibilidade) sob Lei 14.133/2021.
- **Lei 14.133/2021, art. 23 §3º**: Estados/DF/Municípios podem usar outros sistemas em recursos próprios, mas para recursos da União permanece a regra federal.

**Obrigatório vs. recomendado:**
- *Obrigatório*: para qualquer obra/serviço de engenharia executado com recursos federais (União ou repasse), o valor estimado deve ser ≤ mediana SINAPI (ou justificar incompatibilidade por escrito, art. 5º do Dec. 7.983/2013).
- *Recomendado*: para Estados/DF/Municípios com recursos próprios e para o setor privado — TCU admite tabelas alternativas (TCPO/Pini/SBC) só após "juízo crítico sobre adequação" e pesquisa de mercado comparativa (Ac. 2595/2021).

**Jurisprudência consolidada do TCU para manutenção predial:**
- Ac. 1238/2016-Plenário (Min. Ana Arraes): SINAPI pode referenciar materiais de manutenção; rejeita argumento de "dificuldade de pesquisa de mercado".
- Ac. 1381/2018-Plenário: critério "menor preço por maior desconto sobre SINAPI" é válido, **desde que pagamentos durante a ata sigam a tabela SINAPI da data da licitação**; veda Tabela SINAPI do mês da execução como reajuste automático.
- Ac. 1708/2019-Plenário: termo de referência de manutenção sob demanda deve estimar serviços e quantitativos prováveis com base em SINAPI ou tabela referencial.
- Ac. 2622/2013-Plenário: fixa faixas de BDI por tipo de obra; manutenção 17,72%–20,86%; veda IRPJ/CSLL no BDI; obriga composição analítica.
- Ac. 482/2011-Plenário: manutenção predial limita-se a "viabilizar o funcionamento do prédio tal como recebido para o uso" — não comporta reformas/projetos.
- Ac. 2.984/2013-Plenário (auditoria sobre "efeito barganha"): *"O principal achado da auditoria evidenciou que as pesquisas de preços realizadas pela equipe de fiscalização resultaram, em média, em valores 13,78% mais baixos do que a mediana do Sinapi."*

### 8. SINAPI para gestão de manutenção predial em órgão militar (CMASM.ERP)

Para uma instalação militar com manutenção predial/naval, o SINAPI é diretamente aplicável a:
- Pregões eletrônicos de manutenção predial sob demanda (modelo SINAPI com desconto) — formato dominante em órgãos federais (exemplos públicos: GAP-CO/FAB Pregão 121/2023; CREA-PI Pregão 2025; Prefeitura de Descanso/SC PP 07/2023; Prefeitura de Piedade/SP PE 020/2024).
- Aquisição de materiais de construção civil (lâmpadas, tubulação, cimento) sob jurisprudência do Ac. 1238/2016-Plenário, **mas atenção ao "efeito barganha"**: a auditoria documentada no Ac. 2.984/2013-Plenário revelou economia média de 13,78% das pesquisas de preço da equipe de fiscalização do TCU sobre a mediana SINAPI — recomenda-se Curva ABC dos materiais mais usados e licitação à parte dos itens de maior peso financeiro.
- Estimativa de custo (ETP — Estudo Técnico Preliminar) e elaboração do Documento de Formalização de Demanda (DFD) sob Lei 14.133/2021.

**Para instalações navais**, atenção: SINAPI cobre construção civil de edificações e infraestrutura urbana, mas **não cobre montagem industrial nem itens náuticos/estaleirais** (vide art. 3º do Dec. 7.983/2013 exclui "montagem industrial"). Para serviços específicos de docagem, casco, pintura naval, sistemas embarcados, o referencial primário é o **SICRO (DNIT)** para itens de transporte, ou tabelas próprias do órgão (SBC, Sinduscon, ou aprovadas por SECINT/MGI).

### 9. Casos de uso concretos para o CMASM.ERP (FastAPI + frontend)

Casos priorizados, decididos por aplicabilidade direta à manutenção predial em órgão militar:

| Funcionalidade | Endpoints FastAPI sugeridos | Valor para o ERP |
|---|---|---|
| **Busca de insumos/composições** | `GET /sinapi/insumos?q={termo}&uf={UF}&mes={YYYYMM}` `GET /sinapi/composicoes?q=...` | Substitui Ctrl+F nos XLSX da CAIXA |
| **Explosão de composição (BOM)** | `GET /sinapi/composicoes/{codigo}/bom?desonerado=true&uf=RJ&mes=202604` | Detalha insumos, coeficientes, custos para análise |
| **Estimativa de custo de OS** | `POST /manutencao/orcamento` com lista `{codigo_sinapi, quantidade}` | Gera orçamento sintético/analítico vinculado a uma Ordem de Serviço |
| **Vinculação a requisições de compra** | Campo `codigo_sinapi` em modelo `RequisicaoCompra` | Liga requisição de material ao código SINAPI para auditoria |
| **Geração de planilha orçamentária (CSV/XLSX)** | `GET /orcamentos/{id}/exportar?formato=xlsx` | Anexo padrão para edital PNCP |
| **Cálculo BDI configurável** | `POST /orcamentos/{id}/bdi` com parâmetros AC, S, R, G, L, T | Aplica faixas TCU Ac. 2622/2013 com validação |
| **Pregão "maior desconto sobre SINAPI"** | Módulo `desconto_linear` aplicando ao orçamento da data da licitação | Atende Ac. 1381/2018 (preço fixo SINAPI da licitação) |
| **Curva ABC de manutenção** | `GET /manutencao/abc?periodo=12m` | Identifica materiais críticos para licitar à parte |
| **Série histórica de preço** | `GET /sinapi/insumos/{codigo}/historico?meses=24` | Análise de inflação real, suporte a repactuações |
| **Alerta de atualização SINAPI** | Webhook quando CAIXA publica novo mês | ETL automático (modelo AutoSINAPI) |
| **Comparativo entre estados** | `GET /sinapi/comparar?codigo=87449&ufs=RJ,SP,MG` | Útil para manutenções em múltiplas instalações |
| **Validação de mediana** | `POST /editais/validar` retorna itens > mediana SINAPI | Pré-publicação no PNCP |

**Arquitetura recomendada:**
- Ingestão: usar `LAMP-LUCAS/AutoSINAPI` (open-source) como ETL — Docker compose, baixa ZIP CAIXA, normaliza para PostgreSQL.
- API: FastAPI próprio + autenticação JWT, espelhando padrão de `autoSINAPI_API`.
- Cache: Redis para composições explodidas (BOM tem profundidade até 4 níveis).
- Front: integração com módulos de OS, requisição, compras e contratos existentes do CMASM.ERP.

### 10. Limitações, cuidados e riscos

**Licença dos dados:** SINAPI é informação pública (Lei de Acesso à Informação 12.527/2011) e está catalogada no Portal Brasileiro de Dados Abertos (`dados.gov.br`). **Não há licença explícita Creative Commons/ODbL aplicada pela CAIXA aos arquivos.** O uso é amplamente livre (CAIXA distribui sem cadastro nem cobrança), mas há ressalvas:
- A CAIXA reserva o direito de retificação ("Notas SINAPI" extraordinárias).
- Não há SLA de disponibilidade do portal ou estabilidade da URL.
- Republicação comercial é prática consolidada (Sienge, TOTVS) mas em zona cinzenta: não existe autorização expressa.

**Limitações de cobertura:**
- Excluídos: projetos, licenças, seguros, terreno, transporte logístico, instalações provisórias, depreciação de equipamentos próprios, BDI completo.
- Excluídos: montagem industrial e itens que não sejam de construção civil (art. 3º Dec. 7.983/2013).
- Insumos por família — pesquisa um item representativo; itens menos representativos têm preço derivado (não pesquisado).
- Volume não considerado — preços são para 1 unidade; grandes volumes geram "efeito barganha" (economia média de 13,78% documentada em Ac. 2.984/2013-Plenário).

**Riscos para o ERP:**
- **Defasagem temporal**: publicação tem atraso de 1–2 meses; em períodos de alta de insumos (cimento, aço) o orçamento pode subestimar.
- **Retificações**: a CAIXA pode retificar dados publicados; ETL deve recarregar mensalmente.
- **Mudança de regime tributário** afeta escolha entre desonerada/não desonerada — campo crítico do contrato.
- **Reajuste**: cuidado com cláusula de reajuste vinculada a "SINAPI do mês da execução" — vedada pelo Ac. 1381/2018; usar SINAPI da data da licitação + cláusula anual.
- **Pseudo-API**: dependência de wrappers comerciais (mundoaec, orcamentador) introduz custo recorrente e risco de descontinuação; ETL próprio via AutoSINAPI é mais soberano.
- **Migração para PNCP**: a transição completa para o PNCP sob a Lei 14.133/2021 exigirá publicação estruturada do PCA/edital; ainda não há campo SINAPI no esquema PNCP — anexar planilha como documento.

---

## Recommendations (decisão por etapas)

### Etapa 1 — Fundação (4–6 semanas)
1. **Adotar `LAMP-LUCAS/AutoSINAPI` como ETL base**, hospedando em container Docker no ambiente CMASM.ERP. Carregar dados das UFs relevantes para a instalação militar (provavelmente RJ ou onde está a base naval) + DF como fallback.
2. **Implementar tabelas PostgreSQL** com schema `sinapi.insumos`, `sinapi.composicoes`, `sinapi.composicao_itens`, `sinapi.encargos_sociais`, `sinapi.publicacoes` — modelo já testado no AutoSINAPI_API.
3. **Criar endpoints FastAPI mínimos viáveis**: busca de insumo/composição, explosão BOM, exportação XLSX.
4. **Versionar publicações** — cada mês SINAPI baixado vira um snapshot imutável (crítico para auditoria TCU e para cláusula "data da licitação" do Ac. 1381/2018).

**Benchmark para avançar à Etapa 2**: ingestão automática mensal funcionando + ≥ 80% das composições de manutenção predial recorrentes consultáveis via API interna.

### Etapa 2 — Aplicação ao fluxo de manutenção (6–10 semanas)
5. **Vincular código SINAPI à entidade `Servico` e `Material` do CMASM.ERP** — campo opcional inicialmente, obrigatório após maturidade.
6. **Construir gerador de planilha orçamentária**: dado um conjunto de OS/RM, gerar planilha sintética + analítica padrão CAIXA (Excel) + PDF, anexável ao edital PNCP.
7. **Implementar módulo BDI** com faixas TCU Ac. 2622/2013 e validação automática (alerta se acima de 20,86% para manutenção).
8. **Endpoint de validação pré-licitação**: comparar planilha proposta com mediana SINAPI por item; rejeitar/alertar acima.

**Benchmark para avançar à Etapa 3**: 1 a 3 termos de referência de manutenção predial completamente gerados pelo sistema, com validação por engenheiro orçamentista.

### Etapa 3 — Integração externa (3–6 meses)
9. **Cliente da API de Consulta do PNCP** (`pncp.gov.br/api/pncp/v1/...`) — para publicação automática do edital e acompanhamento de fase de propostas; anexar planilha orçamentária SINAPI como documento.
10. **Integração com Compras.gov.br** via mecanismo de credenciamento da plataforma (Decreto 10.024/2019 + Lei 14.133/2021) — submeter pregão eletrônico de manutenção com desconto sobre SINAPI.
11. **Pipeline de auditoria**: para cada OS executada, registrar código SINAPI usado, mês de referência, valor pago, desvio do valor mediano. Pronto para análise TCU.

### Etapa 4 — Sofisticação (opcional, 6+ meses)
12. **Curva ABC dinâmica** sobre histórico de OS — sugerir itens para licitação separada via SRP.
13. **Série histórica e previsão** (regressão linear simples, como no orcamentador.com) — apoio a planejamento orçamentário anual e DFD.
14. **Validação cruzada com SICRO** para itens de infraestrutura de transportes (acessos viários da base, pátios) — manter ETL paralelo do DNIT.
15. **Sugestão semântica de composição via NLP** sobre a descrição da OS — reduz erro de orçamentista.

### Quando reavaliar
- Se a CAIXA lançar API REST oficial → migrar do ETL para consumo direto. (Atenção: o Plano de Dados Abertos IBGE 2024-2025 menciona apenas APISIDRA e APIMetadados existentes, sem registro explícito de nova API para composições/insumos SINAPI — não há sinal documentado de mudança no curto prazo.)
- Se o PNCP incorporar SINAPI ao esquema de itens (improvável no curto prazo) → integrar via campo nativo.
- Se aparecer regulamentação específica para órgãos militares (MD/EME/MM/COMAER) → ajustar fluxos de aprovação.

---

## Caveats

- **Não foi possível inspecionar runtime do Swagger PNCP** (requer JS render); a base é o Manual das APIs de Consulta v.1.0 — versões 2.x adicionaram campos `catalogoId`/`categoriaItemPcaNome`/`ClassicifacaocatalogoId` mas **sem campo SINAPI**.
- A LDO de 2014 vetou a obrigatoriedade SINAPI naquele ano, mas o Decreto 7.983/2013 permaneceu vigente — a controvérsia foi pacificada pela Lei 14.133/2021.
- A jurisprudência TCU sobre uso de SINAPI antes de sua inclusão nas LDOs (2003) está em revisão desde o Ac. 1254/2020-Plenário — para o CMASM.ERP isso é irrelevante (uso atual).
- O exemplo dado de URL CAIXA com padrão `SINAPI_ref_Insumos_Composicoes_{UF}_{MMYYYY}_{Desonerado|NaoDesonerado}.zip` foi observado em literatura técnica e em código do `yorikvanhavre/priceAPI`, mas a CAIXA reorganiza periodicamente seus diretórios — não há contrato formal de estabilidade de URL. ETL deve usar scraping do índice "Sumário de Publicações" ao invés de URL hardcoded.
- "Tabela SINAPI" é nomenclatura coloquial; tecnicamente o SINAPI é um **sistema** de pesquisa com múltiplas tabelas, relatórios e índices — distinguir o índice nacional (publicado pelo IBGE) das tabelas de insumos/composições (publicadas pela CAIXA).
- Wrappers comerciais (mundoaec, orcamentador, apisinapi.com.br) **não são oficiais** — endereçam um vácuo de mercado mas não substituem ETL próprio para uso em órgão público sujeito a auditoria.
- Os repositórios `viviangiulia/sinapi_plus` e `burhan0308/sinapi_plus` aparentam ser projetos de aprendizado com baixa maturidade; o `augustogoncalves/sinapi` é POC de 2018 não mantida. Apenas `LAMP-LUCAS/AutoSINAPI` e `yorikvanhavre/priceAPI` são opções razoáveis para produção.
- O dado "13,78% de economia sobre mediana SINAPI" provém do Acórdão TCU 2.984/2013-Plenário (auditoria de fiscalização) e refere-se a contexto de pesquisa de preço pela equipe de auditoria — não deve ser extrapolado como meta universal de desconto em pregão.