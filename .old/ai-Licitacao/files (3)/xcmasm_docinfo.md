# xCMASM · Documentação do Sistema

> **xCMASM ERP v5.0** — Sistema de Gestão Integrada  
> Centro de Mísseis e Armas Submarinas da Marinha · UASG 744030  
> São Gonçalo, RJ

---

## 1. Visão Geral

O xCMASM é um sistema ERP (Enterprise Resource Planning) single-file desenvolvido para gerenciar as operações do CMASM. Roda diretamente no navegador sem necessidade de servidor, banco de dados externo ou instalação — basta abrir o arquivo `xcmasm.html`.

**Características principais:**
- Arquivo HTML único (~3.500 linhas) com CSS, HTML e JS embutidos
- Dados persistidos em `localStorage` com prefixo `xcmasm_`
- 11 módulos funcionais integrados em uma interface unificada
- Suporte a múltiplos usuários com papéis de acesso
- Tema claro/escuro
- Acesso visitante (somente leitura, sem autenticação)
- Backup/restore JSON completo

---

## 2. Arquitetura

### 2.1 Stack Tecnológica

```
Frontend:  HTML5 + CSS3 + Vanilla JavaScript (ES2020)
Fontes:    IBM Plex Sans + IBM Plex Mono (Google Fonts CDN)
Storage:   localStorage (navegador) — sem backend
Auth:      Hash deterministico simples (sem bcrypt — uso local apenas)
Theme:     CSS Custom Properties + data-theme="dark|light"
```

### 2.2 Estrutura do Arquivo

```
xcmasm.html
├── <head>
│   ├── Meta charset, viewport, title
│   └── <style> ~800 linhas de CSS global
│
├── <body>
│   ├── #login-screen          Tela de login (flex, centralizada)
│   ├── #app (display:grid)
│   │   ├── .topbar            Logo · Módulo ativo · Badge status · Avatar
│   │   ├── .sidebar           Navegação · Avatar · Botões Perfil/Sair
│   │   └── .main              11 páginas (.page, só 1 .active por vez)
│   ├── #toast-area            Notificações temporárias
│   └── [modais]               ~14 modais (display:none por padrão)
│
└── <script> ~2.500 linhas de JS
    ├── DB object              Interface localStorage
    ├── SEED_* constants       Dados iniciais de cada módulo
    ├── Auth functions         hashPw, doLogin, loginVisitante, doLogout
    ├── initApp()              Boot da aplicação
    ├── showPage()             Navegação + lazy render
    ├── [Módulo A]             get/save/render/CRUD para cada módulo
    ├── [Módulo B]             ...
    ├── Helpers                toast, setText, fmtDate, badges, populates
    └── DOMContentLoaded       Restore theme + session
```

### 2.3 Layout CSS Grid

```
body
└── #app  →  display: grid
             grid-template-columns: 220px 1fr
             grid-template-rows: 48px 1fr

┌─────────────────────────────────────────────────┐
│ .topbar  [col 1-3, row 1]  48px                 │
├──────────┬──────────────────────────────────────┤
│          │                                      │
│ .sidebar │  .main                               │
│  220px   │  1fr (overflow-y: auto)              │
│  [col 1] │  [col 2]                             │
│  [row 2] │  [row 2]                             │
│          │                                      │
└──────────┴──────────────────────────────────────┘
```

### 2.4 Fluxo de Boot

```
DOMContentLoaded
    │
    ├── Restaurar tema (localStorage xcmasm_theme)
    │
    ├── Restaurar sessão (xcmasm_session)
    │   ├── Sessão válida → initApp()
    │   └── Sem sessão → mostrar #login-screen
    │
initApp()
    ├── Mostrar #app
    ├── updateUserUI() — avatar, nome, cargo
    ├── initAdminVisibility() — mostrar/ocultar seção Admin
    ├── initDashboard() — único módulo renderizado no boot (lazy)
    ├── populateSelects() — preencher selects de usuários/ativos
    └── setInterval(updateDashClock, 1000)
```

---

## 3. Módulos e Funcionalidades

### 3.1 Autenticação

**Identificação:** busca parcial case-insensitive por:
- Nome completo
- NIP / Matrícula
- Lotação (ex: CMASM-21)
- E-mail

**Papéis de acesso (role):**

| Role | Descrição | Permissões |
|---|---|---|
| `admin` | Administrador | Acesso total, incluindo seção Administração |
| `gestor` | Gestor | Autoriza PS, confirma agendamentos, gerencia módulos |
| `operador` | Operador | Cria PS, registra dados operacionais |
| `visualizador` | Visualizador | Somente leitura das telas (sem modificar dados) |
| `visitante` | Acesso anônimo | Somente leitura, sem persistência de sessão |

**Hash de senha:** `hashPw()` — função determinística simples baseada em charCode XOR. **Adequada apenas para uso local/intranet — não usar em ambiente exposto à internet.**

---

### 3.2 Dashboard

**Componentes:**
- **KPIs globais (6):** Pessoal TMFT, OS Abertas, Agendamentos Pendentes, Ativos com Pendência, Frota (prontos/total), Calibrações
- **Badge topbar:** `● Sistema OK` verde / `⚠ N alertas` âmbar quando há calibrações vencidas ou ativos INOP/MANUT
- **Ações Rápidas:** Nova PS, Agendar Veículo, OS Manutenção, Registro de Calibração
- **Últimas OS:** tabela das 5 OS mais recentes com link para Serviços
- **Status dos Módulos:** cards clicáveis para Serviços, Transportes, Manutenção, Calibração com contadores

---

### 3.3 Pessoal (TMFT)

**Tabela Mestra de Força de Trabalho** — fonte de verdade para militares e civis.

**Campos por pessoa:** NIP/Matrícula, Nome, Posto/Graduação, Tipo (MIL/CIV), Departamento, Seção/Lotação, Função.

**Operações:** Busca por nome/NIP/seção · Filtro por departamento e tipo · Adicionar / Editar / Remover · Exportar CSV.

**Seed inicial:** 15 registros (dados reais CMASM-20, Div. Torpedos, GAS, GM, Infraestrutura, Administração).

---

### 3.4 Cargos

**Estrutura de cargos** extraída do Regimento Interno.

**Campos:** Código (ex: CMASM-21.1), Denominação, Nível (Direção/Departamento/Grupo/Divisão/Seção/Assessoria), Tipo, Ocupante (link para usuário).

**Status automático:** Vago (sem ocupante) / Ocupado (com ocupante).

**Seed inicial:** 8 cargos dos níveis mais altos.

---

### 3.5 Organograma

**Árvore colapsável** baseada no Regimento Interno de Novembro/2024.

**Estrutura hierárquica (29 nós):**
```
CMASM (root)
├── Direção [CMASM-01]
│   ├── Ass. Comunicação Social [01.1]
│   ├── Ass. Planejamento [01.2]
│   ├── Ass. Jurídica [01.3]
│   └── Ass. Segurança [01.4]
├── Vice-Direção [CMASM-02]
│   ├── SECOM [02.1]
│   └── SPD [02.2]
├── Dpto. Infraestrutura [CMASM-10]
│   ├── Div. Obras e Serviços [11] → Seção Transportes [11.2]
│   ├── Div. Comunicações [12]
│   └── Div. Segurança do Trabalho [13]
├── Dpto. Armas [CMASM-20]
│   ├── Grupo GAMI [21]
│   │   ├── Div. Torpedos Leves [21.1]
│   │   ├── Div. Torpedos Pesados [21.2]
│   │   └── Seção F21 [21.3]
│   ├── Grupo GAS [22]
│   │   ├── Div. Armas Submarinas [22.1]
│   │   └── Div. Sonar [22.2]
│   └── Grupo GM [23]
│       ├── Div. Mísseis [23.1]
│       └── Div. Lançamento [23.2]
└── Dpto. Administração [CMASM-30]
    ├── Div. Pessoal [30.1]
    ├── Div. Finanças [30.2]
    └── Div. Suprimento [30.3]
```

---

### 3.6 Serviços (PS → OS)

**Workflow de 2 etapas:**

```
Qualquer usuário         Gestor/Admin             Executor
      │                       │                       │
 Cria PS ──────────► Autoriza / Rejeita ──────► Gera OS ──► Em Andamento ──► Concluída
  (pendente)          (autorizada/rejeitada)    (aberta)
```

**PS (Pedido de Serviço):** Solicitante, Destino, Assunto, Descrição, Prioridade, Data Necessária.  
**OS (Ordem de Serviço):** Gerada a partir de PS autorizada. Executor, Prazo, Prioridade.  
**Kanban:** 4 colunas — Pendente / Autorizada / Em Andamento / Concluída.  
**SR (Solicitação de Recursos):** planejado — não implementado.

---

### 3.7 Transportes

**Gestão da Seção de Transportes CMASM-11.2.**

**Frota gerenciada:**
- Viaturas (Ford Transit, Mercedes Sprinter)
- Embarcações (LCM CMASM-01, Bote BX-01)
- Máquinas de Peso (Empilhadeiras, Guindaste, Trator)

**Status:** `P` (Pronto) · `OR` (Operando com Restrição) · `INOP` (Inoperante) · `MANUT` (Em Manutenção)

**Fluxo de agendamento (2 fases):**
1. **Solicitante:** pede data, destino, finalidade (pode ser em nome de outro)
2. **Seção de Transportes:** atribui veículo + motorista → status `confirmado`

**Serviço do Dia:** Motorista do Diretor + Motorista de Serviço (13:30-15:00) com roteiro e histórico.

**Sincronização com Manutenção:** criar OS corretiva → veículo muda para MANUT; concluir OS → veículo volta para P.

---

### 3.8 Manutenção (CMMS)

**Computerized Maintenance Management System** para todos os ativos pesados.

**Ativos gerenciados:** Empilhadeiras diesel/elétrica, Guindaste, Quadriciclo, Trator + qualquer ativo cadastrável.

**OS de Manutenção (OSM):** Corretiva (automático MANUT) / Preventiva / Preditiva.

**Fluxo:** Aberta → Em Andamento → Concluída (restaura ativo para P e registra data).

**Aba Preventiva:** Cards por ativo com barra de progresso do intervalo de horas, próxima manutenção, histórico. Botão de atualização de horímetro.

**Intervalos padrão por categoria:**
- Empilhadeira diesel: 250h
- Empilhadeira elétrica: 500h
- Guindaste/Trator/Quadriciclo: 250h
- Embarcação: 200h

---

### 3.9 Calibração

**Controle de calibração de instrumentos de medição.**

**Campos:** Tag, Instrumento, Fabricante, Nº Série, Data Última/Próxima Calibração, Laboratório, Certificado, Seção, Localização.

**Status automático por prazo:**
- Dentro do prazo: badge verde `OK`
- Dentro de 30 dias: badge âmbar `A Vencer`
- Vencido: badge vermelho `VENCIDO`

**KPIs:** OK / A Vencer (30d) / Vencido / Total.

**Dashboard integration:** badge topbar mostra alerta quando há calibrações vencidas.

---

### 3.10 Estoque

**Almoxarifado e controle de materiais.**

**Campos por item:** Código, Descrição, Categoria, Unidade, Saldo Atual, Mínimo, Máximo, Localização.

**Categorias:** Ferramenta, Elétrico, Hidráulico, EPI, Limpeza, Escritório, Peça de Reposição, Combustível/Lubrificante.

**Status automático:** OK (saldo ≥ mínimo) / Baixo (0 < saldo < mínimo) / Zerado (saldo = 0).

**Movimentações:** Entrada/Saída com responsável, documento e obs. Histórico de 50 últimas.

**Alertas:** tab dedicada com cards de todos os itens abaixo do mínimo + barra de progresso.

**Movimentação rápida:** botões `+` e `−` direto na tabela (prompt).

---

### 3.11 Controle Vegetal

**Gerenciamento de maquinário de corte e atividades de controle de vegetação.**

> **Escopo separado** da Manutenção geral por decisão arquitetural — maquinário de corte não se mistura com veículos/equipamentos industriais.

**Tipos de maquinário:** Roçadeira Costal, Trator de Corte, Motosserra, Roçadeira de Roda, Soprador.

**Status:** P / OR / INOP / MANUT (mesmo padrão que Transportes).

**OS de Manutenção Vegetal (OSV):** ciclo próprio, não aparece na Manutenção geral.

**Atividades:** registro de corte por data, área, maquinário, operador e horas.

---

### 3.12 Locais & Predial

**Gerenciamento de edificações e espaços.**

**Edificações cadastradas (seed):** Prédio Principal, Galpão de Manutenção, Garagem, Laboratório GAMI, Laboratório GAS/GM, Rancho, Pórtico de Entrada.

**Tipos:** Administrativo, Industrial, Garagem, Laboratório, Serviço, Segurança.

**Reservas:** solicitação de uso de espaço com data, período e finalidade.

**Ocorrências prediais:** registro de problemas (Elétrica, Hidráulica, Estrutural, Segurança, Limpeza) por edificação com ciclo aberta → resolvida.

---

### 3.13 Paiois

**Controle de paiois, inventário de material e movimentações.**

**Tipos de paiol:** Munição, Torpedo, Explosivo, Inerte (treinamento).

**Campos de inventário:** Item, Tipo, Quantidade, Unidade, Lote, Validade, Status.

**Alerta de validade:** < 180 dias → `A Vencer`; vencido → `VENCIDO`.

**Movimentações:** Entrada/Saída com autorização, documento e rastreabilidade.

**KPIs:** Total de paiois, itens com validade próxima (<180d), movimentações do mês.

---

### 3.14 Usuários (Admin)

**Gestão de contas de acesso.**

**CRUD completo:** criar, editar, excluir (exceto o próprio usuário logado).

**Reset de senha:** admin redefine para `1234`; usuário pode alterar a própria senha em Perfil.

**Indicador de senha:** `Padrão` (ainda usa 1234) / `Personalizada`.

---

## 4. Dados — localStorage

### 4.1 Estrutura completa

| Chave (`xcmasm_`) | Tipo | Módulo | Seed? |
|---|---|---|---|
| `session` | Object | Auth | — |
| `theme` | String | UI | `'dark'` |
| `users` | Array | Usuários | Sim (13) |
| `tmft` | Array | Pessoal | Sim (15) |
| `cargos` | Array | Cargos | Sim (8) |
| `ps` | Array | Serviços | — |
| `os` | Array | Serviços | — |
| `frota` | Array | Transportes | Sim (8) |
| `agenda` | Array | Transportes | — |
| `ms_servico` | Object | Transportes | — |
| `ativos` | Array | Manutenção | Sim (5) |
| `os_manut` | Array | Manutenção | — |
| `calib` | Array | Calibração | Sim (4) |
| `estoque` | Array | Estoque | Sim (8) |
| `mov_estoque` | Array | Estoque | Sim (2) |
| `maq_vegetal` | Array | Vegetal | Sim (4) |
| `ativ_vegetal` | Array | Vegetal | Sim (2) |
| `os_vegetal` | Array | Vegetal | — |
| `edificacoes` | Array | Predial | Sim (7) |
| `reservas` | Array | Predial | — |
| `ocorrencias` | Array | Predial | — |
| `paiois` | Array | Paiois | Sim (4) |
| `inv_paiois` | Array | Paiois | Sim (5) |
| `mov_paiois` | Array | Paiois | — |

**Total:** 24 chaves · ~150 registros seed.

### 4.2 Interface DB

```js
const DB = {
  get(key, default)   // JSON.parse(localStorage.getItem('xcmasm_'+key)) ?? default
  set(key, value)     // localStorage.setItem('xcmasm_'+key, JSON.stringify(value))
  del(key)            // localStorage.removeItem('xcmasm_'+key)
}
```

### 4.3 Seed Data

- Seeds são constantes JS (`const SEED_*`)
- Usadas como fallback quando a chave não existe no localStorage
- Getters sempre retornam cópia: `.map(x=>({...x}))` evita mutação

### 4.4 Backup/Restore

- **Export:** JSON com todas as 24 chaves + timestamp
- **Import:** restaura chave por chave, chama `initApp()` ao final
- **Limpar:** remove todas as chaves, app reinicia com seeds na próxima visita

---

## 5. Conexões entre Módulos

```
┌──────────────────────────────────────────────────────────────────┐
│                        FLUXO DE DADOS                            │
│                                                                  │
│  Usuários ──► Todos os módulos (SESSION, populateUserSelect)     │
│                                                                  │
│  TMFT ──────► Transportes (motoristas)                           │
│                                                                  │
│  PS ─────────► OS (gerada automaticamente ao autorizar)         │
│                                                                  │
│  Agendamento ──► Frota (veículo atribuído)                       │
│                                                                  │
│  OS Manutenção ──► Ativos (status MANUT ao abrir)               │
│  OS Manutenção ──► Ativos (status P ao concluir)                │
│  OS Manutenção ──► Frota (status MANUT por ativoId linkado)     │
│                                                                  │
│  Ativos ──────► Frota (ativoId: empilhadeiras, guindaste, trator)│
│                                                                  │
│  Calibração ──► Dashboard (alertas de vencimento no badge)       │
│                                                                  │
│  Estoque ──► (futuro) SR de Serviços                             │
│  Predial ──► (futuro) Ocorrência → OS de Serviços               │
│  Paiois ──► (futuro) Saída por OS de Serviços                   │
└──────────────────────────────────────────────────────────────────┘
```

---

## 6. Usuários Seed

| ID | Nome | NIP | Role | Lotação | Senha |
|---|---|---|---|---|---|
| u1 | Ana Valéria Greco de Sousa | 1234567 | admin | CMASM-01 | `admin123` |
| u2 | Carlos Eduardo Lima | 2345678 | gestor | CMASM-20 | `1234` |
| u3 | Marcos Paulo Ferreira | 3456789 | gestor | CMASM-10 | `1234` |
| u4 | João Silva Santos | 4567890 | operador | CMASM-21.1 | `1234` |
| u5 | Maria Aparecida Costa | 5678901 | operador | CMASM-30 | `1234` |
| u6 | Pedro Henrique Rocha | 6789012 | operador | CMASM-22.1 | `1234` |
| u7 | Fernanda Ribeiro Alves | 7890123 | visualizador | CMASM-11.2 | `1234` |
| u8 | Roberto Nunes Barbosa | 8901234 | operador | CMASM-21.2 | `1234` |
| u9 | Luciana Santana Pires | 9012345 | gestor | CMASM-02 | `1234` |
| u10 | Antônio José Carvalho | 0123456 | operador | CMASM-30.2 | `1234` |
| u11 | Paulo Sérgio Mendes | 1122334 | operador | CMASM-23.1 | `1234` |
| u12 | Sandra Lima Figueiredo | 2233445 | visualizador | CMASM-11.1 | `1234` |
| u13 | Luciano Ferreira | 21413428 | admin | CMASM-01 | `1234` |

> ⚠️ O seed só é aplicado quando o localStorage está vazio. Se o usuário Luciano não aparecer, ir em **Configurações → Limpar Todos os Dados** e recarregar.

---

## 7. Convenções de Código

### Funções por tipo
- `render*()` — renderiza HTML na página
- `salvar*()` — salva no localStorage + re-renderiza
- `delete*()` / `cancelar*()` — remove/altera status
- `editar*()` / `edit*()` — abre modal com dados preenchidos
- `show*Tab()` — troca aba ativa dentro de um módulo
- `get*()` — lê do localStorage (com fallback seed)
- `save*()` — escreve no localStorage

### Atualização de tela
Ao salvar qualquer dado, sempre chamar na sequência:
1. `save*(data)` — persistir
2. `render*()` — atualizar tabela/grid
3. `closeModal(el)` — fechar modal (se aplicável)
4. `initDashboard()` — atualizar KPIs globais (se relevante)
5. `toast('mensagem')` — confirmar para o usuário

---

## 8. Segurança e Limitações

**Este sistema foi desenvolvido para uso em intranet local. Não é adequado para exposição pública.**

- Hash de senha não usa salt — vulnerável a rainbow tables
- Dados em localStorage são acessíveis por qualquer JS na mesma origem
- Sem HTTPS, sem tokens, sem CSRF protection
- Sem controle de concorrência (múltiplas abas podem sobrescrever dados)

**Para uso em produção:** migrar para a stack Laravel + Docker (PRD disponível).

---

## 9. Histórico de Versões

| Versão | Data | Principais mudanças |
|---|---|---|
| 1.0 | Abr/2025 | `cmasm-core.html` — organograma, cargos, TMFT, usuários |
| 2.0 | Abr/2025 | `servicos.html` separado — PS→OS workflow |
| 3.0 | Abr/2025 | `transportes.html` — frota, agendamentos, MS |
| 4.0 | Mai/2025 | `calibracao.html` · `manutencao.html` |
| 5.0 | Mai/2026 | `xcmasm.html` — todos os módulos unificados |
| 5.1 | Mai/2026 | Estoque · Vegetal · Predial · Paiois · Lazy render · Visitante |

---

*Documento gerado em: Maio 2026 · xCMASM v5.0*
