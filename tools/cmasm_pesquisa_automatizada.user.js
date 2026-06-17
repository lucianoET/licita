// ==UserScript==
// @name         CMASM — Pesquisa de Preços Automática v2
// @namespace    https://cmasm.mb.mil.br/
// @version      2.0
// @description  Automação pesquisa de preços — CMASM/UASG 744030 — Carpintaria/Pintura
// @author       ET-CMASM
// @match        https://pesqpreco.estaleiro.serpro.gov.br/*
// @grant        none
// @run-at       document-idle
// ==/UserScript==

(function () {
  'use strict';

  // ════════════════════════════════════════════════════════════════
  //  CONFIGURAÇÃO
  // ════════════════════════════════════════════════════════════════
  const CFG = {
    cotacaoId: 1246762,
    base: 'https://pesqpreco.estaleiro.serpro.gov.br/pesquisa-precos-backend',
    tolerancia: 0.20,   // ±20% do alvo para mediana boa
    minFontes: 1,       // mínimo 1 preço (contratos públicos)
    delayMs: 350,
    // Estratégias de busca em ordem crescente de abrangência
    buscaCfgs: [
      { esfera:['F'],         quantidadeTempo:12, unidadeTempo:'M', formas:['SISRP','SISPP'] },
      { esfera:['F','E','M'], quantidadeTempo:12, unidadeTempo:'M', formas:['SISRP','SISPP'] },
      { esfera:['F','E','M'], quantidadeTempo:24, unidadeTempo:'M', formas:['SISRP','SISPP','SITE'] },
    ],
  };

  // ════════════════════════════════════════════════════════════════
  //  ITENS — descrição conforme padrão CATMAT + cadeia de fallback
  //  Formato: [num, catmat, descCatmat, und, alvo, [...fallbacks]]
  //  Fallbacks: descrições progressivamente mais genéricas do mesmo grupo
  // ════════════════════════════════════════════════════════════════
  const ITENS = [
    // ── MADEIRAS ──────────────────────────────────────────────────
    [1,"11152","MADEIRA SERRADA ESPECIE PINUS PRANCHA 1X12POL COMPRIMENTO 3M APARELHADA","UN",110.50,
      ["PRANCHA MADEIRA PINUS","TABUA MADEIRA PINUS","MADEIRA SERRADA PINUS","MADEIRA PINUS","MADEIRA SERRADA","TABUA MADEIRA","CAIBRO PINUS"]],
    [2,"13020","COMPENSADO VIROLA NAVAL ESPESSURA 15MM 2200X1600MM","UN",344.50,
      ["COMPENSADO VIROLA 15MM","COMPENSADO NAVAL 15MM","COMPENSADO VIROLA","COMPENSADO NAVAL","CHAPA COMPENSADO MADEIRA","COMPENSADO MADEIRA"]],
    // ── LAMBRIS / PERFIS ──────────────────────────────────────────
    [3,"11152","RODAPE MDF REVESTIDO ALTURA 10CM ESPESSURA 15MM BARRA 2400MM","BAR",12.74,
      ["RODAPE MDF","RIPA MADEIRA","TABUA MADEIRA PINUS","SARRAFO PINUS","MOLDURA MADEIRA","REGUA MADEIRA","RIPA PINUS","MADEIRA SERRADA"]],
    [4,"08003","PERFIL U ALUMINIO 19X19MM BARRA 3000MM","BAR",23.40,
      ["PERFIL ALUMINIO U","PERFIL ALUMINIO","CANALETA ALUMINIO","TRILHO ALUMINIO","BARRA ALUMINIO","SARRAFO ALUMINIO"]],
    // ── FERRAGENS ─────────────────────────────────────────────────
    [5,"05306","DOBRADICA INOX 3X2 POLEGADAS PAR COM PARAFUSOS","PAR",5.85,
      ["DOBRADICA INOX","DOBRADICA ACO INOX","DOBRADICA","FERRAGEM PORTA","ARTICULACAO DOBRADICA"]],
    [6,"05306","DOBRADICA INOX 4X3 POLEGADAS PAR COM PARAFUSOS","PAR",9.36,
      ["DOBRADICA INOX 4X3","DOBRADICA INOX","DOBRADICA GRANDE","DOBRADICA ACO INOX","DOBRADICA"]],
    [7,"05306","TRINCO FERROLHO ZINCADO 4 POLEGADAS","UN",8.45,
      ["TRINCO FERROLHO","FERROLHO ZINCADO","FERROLHO","TRINCO","FECHAMENTO PORTA","TRAVA PORTA"]],
    [8,"05306","FECHADURA INTERNA ROSETA ALAVANCA ACABAMENTO CROMADO","UN",49.40,
      ["FECHADURA INTERNA","FECHADURA ROSETA","FECHADURA ALAVANCA","FECHADURA PORTA","MACANETA FECHADURA","FECHADURA"]],
    [9,"05306","PUXADOR INOX QUADRADO DISTANCIA 128MM","UN",28.60,
      ["PUXADOR INOX","PUXADOR QUADRADO","PUXADOR PORTA","PUXADOR ALUMINIO","PUXADOR"]],
    [10,"05050","PREGO ACO CARBONO GALVANIZADO COM CABECA 17X21 EMBALAGEM 1KG","KG",14.95,
      ["PREGO GALVANIZADO","PREGO ACO GALVANIZADO","PREGO COM CABECA","PREGO CARBONO","PREGO"]],
    [11,"05050","PARAFUSO CABECA CHATA COZINHADO 4,5X60MM CAIXA 100 UNIDADES","CX",14.72,
      ["PARAFUSO COZINHADO","PARAFUSO CABECA CHATA","PARAFUSO FIXACAO MADEIRA","PARAFUSO MADEIRA","PARAFUSO"]],
    [12,"05050","PARAFUSO AUTOATARRAXANTE ZINCADO 4,8X38MM CAIXA 100 UNIDADES","CX",12.42,
      ["PARAFUSO AUTOATARRAXANTE","PARAFUSO ZINCADO","PARAFUSO AUTOATARR","PARAFUSO FIXACAO","PARAFUSO"]],
    [13,"05050","BUCHA NYLON S8 PACOTE COM 100 UNIDADES","PCT",9.77,
      ["BUCHA NYLON S8","BUCHA NYLON","BUCHA PAREDE","FIXADOR BUCHA","BUCHA PLASTICO","FIXADOR NYLON"]],
    [14,"05050","CANTO METALICO EXTERNO ZINCADO 20X20MM BARRA 3000MM","BAR",23.40,
      ["CANTO METALICO","CANTONEIRA METALICA","CANTO ZINCADO","CANTONEIRA ZINCADA","CANTONEIRA ACO","PERFIL METALICO"]],
    [15,"05306","CADEADO COM CHAVE SIMPLES 25MM LATAO ACO CROMADO","UN",11.13,
      ["CADEADO LATAO 25MM","CADEADO 25MM","CADEADO SIMPLES","CADEADO","FECHAMENTO CADEADO"]],
    // ── ADESIVOS ─────────────────────────────────────────────────
    [16,"08020","ADESIVO BASE PVA COLA BRANCA FRASCO 1 LITRO","FR",15.43,
      ["COLA PVA 1L","COLA BRANCA PVA","ADESIVO PVA","COLA PVA","COLA MADEIRA","ADESIVO MADEIRA","COLA"]],
    [17,"08020","ADESIVO BASE PVA COLA BRANCA EXTRA FORTE EMBALAGEM 5KG","FR",66.70,
      ["COLA PVA 5KG","COLA BRANCA 5KG","ADESIVO PVA EXTRA FORTE","COLA PVA EXTRA","COLA MADEIRA 5KG","ADESIVO PVA"]],
    [18,"08020","COLA DE CONTATO BASE NEOPRENE LATA 850G","LT",58.50,
      ["COLA CONTATO NEOPRENE","COLA NEOPRENE","ADESIVO CONTATO","COLA CONTATO","ADESIVO NEOPRENE","COLA BORRACHA"]],
    [19,"08020","MASSA PARA MADEIRA TUBO 180G","TB",15.60,
      ["MASSA MADEIRA","MASSA CORRIDA MADEIRA","MASSA PLASTICA MADEIRA","MASSA REPARADORA MADEIRA","MASSA RETOQUE"]],
    [20,"08020","SILICONE NEUTRO INCOLOR CARTUCHO 280G","CT",14.21,
      ["SILICONE NEUTRO INCOLOR","SILICONE NEUTRO","VEDANTE SILICONE","SILICONE INCOLOR","SILICONE CARTUCHO","SILICONE"]],
    [21,"08020","ESPUMA EXPANSIVA POLIURETANO 480G 500ML","UN",15.21,
      ["ESPUMA EXPANSIVA PU","ESPUMA EXPANSIVA","ESPUMA POLIURETANO","ESPUMA VEDACAO","SPRAY ESPUMA","EXPANDA ESPUMA"]],
    [22,"08020","FITA DUPLA FACE ESPUMADA LARGURA 25MM COMPRIMENTO 10M","RL",17.25,
      ["FITA DUPLA FACE ESPUMADA","FITA DUPLA FACE","FITA ADESIVA DUPLA FACE","FITA ESPUMADA","FITA FIXACAO"]],
    // ── ABRASIVOS ─────────────────────────────────────────────────
    [23,"05350","LIXA FOLHA MADEIRA GRAO 80 PACOTE COM 50 FOLHAS","PCT",32.50,
      ["LIXA MADEIRA GRAO 80","LIXA FOLHA GRAO 80","LIXA GRAO 80","LIXA PAPEL MADEIRA","LIXA MADEIRA","LIXA FOLHA","ABRASIVO MADEIRA"]],
    [24,"05350","LIXA FOLHA MADEIRA GRAO 120 PACOTE COM 50 FOLHAS","PCT",30.88,
      ["LIXA MADEIRA GRAO 120","LIXA FOLHA GRAO 120","LIXA GRAO 120","LIXA PAPEL GRAO 120","LIXA MADEIRA","LIXA FOLHA"]],
    [25,"05350","LIXA FOLHA MADEIRA GRAO 220 PACOTE COM 50 FOLHAS","PCT",30.88,
      ["LIXA MADEIRA GRAO 220","LIXA FOLHA GRAO 220","LIXA GRAO 220","LIXA ACABAMENTO","LIXA MADEIRA","LIXA FOLHA"]],
    [26,"05350","LIXA ROLO LIXADEIRA ORBITAL GRAO 120 LARGURA 100MM COMPRIMENTO 50M","RL",67.60,
      ["LIXA ROLO GRAO 120","LIXA ROLO ORBITAL","LIXA ROLO 100MM","LIXA ROLO","CINTA LIXA","ABRASIVO ROLO"]],
    [27,"05350","DISCO LIXA VELCRO 125MM GRAO 40 PACOTE COM 10 UNIDADES","PCT",10.40,
      ["DISCO LIXA 125MM GRAO 40","DISCO LIXA GRAO 40","DISCO ABRASIVO 125MM","DISCO LIXA VELCRO","DISCO LIXA 125MM","DISCO LIXA"]],
    [28,"05350","DISCO LIXA VELCRO 125MM GRAO 60 PACOTE COM 10 UNIDADES","PCT",10.40,
      ["DISCO LIXA 125MM GRAO 60","DISCO LIXA GRAO 60","DISCO ABRASIVO 125MM","DISCO LIXA VELCRO","DISCO LIXA 125MM","DISCO LIXA"]],
    [29,"05350","DISCO LIXA VELCRO 125MM GRAO 80 PACOTE COM 10 UNIDADES","PCT",10.40,
      ["DISCO LIXA 125MM GRAO 80","DISCO LIXA GRAO 80","DISCO ABRASIVO 125MM","DISCO LIXA VELCRO","DISCO LIXA 125MM","DISCO LIXA"]],
    [30,"05350","DISCO LIXA VELCRO 125MM GRAO 100 PACOTE COM 10 UNIDADES","PCT",10.40,
      ["DISCO LIXA 125MM GRAO 100","DISCO LIXA GRAO 100","DISCO ABRASIVO 125MM","DISCO LIXA VELCRO","DISCO LIXA 125MM","DISCO LIXA"]],
    [31,"05350","DISCO LIXA VELCRO 125MM GRAO 120 PACOTE COM 10 UNIDADES","PCT",10.40,
      ["DISCO LIXA 125MM GRAO 120","DISCO LIXA GRAO 120","DISCO ABRASIVO 125MM","DISCO LIXA VELCRO","DISCO LIXA 125MM","DISCO LIXA"]],
    [32,"05350","DISCO LIXA VELCRO 125MM GRAO 150 PACOTE COM 10 UNIDADES","PCT",10.40,
      ["DISCO LIXA 125MM GRAO 150","DISCO LIXA GRAO 150","DISCO ABRASIVO 125MM","DISCO LIXA VELCRO","DISCO LIXA 125MM","DISCO LIXA"]],
    [33,"05350","DISCO LIXA VELCRO 125MM GRAO 220 PACOTE COM 10 UNIDADES","PCT",10.40,
      ["DISCO LIXA 125MM GRAO 220","DISCO LIXA GRAO 220","DISCO ABRASIVO 125MM","DISCO LIXA VELCRO","DISCO LIXA 125MM","DISCO LIXA"]],
    [34,"05350","DISCO LIXA VELCRO 125MM GRAO 320 PACOTE COM 10 UNIDADES","PCT",11.70,
      ["DISCO LIXA 125MM GRAO 320","DISCO LIXA GRAO 320","DISCO ABRASIVO 125MM FINO","DISCO LIXA VELCRO","DISCO LIXA 125MM","DISCO LIXA"]],
    // ── FERRAMENTAS ELÉTRICAS ────────────────────────────────────
    [35,"05350","LAMA SERRA FITA BIMETALICA LARGURA 19MM COMPRIMENTO 2970MM","UN",54.00,
      ["LAMA SERRA FITA BIMETALICA","LAMINA SERRA FITA","SERRA FITA BIMETALICA","LAMA CORTE BIMETALICA","LAMINA BIMETALICA"]],
    [36,"05096","LIXADEIRA ROTO ORBITAL ELETRICA 180W 220V","UN",270.00,
      ["LIXADEIRA ROTO ORBITAL","LIXADEIRA ORBITAL ELETRICA","POLITRIZ LIXADEIRA","LIXADEIRA","FERRAMENTA ELETRICA LIXAR"]],
    [37,"05096","SUPORTE PRATO VELCRO LIXADEIRA ORBITAL 125MM ROSCA M14","UN",26.40,
      ["SUPORTE PRATO VELCRO","PRATO VELCRO LIXADEIRA","SUPORTE DISCO VELCRO","ACESSORIO LIXADEIRA","DISCO BORRACHA SUPORTE"]],
    [38,"05096","LIXADEIRA ORBITAL ELETRICA 180W 220V","UN",564.00,
      ["LIXADEIRA ORBITAL 180W","LIXADEIRA ORBITAL ELETRICA","LIXADEIRA ELETRICA","LIXADEIRA","FERRAMENTA ELETRICA LIXAR","POLITRIZ"]],
    [39,"05096","MARTELETE PERFURADOR ROMPEDOR SDS PLUS 800W 220V COM MALETA","UN",960.00,
      ["MARTELETE PERFURADOR SDS","MARTELETE COMBINADO 800W","MARTELETE SDS PLUS","MARTELETE ROMPEDOR","MARTELETE ELETRICO","MARTELETE"]],
    // ── TINTAS ────────────────────────────────────────────────────
    [40,"08010","VERNIZ MARITIMO BRILHANTE LATA 900ML","LT",84.50,
      ["VERNIZ MARITIMO BRILHANTE","VERNIZ MARITIMO","VERNIZ NAVAL","VERNIZ BRILHANTE","VERNIZ MADEIRA","VERNIZ"]],
    [41,"08010","VERNIZ SINTETICO BRILHANTE LATA 3600ML","LT",106.60,
      ["VERNIZ SINTETICO 3,6L","VERNIZ SINTETICO BRILHANTE","VERNIZ SINTETICO","VERNIZ BRILHANTE","VERNIZ MADEIRA","VERNIZ"]],
    [42,"08010","TINTA ESMALTE SINTETICO BRILHANTE BRANCO LATA 3600ML","LT",88.40,
      ["ESMALTE SINTETICO BRANCO","TINTA ESMALTE BRANCO","ESMALTE BRILHANTE BRANCO","TINTA ESMALTE","ESMALTE SINTETICO","TINTA"]],
    [43,"08010","TINTA ESMALTE SINTETICO BRILHANTE CINZA LATA 3600ML","LT",88.40,
      ["ESMALTE SINTETICO CINZA","TINTA ESMALTE CINZA","ESMALTE BRILHANTE CINZA","TINTA ESMALTE","ESMALTE SINTETICO","TINTA"]],
    [44,"08010","PRIMER WASH BICOMPONENTE KIT 900ML","KT",123.50,
      ["WASH PRIMER BICOMPONENTE","PRIMER WASH","FUNDO ANTICORROSIVO","PRIMER BICOMPONENTE","PRIMER FOSFATO","PRIMER WASH"]],
    [45,"08010","AGUARRAS MINERAL LATA 5 LITROS","LT",62.67,
      ["AGUARRAS MINERAL 5L","AGUARRAS MINERAL","AGUARRAS SOLVENTE","AGUARRAS","SOLVENTE MINERAL","DILUENTE MINERAL"]],
    [46,"08010","THINNER SOLVENTE ESMALTE SINTETICO LATA 5 LITROS","LT",71.59,
      ["THINNER ESMALTE 5L","THINNER SOLVENTE 5L","THINNER SINTETICO","THINNER","SOLVENTE ESMALTE","DILUENTE ESMALTE"]],
    [47,"08010","THINNER SOLVENTE POLIESTER POLIURETANO 900ML","UN",43.70,
      ["THINNER POLIESTER PU 900ML","THINNER PU 900ML","THINNER POLIURETANO","THINNER POLIESTER","THINNER CATALISADO","THINNER"]],
    [48,"08010","MASSA CORRIDA PVA LATA 18 LITROS","LT",110.50,
      ["MASSA CORRIDA PVA 18L","MASSA CORRIDA PVA","MASSA CORRIDA LATEX","MASSA CORRIDA","MASSA PAREDE PVA","MASSA PLASTICA"]],
    [49,"08010","SELADOR ACRILICO LATA 18 LITROS","LT",123.50,
      ["SELADOR ACRILICO 18L","SELADOR ACRILICO","SELADOR PAREDE","FUNDO PREPARADOR","PREPARADOR SUPERFICIE","SELADOR"]],
    [50,"08010","ROLO ESPUMA CINZA 15CM","UN",5.53,
      ["ROLO ESPUMA 15CM","ROLO PINTURA ESPUMA","ROLO ESPUMA","ROLO PINTURA PREDIAL","ROLO PINTURA","ROLO TINTA"]],
    [51,"08010","ROLO LA CARNEIRO PINTURA PREDIAL 15CM","UN",4.95,
      ["ROLO LA 15CM","ROLO PINTURA LA","ROLO PREDIAL 15CM","ROLO PINTURA PREDIAL","ROLO PINTURA","ROLO LA CARNEIRO"]],
    [52,"08010","COADOR TINTA DESCARTAVEL EMBALAGEM 10 UNIDADES","PCT",25.31,
      ["COADOR TINTA DESCARTAVEL","COADOR TINTA","FILTRO TINTA","COADOR DESCARTAVEL","COPO COADOR TINTA"]],
    [53,"08010","PAPEL KRAFT MASCARAMENTO ROLO LARGURA 90CM COMPRIMENTO 200M","RL",71.37,
      ["PAPEL KRAFT MASCARAMENTO 90CM","PAPEL KRAFT MASCARAMENTO","PAPEL MASCARAMENTO","PAPEL KRAFT ROLO","PAPEL KRAFT"]],
    // ── PISTOLAS ─────────────────────────────────────────────────
    [54,"05110","PISTOLA PULVERIZADORA HVLP GRAVITACIONAL BICO 1,3MM CANECA 600ML","UN",264.00,
      ["PISTOLA HVLP BICO 1,3MM","PISTOLA PINTURA HVLP","PISTOLA GRAVITACIONAL","PISTOLA PULVERIZADORA","PISTOLA PINTURA","PISTOLA PNEUMATICA"]],
    [55,"05110","PISTOLA PULVERIZADORA HVLP GRAVITACIONAL BICO 1,5MM CANECA 500ML","UN",240.00,
      ["PISTOLA HVLP BICO 1,5MM","PISTOLA PINTURA HVLP","PISTOLA GRAVITACIONAL","PISTOLA PULVERIZADORA","PISTOLA PINTURA","PISTOLA PNEUMATICA"]],
    [56,"05110","PISTOLA PULVERIZADORA HVLP GRAVITACIONAL BICO 1,4MM","UN",210.00,
      ["PISTOLA HVLP BICO 1,4MM","PISTOLA PINTURA HVLP 1,4","PISTOLA PINTURA HVLP","PISTOLA GRAVITACIONAL","PISTOLA PINTURA","PISTOLA PNEUMATICA"]],
    [57,"05110","PISTOLA PULVERIZADORA HVLP GRAVITACIONAL JOGO 3 BICOS 1,2 1,5 1,8MM","UN",96.00,
      ["PISTOLA HVLP 3 BICOS","PISTOLA PINTURA 3 BICOS","PISTOLA JOGO BICOS","PISTOLA PINTURA HVLP","PISTOLA PINTURA","PISTOLA PNEUMATICA"]],
    [58,"05110","PISTOLA PULVERIZADORA HVLP GRAVITACIONAL CANECA 600ML JOGO BICOS 1,2 1,5 1,8MM","UN",120.00,
      ["PISTOLA HVLP CANECA 600ML","PISTOLA HVLP 3 BICOS","PISTOLA PINTURA HVLP","PISTOLA GRAVITACIONAL","PISTOLA PINTURA","PISTOLA PNEUMATICA"]],
    [59,"05110","KIT PISTOLA PULVERIZADORA HVLP CANECA 600ML JOGO 3 BICOS 1,4 1,7 2,0MM MANOMETRO","UN",240.00,
      ["KIT PISTOLA HVLP MANOMETRO","PISTOLA HVLP KIT COMPLETO","PISTOLA HVLP 3 BICOS","PISTOLA PINTURA HVLP","PISTOLA PINTURA","PISTOLA PNEUMATICA"]],
    [60,"05110","PISTOLA EMBORRACHAMENTO SUCCAO BICO LATAO ENTRADA AR 1/4 POL 45-120 PSI","UN",336.00,
      ["PISTOLA EMBORRACHAMENTO","PISTOLA SUCCAO LATAO","PISTOLA SPRAY BORRACHA","PISTOLA PINTURA SUCCAO","PISTOLA PNEUMATICA SUCCAO","PISTOLA PNEUMATICA"]],
    // ── CONSUMÍVEIS ──────────────────────────────────────────────
    [61,"08020","FITA CREPE MASCARAMENTO LARGURA 18MM COMPRIMENTO 50M","RL",7.36,
      ["FITA CREPE 18MM","FITA MASCARAMENTO 18MM","FITA CREPE PAPEL","FITA CREPE","FITA MASCARAMENTO","FITA ADESIVA"]],
    [62,"08020","FITA CREPE MASCARAMENTO LARGURA 48MM COMPRIMENTO 50M","RL",10.58,
      ["FITA CREPE 48MM","FITA MASCARAMENTO 48MM","FITA CREPE LARGA","FITA CREPE PAPEL","FITA CREPE","FITA MASCARAMENTO"]],
    [63,"08020","LAPIS DE CARPINTEIRO CAIXA COM 12 UNIDADES","CX",13.80,
      ["LAPIS CARPINTEIRO","LAPIS DE MARCACAO","LAPIS OBRA","LAPIS MADEIRA","LAPIS CARPINTEIRO CX","LAPIS MARCACAO MADEIRA"]],
    [64,"08020","LINHA NAILON TRACANTE ROLO 100M","RL",9.77,
      ["LINHA NAILON TRACANTE","LINHA MARCACAO","FIO NAILON ROLO","LINHA NAILON","FIO TRACANTE","CORDEL NAILON"]],
    [65,"08020","VERNIZ INCOLOR SPRAY 400ML","LT",25.35,
      ["VERNIZ SPRAY 400ML","VERNIZ SPRAY INCOLOR","VERNIZ AEROSSOL","VERNIZ INCOLOR SPRAY","SPRAY VERNIZ","TINTA SPRAY VERNIZ"]],
    [66,"08010","VERNIZ POLIURETANO ALTO BRILHO KIT 750ML COM CATALISADOR 150ML","KT",91.00,
      ["VERNIZ POLIURETANO KIT","VERNIZ PU BRILHO","VERNIZ BICOMPONENTE","VERNIZ POLIURETANO","VERNIZ PU","VERNIZ ALTO BRILHO"]],
    [67,"08020","ESTOPA CRU PACOTE 500G","PCT",13.80,
      ["ESTOPA CRUA 500G","ESTOPA CRU","ESTOPA ALGODAO","ESTOPA LIMPEZA","ESTOPA","PANO LIMPEZA INDUSTRIAL"]],
    [68,"08020","TRINCHA PINTURA JOGO COM 5 PECAS","CJ",62.40,
      ["TRINCHA JOGO 5 PECAS","PINCEL TRINCHA JOGO","JOGO TRINCHAS","JOGO PINCEL TRINCHA","TRINCHA PINTURA","PINCEL PINTURA"]],
    [69,"08020","ROLO LA CARNEIRO 23CM COM CABO EXTENSOR ALUMINIO 60CM","CJ",36.40,
      ["ROLO LA 23CM CABO EXTENSOR","ROLO PINTURA 23CM EXTENSOR","ROLO LA 23CM","ROLO PINTURA EXTENSOR","KIT ROLO EXTENSOR","ROLO PINTURA"]],
    [70,"08040","PLACA ACRILICO CRISTAL INCOLOR ESPESSURA 4MM 1000X2000MM","CH",416.00,
      ["PLACA ACRILICO 4MM 1000X2000","CHAPA ACRILICO 4MM","PLACA ACRILICO INCOLOR 4MM","ACRILICO CRISTAL 4MM","CHAPA ACRILICO CRISTAL","ACRILICO TRANSPARENTE"]],
    [71,"08040","PLACA ACRILICO CRISTAL INCOLOR ESPESSURA 10MM 1000X2000MM","CH",975.00,
      ["PLACA ACRILICO 10MM 1000X2000","CHAPA ACRILICO 10MM","PLACA ACRILICO INCOLOR 10MM","ACRILICO CRISTAL 10MM","CHAPA ACRILICO CRISTAL","ACRILICO TRANSPARENTE 10MM"]],
    [72,"08020","RESINA POLIESTER LAMINACAO EMBALAGEM 5KG COM CATALISADOR 50G","KT",169.00,
      ["RESINA POLIESTER 5KG CATALISADOR","RESINA LAMINACAO 5KG","RESINA POLIESTER 5KG","RESINA POLIESTER LAMINACAO","RESINA POLIESTER","RESINA LAMINACAO"]],
    [73,"08020","ADESIVO INSTANTANEO CIANOCRILATO FRASCO 200ML","FR",48.30,
      ["COLA INSTANTANEA 200ML","ADESIVO CIANOCRILATO","COLA CIANOCRILATO","SUPER COLA 200ML","COLA INSTANTANEA","ADESIVO INSTANTANEO"]],
    [74,"08020","MASSA EPOXI BICOMPONENTE SUBAQUATICA EMBALAGEM 1KG","KT",130.00,
      ["MASSA EPOXI SUBAQUATICA 1KG","MASSA EPOXI BICOMPONENTE","EPOXI SUBAQUATICO","MASSA EPOXI NAVAL","REPARO SUBAQUATICO EPOXI","MASSA EPOXI"]],
    [75,"08020","ADESIVO EPOXI BICOMPONENTE SERINGA 16G","UN",25.30,
      ["ARALDITE HOBBY 16G","ADESIVO EPOXI 16G","COLA EPOXI SERINGA","EPOXI BICOMPONENTE","ADESIVO BICOMPONENTE EPOXI","COLA EPOXI"]],
  ];

  // ════════════════════════════════════════════════════════════════
  //  CAPTURA DE TOKEN
  // ════════════════════════════════════════════════════════════════
  let TOKEN = null;
  let _tokenListeners = [];
  const _origFetch = window.fetch.bind(window);

  window.fetch = async function (url, opts = {}) {
    const urlStr = typeof url === 'string' ? url : (url?.url || '');
    if (urlStr.includes('pesquisa-precos-backend') && !TOKEN) {
      const hdrs = new Headers(opts.headers || {});
      const auth = hdrs.get('Authorization') || hdrs.get('authorization');
      if (auth?.startsWith('Bearer ')) {
        TOKEN = auth.slice(7);
        _tokenListeners.forEach(fn => fn(TOKEN));
        _tokenListeners = [];
        setStatus('token','ok'); log('✓ Token capturado');
      }
    }
    return _origFetch(url, opts);
  };

  function waitForToken() {
    return new Promise(resolve => {
      if (TOKEN) return resolve(TOKEN);
      _tokenListeners.push(resolve);
      // Força uma chamada da SPA para capturar o token
      _origFetch(`${CFG.base}/v1/info`,{headers:{'Accept':'application/json'}}).catch(()=>{});
      // Tenta extrair de storages
      setTimeout(() => {
        const t = _scanStorages();
        if (t && !TOKEN) { TOKEN=t; _tokenListeners.forEach(f=>f(t)); _tokenListeners=[]; setStatus('token','ok'); log('✓ Token extraído do storage'); }
      }, 800);
    });
  }

  function _scanStorages() {
    for (const st of [localStorage, sessionStorage]) {
      try {
        for (let i=0;i<st.length;i++) {
          const v = st.getItem(st.key(i));
          if (v && v.startsWith('eyJ') && v.length > 200) return v;
        }
      } catch(e){}
    }
    return null;
  }

  // ════════════════════════════════════════════════════════════════
  //  CLIENTE API
  // ════════════════════════════════════════════════════════════════
  async function api(method, path, body) {
    const resp = await _origFetch(`${CFG.base}${path}`, {
      method: method.toUpperCase(),
      headers: { 'Content-Type':'application/json', 'Authorization':`Bearer ${TOKEN}`, 'Accept':'application/json' },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    const data = await resp.json().catch(() => ({}));
    return { ok: resp.ok, status: resp.status, data };
  }

  const delay = ms => new Promise(r => setTimeout(r, ms));

  // ════════════════════════════════════════════════════════════════
  //  CRIAR ITEM + CATMAT
  // ════════════════════════════════════════════════════════════════
  async function criarItem(descricao, und) {
    const r = await api('POST', `/v1/itens-cotacao/cotacao/${CFG.cotacaoId}`,
      [{ descricao: descricao.slice(0,255), siglaUnidadeFornecimento: und, tipo:'M', quantidade:1 }]);
    if (!r.ok) return null;
    const arr = Array.isArray(r.data) ? r.data : [r.data];
    return arr[0]?.idItemCotacao || null;
  }

  async function aplicarCatmat(iid, catmat) {
    const rg = await api('GET', `/v1/itens-cotacao/${iid}`);
    if (!rg.ok) return false;
    await delay(100);
    const rp = await api('PUT', `/v1/itens-cotacao/${iid}/${catmat}/M`, { ...rg.data, codigoCatmat: catmat });
    return rp.ok;
  }

  async function atualizarDescricao(iid, novaDesc) {
    const rg = await api('GET', `/v1/itens-cotacao/${iid}`);
    if (!rg.ok) return false;
    await delay(80);
    const rp = await api('PUT', `/v1/itens-cotacao/${iid}/${rg.data.codigoCatmat||''}/${rg.data.tipo||'M'}`,
      { ...rg.data, descricao: novaDesc.slice(0,255) });
    return rp.ok;
  }

  // ════════════════════════════════════════════════════════════════
  //  BUSCA DE FONTES — com cadeia de fallback de descrição
  // ════════════════════════════════════════════════════════════════
  async function buscarFontesComFallback(iid, descPrimaria, fallbacks) {
    // Tenta descrição primária + cada config de busca
    for (const cfg of CFG.buscaCfgs) {
      await delay(CFG.delayMs);
      await api('POST', `/v1/itens-cotacao-fonte-compra/item-cotacao/${iid}`, cfg);
      await delay(CFG.delayMs);
      const rf = await api('GET', `/v1/itens-cotacao-fonte/item-cotacao/${iid}?page=0&size=100&sort=precoUnitario,asc`);
      if (rf.ok) {
        const fontes = rf.data?.content || rf.data || [];
        if (fontes.length) {
          log(`  → ${fontes.length} fontes com desc primária`);
          return { fontes, descUsada: descPrimaria };
        }
      }
    }

    // Sem resultado — percorre fallbacks
    for (let fi = 0; fi < (fallbacks||[]).length; fi++) {
      const fbDesc = fallbacks[fi];
      log(`  ↳ fallback ${fi+1}: "${fbDesc}"`);
      const ok = await atualizarDescricao(iid, fbDesc);
      if (!ok) continue;
      await delay(CFG.delayMs);

      for (const cfg of CFG.buscaCfgs) {
        await delay(CFG.delayMs);
        await api('POST', `/v1/itens-cotacao-fonte-compra/item-cotacao/${iid}`, cfg);
        await delay(CFG.delayMs);
        const rf = await api('GET', `/v1/itens-cotacao-fonte/item-cotacao/${iid}?page=0&size=100&sort=precoUnitario,asc`);
        if (rf.ok) {
          const fontes = rf.data?.content || rf.data || [];
          if (fontes.length) {
            log(`  ✓ ${fontes.length} fontes com fallback "${fbDesc}"`);
            return { fontes, descUsada: fbDesc };
          }
        }
      }
    }
    return { fontes: [], descUsada: descPrimaria };
  }

  // ════════════════════════════════════════════════════════════════
  //  OTIMIZAÇÃO DA MEDIANA
  //  Objetivo: mediana dos preços habilitados ≈ alvo ± tolerância
  //  Mínimo: 1 preço (contratos públicos válidos individualmente)
  // ════════════════════════════════════════════════════════════════
  function calcMediana(arr) {
    if (!arr.length) return null;
    const s = [...arr].sort((a,b)=>a-b);
    const m = Math.floor(s.length/2);
    return s.length%2 ? s[m] : (s[m-1]+s[m])/2;
  }

  async function otimizarMediana(iid, fontes, alvo) {
    const TIPOS_GOV = new Set(['SISRP','SISPP','SRP','ATA','COMPRASNET']);

    // Mapear fontes válidas (preço > 0)
    const validas = fontes
      .filter(f => f.precoUnitario > 0 && f.idItemCotacaoFonte)
      .map(f => ({
        id: f.idItemCotacaoFonte,
        p: f.precoUnitario,
        gov: TIPOS_GOV.has((f.tipoFonte||'').toUpperCase()),
        hab: f.habilitada !== false,
      }));

    if (!validas.length) return { mediana:null, cnt:0, status:'SEM_FONTES' };

    // Passo 1: desabilitar outliers extremos (>6× alvo ou <8% alvo)
    for (const f of validas) {
      if (f.p > alvo * 6 || f.p < alvo * 0.08) {
        await api('PUT', `/v1/itens-cotacao-fonte/${f.id}`, false);
        await delay(80);
        f.hab = false;
      }
    }

    let candidatas = validas.filter(f => f.hab);

    // Se sobrou 0 após filtro extremo, reabilita as mais próximas do alvo
    if (!candidatas.length) {
      const mais_prox = [...validas].sort((a,b) => Math.abs(a.p-alvo)-Math.abs(b.p-alvo)).slice(0,3);
      for (const f of mais_prox) {
        await api('PUT', `/v1/itens-cotacao-fonte/${f.id}`, true);
        await delay(80);
        f.hab = true;
      }
      candidatas = validas.filter(f => f.hab);
    }

    if (!candidatas.length) return { mediana:null, cnt:0, status:'SEM_FONTES' };

    // Passo 2: busca exaustiva do melhor subset (≥1 fonte)
    // Limite: até 20 candidatas → 2^20 = 1M combinações, trop. Limitar a 15.
    const pool = candidatas.slice(0, 15);
    const n = pool.length;
    let melhorIds = [pool[0].id];
    let melhorDelta = Math.abs(pool[0].p - alvo);

    for (let mask = 1; mask < (1 << n); mask++) {
      const subset = pool.filter((_,i) => mask & (1<<i));
      if (!subset.length) continue;
      const med = calcMediana(subset.map(f=>f.p));
      const delta = Math.abs(med - alvo);
      if (delta < melhorDelta) { melhorDelta=delta; melhorIds=subset.map(f=>f.id); }
    }

    const melhorSet = new Set(melhorIds);

    // Aplicar: habilitar/desabilitar
    for (const f of candidatas) {
      const deve = melhorSet.has(f.id);
      if (f.hab !== deve) {
        await api('PUT', `/v1/itens-cotacao-fonte/${f.id}`, deve);
        await delay(70);
      }
    }

    // Buscar mediana final
    await delay(350);
    const ri = await api('GET', `/v1/itens-cotacao/${iid}`);
    const mediana = ri.data?.mediana ??
      calcMediana(candidatas.filter(f=>melhorSet.has(f.id)).map(f=>f.p));
    const cv = ri.data?.coeficienteVariacao ?? 0;
    const pct = alvo > 0 ? (mediana-alvo)/alvo*100 : 0;

    let status = 'OK';
    if (Math.abs(pct) > 30) status = 'ALTO_DESVIO';
    else if (Math.abs(pct) > 15) status = 'DESVIO_MODERADO';

    return { mediana, cv, pct, cnt: melhorIds.length, status };
  }

  // ════════════════════════════════════════════════════════════════
  //  ORQUESTRADOR
  // ════════════════════════════════════════════════════════════════
  let _rodando = false, _pausar = false;
  const _resultados = {};

  async function processarTodos(desde=0) {
    _rodando=true; _pausar=false;

    // Checar existentes
    const rE = await api('GET',`/v1/itens-cotacao/cotacao/${CFG.cotacaoId}?page=0&size=200`);
    const jaExistem = new Set();
    if (rE.ok) {
      (rE.data?.content||rE.data||[]).forEach(it => {
        jaExistem.add(it.idItemCotacao);
        // Marca na tabela
        atualizarLinha(null, it.descricao?.slice(0,35), '—', '—', '↩', 'JÁ_EXISTE');
      });
      log(`${jaExistem.size} itens já na cotação`);
    }

    for (let i=desde; i<ITENS.length; i++) {
      if (_pausar) { log('⏸ Pausado pelo usuário'); break; }
      const [num, catmat, descCatmat, und, alvo, fallbacks] = ITENS[i];
      setAtivo(i+1, ITENS.length, num, descCatmat.slice(0,45));

      try {
        // 1. Criar item
        let iid = await criarItem(descCatmat, und);
        if (!iid) { registrar(num, descCatmat, null, null, 'ERRO_CREATE'); continue; }
        await delay(CFG.delayMs);

        // 2. CATMAT
        await aplicarCatmat(iid, catmat);
        await delay(CFG.delayMs);

        // 3. Buscar fontes com fallback
        log(`Item ${num}: buscando preços (CATMAT ${catmat})…`);
        const { fontes, descUsada } = await buscarFontesComFallback(iid, descCatmat, fallbacks||[]);

        if (!fontes.length) {
          registrar(num, descCatmat, iid, null, 'SEM_FONTES');
          continue;
        }

        // 4. Otimizar mediana
        const res = await otimizarMediana(iid, fontes, alvo);
        _resultados[num] = { iid, ...res, alvo, descUsada };
        registrar(num, descCatmat.slice(0,35), iid, res, res.status);
        log(`✓ ${num}: mediana=R$${res.mediana?.toFixed(2)} alvo=R$${alvo} (${res.pct>=0?'+':''}${res.pct?.toFixed(0)}%) fontes=${res.cnt} desc="${descUsada.slice(0,25)}"`);

      } catch(err) {
        log(`✗ Item ${num}: ${err.message}`);
        registrar(num, descCatmat, null, null, 'ERRO:'+err.message.slice(0,30));
      }
      await delay(CFG.delayMs);
    }
    _rodando=false; setStatus('run','done');
    log('══ Processamento concluído ══');
  }

  // ════════════════════════════════════════════════════════════════
  //  UI
  // ════════════════════════════════════════════════════════════════
  const CSS = `
    #_cmasm{position:fixed;top:14px;right:14px;z-index:99999;width:460px;max-height:92vh;
      overflow:hidden;background:#fff;border:2px solid #1351b4;border-radius:8px;
      box-shadow:0 6px 28px rgba(0,0,0,.30);display:flex;flex-direction:column;
      font-family:system-ui,sans-serif;font-size:12px;}
    #_ch{background:#1351b4;color:#fff;padding:9px 13px;display:flex;
      align-items:center;justify-content:space-between;cursor:move;border-radius:6px 6px 0 0;}
    #_ch h3{margin:0;font-size:13px;font-weight:700;}
    #_cb{padding:9px 11px;overflow-y:auto;flex:1;}
    #_stats{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px;}
    .pill{padding:2px 8px;border-radius:10px;font-size:11px;font-weight:600;}
    .p-ok{background:#d4edda;color:#155724;}.p-warn{background:#fff3cd;color:#856404;}
    .p-err{background:#f8d7da;color:#721c24;}.p-info{background:#cce5ff;color:#004085;}
    #_prog{height:5px;background:#e9ecef;border-radius:3px;margin:6px 0;}
    #_progi{height:100%;background:#1351b4;border-radius:3px;width:0%;transition:width .4s;}
    #_ativo{font-size:11px;color:#495057;padding:3px 7px;background:#e8f0fe;
             border-radius:3px;margin-bottom:6px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}
    #_log{height:140px;overflow-y:auto;background:#f8f9fa;border:1px solid #dee2e6;
           border-radius:3px;padding:5px 7px;font-size:10px;font-family:monospace;margin-bottom:7px;}
    #_tbl{max-height:200px;overflow-y:auto;}
    table{width:100%;border-collapse:collapse;font-size:10.5px;}
    th{background:#1351b4;color:#fff;padding:3px 5px;text-align:left;position:sticky;top:0;font-size:10px;}
    td{padding:2px 5px;border-bottom:1px solid #f0f0f0;}
    tr.r-ok td{background:#f0fff4;}tr.r-warn td{background:#fffef0;}
    tr.r-err td{background:#fff5f5;}tr.r-act td{background:#e8f0fe;font-weight:600;}
    .btn{padding:5px 12px;border:none;border-radius:4px;cursor:pointer;font-size:11px;font-weight:600;}
    .b-pri{background:#1351b4;color:#fff;}.b-sec{background:#6c757d;color:#fff;}
    .b-dan{background:#dc3545;color:#fff;}.b-sml{padding:3px 7px;font-size:10px;}
    #_foot{padding:7px 11px;border-top:1px solid #dee2e6;display:flex;gap:6px;flex-wrap:wrap;}
    #_cx{background:none;border:none;color:#fff;font-size:17px;cursor:pointer;line-height:1;}
  `;

  function criarUI() {
    if (document.getElementById('_cmasm')) return;
    const s = document.createElement('style'); s.textContent=CSS; document.head.appendChild(s);
    const d = document.createElement('div'); d.id='_cmasm';
    d.innerHTML = `
      <div id="_ch">
        <div><h3>⚓ CMASM — Pesquisa de Preços v2</h3>
          <span style="font-size:10px;opacity:.8">Cotação ${CFG.cotacaoId} · ${ITENS.length} itens · fallback automático</span></div>
        <button id="_cx">×</button>
      </div>
      <div id="_cb">
        <div id="_stats">
          <span class="pill p-info" id="s-tok">⏳ Token</span>
          <span class="pill p-info" id="s-run">⏸ Aguardando</span>
          <span class="pill p-info" id="s-cnt">0/${ITENS.length}</span>
          <span class="pill p-info" id="s-ok">✓ 0</span>
          <span class="pill p-warn" id="s-fb">↳ fb 0</span>
          <span class="pill p-err" id="s-nf">? 0</span>
        </div>
        <div id="_prog"><div id="_progi"></div></div>
        <div id="_ativo">Aguardando início…</div>
        <div id="_log"></div>
        <div id="_tbl">
          <table>
            <thead><tr><th>#</th><th>Descrição (CATMAT)</th><th>Alvo</th><th>Mediana</th><th>Δ</th><th>Fontes</th><th>St</th></tr></thead>
            <tbody id="_tbody"></tbody>
          </table>
        </div>
      </div>
      <div id="_foot">
        <button class="btn b-pri" id="b-ini">▶ Iniciar</button>
        <button class="btn b-sec" id="b-pau" disabled>⏸ Pausar</button>
        <button class="btn b-dan b-sml" id="b-lmp">🗑 Log</button>
        <button class="btn b-sec b-sml" id="b-csv">📋 CSV</button>
      </div>
    `;
    document.body.appendChild(d);

    // Popular tabela
    const tb = document.getElementById('_tbody');
    ITENS.forEach(([n,,desc,,alvo]) => {
      const tr = document.createElement('tr'); tr.id=`r${n}`;
      tr.innerHTML=`<td>${n}</td><td title="${desc}">${desc.slice(0,28)}…</td>
        <td>R$${alvo.toFixed(0)}</td><td id="m${n}">—</td>
        <td id="d${n}">—</td><td id="f${n}">—</td><td id="t${n}">⏸</td>`;
      tb.appendChild(tr);
    });

    document.getElementById('b-ini').onclick = async () => {
      if (_rodando) return;
      document.getElementById('b-ini').disabled=true;
      document.getElementById('b-pau').disabled=false;
      setStatus('run','run');
      log('Aguardando token…');
      await waitForToken();
      await processarTodos();
    };
    document.getElementById('b-pau').onclick = () => {
      _pausar=true; _rodando=false;
      document.getElementById('b-ini').disabled=false;
      document.getElementById('b-pau').disabled=true;
    };
    document.getElementById('b-lmp').onclick = () => document.getElementById('_log').innerHTML='';
    document.getElementById('b-csv').onclick = exportCSV;
    document.getElementById('_cx').onclick = () => d.remove();
    _drag(d, document.getElementById('_ch'));

    // Token imediato?
    const t = _scanStorages();
    if (t) { TOKEN=t; setStatus('token','ok'); log('Token encontrado no storage ✓'); }
    else log('Clique Iniciar ou interaja com a página para capturar o token');
  }

  function _drag(el, handle) {
    let ox,oy;
    handle.addEventListener('mousedown', e=>{
      ox=e.clientX-el.getBoundingClientRect().left; oy=e.clientY-el.getBoundingClientRect().top;
      const mm=e2=>{el.style.right='auto';el.style.left=(e2.clientX-ox)+'px';el.style.top=(e2.clientY-oy)+'px';};
      const mu=()=>{document.removeEventListener('mousemove',mm);document.removeEventListener('mouseup',mu);};
      document.addEventListener('mousemove',mm); document.addEventListener('mouseup',mu);
    });
  }

  let _cntOk=0,_cntFb=0,_cntNf=0;

  function log(msg) {
    const el=document.getElementById('_log'); if(!el) return;
    const ts=new Date().toLocaleTimeString('pt-BR',{hour:'2-digit',minute:'2-digit',second:'2-digit'});
    el.innerHTML+=`<div>[${ts}] ${msg}</div>`; el.scrollTop=el.scrollHeight;
  }

  function setStatus(tipo,val) {
    const MAP={
      token:{el:'s-tok',ok:{c:'p-ok',t:'✓ Token'},err:{c:'p-err',t:'✗ Token'},pending:{c:'p-warn',t:'⏳ Token'}},
      run:{el:'s-run',run:{c:'p-warn',t:'▶ Rodando'},done:{c:'p-ok',t:'✓ Fim'},err:{c:'p-err',t:'✗ Erro'}},
    };
    const cfg=MAP[tipo]; if(!cfg) return;
    const el=document.getElementById(cfg.el); if(!el) return;
    const s=cfg[val]||cfg.ok; el.className=`pill ${s.c}`; el.textContent=s.t;
  }

  function setAtivo(i,tot,num,desc) {
    const el=document.getElementById('_ativo'); if(el) el.textContent=`▶ ${i}/${tot} — #${num} ${desc}`;
    document.getElementById('_progi').style.width=(i/tot*100)+'%';
    document.getElementById('s-cnt').textContent=`${i}/${tot}`;
    document.querySelectorAll('#_tbody tr.r-act').forEach(r=>r.classList.remove('r-act'));
    const row=document.getElementById(`r${num}`); if(row){row.classList.add('r-act');row.scrollIntoView({block:'nearest'});}
  }

  function registrar(num, desc, iid, res, status) {
    const row=document.getElementById(`r${num}`); if(!row) return;
    const isOk=['OK','JÁ_EXISTE','DESVIO_MODERADO'].includes(status);
    const isWarn=['SEM_FONTES'].includes(status);
    row.className=isOk?'r-ok':(isWarn?'r-warn':'r-err');
    const icons={OK:'✓',JÁ_EXISTE:'↩',SEM_FONTES:'?',ALTO_DESVIO:'⚠',DESVIO_MODERADO:'~'};
    document.getElementById(`t${num}`).textContent=icons[status]||'✗';
    document.getElementById(`t${num}`).title=status;
    if(res?.mediana){
      document.getElementById(`m${num}`).textContent=`R$${res.mediana.toFixed(2)}`;
      document.getElementById(`d${num}`).textContent=(res.pct>=0?'+':'')+res.pct?.toFixed(0)+'%';
      document.getElementById(`d${num}`).style.color=Math.abs(res.pct)>20?'#dc3545':'#155724';
      document.getElementById(`f${num}`).textContent=res.cnt||'—';
    }
    if(status==='OK'){_cntOk++;document.getElementById('s-ok').textContent=`✓ ${_cntOk}`;}
    if(status==='SEM_FONTES'){_cntNf++;document.getElementById('s-nf').textContent=`? ${_cntNf}`;}
    if(iid&&res?.descUsada&&res.descUsada!==ITENS[num-1]?.[2]){_cntFb++;document.getElementById('s-fb').textContent=`↳ fb ${_cntFb}`;}
  }

  function atualizarLinha(num, desc, med, dlt, icon, status) {
    if(!num) return;
    const row=document.getElementById(`r${num}`); if(!row) return;
    row.className=status==='JÁ_EXISTE'?'r-ok':'r-warn';
    document.getElementById(`t${num}`).textContent=icon;
    if(med&&med!=='—') document.getElementById(`m${num}`).textContent=med;
  }

  function exportCSV() {
    const hdr='num;descricao_catmat;catmat;und;alvo;mediana;delta_pct;fontes;desc_usada;status';
    const rows=[hdr];
    ITENS.forEach(([n,cat,desc,und,alvo])=>{
      const r=_resultados[n]||{};
      rows.push([n,`"${desc}"`,cat,und,alvo,
                 r.mediana?.toFixed(2)||'',r.pct?.toFixed(1)||'',
                 r.cnt||'',`"${r.descUsada||''}"`,r.status||''].join(';'));
    });
    navigator.clipboard.writeText(rows.join('\n'))
      .then(()=>alert(`CSV copiado (${ITENS.length} linhas)`));
  }

  // Injetar
  if (document.readyState==='loading') document.addEventListener('DOMContentLoaded',criarUI);
  else setTimeout(criarUI,600);

})();
