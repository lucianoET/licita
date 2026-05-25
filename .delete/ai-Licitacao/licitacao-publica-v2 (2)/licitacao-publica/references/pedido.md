# Referência: Processamento do Pedido de Material

Esta referência detalha como receber, analisar e converter um pedido bruto
do setor demandante em input para a planilha do processo licitatório.

---

## Tipos de entrada e como processar

### Link direto de produto
Ex: https://www.mercadolivre.com.br/fonte-3a-12v/p/MLB2039727458

Ação:
1. Acessar o link e extrair: nome do produto, especificações principais, preço atual
2. Gerar descrição técnica por desempenho (não copiar o título da loja)
3. Registrar preço como V.REF.MERCADO
4. Sugerir CATMAT adequado

### Descrição completa
Ex: "Câmera Dome Intelbras 4 MP VIP 1430 D com Lente 2,8mm PoE IP67"

Ação:
1. Identificar fabricante e modelo a partir do texto
2. Buscar specs completas se necessário
3. Gerar descrição técnica padronizada
4. Buscar preço de referência de mercado

### Modelo / referência do fabricante
Ex: "VIP 1430 D", "TL-SG2210P", "XNB 720 BI"

Ação:
1. Identificar fabricante pelo modelo
2. Buscar specs e preço atual no mercado
3. Gerar descrição técnica padronizada

### Texto livre / genérico
Ex: "fita isolante", "parafuso m6 inox", "camera ip", "bobina fibra drop 1fo"

Ação:
1. Identificar a categoria de produto
2. Usar preço médio de mercado para a categoria
3. Gerar descrição genérica com especificações mínimas
4. Marcar com ⚠ para revisão — usuário deve confirmar especificação antes de publicar
5. Não bloquear o processo — incluir com o que foi possível identificar

### Busca genérica (link Google/ML search)
Ex: https://www.google.com/search?q=camera+ip

Ação: tratar como texto livre. Extrair o termo buscado e processar como texto livre.

---

## Regras gerais

### Quantidade padrão
Se não especificada: QTD SOL = 1

### Consolidação de itens duplicados
Mesmo produto com entradas diferentes → consolidar em um único item na aba PROCESSO.
Registrar na coluna OBS: "Consolidado dos itens X, Y e Z do pedido (entrada por link/descrição/modelo)."
Manter todos na aba PEDIDO para rastreabilidade.

### Itens sem preço definido
Marcar V.REF.MERCADO = [A PESQUISAR] em vermelho.
Não bloquear os demais itens.

### Verificação de embalagem
Para cada item, verificar se o mercado vende por unidade ou em embalagem.
Ver regras de otimização no SKILL.md (Etapa 1).
Registrar decisão na coluna EMBALAGEM/CONVERSÃO.

---

## Descrição técnica padronizada para o TR

Estrutura da descrição:
[TIPO DO EQUIPAMENTO], [ESPECIFICAÇÃO PRINCIPAL].
[PARÂMETROS TÉCNICOS DETALHADOS].
Certificação/normas: [quando aplicável].
Garantia mínima: [prazo].
Ref.: [Fabricante Modelo] ou equivalente/superior.

Exemplos:

Fonte chaveada:
FONTE DE ALIMENTAÇÃO CC 12 VDC / 3 A, BIVOLT.
Entrada 100–240 Vca, 50/60 Hz. Saída 12 Vcc ±5% / 3 A / 36 W.
Plug P4 5,5×2,1 mm, polaridade positiva central.
Proteção: curto-circuito, sobrecarga e sobretemperatura. Filtros EMI/EFI.
Cabo CA mínimo 1 m. Garantia mínima 12 meses.
Ref.: similar ao MLB2039727458 (ML) ou equivalente.

Câmera IP dome 4MP:
CÂMERA DE VÍDEO IP, TIPO DOME, 4 MP (2560×1440 px).
Lente 2,8 mm fixo, ângulo horizontal mínimo 100°. Infravermelho alcance mínimo 30 m.
Alimentação PoE IEEE 802.3af (máx. 12,95 W). IP67. H.265/H.264. ONVIF Perfil S.
Sensor 1/3" CMOS. WDR mínimo 120 dB. BLC, HLC, DWDR.
Certificação ANATEL obrigatória. Manual em português. Garantia mínima 12 meses.
Ref.: Intelbras VIP 1430 D G2 ou equivalente/superior.

Parafuso M6 inox — caixa 100 unidades:
PARAFUSO SEXTAVADO M6 AÇO INOX AISI 304 — CAIXA COM 100 UNIDADES.
Diâmetro M6, rosca MA 1,0 mm, comprimento [XX] mm, DIN 933, acabamento passivado.
Ref.: Ciser, SG, MIXPAR ou equivalente.

Fibra óptica drop 1FO:
CABO DE FIBRA ÓPTICA DROP, 1 FIBRA (1 FO), MONOMODO SM ITU-T G.657.A2.
Elementos de tração metálicos (2 cabos de aço). Bainha LSZH antichama.
Tensão de instalação máxima 600 N. Vão de instalação mínimo 80 m.
Atenuação: 1310 nm máx. 0,35 dB/km; 1550 nm máx. 0,21 dB/km.
Certificação ANATEL. Bobina com 1000 m.
Ref.: Intelbras, Condutti, Multiteck ou equivalente.

---

## Marcadores de status

Usar nas colunas de observação:

✅ — Item completo, pronto para o processo
⚠ — Item incompleto, revisar antes de publicar
❌ — Item bloqueado, não incluir sem definição
🔄 — Consolidado com outro(s) item(ns)
