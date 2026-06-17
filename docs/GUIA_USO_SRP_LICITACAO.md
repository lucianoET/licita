SRP Licitação — Guia de Uso | CMASM UASG 744030

**CENTRO DE MÍSSEIS E ARMAS SUBMARINAS**

CMASM — UASG 744030

**SRP LICITAÇÃO**

Sistema de Automação de Processos Licitatórios

**GUIA DE USO — PASSO A PASSO**

*Do pedido de material à planilha com preços do PNCP*

Versão 1.0 — Maio de 2026

*Elaborado com apoio do sistema Claude (Anthropic)*

# **1. O QUE ESTE SISTEMA FAZ**

O script srp_main.py automatiza a parte mais trabalhosa do processo licitatório: receber uma lista de materiais e gerar a planilha do processo com preços de referência do PNCP.

Em vez de pesquisar cada item manualmente no Compras.gov.br, você:

- Monta uma lista simples de itens (links, modelos ou descrições)

- Roda o script uma vez

- Recebe a planilha pronta com CATMAT, descrição técnica padronizada, valor de mercado, teto +30% e mediana PNCP

| **FLUXO RESUMIDO** PEDIDO (lista de itens)  →  srp_main.py  →  planilha PROCESSO.xlsx Com token do Compras.gov.br:  também cria itens na pesquisa de preços e preenche a mediana PNCP automaticamente. |
| --- |

# **2. REQUISITOS — O QUE VOCÊ PRECISA TER**

## **2.1. Python instalado no seu computador**

O script roda em Python 3.8 ou superior. Se não souber se tem Python instalado:

- Abra o Prompt de Comando (Windows: tecla Windows → digite cmd → Enter)

- Digite:  python --version  e pressione Enter

- Se aparecer algo como **Python 3.11.0**, está instalado. Se aparecer erro, instale.

Para instalar o Python (caso necessário):

- Acesse: https://www.python.org/downloads/

- Clique em "Download Python 3.x.x"

- Execute o instalador. IMPORTANTE: marque a opção "Add Python to PATH" antes de clicar em Install

## **2.2. Dependências Python**

Após instalar o Python, instale as bibliotecas necessárias. No Prompt de Comando:

| **COPIAR E COLAR NO PROMPT DE COMANDO:** pip install openpyxl unidecode |
| --- |

Aguarde a instalação concluir (aparecerá uma mensagem de sucesso).

## **2.3. Arquivos do script**

Você precisa de dois arquivos que estão neste pacote:

| **ARQUIVO** | PARA QUE SERVE |
| --- | --- |
| srp_main.py | O script principal — não precisa abrir ou editar |
| pedido_exemplo.txt | Modelo de pedido de material — copie e edite com seus itens |

# **3. INSTALAÇÃO — PASSO A PASSO**

## **3.1. Criar uma pasta de trabalho**

- Abra o Explorador de Arquivos (Windows)

- Crie uma pasta em local de fácil acesso. Sugestão: C:\SRP_Licitacao\

- Copie os arquivos srp_main.py e pedido_exemplo.txt para essa pasta

## **3.2. Verificar se o script funciona**

- Abra o Prompt de Comando

- Navegue até a pasta criada. Digite o comando abaixo e pressione Enter:

| **COMANDO:** cd C:\SRP_Licitacao |
| --- |

- Teste o script com o pedido de exemplo:

| **COMANDO:** python srp_main.py pedido_exemplo.txt |
| --- |

- Se tudo funcionar, aparecerá algo como:

| **SAÍDA ESPERADA:** [09:15:00] [INFO] Lendo pedido: pedido_exemplo.txt [09:15:00] [INFO] Itens recebidos: 8 [09:15:00] [INFO] Processando item 1/8: ... ... Concluído! Planilha: output\processo_pedido_exemplo.xlsx |
| --- |

A planilha processada ficará na subpasta output\ criada automaticamente.

# **4. MONTAR O PEDIDO DE MATERIAL**

## **4.1. Formato do arquivo de pedido**

O pedido é um arquivo de texto simples (.txt) ou planilha Excel (.xlsx). O formato mais prático é o .txt:

| **FORMATO DO PEDIDO.TXT:** # linhas com # são comentários (ignorados) # QUANTIDADE │ ENTRADA 10 │ https://www.mercadolivre.com.br/produto/link-completo 4  │ câmera dome intelbras VIP 1430 D 1  │ fita isolante 5  │ parafuso m6 inox 1  │ bobina fibra drop 1fo |
| --- |

## **4.2. Tipos de entrada aceitos**

| **TIPO** | COMO USAR / EXEMPLO |
| --- | --- |
| Link de produto | Cole o link completo da página do produto (Mercado Livre, KaBuM, TudoForte, Amazon, fabricante) |
| Modelo do fabricante | Digite só o código do modelo: VIP 1430 D, TL-SG2210P, XNB 720 BI |
| Descrição completa | Cole o título completo do produto copiado da loja ou catálogo |
| Texto livre | Descrição simples: fita isolante, parafuso m6 inox, nobreak 1kva |

## **4.3. Quantidade**

- Se especificada antes do |, é usada diretamente: **5 | parafuso m6 inox**

- Se não especificada, o script usa 1 como padrão

- Para embalagens (parafuso, fita, abraçadeira): você coloca a quantidade do setor (ex: 5 parafusos). O script otimiza automaticamente para a embalagem de mercado (ex: 1 caixa com 100 unidades)

## **4.4. Itens sem produto específico**

Se o link for de uma busca (Google, ML search), ou a descrição for muito genérica (ex: *câmera ip*), o script inclui o item com um valor médio de mercado e marca com ⚠ para revisão. Não bloqueia os demais itens.

# **5. RODAR O SCRIPT — SEM PESQUISA PNCP**

Esta é a opção mais simples: só processa o pedido e gera a planilha com valores de mercado.

- Abra o Prompt de Comando

- Navegue até a pasta do script: cd C:\SRP_Licitacao

- Execute:

| **COMANDO:** python srp_main.py meu_pedido.txt |
| --- |

- A planilha é salva em: output\processo_meu_pedido.xlsx

A planilha gerada tem duas abas:

| **ABA** | CONTEÚDO |
| --- | --- |
| PEDIDO | Lista de todos os itens do pedido original, com tipo de entrada e produto identificado |
| PROCESSO | Planilha do processo licitatório com: CATMAT, QTD SOL, QTD OTM, QTD, UN, embalagem, descrição técnica, valor de mercado, teto +30%, teto +50%, colunas para mediana PNCP |

# **6. PESQUISAR PREÇOS NO PNCP**

## **6.1. O que é necessário**

Para pesquisar preços no PNCP automaticamente, você precisa:

- Estar logado no Compras.gov.br no seu navegador (Chrome ou Edge)

- Ter uma pesquisa de preços já criada (ex: pesquisa 196/2026)

- Copiar o token de autenticação do navegador (validade: 10 minutos)

## **6.2. Como pegar o token do navegador**

- Abra o Chrome ou Edge

- Acesse: https://pesqpreco.estaleiro.serpro.gov.br

- Faça login com seu GOV.BR

- Pressione F12 para abrir as Ferramentas do Desenvolvedor

- Clique na aba Network (Rede)

- No filtro, selecione XHR ou Fetch

- Faça qualquer ação na tela (clique num botão, abra uma pesquisa)

- Uma ou mais requisições aparecerão na lista. Clique em qualquer uma

- Na aba Headers (Cabeçalhos), role até encontrar o campo Authorization

- Copie o valor completo (começa com **Bearer eyJ...**)

| **IMPORTANTE:** O token dura apenas 10 minutos. Cole o token IMEDIATAMENTE após copiar, sem fechar o navegador. Se expirar durante o processamento, o script avisa e pede um novo token. |
| --- |

## **6.3. Comando com pesquisa PNCP**

| **COMANDO:** python srp_main.py meu_pedido.txt --cotacao 1187422 O script vai pedir o token interativamente: Cole o token Bearer aqui: [cole aqui e pressione Enter] |
| --- |

Ou, se preferir passar o token direto na linha de comando:

| **COMANDO:** python srp_main.py meu_pedido.txt --cotacao 1187422 --token "Bearer eyJ..." |
| --- |

## **6.4. O que acontece durante a execução**

- O script cria cada item na pesquisa de preços do Compras.gov.br

- Para cada item, busca compras similares dos últimos 12 meses (esfera federal)

- Seleciona automaticamente 2-3 preços próximos ao valor de mercado

- Desabilita outliers (preços absurdamente altos ou baixos) — nunca exclui, só desabilita

- Obtém a mediana calculada pelo sistema

- Salva a planilha com checkpoint a cada item (caso haja interrupção)

- Ao final, baixa o CSV completo da pesquisa

O log no terminal mostra o progresso em tempo real:

| **EXEMPLO DE LOG:** [09:20:15] [INFO] [1/8] Fonte Chaveada 12V 3A Bivolt CFTV [09:20:16] [INFO]   5 fontes encontradas [09:20:17] [INFO]   Mediana PNCP: R$186,59 (2 fontes) [09:20:18] [INFO] [2/8] Câmera IP — genérica [09:20:19] [INFO]   3 fontes encontradas [09:20:20] [INFO]   Mediana PNCP: R$420,00 (3 fontes) ... Concluído! Itens com mediana PNCP: 7/8 |
| --- |

# **7. RENOVAR O TOKEN DURANTE O PROCESSAMENTO**

Se o token expirar no meio da execução, o script detecta e avisa:

| **MENSAGEM DO SCRIPT:** [AVISO] Token com menos de 60s! Renove o token antes de continuar. Cole o novo token Bearer (ou Enter para tentar continuar): |
| --- |

- Volte para o Chrome/Edge (sem fechar)

- Faça qualquer clique na tela do Compras.gov.br para gerar uma nova requisição

- Copie o novo Authorization Bearer do DevTools (F12 > Network > qualquer requisição)

- Cole no terminal e pressione Enter

O script continua do ponto onde parou. A planilha já foi salva com os itens processados até aquele momento (checkpoint).

# **8. VERIFICAR E AJUSTAR A PLANILHA**

## **8.1. Abrir a planilha**

A planilha fica em: C:\SRP_Licitacao\output\processo_[nome_do_pedido].xlsx

Abra no Microsoft Excel ou LibreOffice Calc.

## **8.2. Aba PROCESSO — o que verificar**

| **COLUNA** | O QUE VERIFICAR / AJUSTAR |
| --- | --- |
| CATMAT | Conferir se o código é adequado para o item. Ajustar se necessário. |
| QTD SOL / QTD OTM / QTD | Verificar se a otimização de embalagem faz sentido para o item |
| DESCRIÇÃO | Itens marcados em vermelho (⚠) precisam de especificação técnica antes de publicar |
| V.MERCADO | Conferir preço de referência — ajustar se o mercado mudou |
| MED.PNCP | Preenchida automaticamente se o script rodou com token. Preencher manualmente se necessário. |
| Δ% (Delta) | Mostra a variação entre mediana PNCP e preço de mercado. Se > 50% ou negativo, revisar. |
| V.UNIT.TR | Valor estimado para o TR. Usa mediana PNCP se disponível, senão teto +30%. |

## **8.3. Itens com ⚠ (alerta)**

Itens em vermelho com ⚠ têm descrição incompleta ou modelo não identificado. Antes de publicar o edital:

- Localize o item na aba PEDIDO para ver a entrada original

- Confirme o modelo ou especificação com o setor demandante

- Edite a coluna DESCRIÇÃO na aba PROCESSO com a especificação técnica correta

## **8.4. Ajuste fino no Compras.gov.br**

O script faz a seleção inicial das fontes automaticamente. Para revisar ou ajustar:

- Acesse a pesquisa de preços no Compras.gov.br

- Para cada item, verifique as fontes habilitadas e desabilitadas

- Ajuste pontualmente se necessário (habilitar/desabilitar fontes específicas)

- O sistema recalcula a mediana automaticamente

# **9. OUTROS MODOS DE USO**

## **9.1. Pedido em planilha Excel**

Em vez de .txt, você pode usar uma planilha .xlsx com:

- Coluna A: quantidade

- Coluna B: entrada (link, descrição ou modelo)

- Linha 1: cabeçalho (ignorado automaticamente)

| **COMANDO:** python srp_main.py meu_pedido.xlsx --cotacao 1187422 |
| --- |

## **9.2. Só baixar o CSV da pesquisa**

Se a pesquisa já foi feita e você só quer exportar o CSV:

| **COMANDO:** python srp_main.py --relatorio 1187422 --token "Bearer eyJ..." |
| --- |

## **9.3. Alterar a margem do teto**

Por padrão o teto é +30%. Para alterar (ex: +50% para itens de pouca concorrência):

| **COMANDO:** python srp_main.py meu_pedido.txt --margem 50 |
| --- |

## **9.4. Definir arquivo de saída**

| **COMANDO:** python srp_main.py meu_pedido.txt --saida C:\Licitacoes\SRP_2026.xlsx |
| --- |

# **10. SOLUÇÃO DE PROBLEMAS COMUNS**

| **PROBLEMA** | SOLUÇÃO |
| --- | --- |
| 'python' não reconhecido | Python não está no PATH. Reinstale Python marcando 'Add to PATH', ou use 'python3' no lugar de 'python'. |
| 'No module named openpyxl' | Execute: pip install openpyxl unidecode |
| Token expirado | O token dura 10 min. Copie um novo do DevTools do browser e cole quando o script pedir. |
| Erro 401 (não autorizado) | Token inválido ou expirado. Gerar novo token no browser. |
| Erro 400 (bad request) na busca PNCP | Período de busca inválido (PNCP aceita máx. 12 meses). O script já usa 12 meses por padrão. |
| Item sem mediana no PNCP | PNCP não tem compras similares no período. Usar teto +30% como estimativa (automático). |
| Planilha não abre | Verificar se o Excel está instalado. Usar LibreOffice Calc (gratuito) se necessário. |
| Script fecha sem mensagem | Rodar direto no Prompt de Comando (não por duplo clique) para ver a mensagem de erro. |

# **11. REFERÊNCIA RÁPIDA — COMANDOS**

| **TODOS OS COMANDOS DISPONÍVEIS:** # Processar pedido (sem PNCP): python srp_main.py pedido.txt # Processar pedido + pesquisar PNCP: python srp_main.py pedido.txt --cotacao 1187422 # Passar token direto na linha de comando: python srp_main.py pedido.txt --cotacao 1187422 --token "Bearer eyJ..." # Baixar CSV da pesquisa PNCP: python srp_main.py --relatorio 1187422 # Alterar margem do teto (padrão: 30%): python srp_main.py pedido.txt --margem 50 # Definir nome do arquivo de saída: python srp_main.py pedido.txt --saida saida.xlsx # Ver ajuda completa: python srp_main.py --help |
| --- |

# **12. INFORMAÇÕES TÉCNICAS**

| **CAMPO** | DETALHE |
| --- | --- |
| Script | srp_main.py — Python 3.8+ |
| Dependências | openpyxl, unidecode (instaladas com pip) |
| API utilizada | Pesquisa de Preços SERPRO (pesqpreco.estaleiro.serpro.gov.br) |
| Token | Bearer JWT, válido 10 minutos, gerado pelo Compras.gov.br |
| Pesquisa PNCP | 12 meses, esfera federal, SRP + compra direta |
| Seleção de fontes | 2-3 preços próximos ao valor de mercado. Outliers desabilitados (não excluídos). |
| Valor de referência | Mediana PNCP conforme IN SEGES/ME 65/2021 |
| Teto TR | Mediana PNCP se disponível; caso contrário, V.Mercado × (1 + margem%) |
| Checkpoint | Planilha salva após cada item processado no PNCP |
| Base legal | Lei 14.133/2021 │ IN SEGES/ME 65/2021 │ Decreto 11.462/2023 |

*Dúvidas ou problemas: registrar no sistema de acompanhamento do projeto.*

Página  de