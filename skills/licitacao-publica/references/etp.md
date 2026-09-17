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

## Estrutura — 13 elementos, na ordem do ETP Digital (IN 58/2022, art. 9º)

Obrigatórios (art. 9º, §1º; Lei 14.133, art. 18, §2º): **1, 5, 6, 7 e 13**.
Os demais podem ser omitidos **com justificativa** (o gerador emite AVISO).

| Nº | Chave JSON | Título do campo | Obrig. |
|----|-----------|-----------------|--------|
| 1 | `necessidade` | DESCRIÇÃO DA NECESSIDADE DA CONTRATAÇÃO | Sim |
| 2 | `requisitos` | REQUISITOS DA CONTRATAÇÃO | |
| 3 | `levantamento_mercado` | LEVANTAMENTO DE MERCADO E JUSTIFICATIVA DA ESCOLHA DA SOLUÇÃO | |
| 4 | `solucao` | DESCRIÇÃO DA SOLUÇÃO COMO UM TODO | |
| 5 | `quantidades` | ESTIMATIVA DAS QUANTIDADES | Sim |
| 6 | `valor` | ESTIMATIVA DO VALOR DA CONTRATAÇÃO | Sim |
| 7 | `parcelamento` | JUSTIFICATIVA PARA O PARCELAMENTO OU NÃO DA SOLUÇÃO | Sim |
| 8 | `correlatas` | CONTRATAÇÕES CORRELATAS E/OU INTERDEPENDENTES | |
| 9 | `pca` | ALINHAMENTO ENTRE A CONTRATAÇÃO E O PLANEJAMENTO (PCA) | |
| 10 | `resultados` | RESULTADOS PRETENDIDOS | |
| 11 | `providencias` | PROVIDÊNCIAS A SEREM ADOTADAS PREVIAMENTE À CELEBRAÇÃO DO CONTRATO | |
| 12 | `impactos_ambientais` | POSSÍVEIS IMPACTOS AMBIENTAIS E MEDIDAS MITIGADORAS | |
| 13 | `viabilidade` | POSICIONAMENTO CONCLUSIVO SOBRE A ADEQUAÇÃO DA CONTRATAÇÃO | Sim |

> A ordem da Lei (art. 18, §1º) é diferente: lá, PCA é o II e quantidades o IV. O sistema segue a IN.

---

## O que escrever em cada elemento

**1. Necessidade** — problema a resolver sob a ótica do interesse público; missão/setor afetado;
consequência da não contratação.
> "A presente contratação visa suprir a necessidade de [objeto] destinado ao [setor/missão],
> em razão de [justificativa técnica/operacional], cujo não atendimento implicará [consequência]."

**2. Requisitos** — requisitos necessários à escolha da solução, por desempenho (sem marca;
se citar referência, "ou equivalente"), normas técnicas, certificações, critérios de
sustentabilidade. Habilitação técnica pretendida pode ser antecipada aqui, proporcional ao objeto
(Súmula 272 TCU).

**3. Levantamento de mercado** — no mínimo 2 alternativas analisadas (compra, locação, adesão a
ata, outra tecnologia), com justificativa técnica e econômica da escolhida. Se houver poucos
fornecedores, rever requisitos restritivos (art. 9º, §2º).

**4. Solução como um todo** — o que será contratado, ciclo de vida, manutenção e assistência técnica
quando houver.

**5. Quantidades** — memória de cálculo (histórico de consumo, pontos, metragem) e interdependências
que gerem economia de escala. SRP: quantidades máximas, sem obrigação de aquisição total.

**6. Valor** — metodologia da pesquisa (IN SEGES/ME 65/2021, ver `planilha.md`), mediana de no mínimo
3 fontes por item, valor total. Preços unitários ficam no anexo (pode ser sigiloso até a licitação).
Informe `valor_total` no JSON: o gerador confere com a soma dos itens.

**7. Parcelamento** — por item/lote/global e por quê (princípio do parcelamento, art. 40, V, "b").
Agrupamento em lote exige justificativa técnica ou econômica.

**8. Contratações correlatas** — contratos vigentes que dependem desta, ou sobreposição de objeto.
"Não há" é resposta válida.

**9. PCA** — item do Plano de Contratações Anual do exercício, ou justificativa de demanda extra-PCA.

**10. Resultados pretendidos** — economicidade e melhor aproveitamento de recursos humanos, materiais
e financeiros.

**11. Providências prévias** — designação de gestor/fiscais, capacitação, adequação de ambiente.

**12. Impactos ambientais** — resíduos, baixo consumo de energia, logística reversa (Decreto 7.746/2012).

**13. Posicionamento conclusivo**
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
