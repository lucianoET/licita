# xCMASM · TODO / Backlog / Planos Futuros

> Status: Maio 2026 · versão 5.0

---

## 🔴 PRIORIDADE ALTA — Funcionalidades incompletas em módulos existentes

### Auth & Sessão
- [ ] Timeout de sessão por inatividade (ex: 8h — seguir `.env.example PORT TTL_HOURS`)
- [ ] Log de acesso: registrar login/logout com timestamp e IP simulado
- [ ] Perfil de acesso por seção: gestor só autoriza PS da sua lotação

### Serviços (PS → OS → SR)
- [ ] **SR (Solicitação de Recursos)** — o terceiro passo do workflow nunca foi implementado
  - SR de material → alimenta Estoque (baixa automática)
  - SR de transporte → alimenta Transportes (cria agendamento)
  - SR de local → alimenta Predial (cria reserva)
  - SR de serviço externo → registra fornecedor e NF
- [ ] Histórico de alterações em cada PS/OS (quem fez o quê e quando)
- [ ] Rejeição com motivo obrigatório
- [ ] Notificação visual quando uma PS do usuário logado muda de status
- [ ] Prazo em OS: alerta visual quando está vencendo (< 2 dias)

### Transportes
- [ ] Modal de detalhes do agendamento confirmado (ver motorista, veículo, obs)
- [ ] Histórico de viagens por veículo
- [ ] Exportação de escala de transportes (PDF/CSV)
- [ ] Controle de kilometragem: atualizar km ao concluir agendamento
- [ ] Integração com Manutenção: bloqueio automático de veículo com OS aberta

### Estoque
- [ ] Modal completo de `+ Item` (modal-novo-item-estoque) — atualmente stub
- [ ] Modal de `+ Entrada` e `− Saída` com campos: documento, fornecedor/requisitante, obs
- [ ] Relatório de consumo por período
- [ ] Requisição de material linkada a OS de Serviços (SR → Estoque)
- [ ] Controle de validade para itens perecíveis
- [ ] Alertas de reposição automáticos no dashboard

### Controle Vegetal
- [ ] Modal `+ Maquinário` (modal-novo-maq-vegetal)
- [ ] Modal `+ Atividade` com seleção de maquinário e operador
- [ ] Área cadastrada: polígonos das zonas verdes com frequência de corte
- [ ] Integração com horímetro: atualizar ao registrar atividade
- [ ] Programação de cortes por área (calendário)

### Locais & Predial
- [ ] Modal `+ Edificação` para cadastrar novas edificações
- [ ] Mapa/planta baixa simplificada da instalação (SVG interativo)
- [ ] Controle de chaves: quem está com qual chave de qual sala
- [ ] Integração com Serviços: ocorrência predial pode gerar OS automaticamente
- [ ] Salas com lotação: reserva respeita capacidade máxima

### Paiois
- [ ] Modal `+ Paiol` (modal-novo-paiol)
- [ ] Modal `+ Item de Inventário` com lote, validade, quantidade inicial
- [ ] Controle de acesso: log de quem entrou/saiu do paiol
- [ ] Alerta de validade: 180 dias, 90 dias, 30 dias
- [ ] Relatório de inventário periódico (mensal) com assinatura do responsável
- [ ] Integração com OS de Serviços: saída de material por OS

---

## 🟡 PRIORIDADE MÉDIA — Módulos planejados mas não iniciados

### Calibração (módulo existente — melhorias)
- [ ] Importação CSV de instrumentos
- [ ] Gerar documento de programação de calibração (lista mensal)
- [ ] Histórico completo por instrumento (todos os certificados anteriores)
- [ ] Alerta de vencimento no dashboard por módulo (GAMI, GAS, GM separados)

### Manutenção (módulo existente — melhorias)
- [ ] Plano preventivo completo: frequência por tipo de equipamento configurável
- [ ] Peças de reposição: link com Estoque (ao criar OS, reservar peças)
- [ ] Checklist de inspeção por ativo
- [ ] QR Code por ativo para abertura rápida de OS via celular
- [ ] Exportar histórico de manutenção de um ativo (PDF)

### Serviço de Estado
- [ ] Escala de serviço: plantões (OSD, OID, Quarto de Serviço)
- [ ] Motorista de Serviço: escala mensal com visualização
- [ ] Lançador de ilha: roteiro fixo de horários (saída 07:00, 12:00, 17:30)
- [ ] Oficial de Serviço do Dia: designação diária com roteiro e passagem de serviço
- [ ] Livro de Quarto digital: registro de ocorrências do plantão
- [ ] Integração com organograma: só militares CMASM podem ser escalados

### Recursos Humanos / Pessoal
- [ ] Férias e licenças: controle de períodos por militar
- [ ] Cursos e qualificações: registro por pessoa com validade
- [ ] Avaliações de desempenho: TAF, ficha de conceito
- [ ] Organograma com fotos (upload de foto por usuário)
- [ ] Quadro de pessoal presente/ausente do dia

### Contratos e Licitações (CMASM-30)
- [ ] Registro de contratos ativos: fornecedor, objeto, vigência, valor
- [ ] Alerta de vencimento de contratos
- [ ] Integração com Estoque (NFs vinculadas a contratos)
- [ ] DFD, ETP, Termo de Referência — formulários padronizados
- [ ] Pesquisa de preços PNCP (integração API externa — requer conexão)

### Comunicação Interna
- [ ] Avisos e comunicados: admin publica, todos visualizam no dashboard
- [ ] Mensagens diretas entre usuários (BroadcastChannel ou localStorage polling)
- [ ] Boletim Interno digital: criação e publicação de BIs

---

## 🟢 PRIORIDADE BAIXA — Roadmap futuro

### IoT / Telemetria ESP32
- [ ] Bridge Python/Raspberry Pi ↔ ESP32 via MQTT (Mosquitto)
- [ ] Endpoint local REST: `POST /telemetria` recebe JSON do bridge
- [ ] Dados por veículo/embarcação: GPS (lat/lon), temperatura motor, vibração
- [ ] Mapa de posicionamento em tempo real (Leaflet.js + tile local)
- [ ] Histórico de rotas por veículo
- [ ] RFID: registro automático de saída/retorno do cais/garagem
- [ ] Alertas de temperatura: motor acima de 95°C → notificação em Transportes

### BMS (Building Management System)
- [ ] Sensores de temperatura por ambiente (ESP32 + DHT22)
- [ ] Consumo elétrico por edificação (via medidor com saída RS-485)
- [ ] Nível de cisternas e reservatórios
- [ ] Dashboard predial em tempo real com mapa da instalação
- [ ] Histórico de consumo de água/energia com gráficos mensais

### Migração para Stack Laravel + Docker
- [ ] PRD já gerado (sessão anterior — disponível em project files)
- [ ] Docker Compose com: app, nginx, postgres, redis, websockets, mqtt
- [ ] Laravel 10+ / PHP 8.2 backend
- [ ] Vue.js 3 + CoreUI Free Edition frontend
- [ ] Migração dos dados do localStorage para PostgreSQL 15
- [ ] Auth com JWT + refresh tokens
- [ ] WebSockets para notificações em tempo real (substituir polling)
- [ ] API REST documentada com OpenAPI/Swagger
- [ ] RBAC completo por módulo e operação

### Mobile
- [ ] PWA: manifest.json + service worker para uso offline
- [ ] Interface responsiva para tablets (patrulha, depósito, cais)
- [ ] QR Code scanner via câmera do celular (ativos, paiois)

### Relatórios e BI
- [ ] Relatório mensal de OS por departamento (exportar PDF)
- [ ] Indicadores de manutenção: MTBF, MTTR por ativo
- [ ] Consumo de estoque por período e por seção
- [ ] Painel gerencial: KPIs consolidados para Direção

---

## 🔧 DÍVIDA TÉCNICA

- [ ] `editCargo()` / `salvarCargo()` — modal existe mas função edit não preenche select de ocupante corretamente
- [ ] `populateUserSelect()` usa nome como `value` em vez de `id` — inconsistente com o resto
- [ ] `renderAdminDB()` não conta dados dos módulos novos (estoque, vegetal, predial, paiois)
- [ ] `exportBackup()` / `importBackup()` não incluem módulos novos
- [ ] `clearAllData()` não limpa chaves dos módulos novos
- [ ] Dashboard: cards de módulo não refletem status de estoque/paiois
- [ ] IDs em módulos novos usam `Date.now()` — possível colisão em loop
- [ ] `fmtDateSimple()` não trata datas no formato `ISO completo` corretamente

---

## ✅ CONCLUÍDO (histórico)

- [x] Single-file HTML unificado (todos os módulos separados → xcmasm.html)
- [x] Login com identificação parcial (nome/NIP/lotação/e-mail, case-insensitive)
- [x] Acesso visitante (somente leitura, sem senha)
- [x] TMFT com seed data real (15 pessoas)
- [x] Cargos com CRUD e ocupante linkado
- [x] Organograma colapsável (Regimento Interno Nov/2024, 29 nós)
- [x] Fluxo PS → OS (criação, autorização, rejeição, execução, conclusão)
- [x] Kanban de OS por status
- [x] Transportes: frota (viatura/embarcação/máquina), agendamento 2 fases
- [x] Serviço do Dia: Motorista do Diretor + MS com histórico
- [x] Manutenção CMMS: ativos, OS corretiva/preventiva, horímetro
- [x] Calibração: instrumentos, KPIs, alertas de vencimento
- [x] Dashboard com KPIs globais, badge de alertas, relógio
- [x] Lazy rendering (boot rápido — apenas dashboard na inicialização)
- [x] Tema dark/light com persistência
- [x] Backup/restore JSON
- [x] Guard de visitante em todas as funções de escrita
- [x] Módulo Estoque (estrutura + seed + CRUD básico)
- [x] Módulo Controle Vegetal (maquinário + atividades + OS)
- [x] Módulo Locais & Predial (edificações + reservas + ocorrências)
- [x] Módulo Paiois (inventário + movimentações + alertas de validade)

---

*Atualizado em: Maio 2026*
