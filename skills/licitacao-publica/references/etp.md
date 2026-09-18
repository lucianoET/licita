# Referência: ETP – Estudo Técnico Preliminar

**Base legal:** IN SEGES/ME nº 58/2022, art. 9º (elementos) e art. 14 (exceções) |
Lei nº 14.133/2021, art. 18, §§1º e 2º
**Gerador:** `scripts/docs_processo.py etp` (chaves do JSON em `conteudo-json.md`)

---

## Quando é exigido (IN 58/2022, art. 14)

O ETP é a regra em toda contratação. Exceções:

- **Facultado:** art. 75, I e II (dispensa por valor), VII e VIII (guerra/calamidade, emergência)
  da Lei 14.133, e art. 90, §7º.
- **Dispensado:** art. 75, III (licitação deserta/fracassada mantidas as condições) e
  prorrogações de contratos de serviços e fornecimentos contínuos.

SRP: o ETP é o ponto de partida; a ata de registro de preços não dispensa o ETP.
Não há limiar de valor para exigir o ETP.

---

## Estrutura — campos do ETP Digital (IN 58/2022, art. 9º)

Numeração, títulos e ordem conferidos contra ETP real impresso pelo sistema
(`examples/samples/ETP744030_000041_2026.pdf`). **O campo 1 é "Informações Básicas"**
(nº do processo, preenchido pelo sistema): o texto redigido começa no campo 2. O campo 16,
"Responsáveis", são as assinaturas eletrônicas.

Obrigatórios (art. 9º, §1º; Lei 14.133, art. 18, §2º): **necessidade, quantidades, valor,
parcelamento e viabilidade**. Os demais podem ser omitidos **com justificativa** (o gerador
emite AVISO).

| Nº na tela | Chave JSON | Título do campo | Obrig. |
|----|-----------|-----------------|--------|
| 2 | `necessidade` | DESCRIÇÃO DA NECESSIDADE | Sim |
| 3 | `area_requisitante` | ÁREA REQUISITANTE (no sistema é tabela área/responsável) | |
| 4 | `requisitos` | DESCRIÇÃO DOS REQUISITOS DA CONTRATAÇÃO | |
| 5 | `levantamento_mercado` | LEVANTAMENTO DE MERCADO | |
| 6 | `solucao` | DESCRIÇÃO DA SOLUÇÃO COMO UM TODO | |
| 7 | `quantidades` | ESTIMATIVA DAS QUANTIDADES A SEREM CONTRATADAS | Sim |
| 8 | `valor` | ESTIMATIVA DO VALOR DA CONTRATAÇÃO | Sim |
| 9 | `parcelamento` | JUSTIFICATIVA PARA O PARCELAMENTO OU NÃO DA SOLUÇÃO | Sim |
| 10 | `correlatas` | CONTRATAÇÕES CORRELATAS E/OU INTERDEPENDENTES | |
| 11 | `pca` | ALINHAMENTO ENTRE A CONTRATAÇÃO E O PLANEJAMENTO | |
| 12 | `resultados` | BENEFÍCIOS A SEREM ALCANÇADOS COM A CONTRATAÇÃO (art. 9º, IX) | |
| 13 | `providencias` | PROVIDÊNCIAS A SEREM ADOTADAS (art. 18, §1º, X) | |
| 14 | `impactos_ambientais` | POSSÍVEIS IMPACTOS AMBIENTAIS | |
| 15 | `viabilidade` | DECLARAÇÃO DE VIABILIDADE (art. 18, §1º, XIII) | Sim |

> A ordem da Lei (art. 18, §1º) é diferente: lá, PCA é o II e quantidades o IV. O sistema segue a IN.
> O campo "Valor (R$)" da seção 8 é numérico e separado do texto. A tabela de itens é inserida pelo
> próprio sistema dentro da seção 6 — não escreva tabela em nenhum campo.

---

## O que escrever em cada campo (números da tela)

**2. Descrição da necessidade** — problema a resolver sob a ótica do interesse público;
missão/setor afetado; consequência da não contratação. O sistema aceita subitens: no ETP real
o campo traz "2.1 Justificativa de Necessidade" (operacional) e "2.2 Justificativa Técnica"
(dimensionamento, manuais, histórico).
> "A presente contratação visa suprir a necessidade de [objeto] destinado ao [setor/missão],
> em razão de [justificativa técnica/operacional], cujo não atendimento implicará [consequência]."

**3. Área requisitante** — no sistema é uma tabela de duas colunas: setor e responsável
(ex.: "Divisão de Manutenção Especializada" | "1T(RM2-EN) Fulano"). No JSON, uma linha de texto.

**4. Requisitos da contratação** — requisitos necessários à escolha da solução, por desempenho
(sem marca; se citar referência, "ou equivalente"), normas técnicas, certificações, critérios de
sustentabilidade. Habilitação técnica pretendida pode ser antecipada aqui, proporcional ao objeto
(Súmula 272 TCU).

**5. Levantamento de mercado** — no mínimo 2 alternativas analisadas (compra, locação, adesão a
ata, outra tecnologia), com justificativa técnica e econômica da escolhida. Se houver poucos
fornecedores, rever requisitos restritivos (art. 9º, §2º).

**6. Solução como um todo** — o que será contratado, ciclo de vida, manutenção e assistência técnica
quando houver. É neste campo que o sistema insere a tabela de itens — não escreva a tabela.

**7. Quantidades** — memória de cálculo (histórico de consumo, horas de operação, pontos, metragem)
e interdependências que gerem economia de escala. SRP: quantidades máximas, sem obrigação de
aquisição total.

**8. Valor** — o sistema tem um campo numérico "Valor (R$)" e o texto. No texto: metodologia da
pesquisa (IN SEGES/ME 65/2021, ver `planilha.md`), mediana de no mínimo 3 fontes por item, valor
total e, quando for o caso, o enquadramento no limite de dispensa (art. 75). Preços unitários ficam
no anexo (podem ser sigilosos até a licitação). Informe `valor_total` no JSON: o gerador confere com
a soma dos itens.

**9. Parcelamento** — por item/lote/global e por quê (princípio do parcelamento, art. 40, V, "b").
Agrupamento em lote exige justificativa técnica ou econômica.

**10. Contratações correlatas** — contratos vigentes que dependem desta, ou sobreposição de objeto.
"Não há" é resposta válida.

**11. Alinhamento com o planejamento** — item do Plano de Contratações Anual do exercício, ou
justificativa de demanda extra-PCA, e a ligação com os objetivos institucionais.

**12. Benefícios a serem alcançados** (art. 9º, IX) — resultados mensuráveis: economicidade,
disponibilidade, redução de parada, melhor aproveitamento de recursos humanos e materiais.

**13. Providências a serem adotadas** (art. 18, §1º, X) — designação de gestor/fiscais, capacitação,
adequação de ambiente. "Não há providências específicas" é resposta válida quando a equipe já exerce
a função.

**14. Possíveis impactos ambientais** — resíduos, consumo de energia, logística reversa
(Decreto 7.746/2012; Lei 12.305/2010 para descarte).

**15. Declaração de viabilidade** (art. 18, §1º, XIII) — declaração + justificativa nos três planos:
técnica (disponibilidade de mercado, equivalentes), econômica (valor sustentado em pesquisa) e
operacional (por que não pode ser postergada).
> "Com base nos elementos deste Estudo Técnico Preliminar, declara-se VIÁVEL a contratação
> pretendida, recomendando-se o prosseguimento com a elaboração do Termo de Referência."

---

## Erros comuns no ETP — evitar

| Erro | Consequência | Correção |
|------|-------------|----------|
| Copiar o TR no ETP | ETP perde função de planejamento | ETP é análise; TR é prescrição |
| Omitir análise de alternativas | TCU pode questionar a escolha | Documentar pelo menos 2 alternativas |
| Usar preço de fornecedor único | Estimativa irreal | Mínimo 3 fontes distintas |
| Omitir elemento não obrigatório sem justificar | Descumpre art. 18, §2º | Escrever por que não se aplica |
| ETP genérico sem dados da unidade | Não atende o art. 18 | Personalizar para a necessidade real |
| Tabela de itens no corpo | Sistema não preserva tabelas | Itens no anexo / Anexo I do TR |

---

## Checklist ETP

- [ ] Elementos 1, 5, 6, 7 e 13 preenchidos
- [ ] Elementos omitidos com justificativa
- [ ] Mínimo 2 alternativas de solução analisadas
- [ ] Mínimo 3 fontes de preços por item (mediana)
- [ ] `valor_total` igual à soma dos itens
- [ ] Nenhuma marca sem "ou equivalente"
- [ ] Item do PCA registrado
- [ ] `docs_processo.py etp` sem ERRO
