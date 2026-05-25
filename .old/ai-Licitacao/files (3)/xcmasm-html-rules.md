# xCMASM · Guia de Desenvolvimento de Módulos

> Regras obrigatórias para criar novos módulos compatíveis com `xcmasm.html`.
> Todo novo módulo deve seguir este guia — sem exceções.

---

## 1. Arquitetura do Arquivo

O `xcmasm.html` é um **Single-File App (SFA)** — tudo reside em um único arquivo HTML:

```
xcmasm.html
├── <head>          CSS global + variáveis de tema
├── <body>
│   ├── #login-screen   Tela de login
│   ├── #app
│   │   ├── .topbar     Barra superior
│   │   ├── .sidebar    Navegação lateral
│   │   └── .main       Páginas (todas no DOM, só 1 visível)
│   ├── modals          Todos os modais do sistema
│   └── <script>        Todo o JS inline
```

**Não existe:**
- `<link>` a CSS externo (exceto Google Fonts)
- `<script src="">` a JS externo
- Frameworks (React, Vue, Alpine)
- Build step / bundler
- Backend / fetch para APIs (dados vivem no localStorage)

---

## 2. Namespace localStorage

**Prefixo obrigatório:** `xcmasm_`

```js
// CORRETO
DB.set('meu_modulo', dados);       // salva em xcmasm_meu_modulo
DB.get('meu_modulo', []);          // lê xcmasm_meu_modulo

// ERRADO — sem prefixo, conflito com módulos antigos
localStorage.setItem('meu_modulo', dados);
```

**Chaves em uso (não reutilizar):**

| Chave | Módulo |
|---|---|
| `xcmasm_session` | Auth |
| `xcmasm_theme` | Tema |
| `xcmasm_users` | Usuários |
| `xcmasm_tmft` | Pessoal |
| `xcmasm_cargos` | Cargos |
| `xcmasm_ps` | Serviços |
| `xcmasm_os` | Serviços |
| `xcmasm_frota` | Transportes |
| `xcmasm_agenda` | Transportes |
| `xcmasm_ms_servico` | Transportes |
| `xcmasm_ativos` | Manutenção |
| `xcmasm_os_manut` | Manutenção |
| `xcmasm_calib` | Calibração |
| `xcmasm_estoque` | Estoque |
| `xcmasm_mov_estoque` | Estoque |
| `xcmasm_maq_vegetal` | Controle Vegetal |
| `xcmasm_ativ_vegetal` | Controle Vegetal |
| `xcmasm_os_vegetal` | Controle Vegetal |
| `xcmasm_edificacoes` | Predial |
| `xcmasm_reservas` | Predial |
| `xcmasm_ocorrencias` | Predial |
| `xcmasm_paiois` | Paiois |
| `xcmasm_inv_paiois` | Paiois |
| `xcmasm_mov_paiois` | Paiois |

---

## 3. Padrão de Dados (CRUD)

Todo módulo segue este padrão:

```js
// 1. Seed data (fallback quando localStorage está vazio)
const SEED_MINHA_ENTIDADE = [
  {id:'xx1', campo1:'valor', campo2:'valor', ...},
];

// 2. Getters/Setters
function getMinha(){ return DB.get('minha_entidade', SEED_MINHA_ENTIDADE.map(x=>({...x}))); }
function saveMinha(d){ DB.set('minha_entidade', d); }

// 3. IDs gerados
id: 'prefix_' + Date.now()        // para registros únicos
id: 'COD-' + padZero(n, 4)       // para documentos sequenciais (OS-0001)
```

**Regras de seed:**
- Sempre usar `.map(x=>({...x}))` no getter para evitar mutação do array seed
- IDs curtos e descritivos: `'e1'`, `'mv1'`, `'p1'`
- Datas em ISO 8601: `'2025-04-15'` ou `new Date().toISOString()`

---

## 4. Estrutura HTML de uma Página

```html
<!-- ════ NOME DO MÓDULO ════════════════════════════════════ -->
<div id="page-meumodulo" class="page">

  <!-- Cabeçalho padronizado -->
  <div class="page-hdr">
    <div class="page-hdr-left">
      <h1>Nome do Módulo</h1>
      <p>Subtítulo descritivo</p>
    </div>
    <div class="page-hdr-right">
      <button class="btn btn-primary" onclick="openModal('modal-novo-item')">+ Novo</button>
    </div>
  </div>

  <!-- KPIs opcionais -->
  <div class="kpi-grid" style="grid-template-columns:repeat(4,1fr);margin-bottom:20px">
    <div class="kpi kpi-accent"><div class="kpi-label">Label</div><div class="kpi-value" id="kpi-id">0</div></div>
    <!-- kpi-ok · kpi-warn · kpi-danger · kpi-accent -->
  </div>

  <!-- Abas (se houver múltiplas views) -->
  <div class="tabs">
    <div class="tab active" onclick="showMeuTab('aba1',this)">Aba 1</div>
    <div class="tab" onclick="showMeuTab('aba2',this)">Aba 2</div>
  </div>

  <div class="tab-panel active" id="meu-tab-aba1">
    <!-- tabela, grid de cards, etc. -->
  </div>

  <div class="tab-panel" id="meu-tab-aba2">
    <!-- conteúdo da aba 2 -->
  </div>

</div>
```

**IDs obrigatórios:**
- Página: `page-{nome}` (kebab-case, sem acentos)
- Abas: `{prefixo}-tab-{nome}`
- Corpos de tabela: `{prefixo}-body`
- KPIs: `{prefixo}-kpi-{descritor}`

---

## 5. CSS — Classes Disponíveis

### Layout
```css
.page              /* container de página, display:none por padrão */
.page.active       /* página visível */
.page-hdr          /* flex header com left/right */
.page-hdr-left     /* título + subtítulo */
.page-hdr-right    /* botões de ação */
.grid-2            /* grid 2 colunas */
.status-grid       /* grid de cards de status (auto-fill 260px) */
.fleet-grid        /* grid de cards de frota (auto-fill 280px) */
.kpi-grid          /* grid de KPIs */
```

### Cards
```css
.card              /* card branco com border */
.card-header       /* flex header do card */
.card-title        /* título do card */
.card-body         /* corpo do card com padding */

.status-card       /* card de ativo/status */
.sc-header         /* header do status-card */
.sc-name           /* nome principal */
.sc-code           /* código/subtítulo */
.sc-meta           /* corpo de metadados */
.sc-row            /* linha label+value */
.sc-row-label      /* label da linha */
.sc-row-value      /* valor da linha */
.sc-actions        /* botões do card */

.fleet-card        /* card de veículo/maquinário */
.fc-header         /* header do fleet-card */
.fc-name           /* nome do veículo */
.fc-type           /* tipo/placa */
.fc-body           /* grid de campos */
.fc-field          /* campo do fleet-card */
.fc-field-label    /* label do campo */
.fc-field-value    /* valor do campo */
.fc-actions        /* botões do fleet-card */
```

### Tabelas
```css
.table-wrap        /* container da tabela com overflow */
.table-toolbar     /* flex toolbar com search + filters */
.search-box        /* input de busca com ícone */
.tbl               /* tabela padrão */
.tbl thead tr th   /* cabeçalho */
.tbl tbody tr td   /* célula */
.tbl-empty         /* célula de estado vazio (colspan) */
```

### Abas
```css
.tabs              /* container das abas */
.tab               /* aba individual */
.tab.active        /* aba selecionada */
.tab-panel         /* painel de aba (display:none por padrão) */
.tab-panel.active  /* painel visível */
```

### Botões
```css
.btn               /* base */
.btn-primary       /* azul principal (ações primárias) */
.btn-secondary     /* cinza (ações secundárias) */
.btn-danger        /* vermelho (deletar, alertas) */
.btn-ghost         /* sem background (ações leves) */
.btn-sm            /* tamanho pequeno */
```

### Badges
```css
.badge             /* base */
.badge-ok          /* verde */
.badge-warn        /* amarelo */
.badge-danger      /* vermelho */
.badge-info        /* azul claro */
.badge-cyan        /* ciano */
.badge-neutral     /* cinza */
```

### Tipografia utilitária
```css
.text-mono         /* IBM Plex Mono */
.text-xs           /* font-size: 11px */
.text-sm           /* font-size: 12px */
.text-muted        /* color: var(--text3) */
.font-bold         /* font-weight: 700 */
```

---

## 6. Variáveis CSS de Tema

Usar sempre variáveis — nunca cores hardcoded:

```css
/* Backgrounds */
--bg1              /* fundo principal */
--bg2              /* fundo sidebar */
--bg3              /* fundo inputs, cards secundários */

/* Texto */
--text1            /* texto primário */
--text2            /* texto secundário */
--text3            /* texto terciário / muted */

/* Borders */
--border           /* borda padrão */
--border2          /* borda de inputs */

/* Status */
--ok               /* verde */
--warn             /* amarelo/âmbar */
--danger           /* vermelho */
--acc              /* azul accent (primary) */
--acc2             /* cyan accent */

/* Específicos de frota/status */
/* P → ok, OR → warn, INOP → danger, MANUT → neutral */
```

---

## 7. Funções Helper Disponíveis

Não reimplementar — usar as existentes:

```js
// Utilitários
toast(msg, type)          // type: 'success'|'warning'|'error'
setText(id, value)         // document.getElementById(id).textContent = value
fmtDate(isoString)         // → "15/04/2025"
fmtDateSimple('2025-04-15') // → "15/04/2025"
padZero(n, len)            // padZero(5,4) → "0005"
download(filename, content, mimeType)

// Status badges
statusBadge(status)         // → HTML badge com cor automática
statusFrotaBadge(status)    // → badge P/OR/INOP/MANUT
roleBadge(role)             // → badge admin/gestor/operador/visualizador
prioBadge(prioridade)       // → badge normal/alta/urgente

// Selects populados
populateUserSelect(selId, selectedId)
populateMotoristaSelect(selId)
populateAtivoSelect(selectedId)
populateVeiculoSelect(selId, tipoFilter)

// Permissão
soLeitura()                 // retorna true + mostra toast se visitante
SESSION                     // objeto do usuário logado {id, nome, role, ...}
```

---

## 8. Padrão de Modais

```html
<div id="modal-meu-modal" class="modal-backdrop" onclick="if(event.target===this)closeModal(this)">
  <div class="modal">                         <!-- ou .modal.modal-lg para largo -->
    <div class="modal-header">
      <h2>Título do Modal</h2>
      <button class="modal-close" onclick="closeModal(document.getElementById('modal-meu-modal'))">✕</button>
    </div>
    <div class="modal-body">
      <input type="hidden" id="meu-edit-id">  <!-- para edição -->
      <div class="form-grid">
        <div class="form-group"><label>Campo</label><input type="text" id="meu-campo"></div>
        <div class="form-group form-full"><label>Campo largo</label><textarea id="meu-area"></textarea></div>
      </div>
    </div>
    <div class="modal-footer">
      <button class="btn btn-secondary" onclick="closeModal(document.getElementById('modal-meu-modal'))">Cancelar</button>
      <button class="btn btn-primary" onclick="salvarMeuItem()">Salvar</button>
    </div>
  </div>
</div>
```

**Abrir modal:**
```js
openModal('modal-meu-modal');   // já popula campos se configurado em openModal()
```

**Fechar modal:**
```js
closeModal(document.getElementById('modal-meu-modal'));
```

---

## 9. Padrão de Sidebar

Adicionar na seção correta dentro de `.sb-nav`:

```html
<!-- Dentro de <div class="sb-nav"> -->
<div class="sb-section">Nome da Seção</div>
<div class="ni" data-page="meumodulo" onclick="showPage('meumodulo',this)">
  <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
    <!-- SVG icon (Feather Icons recomendado) -->
  </svg>
  Nome do Módulo
</div>
```

Registrar em **dois lugares** no JS:

```js
// 1. PAGE_TITLES
const PAGE_TITLES = {
  // ...existentes...
  meumodulo: 'Meu Módulo · Subtítulo',
};

// 2. renders map dentro de showPage()
const renders = {
  // ...existentes...
  meumodulo: ()=>{ renderMeuModulo(); renderMeuKPIs(); },
};
```

---

## 10. Padrão de Renderização

```js
function renderMeuModulo(){
  // 1. Buscar dados com filtros
  const data = getMeuDado();
  const q = (document.getElementById('meu-search')||{}).value?.toLowerCase()||'';
  const filtered = data.filter(d => !q || d.nome.toLowerCase().includes(q));

  // 2. Selecionar tbody
  const tbody = document.getElementById('meu-body');
  if(!tbody) return;

  // 3. Renderizar
  tbody.innerHTML = filtered.length === 0
    ? '<tr><td colspan="N" class="tbl-empty">Mensagem vazia</td></tr>'
    : filtered.map(d => `<tr>
        <td>${d.campo}</td>
        <!-- ... -->
      </tr>`).join('');
}
```

**Regras:**
- Sempre verificar `if(!tbody) return;` — a página pode não estar no DOM ainda
- Usar `||{}` ao acessar elementos de filtro (podem não existir)
- Usar `.reverse()` para mostrar mais recentes primeiro em listas de documentos
- Usar `.slice(0,50)` em listas de movimentação para limitar DOM

---

## 11. Guard de Visitante

Toda função que escreve dados deve começar com:

```js
function salvarAlgo(){
  if(soLeitura()) return;   // bloqueia visitante com toast automático
  // ... código de escrita
}
```

---

## 12. Integração com o Dashboard

Ao adicionar um novo módulo, atualizar `initDashboard()` para incluir KPIs:

```js
function initDashboard(){
  // ... KPIs existentes ...
  
  // Seu módulo
  const meusDados = DB.get('meu_dado', SEED_MEU_DADO);
  setText('kpi-meu', meusDados.length);
}
```

E atualizar `renderAdminDB()` para incluir nas estatísticas do banco:

```js
function renderAdminDB(){
  // ...
  const meus = getMeuDado().length;
  stats.textContent = `... · MeuMódulo: ${meus}`;
}
```

E atualizar `exportBackup()` / `importBackup()`:

```js
// exportBackup
const backup = { ..., meu_dado: getMeuDado() };

// importBackup
if(data.meu_dado) DB.set('meu_dado', data.meu_dado);
```

---

## 13. Nomenclatura

| Elemento | Convenção | Exemplo |
|---|---|---|
| Page ID | `page-{modulo}` | `page-estoque` |
| Tab ID | `{prefix}-tab-{nome}` | `estq-tab-itens` |
| Body tbody | `{prefix}-body` | `estq-body` |
| KPI element | `{prefix}-kpi-{nome}` | `estq-kpi-total` |
| Modal ID | `modal-{acao}-{entidade}` | `modal-novo-item` |
| Form field | `{entidade}-{campo}` | `item-descricao` |
| JS function render | `render{Entidade}()` | `renderEstoque()` |
| JS function save | `salvar{Entidade}()` | `salvarItem()` |
| JS function tab | `show{Modulo}Tab(name,el)` | `showEstqTab()` |
| localStorage key | `xcmasm_{chave}` | `xcmasm_estoque` |
| Seed const | `SEED_{ENTIDADE}` | `SEED_ESTOQUE` |
| Get function | `get{Entidade}()` | `getEstoque()` |
| Save function | `save{Entidade}(d)` | `saveEstoque(d)` |

---

## 14. Checklist ao Criar um Módulo Novo

- [ ] Seed data com `id` curtos (`e1`, `mv1`)
- [ ] `getSomething()` usa `.map(x=>({...x}))` — nunca retorna referência direta ao seed
- [ ] `saveSomething(d)` usa `DB.set()`
- [ ] Page HTML com id `page-{nome}`
- [ ] Sidebar item com `data-page="{nome}"`
- [ ] `PAGE_TITLES` atualizado
- [ ] `renders` map atualizado
- [ ] Todos os render functions verificam `if(!el) return;`
- [ ] Funções de escrita começam com `if(soLeitura()) return;`
- [ ] Tab switcher usa `.classList.remove('active')` em todos antes de adicionar
- [ ] `exportBackup()` inclui novo dado
- [ ] `importBackup()` restaura novo dado
- [ ] `renderAdminDB()` mostra contagem
- [ ] Dashboard KPI atualizado (se aplicável)

---

## 15. Performance

- **Lazy rendering:** `initApp()` só renderiza o dashboard. Os demais módulos renderizam na primeira navegação via `showPage()`.
- Não renderizar dados em módulos não visíveis durante o boot.
- Limitar tabelas de histórico a 50 linhas com `.slice(0,50)`.
- `setInterval` apenas para o relógio do dashboard.
- Evitar `document.querySelector` em loops — usar `getElementById`.

---

*Última atualização: Maio 2026 · xCMASM v5.0*
