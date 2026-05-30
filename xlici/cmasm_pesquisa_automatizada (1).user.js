// ==UserScript==
// @name         CMASM — Pesquisa de Preços Automática v3
// @namespace    https://cmasm.mb.mil.br/
// @version      3.0
// @description  Automação pesquisa de preços — CMASM/UASG 744030 — detecta cotação da URL, limpa antes de rodar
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
    base: 'https://pesqpreco.estaleiro.serpro.gov.br/pesquisa-precos-backend',
    tolerancia: 0.20,
    delayMs: 300,
    buscaCfgs: [
      { esfera:['F'],         quantidadeTempo:12, unidadeTempo:'M', formas:['SISRP','SISPP'] },
      { esfera:['F','E','M'], quantidadeTempo:12, unidadeTempo:'M', formas:['SISRP','SISPP'] },
      { esfera:['F','E','M'], quantidadeTempo:24, unidadeTempo:'M', formas:['SISRP','SISPP','SITE'] },
    ],
  };

  // ════════════════════════════════════════════════════════════════
  //  ITENS — descrição CATMAT + cadeia de fallback
  // ════════════════════════════════════════════════════════════════
  const ITENS = [
    [1,"11152","MADEIRA SERRADA ESPECIE PINUS PRANCHA 1X12POL COMPRIMENTO 3M APARELHADA","UN",110.50,
      ["PRANCHA MADEIRA PINUS","TABUA MADEIRA PINUS","MADEIRA SERRADA PINUS","MADEIRA PINUS","MADEIRA SERRADA","TABUA MADEIRA"]],
    [2,"13020","COMPENSADO VIROLA NAVAL ESPESSURA 15MM 2200X1600MM","UN",344.50,
      ["COMPENSADO VIROLA 15MM","COMPENSADO NAVAL 15MM","COMPENSADO VIROLA","COMPENSADO NAVAL","CHAPA COMPENSADO"]],
    [3,"11152","RODAPE MDF REVESTIDO ALTURA 10CM ESPESSURA 15MM BARRA 2400MM","BAR",12.74,
      ["RODAPE MDF","RIPA MADEIRA","TABUA MADEIRA PINUS","SARRAFO PINUS","MOLDURA MADEIRA","MADEIRA SERRADA"]],
    [4,"08003","PERFIL U ALUMINIO 19X19MM BARRA 3000MM","BAR",23.40,
      ["PERFIL ALUMINIO U","PERFIL ALUMINIO","CANALETA ALUMINIO","TRILHO ALUMINIO","BARRA ALUMINIO"]],
    [5,"05306","DOBRADICA INOX 3X2 POLEGADAS PAR COM PARAFUSOS","PAR",5.85,
      ["DOBRADICA INOX","DOBRADICA ACO INOX","DOBRADICA PORTA","ARTICULACAO DOBRADICA","DOBRADICA"]],
    [6,"05306","DOBRADICA INOX 4X3 POLEGADAS PAR COM PARAFUSOS","PAR",9.36,
      ["DOBRADICA INOX 4X3","DOBRADICA INOX","DOBRADICA GRANDE","DOBRADICA ACO INOX","DOBRADICA"]],
    [7,"05306","TRINCO FERROLHO ZINCADO 4 POLEGADAS","UN",8.45,
      ["TRINCO FERROLHO","FERROLHO ZINCADO","FERROLHO","TRINCO PORTA","TRAVA PORTA","FECHAMENTO"]],
    [8,"05306","FECHADURA INTERNA ROSETA ALAVANCA ACABAMENTO CROMADO","UN",49.40,
      ["FECHADURA INTERNA","FECHADURA ROSETA","FECHADURA ALAVANCA","MACANETA FECHADURA","FECHADURA"]],
    [9,"05306","PUXADOR INOX QUADRADO DISTANCIA 128MM","UN",28.60,
      ["PUXADOR INOX","PUXADOR QUADRADO","PUXADOR PORTA","PUXADOR ALUMINIO","PUXADOR"]],
    [10,"05050","PREGO ACO CARBONO GALVANIZADO COM CABECA 17X21 EMBALAGEM 1KG","KG",14.95,
      ["PREGO GALVANIZADO","PREGO ACO GALVANIZADO","PREGO COM CABECA","PREGO"]],
    [11,"05050","PARAFUSO CABECA CHATA COZINHADO 4,5X60MM CAIXA 100 UNIDADES","CX",14.72,
      ["PARAFUSO COZINHADO","PARAFUSO CABECA CHATA","PARAFUSO FIXACAO MADEIRA","PARAFUSO"]],
    [12,"05050","PARAFUSO AUTOATARRAXANTE ZINCADO 4,8X38MM CAIXA 100 UNIDADES","CX",12.42,
      ["PARAFUSO AUTOATARRAXANTE","PARAFUSO ZINCADO","PARAFUSO FIXACAO","PARAFUSO"]],
    [13,"05050","BUCHA NYLON S8 PACOTE COM 100 UNIDADES","PCT",9.77,
      ["BUCHA NYLON S8","BUCHA NYLON","BUCHA PAREDE","FIXADOR NYLON","BUCHA PLASTICO"]],
    [14,"05050","CANTO METALICO EXTERNO ZINCADO 20X20MM BARRA 3000MM","BAR",23.40,
      ["CANTO METALICO","CANTONEIRA METALICA","CANTONEIRA ZINCADA","CANTONEIRA ACO","PERFIL METALICO"]],
    [15,"05306","CADEADO COM CHAVE SIMPLES 25MM LATAO ACO CROMADO","UN",11.13,
      ["CADEADO LATAO 25MM","CADEADO 25MM","CADEADO SIMPLES","CADEADO"]],
    [16,"08020","ADESIVO BASE PVA COLA BRANCA FRASCO 1 LITRO","FR",15.43,
      ["COLA PVA 1L","COLA BRANCA PVA","ADESIVO PVA","COLA MADEIRA","ADESIVO MADEIRA","COLA"]],
    [17,"08020","ADESIVO BASE PVA COLA BRANCA EXTRA FORTE EMBALAGEM 5KG","FR",66.70,
      ["COLA PVA 5KG","COLA BRANCA 5KG","ADESIVO PVA EXTRA FORTE","COLA MADEIRA 5KG","ADESIVO PVA"]],
    [18,"08020","COLA DE CONTATO BASE NEOPRENE LATA 850G","LT",58.50,
      ["COLA CONTATO NEOPRENE","COLA NEOPRENE","ADESIVO CONTATO","COLA BORRACHA","COLA CONTATO"]],
    [19,"08020","MASSA PARA MADEIRA TUBO 180G","TB",15.60,
      ["MASSA MADEIRA","MASSA PLASTICA MADEIRA","MASSA REPARADORA MADEIRA","MASSA CORRIDA MADEIRA"]],
    [20,"08020","SILICONE NEUTRO INCOLOR CARTUCHO 280G","CT",14.21,
      ["SILICONE NEUTRO INCOLOR","SILICONE NEUTRO","VEDANTE SILICONE","SILICONE INCOLOR","SILICONE"]],
    [21,"08020","ESPUMA EXPANSIVA POLIURETANO 480G 500ML","UN",15.21,
      ["ESPUMA EXPANSIVA PU","ESPUMA EXPANSIVA","ESPUMA POLIURETANO","SPRAY ESPUMA","ESPUMA VEDACAO"]],
    [22,"08020","FITA DUPLA FACE ESPUMADA LARGURA 25MM COMPRIMENTO 10M","RL",17.25,
      ["FITA DUPLA FACE ESPUMADA","FITA DUPLA FACE","FITA ADESIVA DUPLA FACE","FITA FIXACAO"]],
    [23,"05350","LIXA FOLHA MADEIRA GRAO 80 PACOTE COM 50 FOLHAS","PCT",32.50,
      ["LIXA MADEIRA GRAO 80","LIXA FOLHA GRAO 80","LIXA GRAO 80","LIXA PAPEL MADEIRA","LIXA MADEIRA","LIXA FOLHA"]],
    [24,"05350","LIXA FOLHA MADEIRA GRAO 120 PACOTE COM 50 FOLHAS","PCT",30.88,
      ["LIXA MADEIRA GRAO 120","LIXA FOLHA GRAO 120","LIXA GRAO 120","LIXA PAPEL GRAO 120","LIXA MADEIRA"]],
    [25,"05350","LIXA FOLHA MADEIRA GRAO 220 PACOTE COM 50 FOLHAS","PCT",30.88,
      ["LIXA MADEIRA GRAO 220","LIXA FOLHA GRAO 220","LIXA GRAO 220","LIXA ACABAMENTO","LIXA MADEIRA"]],
    [26,"05350","LIXA ROLO LIXADEIRA ORBITAL GRAO 120 LARGURA 100MM COMPRIMENTO 50M","RL",67.60,
      ["LIXA ROLO GRAO 120","LIXA ROLO ORBITAL","LIXA ROLO 100MM","LIXA ROLO","CINTA LIXA"]],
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
    [35,"05350","LAMA SERRA FITA BIMETALICA LARGURA 19MM COMPRIMENTO 2970MM","UN",54.00,
      ["LAMA SERRA FITA BIMETALICA","LAMINA SERRA FITA","SERRA FITA BIMETALICA","LAMA CORTE BIMETALICA","LAMINA BIMETALICA"]],
    [36,"05096","LIXADEIRA ROTO ORBITAL ELETRICA 180W 220V","UN",270.00,
      ["LIXADEIRA ROTO ORBITAL","LIXADEIRA ORBITAL ELETRICA","POLITRIZ LIXADEIRA","LIXADEIRA ELETRICA","LIXADEIRA"]],
    [37,"05096","SUPORTE PRATO VELCRO LIXADEIRA ORBITAL 125MM ROSCA M14","UN",26.40,
      ["SUPORTE PRATO VELCRO LIXADEIRA","PRATO VELCRO LIXADEIRA","SUPORTE DISCO VELCRO","DISCO BORRACHA SUPORTE","ACESSORIO LIXADEIRA"]],
    [38,"05096","LIXADEIRA ORBITAL ELETRICA 180W 220V","UN",564.00,
      ["LIXADEIRA ORBITAL 180W","LIXADEIRA ORBITAL ELETRICA","LIXADEIRA ELETRICA","LIXADEIRA","FERRAMENTA LIXAR"]],
    [39,"05096","MARTELETE PERFURADOR ROMPEDOR SDS PLUS 800W 220V COM MALETA","UN",960.00,
      ["MARTELETE PERFURADOR SDS 800W","MARTELETE COMBINADO 800W","MARTELETE SDS PLUS","MARTELETE ROMPEDOR","MARTELETE"]],
    [40,"08010","VERNIZ MARITIMO BRILHANTE LATA 900ML","LT",84.50,
      ["VERNIZ MARITIMO BRILHANTE","VERNIZ MARITIMO","VERNIZ NAVAL","VERNIZ BRILHANTE","VERNIZ MADEIRA","VERNIZ"]],
    [41,"08010","VERNIZ SINTETICO BRILHANTE LATA 3600ML","LT",106.60,
      ["VERNIZ SINTETICO 3,6L","VERNIZ SINTETICO BRILHANTE","VERNIZ SINTETICO","VERNIZ BRILHANTE","VERNIZ"]],
    [42,"08010","TINTA ESMALTE SINTETICO BRILHANTE BRANCO LATA 3600ML","LT",88.40,
      ["ESMALTE SINTETICO BRANCO","TINTA ESMALTE BRANCO","ESMALTE BRILHANTE BRANCO","TINTA ESMALTE","ESMALTE SINTETICO"]],
    [43,"08010","TINTA ESMALTE SINTETICO BRILHANTE CINZA LATA 3600ML","LT",88.40,
      ["ESMALTE SINTETICO CINZA","TINTA ESMALTE CINZA","ESMALTE BRILHANTE CINZA","TINTA ESMALTE","ESMALTE SINTETICO"]],
    [44,"08010","PRIMER WASH BICOMPONENTE KIT 900ML","KT",123.50,
      ["WASH PRIMER BICOMPONENTE","PRIMER WASH","FUNDO ANTICORROSIVO","PRIMER BICOMPONENTE","PRIMER FOSFATO"]],
    [45,"08010","AGUARRAS MINERAL LATA 5 LITROS","LT",62.67,
      ["AGUARRAS MINERAL 5L","AGUARRAS MINERAL","AGUARRAS SOLVENTE","SOLVENTE MINERAL","DILUENTE MINERAL","AGUARRAS"]],
    [46,"08010","THINNER SOLVENTE ESMALTE SINTETICO LATA 5 LITROS","LT",71.59,
      ["THINNER ESMALTE 5L","THINNER SOLVENTE 5L","THINNER SINTETICO","SOLVENTE ESMALTE","DILUENTE ESMALTE","THINNER"]],
    [47,"08010","THINNER SOLVENTE POLIESTER POLIURETANO 900ML","UN",43.70,
      ["THINNER POLIESTER PU 900ML","THINNER PU 900ML","THINNER POLIURETANO","THINNER POLIESTER","THINNER CATALISADO","THINNER"]],
    [48,"08010","MASSA CORRIDA PVA LATA 18 LITROS","LT",110.50,
      ["MASSA CORRIDA PVA 18L","MASSA CORRIDA PVA","MASSA CORRIDA LATEX","MASSA PAREDE PVA","MASSA PLASTICA","MASSA CORRIDA"]],
    [49,"08010","SELADOR ACRILICO LATA 18 LITROS","LT",123.50,
      ["SELADOR ACRILICO 18L","SELADOR ACRILICO","FUNDO PREPARADOR","PREPARADOR SUPERFICIE","SELADOR PAREDE","SELADOR"]],
    [50,"08010","ROLO ESPUMA CINZA 15CM","UN",5.53,
      ["ROLO ESPUMA 15CM","ROLO PINTURA ESPUMA","ROLO ESPUMA","ROLO PINTURA PREDIAL","ROLO PINTURA"]],
    [51,"08010","ROLO LA CARNEIRO PINTURA PREDIAL 15CM","UN",4.95,
      ["ROLO LA 15CM","ROLO PINTURA LA","ROLO PREDIAL 15CM","ROLO LA CARNEIRO","ROLO PINTURA"]],
    [52,"08010","COADOR TINTA DESCARTAVEL EMBALAGEM 10 UNIDADES","PCT",25.31,
      ["COADOR TINTA DESCARTAVEL","COADOR TINTA","FILTRO TINTA","COADOR DESCARTAVEL"]],
    [53,"08010","PAPEL KRAFT MASCARAMENTO ROLO LARGURA 90CM COMPRIMENTO 200M","RL",71.37,
      ["PAPEL KRAFT MASCARAMENTO 90CM","PAPEL KRAFT MASCARAMENTO","PAPEL MASCARAMENTO","PAPEL KRAFT ROLO","PAPEL KRAFT"]],
    [54,"05110","PISTOLA PULVERIZADORA HVLP GRAVITACIONAL BICO 1,3MM CANECA 600ML","UN",264.00,
      ["PISTOLA HVLP BICO 1,3MM","PISTOLA PINTURA HVLP","PISTOLA GRAVITACIONAL","PISTOLA PULVERIZADORA","PISTOLA PINTURA","PISTOLA PNEUMATICA"]],
    [55,"05110","PISTOLA PULVERIZADORA HVLP GRAVITACIONAL BICO 1,5MM CANECA 500ML","UN",240.00,
      ["PISTOLA HVLP BICO 1,5MM","PISTOLA PINTURA HVLP","PISTOLA GRAVITACIONAL","PISTOLA PULVERIZADORA","PISTOLA PINTURA","PISTOLA PNEUMATICA"]],
    [56,"05110","PISTOLA PULVERIZADORA HVLP GRAVITACIONAL BICO 1,4MM","UN",210.00,
      ["PISTOLA HVLP BICO 1,4MM","PISTOLA PINTURA HVLP 1,4","PISTOLA PINTURA HVLP","PISTOLA GRAVITACIONAL","PISTOLA PINTURA","PISTOLA PNEUMATICA"]],
    [57,"05110","PISTOLA PULVERIZADORA HVLP GRAVITACIONAL JOGO 3 BICOS 1,2 1,5 1,8MM","UN",96.00,
      ["PISTOLA HVLP 3 BICOS","PISTOLA PINTURA 3 BICOS","PISTOLA JOGO BICOS","PISTOLA PINTURA HVLP","PISTOLA PINTURA","PISTOLA PNEUMATICA"]],
    [58,"05110","PISTOLA PULVERIZADORA HVLP GRAVITACIONAL CANECA 600ML JOGO BICOS","UN",120.00,
      ["PISTOLA HVLP CANECA 600ML","PISTOLA HVLP 3 BICOS","PISTOLA PINTURA HVLP","PISTOLA GRAVITACIONAL","PISTOLA PINTURA","PISTOLA PNEUMATICA"]],
    [59,"05110","KIT PISTOLA PULVERIZADORA HVLP CANECA 600ML JOGO 3 BICOS MANOMETRO","UN",240.00,
      ["KIT PISTOLA HVLP MANOMETRO","PISTOLA HVLP KIT COMPLETO","PISTOLA HVLP 3 BICOS","PISTOLA PINTURA HVLP","PISTOLA PINTURA","PISTOLA PNEUMATICA"]],
    [60,"05110","PISTOLA EMBORRACHAMENTO SUCCAO BICO LATAO ENTRADA AR 1/4 POL 45-120 PSI","UN",336.00,
      ["PISTOLA EMBORRACHAMENTO SUCCAO","PISTOLA SPRAY BORRACHA","PISTOLA SUCCAO LATAO","PISTOLA PINTURA SUCCAO","PISTOLA PNEUMATICA"]],
    [61,"08020","FITA CREPE MASCARAMENTO LARGURA 18MM COMPRIMENTO 50M","RL",7.36,
      ["FITA CREPE 18MM","FITA MASCARAMENTO 18MM","FITA CREPE PAPEL","FITA MASCARAMENTO","FITA CREPE","FITA ADESIVA"]],
    [62,"08020","FITA CREPE MASCARAMENTO LARGURA 48MM COMPRIMENTO 50M","RL",10.58,
      ["FITA CREPE 48MM","FITA MASCARAMENTO 48MM","FITA CREPE LARGA","FITA CREPE PAPEL","FITA MASCARAMENTO","FITA CREPE"]],
    [63,"08020","LAPIS DE CARPINTEIRO CAIXA COM 12 UNIDADES","CX",13.80,
      ["LAPIS CARPINTEIRO","LAPIS DE MARCACAO","LAPIS OBRA","LAPIS MADEIRA","LAPIS MARCACAO"]],
    [64,"08020","LINHA NAILON TRACANTE ROLO 100M","RL",9.77,
      ["LINHA NAILON TRACANTE","FIO NAILON ROLO","LINHA MARCACAO","CORDEL NAILON","FIO TRACANTE"]],
    [65,"08020","VERNIZ INCOLOR SPRAY 400ML","LT",25.35,
      ["VERNIZ SPRAY 400ML","VERNIZ SPRAY INCOLOR","VERNIZ AEROSSOL","SPRAY VERNIZ","TINTA SPRAY VERNIZ"]],
    [66,"08010","VERNIZ POLIURETANO ALTO BRILHO KIT 750ML COM CATALISADOR 150ML","KT",91.00,
      ["VERNIZ POLIURETANO KIT","VERNIZ PU BRILHO","VERNIZ BICOMPONENTE","VERNIZ PU","VERNIZ ALTO BRILHO"]],
    [67,"08020","ESTOPA CRU PACOTE 500G","PCT",13.80,
      ["ESTOPA CRUA 500G","ESTOPA CRU","ESTOPA ALGODAO","ESTOPA LIMPEZA","PANO LIMPEZA INDUSTRIAL","ESTOPA"]],
    [68,"08020","TRINCHA PINTURA JOGO COM 5 PECAS","CJ",62.40,
      ["TRINCHA JOGO 5 PECAS","PINCEL TRINCHA JOGO","JOGO TRINCHAS","JOGO PINCEL TRINCHA","TRINCHA PINTURA","PINCEL PINTURA"]],
    [69,"08020","ROLO LA CARNEIRO 23CM COM CABO EXTENSOR ALUMINIO 60CM","CJ",36.40,
      ["ROLO LA 23CM CABO EXTENSOR","ROLO PINTURA 23CM EXTENSOR","ROLO LA 23CM","ROLO PINTURA EXTENSOR","KIT ROLO EXTENSOR"]],
    [70,"08040","PLACA ACRILICO CRISTAL INCOLOR ESPESSURA 4MM 1000X2000MM","CH",416.00,
      ["PLACA ACRILICO 4MM 1000X2000","CHAPA ACRILICO 4MM","PLACA ACRILICO INCOLOR 4MM","ACRILICO CRISTAL 4MM","ACRILICO TRANSPARENTE 4MM"]],
    [71,"08040","PLACA ACRILICO CRISTAL INCOLOR ESPESSURA 10MM 1000X2000MM","CH",975.00,
      ["PLACA ACRILICO 10MM 1000X2000","CHAPA ACRILICO 10MM","PLACA ACRILICO INCOLOR 10MM","ACRILICO CRISTAL 10MM","ACRILICO TRANSPARENTE 10MM"]],
    [72,"08020","RESINA POLIESTER LAMINACAO EMBALAGEM 5KG COM CATALISADOR 50G","KT",169.00,
      ["RESINA POLIESTER 5KG CATALISADOR","RESINA LAMINACAO 5KG","RESINA POLIESTER 5KG","RESINA POLIESTER LAMINACAO","RESINA POLIESTER"]],
    [73,"08020","ADESIVO INSTANTANEO CIANOCRILATO FRASCO 200ML","FR",48.30,
      ["COLA INSTANTANEA 200ML","ADESIVO CIANOCRILATO","COLA CIANOCRILATO","SUPER COLA 200ML","COLA INSTANTANEA","ADESIVO INSTANTANEO"]],
    [74,"08020","MASSA EPOXI BICOMPONENTE SUBAQUATICA EMBALAGEM 1KG","KT",130.00,
      ["MASSA EPOXI SUBAQUATICA 1KG","MASSA EPOXI BICOMPONENTE","EPOXI SUBAQUATICO","MASSA EPOXI NAVAL","MASSA EPOXI"]],
    [75,"08020","ADESIVO EPOXI BICOMPONENTE SERINGA 16G","UN",25.30,
      ["ARALDITE HOBBY 16G","ADESIVO EPOXI 16G","COLA EPOXI SERINGA","EPOXI BICOMPONENTE","COLA EPOXI","ADESIVO BICOMPONENTE"]],
  ];

  // ════════════════════════════════════════════════════════════════
  //  DETECÇÃO AUTOMÁTICA DO ID DE COTAÇÃO
  // ════════════════════════════════════════════════════════════════
  function detectarCotacaoId() {
    // 1. URL path — padrões mais comuns do pesqpreco
    const url = window.location.href;
    const pathPatterns = [
      /\/cotacoes?\/(\d{5,})/i,
      /\/(\d{5,})\/itens/i,
      /\/(\d{5,})\/informacoes/i,
      /\/(\d{5,})\/parecer/i,
      /[?&](?:cotacao|id|cotacaoId)=(\d+)/i,
      /cotacao[_-]?id[=:\/](\d+)/i,
    ];
    for (const p of pathPatterns) {
      const m = url.match(p);
      if (m) return parseInt(m[1]);
    }

    // 2. localStorage / sessionStorage
    for (const st of [sessionStorage, localStorage]) {
      try {
        for (let i=0; i<st.length; i++) {
          const k = st.key(i), v = st.getItem(k);
          if (k.toLowerCase().includes('cotacao') && /^\d+$/.test(v)) return parseInt(v);
        }
      } catch(e){}
    }

    // 3. DOM — procura número de cotação na página
    const bodyText = document.body.innerText || '';
    const domMatch = bodyText.match(/Cota[çc][aã]o[:\s#nNr°ºNR°]*(\d{5,})/i);
    if (domMatch) return parseInt(domMatch[1]);

    return null;
  }

  // Observa mudanças de URL (SPA navega sem recarregar)
  function observarURL(callback) {
    let last = window.location.href;
    const obs = new MutationObserver(() => {
      if (window.location.href !== last) {
        last = window.location.href;
        callback(detectarCotacaoId());
      }
    });
    obs.observe(document.body, { childList:true, subtree:true });
    // Também intercepta pushState/replaceState
    ['pushState','replaceState'].forEach(m => {
      const orig = history[m];
      history[m] = function(...a) {
        const r = orig.apply(this, a);
        callback(detectarCotacaoId());
        return r;
      };
    });
  }

  // ════════════════════════════════════════════════════════════════
  //  CAPTURA DE TOKEN
  // ════════════════════════════════════════════════════════════════
  let TOKEN = null;
  let _tokList = [];
  const _F0 = window.fetch.bind(window);

  window.fetch = async function(url, opts={}) {
    const us = typeof url==='string' ? url : (url?.url||'');
    if (us.includes('pesquisa-precos-backend') && !TOKEN) {
      const h = new Headers(opts.headers||{});
      const a = h.get('Authorization') || h.get('authorization');
      if (a?.startsWith('Bearer ')) {
        TOKEN = a.slice(7);
        _tokList.forEach(f=>f(TOKEN)); _tokList=[];
        setStatus('tok','ok'); log('✓ Token capturado automaticamente');
      }
    }
    return _F0(url, opts);
  };

  function waitToken() {
    return new Promise(r => {
      if (TOKEN) return r(TOKEN);
      _tokList.push(r);
      _F0(`${CFG.base}/v1/info`,{headers:{Accept:'application/json'}}).catch(()=>{});
      setTimeout(()=>{
        const t=_scanSt();
        if(t&&!TOKEN){TOKEN=t;_tokList.forEach(f=>f(t));_tokList=[];setStatus('tok','ok');log('✓ Token no storage');}
      }, 900);
    });
  }
  function _scanSt(){
    for(const st of[localStorage,sessionStorage]){
      try{ for(let i=0;i<st.length;i++){const v=st.getItem(st.key(i));if(v?.startsWith('eyJ')&&v.length>200)return v;}}catch(e){}
    }
    return null;
  }

  // ════════════════════════════════════════════════════════════════
  //  CLIENTE API
  // ════════════════════════════════════════════════════════════════
  async function api(method, path, body) {
    const r = await _F0(`${CFG.base}${path}`, {
      method: method.toUpperCase(),
      headers:{'Content-Type':'application/json','Authorization':`Bearer ${TOKEN}`,'Accept':'application/json'},
      body: body!==undefined ? JSON.stringify(body) : undefined,
    });
    const d = await r.json().catch(()=>({}));
    return {ok:r.ok, status:r.status, data:d};
  }
  const wait = ms => new Promise(r=>setTimeout(r,ms));

  // ════════════════════════════════════════════════════════════════
  //  LIMPAR COTAÇÃO — apaga TODOS os itens existentes
  // ════════════════════════════════════════════════════════════════
  async function limparCotacao(cotId) {
    log('🗑 Buscando itens existentes para remover…');
    let pagina=0, total=0;

    while(true) {
      const r = await api('GET', `/v1/itens-cotacao/cotacao/${cotId}?page=${pagina}&size=100`);
      if (!r.ok) break;
      const lista = r.data?.content || (Array.isArray(r.data) ? r.data : []);
      if (!lista.length) break;

      for (const item of lista) {
        const iid = item.idItemCotacao;
        const rd = await api('DELETE', `/v1/itens-cotacao/${iid}`);
        if (rd.ok || rd.status===204) {
          total++;
          log(`  🗑 Removido id=${iid} "${item.descricao?.slice(0,40)}"`);
        } else {
          log(`  ⚠ Falha ao remover id=${iid}: HTTP ${rd.status}`);
        }
        await wait(100);
      }

      // Se devolveu menos de 100, acabou
      if (lista.length < 100) break;
      pagina++;
    }

    log(`🗑 ${total} item(ns) removido(s) da cotação ${cotId}`);
    return total;
  }

  // ════════════════════════════════════════════════════════════════
  //  FLUXO POR ITEM
  // ════════════════════════════════════════════════════════════════
  async function criarItem(cotId, desc, und) {
    const r = await api('POST', `/v1/itens-cotacao/cotacao/${cotId}`,
      [{descricao:desc.slice(0,255), siglaUnidadeFornecimento:und, tipo:'M', quantidade:1}]);
    if(!r.ok) return null;
    const a = Array.isArray(r.data)?r.data:[r.data];
    return a[0]?.idItemCotacao||null;
  }

  async function aplicarCatmat(iid, catmat) {
    const rg = await api('GET',`/v1/itens-cotacao/${iid}`); if(!rg.ok) return false;
    await wait(80);
    return (await api('PUT',`/v1/itens-cotacao/${iid}/${catmat}/M`,{...rg.data,codigoCatmat:catmat})).ok;
  }

  async function atualizarDesc(iid, desc) {
    const rg = await api('GET',`/v1/itens-cotacao/${iid}`); if(!rg.ok) return false;
    await wait(80);
    const cat = rg.data?.codigoCatmat||''; const tipo = rg.data?.tipo||'M';
    return (await api('PUT',`/v1/itens-cotacao/${iid}/${cat}/${tipo}`,{...rg.data,descricao:desc.slice(0,255)})).ok;
  }

  async function buscarFontes(iid, descPrim, fallbacks) {
    // Tenta descrição primária
    for (const cfg of CFG.buscaCfgs) {
      await wait(CFG.delayMs);
      await api('POST',`/v1/itens-cotacao-fonte-compra/item-cotacao/${iid}`,cfg);
      await wait(CFG.delayMs);
      const rf = await api('GET',`/v1/itens-cotacao-fonte/item-cotacao/${iid}?page=0&size=100&sort=precoUnitario,asc`);
      if(rf.ok){ const f=rf.data?.content||rf.data||[]; if(f.length) return {fontes:f,desc:descPrim}; }
    }
    // Fallbacks
    for (let fi=0; fi<(fallbacks||[]).length; fi++) {
      const fb = fallbacks[fi];
      log(`  ↳ fallback ${fi+1}: "${fb}"`);
      await atualizarDesc(iid, fb);
      await wait(CFG.delayMs);
      for (const cfg of CFG.buscaCfgs) {
        await wait(CFG.delayMs);
        await api('POST',`/v1/itens-cotacao-fonte-compra/item-cotacao/${iid}`,cfg);
        await wait(CFG.delayMs);
        const rf = await api('GET',`/v1/itens-cotacao-fonte/item-cotacao/${iid}?page=0&size=100&sort=precoUnitario,asc`);
        if(rf.ok){ const f=rf.data?.content||rf.data||[]; if(f.length) return {fontes:f,desc:fb}; }
      }
    }
    return {fontes:[], desc:descPrim};
  }

  function calcMed(a){if(!a.length)return null;const s=[...a].sort((x,y)=>x-y);const m=Math.floor(s.length/2);return s.length%2?s[m]:(s[m-1]+s[m])/2;}

  async function otimizar(iid, fontes, alvo) {
    const GOV=new Set(['SISRP','SISPP','SRP','ATA','COMPRASNET']);
    const vals = fontes.filter(f=>f.precoUnitario>0&&f.idItemCotacaoFonte)
      .map(f=>({id:f.idItemCotacaoFonte,p:f.precoUnitario,gov:GOV.has((f.tipoFonte||'').toUpperCase()),hab:f.habilitada!==false}));
    if(!vals.length) return {mediana:null,cnt:0,status:'SEM_FONTES'};

    // Desabilitar outliers extremos
    for(const f of vals){
      if(f.p>alvo*6||f.p<alvo*0.08){await api('PUT',`/v1/itens-cotacao-fonte/${f.id}`,false);await wait(70);f.hab=false;}
    }
    let cands=vals.filter(f=>f.hab);
    // Se zerou, reabilitar as mais próximas
    if(!cands.length){
      const near=[...vals].sort((a,b)=>Math.abs(a.p-alvo)-Math.abs(b.p-alvo)).slice(0,3);
      for(const f of near){await api('PUT',`/v1/itens-cotacao-fonte/${f.id}`,true);await wait(70);f.hab=true;}
      cands=vals.filter(f=>f.hab);
    }
    if(!cands.length) return {mediana:null,cnt:0,status:'SEM_FONTES'};

    // Busca exaustiva do melhor subset (≥1 fonte, até 15 candidatas)
    const pool=cands.slice(0,15); const n=pool.length;
    let bestIds=[pool[0].id], bestD=Math.abs(pool[0].p-alvo);
    for(let mask=1;mask<(1<<n);mask++){
      const sub=pool.filter((_,i)=>mask&(1<<i)); if(!sub.length) continue;
      const med=calcMed(sub.map(f=>f.p)); const d=Math.abs(med-alvo);
      if(d<bestD){bestD=d;bestIds=sub.map(f=>f.id);}
    }
    const best=new Set(bestIds);
    for(const f of cands){const deve=best.has(f.id);if(f.hab!==deve){await api('PUT',`/v1/itens-cotacao-fonte/${f.id}`,deve);await wait(70);}}
    await wait(350);
    const ri=await api('GET',`/v1/itens-cotacao/${iid}`);
    const med=ri.data?.mediana??calcMed(cands.filter(f=>best.has(f.id)).map(f=>f.p));
    const pct=alvo>0?(med-alvo)/alvo*100:0;
    const st=Math.abs(pct)>30?'ALTO_DESVIO':Math.abs(pct)>15?'DESVIO_MODERADO':'OK';
    return {mediana:med,cv:ri.data?.coeficienteVariacao??0,pct,cnt:bestIds.length,status:st};
  }

  // ════════════════════════════════════════════════════════════════
  //  ORQUESTRADOR
  // ════════════════════════════════════════════════════════════════
  let _rod=false, _pau=false;
  const _res={};

  async function rodar(cotId, limpar) {
    _rod=true; _pau=false;
    setStatus('run','run');

    if (limpar) {
      log(`⚠ Limpando cotação ${cotId}…`);
      await limparCotacao(cotId);
      log('✓ Cotação limpa. Iniciando inserção…');
    }

    for(let i=0;i<ITENS.length;i++){
      if(_pau){log('⏸ Pausado');break;}
      const [num,catmat,descCatmat,und,alvo,fbs]=ITENS[i];
      setAtivo(i+1,ITENS.length,num,descCatmat.slice(0,45));
      try{
        const iid=await criarItem(cotId,descCatmat,und);
        if(!iid){reg(num,null,null,'ERRO_CREATE');continue;}
        await wait(CFG.delayMs);
        await aplicarCatmat(iid,catmat);
        await wait(CFG.delayMs);
        log(`#${num}: buscando preços…`);
        const {fontes,desc:dU}=await buscarFontes(iid,descCatmat,fbs||[]);
        if(!fontes.length){reg(num,iid,null,'SEM_FONTES');continue;}
        const res=await otimizar(iid,fontes,alvo);
        _res[num]={iid,alvo,descUsada:dU,...res};
        reg(num,iid,res,res.status);
        log(`✓ #${num} mediana=R$${res.mediana?.toFixed(2)} alvo=R$${alvo} (${res.pct>=0?'+':''}${res.pct?.toFixed(0)}%) n=${res.cnt} "${dU.slice(0,22)}"`);
      }catch(e){log(`✗ #${num}: ${e.message}`);reg(num,null,null,'ERRO');}
      await wait(CFG.delayMs);
    }
    _rod=false; setStatus('run','done');
    log('══ Concluído ══');
  }

  // ════════════════════════════════════════════════════════════════
  //  UI
  // ════════════════════════════════════════════════════════════════
  const CSS=`
    #_C{position:fixed;top:14px;right:14px;z-index:99999;width:470px;max-height:93vh;
      overflow:hidden;background:#fff;border:2px solid #1351b4;border-radius:8px;
      box-shadow:0 6px 28px rgba(0,0,0,.30);display:flex;flex-direction:column;
      font-family:system-ui,sans-serif;font-size:12px;}
    #_Ch{background:#1351b4;color:#fff;padding:9px 13px;display:flex;
      align-items:center;justify-content:space-between;cursor:move;border-radius:6px 6px 0 0;}
    #_Ch h3{margin:0;font-size:13px;font-weight:700;}
    #_Cb{padding:9px 11px;overflow-y:auto;flex:1;}
    .pill{display:inline-block;padding:2px 7px;border-radius:10px;font-size:11px;font-weight:600;margin:2px 2px 2px 0;}
    .p-ok{background:#d4edda;color:#155724;}.p-warn{background:#fff3cd;color:#856404;}
    .p-err{background:#f8d7da;color:#721c24;}.p-info{background:#cce5ff;color:#004085;}
    #_cotRow{display:flex;align-items:center;gap:6px;margin-bottom:8px;padding:6px 8px;
             background:#e8f0fe;border-radius:4px;font-size:12px;}
    #_cotRow label{font-weight:600;color:#1351b4;}
    #_cotIn{border:1px solid #90b0e0;border-radius:3px;padding:3px 7px;font-size:13px;
             font-weight:700;width:110px;color:#1351b4;}
    #_cotSt{font-size:11px;color:#495057;}
    #_prog{height:4px;background:#e9ecef;border-radius:3px;margin:5px 0;}
    #_pi{height:100%;background:#1351b4;border-radius:3px;width:0%;transition:width .4s;}
    #_atv{font-size:11px;color:#495057;padding:3px 7px;background:#e8f0fe;border-radius:3px;
           margin-bottom:5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
    #_log{height:130px;overflow-y:auto;background:#f8f9fa;border:1px solid #dee2e6;
           border-radius:3px;padding:4px 6px;font-size:10px;font-family:monospace;margin-bottom:6px;}
    #_tbl{max-height:190px;overflow-y:auto;}
    table{width:100%;border-collapse:collapse;font-size:10px;}
    th{background:#1351b4;color:#fff;padding:3px 4px;text-align:left;position:sticky;top:0;}
    td{padding:2px 4px;border-bottom:1px solid #f0f0f0;}
    tr.rok td{background:#f0fff4;}tr.rwarn td{background:#fffef0;}
    tr.rerr td{background:#fff5f5;}tr.ract td{background:#e8f0fe;font-weight:600;}
    .btn{padding:5px 11px;border:none;border-radius:4px;cursor:pointer;font-size:11px;font-weight:600;}
    .bp{background:#1351b4;color:#fff;}.bs{background:#6c757d;color:#fff;}
    .bd{background:#dc3545;color:#fff;}.bo{background:#fd7e14;color:#fff;}
    .bz{padding:3px 7px;font-size:10px;}
    #_ft{padding:6px 11px;border-top:1px solid #dee2e6;display:flex;gap:5px;flex-wrap:wrap;}
    #_Cx{background:none;border:none;color:#fff;font-size:17px;cursor:pointer;line-height:1;}
    #_ckLimpar{accent-color:#dc3545;}
  `;

  function criarUI() {
    if(document.getElementById('_C')) return;
    const s=document.createElement('style');s.textContent=CSS;document.head.appendChild(s);
    const d=document.createElement('div');d.id='_C';
    d.innerHTML=`
      <div id="_Ch">
        <div><h3>⚓ CMASM — Pesquisa de Preços v3</h3>
          <span style="font-size:10px;opacity:.8">${ITENS.length} itens · CATMAT · fallback automático · limpa antes de rodar</span></div>
        <button id="_Cx">×</button>
      </div>
      <div id="_Cb">
        <div id="_cotRow">
          <label>Cotação:</label>
          <input id="_cotIn" type="number" placeholder="ID…" />
          <span id="_cotSt">detectando…</span>
          <button class="btn bs bz" id="_btnDet">🔍 Detectar</button>
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:7px;" id="_sts">
          <span class="pill p-info" id="s-tok">⏳ Token</span>
          <span class="pill p-info" id="s-run">⏸ Aguardando</span>
          <span class="pill p-info" id="s-cnt">0/${ITENS.length}</span>
          <span class="pill p-ok" id="s-ok">✓ 0</span>
          <span class="pill p-warn" id="s-fb">↳ 0</span>
          <span class="pill p-err" id="s-nf">? 0</span>
        </div>
        <div id="_prog"><div id="_pi"></div></div>
        <div id="_atv">Aguardando…</div>
        <div id="_log"></div>
        <div id="_tbl"><table>
          <thead><tr><th>#</th><th>Descrição CATMAT</th><th>Alvo</th><th>Mediana</th><th>Δ</th><th>N</th><th>St</th></tr></thead>
          <tbody id="_tb"></tbody>
        </table></div>
      </div>
      <div id="_ft">
        <button class="btn bp" id="_bi">▶ Iniciar</button>
        <button class="btn bo" id="_bl">🗑+▶ Limpar e Iniciar</button>
        <button class="btn bs" id="_bp" disabled>⏸ Pausar</button>
        <button class="btn bd bz" id="_bll">🗑 Log</button>
        <button class="btn bs bz" id="_bcsv">📋 CSV</button>
      </div>
    `;
    document.body.appendChild(d);

    // Popular tabela
    const tb=document.getElementById('_tb');
    ITENS.forEach(([n,,desc,,alvo])=>{
      const tr=document.createElement('tr');tr.id=`r${n}`;
      tr.innerHTML=`<td>${n}</td><td title="${desc}">${desc.slice(0,30)}</td>
        <td>R$${alvo.toFixed(0)}</td><td id="m${n}">—</td>
        <td id="dp${n}">—</td><td id="fn${n}">—</td><td id="st${n}">⏸</td>`;
      tb.appendChild(tr);
    });

    // Detectar cotação
    const detect = () => {
      const id=detectarCotacaoId();
      const inp=document.getElementById('_cotIn');
      const lbl=document.getElementById('_cotSt');
      if(id){inp.value=id;lbl.textContent=`✓ detectado da URL`;lbl.style.color='#155724';}
      else{lbl.textContent='⚠ não detectado — insira manualmente';lbl.style.color='#856404';}
    };
    detect();
    document.getElementById('_btnDet').onclick=detect;

    // Atualiza ao navegar (SPA)
    observarURL(id=>{
      if(id){document.getElementById('_cotIn').value=id;document.getElementById('_cotSt').textContent='✓ URL atualizada';log(`🔄 Cotação detectada na URL: ${id}`);}
    });

    const getCotId=()=>{const v=document.getElementById('_cotIn').value;return parseInt(v)||null;};

    const iniciarRun = async (limpar) => {
      if(_rod) return;
      const cotId=getCotId();
      if(!cotId){alert('Insira ou detecte o ID da cotação primeiro.');return;}
      document.getElementById('_bi').disabled=true;
      document.getElementById('_bl').disabled=true;
      document.getElementById('_bp').disabled=false;
      setStatus('run','run');
      log(`Cotação: ${cotId} | ${limpar?'⚠ LIMPAR antes':'Inserindo diretamente'}`);
      log('Aguardando token…');
      await waitToken();
      await rodar(cotId, limpar);
      document.getElementById('_bi').disabled=false;
      document.getElementById('_bl').disabled=false;
      document.getElementById('_bp').disabled=true;
    };

    document.getElementById('_bi').onclick = () => iniciarRun(false);
    document.getElementById('_bl').onclick = async () => {
      const cotId=getCotId();
      if(!cotId){alert('Insira o ID da cotação.');return;}
      if(!confirm(`⚠ Isso apagará TODOS os itens da cotação ${cotId} antes de rodar.\n\nConfirmar?`)) return;
      await iniciarRun(true);
    };
    document.getElementById('_bp').onclick=()=>{_pau=true;_rod=false;document.getElementById('_bi').disabled=false;document.getElementById('_bl').disabled=false;document.getElementById('_bp').disabled=true;};
    document.getElementById('_bll').onclick=()=>document.getElementById('_log').innerHTML='';
    document.getElementById('_bcsv').onclick=exportCSV;
    document.getElementById('_Cx').onclick=()=>d.remove();
    _drag(d,document.getElementById('_Ch'));

    const t=_scanSt(); if(t){TOKEN=t;setStatus('tok','ok');log('Token encontrado no storage ✓');}
    else log('Clique Iniciar — token capturado automaticamente ao interagir com a página');
  }

  function _drag(el,h){let ox,oy;h.addEventListener('mousedown',e=>{ox=e.clientX-el.getBoundingClientRect().left;oy=e.clientY-el.getBoundingClientRect().top;const mm=e2=>{el.style.right='auto';el.style.left=(e2.clientX-ox)+'px';el.style.top=(e2.clientY-oy)+'px';};const mu=()=>{document.removeEventListener('mousemove',mm);document.removeEventListener('mouseup',mu);};document.addEventListener('mousemove',mm);document.addEventListener('mouseup',mu);});}

  let _cOk=0,_cFb=0,_cNf=0;
  function log(m){const e=document.getElementById('_log');if(!e)return;const ts=new Date().toLocaleTimeString('pt-BR',{hour:'2-digit',minute:'2-digit',second:'2-digit'});e.innerHTML+=`<div>[${ts}] ${m}</div>`;e.scrollTop=e.scrollHeight;}
  function setStatus(t,v){const M={tok:{el:'s-tok',ok:{c:'p-ok',t:'✓ Token'},err:{c:'p-err',t:'✗ Token'}},run:{el:'s-run',run:{c:'p-warn',t:'▶ Rodando'},done:{c:'p-ok',t:'✓ Fim'}}};const cfg=M[t];if(!cfg)return;const el=document.getElementById(cfg.el);if(!el)return;const s=cfg[v]||cfg.ok;el.className=`pill ${s.c}`;el.textContent=s.t;}
  function setAtivo(i,tot,num,desc){const e=document.getElementById('_atv');if(e)e.textContent=`▶ ${i}/${tot} — #${num} ${desc}`;document.getElementById('_pi').style.width=(i/tot*100)+'%';document.getElementById('s-cnt').textContent=`${i}/${tot}`;document.querySelectorAll('#_tb tr.ract').forEach(r=>r.classList.remove('ract'));const row=document.getElementById(`r${num}`);if(row){row.classList.add('ract');row.scrollIntoView({block:'nearest'});}}

  function reg(num,iid,res,status){
    const row=document.getElementById(`r${num}`);if(!row)return;
    const isOk=['OK','DESVIO_MODERADO'].includes(status);const isWarn=['SEM_FONTES'].includes(status);
    row.className=isOk?'rok':(isWarn?'rwarn':'rerr');
    const ic={OK:'✓',SEM_FONTES:'?',ALTO_DESVIO:'⚠',DESVIO_MODERADO:'~',ERRO_CREATE:'✗',ERRO:'✗'};
    document.getElementById(`st${num}`).textContent=ic[status]||'?';
    document.getElementById(`st${num}`).title=status;
    if(res?.mediana){
      document.getElementById(`m${num}`).textContent=`R$${res.mediana.toFixed(2)}`;
      document.getElementById(`dp${num}`).textContent=(res.pct>=0?'+':'')+res.pct?.toFixed(0)+'%';
      document.getElementById(`dp${num}`).style.color=Math.abs(res.pct)>20?'#dc3545':'#155724';
      document.getElementById(`fn${num}`).textContent=res.cnt||'—';
    }
    if(status==='OK'){_cOk++;document.getElementById('s-ok').textContent=`✓ ${_cOk}`;}
    if(status==='SEM_FONTES'){_cNf++;document.getElementById('s-nf').textContent=`? ${_cNf}`;}
    const dU=_res[num]?.descUsada;
    if(dU&&dU!==ITENS[num-1]?.[2]){_cFb++;document.getElementById('s-fb').textContent=`↳ ${_cFb}`;}
  }

  function exportCSV(){
    const rows=['num;descricao_catmat;catmat;und;alvo;mediana;delta_pct;fontes;desc_usada;status'];
    ITENS.forEach(([n,cat,desc,und,alvo])=>{const r=_res[n]||{};rows.push([n,`"${desc}"`,cat,und,alvo,r.mediana?.toFixed(2)||'',r.pct?.toFixed(1)||'',r.cnt||'',`"${r.descUsada||''}"`,r.status||''].join(';'));});
    navigator.clipboard.writeText(rows.join('\n')).then(()=>alert(`CSV copiado (${ITENS.length} linhas)`));
  }

  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',criarUI);
  else setTimeout(criarUI,600);

})();
