MANUAL DO USUÁRIO

Painel de Consulta — Portal da Transparência

API de Dados do Governo Federal | CMASM · UASG 744030

Guia Prático — Como Obter a Chave API e o Cookie de Sessão

Versão 1.0 · Maio 2026

# O que é este painel?

Este documento explica como usar o Painel de Consulta ao Portal da Transparência do Governo Federal, desenvolvido para o CMASM (Centro de Mísseis e Armas Submarinas da Marinha).

O painel permite consultar, diretamente no navegador, informações sobre:

Licitações realizadas pelo governo federal (incluindo pregões do CMASM)

Notas Fiscais Eletrônicas emitidas por fornecedores

Dados cadastrais de empresas (CNPJ, situação, sanções)

Execução de despesas e empenhos (com chave de acesso completo)

| 💡 | Este guia foi escrito para quem nunca usou API ou ferramentas de desenvolvimento. Siga os passos na ordem e você conseguirá configurar tudo em menos de 10 minutos. |
| --- | --- |

## O que você vai precisar

Para usar o painel completo, você precisa de dois itens:

| 1. CHAVE DA API (obrigatório) Uma senha de texto que identifica você no sistema do Portal da Transparência. Parece com isso: 4f256e7d7dba2522... | 2. COOKIE DE SESSÃO (para execução) Um código temporário gerado quando você faz login no Contratos.gov.br. Necessário para ver quantidades empenhadas nas ARPs. |
| --- | --- |

# Parte 1 — Obtendo a Chave da API

A chave da API é obtida no site do Portal da Transparência. É um cadastro gratuito e rápido.

## Passo 1.1 — Acessar o portal de cadastro

Abra o navegador e acesse o endereço abaixo:

https://portaldatransparencia.gov.br/api-de-dados

| ⚡ | Se já tiver uma chave (como a fornecida neste manual: 4f256e7d...), pode pular para a Parte 2. |
| --- | --- |

## Passo 1.2 — Fazer login com o Gov.br

Clique no botão verde "Acessar com Gov.br".

Entre com seu CPF e senha do Gov.br (mesmo login do SIGDEM, SOUGOV etc.).

Se não tiver conta, será necessário criar uma em: acesso.gov.br

## Passo 1.3 — Solicitar a Chave de Acesso

Após o login, você verá um painel com opções de acesso.

Localize o botão "Cadastrar" ou "Solicitar Acesso".

Preencha o campo de justificativa com o texto:

Acesso para monitoramento de execução de contratos e ARPs da UASG 744030 — CMASM / Marinha do Brasil.

Clique em "Confirmar".

## Passo 1.4 — Copiar a Chave Gerada

Após o cadastro, o sistema exibirá sua chave de acesso:

Clique no botão "Copiar" ao lado da chave.

Cole a chave em um arquivo de texto seguro (não envie por e-mail ou WhatsApp).

Cole também no campo "Chave da API" do painel de consulta.

| ⚠️ | Anote a chave e guarde em local seguro. Se perdê-la, precisará voltar ao portal e gerar uma nova. |
| --- | --- |

# Parte 2 — Obtendo o Cookie de Sessão

O cookie de sessão é necessário para consultar dados de execução das ATAs no Contratos.gov.br (quantidades empenhadas, saldos por item etc.).

Esta etapa usa o "Modo Desenvolvedor" do navegador — é como abrir o capô do carro, mas muito mais simples.

| 🔄 | O cookie muda a cada sessão (a cada vez que você faz login). Se o painel parar de mostrar dados de execução, repita este processo. |
| --- | --- |

## Passo 2.1 — Fazer login no Contratos.gov.br

Abra o Firefox (recomendado) ou Chrome.

Acesse: contratos.sistema.gov.br

Faça login com seu usuário e senha (mesmos do ComprasNet).

Confirme que consegue ver as compras da UASG 744030.

## Passo 2.2 — Abrir as Ferramentas de Desenvolvedor

Com o Contratos.gov.br aberto no navegador:

Pressione a tecla F12 no teclado (ou Fn + F12 em alguns notebooks).

Uma janela aparece na parte inferior ou lateral do navegador. Essa é a "Ferramenta de Desenvolvedor".

Clique na aba "Application" (pode estar em português como "Aplicativo" no Firefox).

No painel esquerdo, expanda "Cookies" clicando na seta ao lado.

Clique em "contratos.sistema.gov.br" que aparece abaixo de Cookies.

Na lista da direita, localize a linha com o nome: contratosgovbr_session

## Passo 2.3 — Copiar o Cookie

Clique uma vez na linha "contratosgovbr_session" para selecioná-la (ela ficará azul).

Na área inferior da tela, você verá o valor completo do cookie (começa com "eyJ...").

Clique no campo de valor, pressione Ctrl+A (selecionar tudo) e depois Ctrl+C (copiar).

Ou: clique com o botão DIREITO do mouse na linha e escolha "Copiar valor".

O cookie foi copiado! Agora cole-o no campo correspondente do painel.

| 🔐 | O valor do cookie parece um texto longo e embaralhado como "eyJpdiI6IjFYSFZjV...". Isso é normal — é um código de segurança criptografado. |
| --- | --- |

# Parte 3 — Usando o Painel de Consulta

## Configuração Inicial

No campo "Alterar Chave" (canto superior direito), cole a chave da API obtida na Parte 1.

Clique "OK" para confirmar.

A chave ficará mascarada (aparece apenas os últimos 4 caracteres) por segurança.

| ✅ | O painel já vem pré-configurado com a chave atual do CMASM e com os dados do Pregão 90028/2024. Na maioria dos casos, não precisará alterar nada. |
| --- | --- |

## Módulo: Licitações

Esta é a tela principal. Consulta licitações do Governo Federal.

Campos de busca:

Cód. UG: código da Unidade Gestora (CMASM = 744030)

Cód. Modalidade: tipo de licitação (5 = Pregão Eletrônico)

Número: número do pregão (ex: 90028)

Ano: ano do pregão (ex: 2024)

Confira se os campos estão preenchidos corretamente.

Clique em "Buscar".

O resultado aparece na tabela abaixo.

Clique em uma linha para ver os detalhes: Empenhos, Itens Licitados, Contratos e Participantes.

| 🔍 | O modo "Por Processo" permite buscar pelo número do processo administrativo (formato: 63440.000197/2024-00). |
| --- | --- |

## Módulo: Notas Fiscais

Consulta Notas Fiscais Eletrônicas (NF-e) emitidas por fornecedores para o Governo Federal.

Informe o CNPJ do fornecedor (com ou sem pontuação).

Clique em "Buscar".

Clique em uma nota para ver os detalhes completos (chave de acesso, órgão destinatário, valor).

## Módulo: Fornecedor PJ

Consulta dados cadastrais de empresas pelo CNPJ.

Digite o CNPJ da empresa.

Clique em "Consultar".

O painel mostrará:

Razão Social e Nome Fantasia

Se é fornecedora de despesas ao governo

Se possui contratos ativos

Se consta em listas de sanção (CEIS, CEPIM, CNEP)

| ⚠️ | CEIS = Cadastro de Empresas Inidôneas e Suspensas. Se uma empresa aparece como "Sim" no CEIS, ela está impedida de contratar com o governo. |
| --- | --- |

## Módulo: Despesas

Consulta Notas Fiscais recebidas por um fornecedor específico. Este módulo mostra as NF-e que o governo recebeu de uma empresa.

Digite o CNPJ do fornecedor.

Clique em "Buscar NFs".

Clique em uma nota para ver o órgão destinatário, valor e evento mais recente.

| 📋 | Endpoints de empenhos e pagamentos requerem chave de API de nível elevado. Para solicitar, acesse portaldatransparencia.gov.br/api-de-dados e preencha o formulário de acesso ampliado. |
| --- | --- |

# Parte 4 — Erros Comuns e Soluções

| Erro / Mensagem | Causa | Solução |
| --- | --- | --- |
| HTTP 401 — Unauthorized | Chave da API inválida ou ausente | Acesse portaldatransparencia.gov.br/api-de-dados, faça login e copie novamente a chave. |
| HTTP 403 — Forbidden | Endpoint não permitido para sua chave | Solicite acesso ampliado no portal ou use apenas os endpoints disponíveis (NF-e, Licitações, PJ). |
| HTTP 400 — Bad Request | Parâmetro obrigatório ausente | Verifique se todos os campos da busca estão preenchidos corretamente. |
| Nenhum resultado | Dados não encontrados com esses filtros | Tente mudar o código de modalidade ou verificar o número do pregão. |
| Cookie inválido / dados não aparecem | Cookie de sessão expirado | Faça login novamente no Contratos.gov.br e repita o Passo 2.3 para copiar um novo cookie. |
| CORS / Bloqueado pelo navegador | O navegador bloqueou a requisição | Tente acessar o painel pelo Claude.ai (claude.ai) — não funciona em arquivo local. |
| "Configure a chave da API" | Campo de chave vazio | Clique em "Alterar Chave" e cole a chave da API. |

# Referência Rápida

## Dados do CMASM (pré-configurados)

| UASG | 744030 |
| --- | --- |
| CNPJ | 00.394.502/0001-44 |
| Cód. Modalidade (Pregão) | 5 |
| Pregão SRP principal | 90028/2024 |
| Nº PNCP | 00394502000144-1-019174/2024 |
| Código SIAFI (Marinha) | 52131 |

## URLs Importantes

| Portal da Transparência API | portaldatransparencia.gov.br/api-de-dados |
| --- | --- |
| Contratos.gov.br | contratos.sistema.gov.br |
| PNCP — Pregão 90028/2024 | pncp.gov.br/app/editais/00394502000144/2024/19174 |
| Swagger (documentação da API) | api.portaldatransparencia.gov.br/swagger-ui/index.html |
| ComprasNet (login) | comprasnet.gov.br |

## Modalidades de Licitação — Códigos

| 1 | Convite |
| --- | --- |
| 2 | Tomada de Preços |
| 3 | Concorrência |
| 4 | Concurso |
| 5 | Pregão Eletrônico |
| 6 | Dispensa de Licitação |
| 7 | Inexigibilidade |
| 8 | Credenciamento |
| 9 | Regime Diferenciado de Contratações (RDC) |

CMASM — Esquadrão de Tecnologia (ET) · UASG 744030 · São Gonçalo/RJ

Documento gerado em maio de 2026. Versão 1.0.
