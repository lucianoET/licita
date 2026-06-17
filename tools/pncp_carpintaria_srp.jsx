import { useState, useCallback, useRef } from "react";

const BASE = "https://pncp.gov.br/api/consulta/v1";

const PALAVRAS_CHAVE = [
  "madeira", "carpint", "compensado", "mdf", "serrad",
  "tabua", "tábua", "chapas", "pinus", "eucalipto",
  "lambri", "drywall", "verniz", "tinta madeira", "lixa",
  "cola pva", "cola para madeira", "dobradiça", "ferragem",
  "prego", "parafuso madeira", "forro", "deck"
];

const ORGAOS_CONHECIDOS_RJ = [
  { cnpj: "22144756000147", nome: "Arsenal de Marinha do RJ" },
  { cnpj: "00394502000144", nome: "Comando da Marinha" },
  { cnpj: "27531475000160", nome: "CTMRJ - Centro Tecnológico Marinha RJ" },
  { cnpj: "33663683000116", nome: "UFRJ" },
  { cnpj: "03062917000109", nome: "Base de Hidrografia da Marinha - Niterói" },
];

function badge(txt, cor) {
  const cores = {
    verde: "background:#0d6e3f;color:#a8ffc8",
    azul: "background:#0a3d7a;color:#a8d4ff",
    amarelo: "background:#6e4c00;color:#ffd87a",
    cinza: "background:#333;color:#aaa",
    vermelho: "background:#6e1010;color:#ffb0b0",
  };
  return (
    <span style={{
      ...Object.fromEntries((cores[cor]||cores.cinza).split(";").map(s=>s.split(":"))),
      fontSize: "0.68rem", fontWeight: 700, padding: "2px 7px",
      borderRadius: 4, letterSpacing: "0.04em", fontFamily: "monospace",
      display: "inline-block", marginRight: 4
    }}>{txt}</span>
  );
}

async function fetchJSON(url) {
  const r = await fetch(url, { headers: { Accept: "application/json" } });
  if (!r.ok) throw new Error(`HTTP ${r.status} — ${url.slice(0, 80)}`);
  return r.json();
}

async function buscarAtasVigentes(dataIni, dataFim, uf, pagina, tamPag) {
  const url = `${BASE}/atas?dataInicial=${dataIni}&dataFinal=${dataFim}&uf=${uf}&pagina=${pagina}&tamanhoPagina=${tamPag}`;
  return fetchJSON(url);
}

async function buscarContratacoesSRP(dataIni, dataFim, uf, pagina, tamPag) {
  const url = `${BASE}/contratacoes/publicacao?dataInicial=${dataIni}&dataFinal=${dataFim}&codigoModalidadeContratacao=6&srp=true&uf=${uf}&pagina=${pagina}&tamanhoPagina=${tamPag}`;
  return fetchJSON(url);
}

async function buscarItensCompra(cnpj, ano, seq) {
  const url = `https://pncp.gov.br/pncp-api/v1/orgaos/${cnpj}/compras/${ano}/${seq}/itens?pagina=1&tamanhoPagina=50`;
  return fetchJSON(url);
}

function temCarpintaria(texto) {
  const t = (texto || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  return PALAVRAS_CHAVE.some(k =>
    t.includes(k.normalize("NFD").replace(/[\u0300-\u036f]/g, ""))
  );
}

function formatData(d) {
  if (!d) return "—";
  return d.slice(0, 10).split("-").reverse().join("/");
}

function formatValor(v) {
  if (!v && v !== 0) return "—";
  return "R$ " + Number(v).toLocaleString("pt-BR", { minimumFractionDigits: 2 });
}

export default function App() {
  const [modo, setModo] = useState("atas"); // "atas" | "contratacoes"
  const [dataIni, setDataIni] = useState("2025-01-01");
  const [dataFim, setDataFim] = useState("2026-12-31");
  const [uf, setUf] = useState("RJ");
  const [somenteCarona, setSomenteCarona] = useState(true);
  const [somenteKeyword, setSomenteKeyword] = useState(true);
  const [resultados, setResultados] = useState([]);
  const [status, setStatus] = useState(null); // "buscando" | "ok" | {erro}
  const [progresso, setProgresso] = useState({ atual: 0, total: 0, msg: "" });
  const [expandido, setExpandido] = useState({});
  const abortRef = useRef(false);

  const fmt = d => d.replace(/-/g, "");

  const buscar = useCallback(async () => {
    abortRef.current = false;
    setResultados([]);
    setStatus("buscando");
    setExpandido({});

    try {
      const ini = fmt(dataIni);
      const fim = fmt(dataFim);

      if (modo === "atas") {
        // Busca direta de ATAs vigentes
        setProgresso({ atual: 0, total: 1, msg: "Buscando atas vigentes no PNCP…" });
        let pag = 1, totalPags = 1, encontradas = [];

        while (pag <= totalPags && pag <= 20 && !abortRef.current) {
          const d = await buscarAtasVigentes(ini, fim, uf, pag, 50);
          totalPags = d.totalPaginas || 1;
          setProgresso({ atual: pag, total: totalPags, msg: `Página ${pag}/${totalPags} — ${d.totalRegistros || "?"} atas totais` });

          for (const ata of (d.data || [])) {
            const obj = ata.objetoCompra || ata.descricaoCompra || "";
            const permiteCarona = ata.permitirAdesaoCarona ?? ata.permiteAdesao ?? null;
            const esfera = ata.orgaoEntidade?.esferaId || ata.esfera || "";
            const isFederal = esfera === "F";

            if (somenteCarona && permiteCarona === false) { pag++; continue; }
            if (somenteKeyword && !temCarpintaria(obj)) { pag++; continue; }

            encontradas.push({
              tipo: "ata",
              id: `${ata.orgaoEntidade?.cnpj}-${ata.anoCompra}-${ata.sequencialCompra}-${ata.sequencialAta}`,
              orgao: ata.orgaoEntidade?.razaoSocial || "—",
              cnpj: ata.orgaoEntidade?.cnpj || "",
              esfera, isFederal,
              uf: ata.unidadeOrgao?.ufNome || uf,
              objeto: obj,
              anoCompra: ata.anoCompra,
              seq: ata.sequencialCompra,
              seqAta: ata.sequencialAta,
              numAta: ata.numeroAta || `${ata.sequencialAta}/${ata.anoCompra}`,
              vigIni: ata.dataVigenciaInicio,
              vigFim: ata.dataVigenciaFim,
              permiteCarona,
              valorTotal: ata.valorTotalAtaRegistroPreco,
              numControle: ata.numeroControlePNCP,
              linkPNCP: ata.linkSistemaOrigem,
              itens: null,
            });
          }
          pag++;
        }
        setResultados(encontradas);

      } else {
        // Busca via contratações publicadas (SRP) → depois busca ATAs dos pregões
        setProgresso({ atual: 0, total: 1, msg: "Buscando pregões SRP publicados…" });
        let pag = 1, totalPags = 1, contratacoes = [];

        while (pag <= totalPags && pag <= 10 && !abortRef.current) {
          const d = await buscarContratacoesSRP(ini, fim, uf, pag, 50);
          totalPags = d.totalPaginas || 1;
          const tot = d.totalRegistros || "?";
          setProgresso({ atual: pag, total: totalPags, msg: `Pg ${pag}/${totalPags} — ${tot} pregões SRP` });

          for (const c of (d.data || [])) {
            const obj = c.objetoCompra || "";
            if (somenteKeyword && !temCarpintaria(obj)) continue;
            const esfera = c.orgaoEntidade?.esferaId || "";
            contratacoes.push({
              cnpj: c.orgaoEntidade?.cnpj,
              orgao: c.orgaoEntidade?.razaoSocial || "—",
              esfera,
              uf: c.unidadeOrgao?.ufNome || uf,
              objeto: obj,
              ano: c.anoCompra,
              seq: c.sequencialCompra,
              numControle: c.numeroControlePNCP,
              linkPNCP: c.linkSistemaOrigem,
            });
          }
          pag++;
        }

        // Para cada contratação, buscar as ATAs
        const encontradas = [];
        for (let i = 0; i < contratacoes.length && !abortRef.current; i++) {
          const c = contratacoes[i];
          setProgresso({ atual: i + 1, total: contratacoes.length, msg: `Buscando ATAs de ${c.orgao.slice(0,30)}…` });
          try {
            const url = `https://pncp.gov.br/pncp-api/v1/orgaos/${c.cnpj}/compras/${c.ano}/${c.seq}/atas?pagina=1&tamanhoPagina=10`;
            const atas = await fetchJSON(url);
            for (const ata of (Array.isArray(atas) ? atas : (atas.data || []))) {
              const permiteCarona = ata.permitirAdesaoCarona ?? ata.permiteAdesao ?? null;
              if (somenteCarona && permiteCarona === false) continue;
              encontradas.push({
                tipo: "contratacao+ata",
                id: `${c.cnpj}-${c.ano}-${c.seq}-${ata.sequencialAta}`,
                orgao: c.orgao,
                cnpj: c.cnpj,
                esfera: c.esfera,
                isFederal: c.esfera === "F",
                uf: c.uf,
                objeto: c.objeto,
                anoCompra: c.ano,
                seq: c.seq,
                seqAta: ata.sequencialAta,
                numAta: ata.numeroAta || `${ata.sequencialAta}/${c.ano}`,
                vigIni: ata.dataVigenciaInicio,
                vigFim: ata.dataVigenciaFim,
                permiteCarona,
                valorTotal: ata.valorTotalAtaRegistroPreco,
                numControle: c.numControle,
                linkPNCP: c.linkPNCP,
                itens: null,
              });
            }
          } catch (_) { /* skip */ }
          await new Promise(r => setTimeout(r, 150));
        }
        setResultados(encontradas);
      }

      setStatus("ok");
    } catch (e) {
      setStatus({ erro: e.message });
    }
  }, [modo, dataIni, dataFim, uf, somenteCarona, somenteKeyword]);

  const carregarItens = async (idx) => {
    const r = resultados[idx];
    if (r.itens !== null) {
      setExpandido(e => ({ ...e, [idx]: !e[idx] }));
      return;
    }
    try {
      const itens = await buscarItensCompra(r.cnpj, r.anoCompra, r.seq);
      setResultados(prev => {
        const cp = [...prev];
        cp[idx] = { ...cp[idx], itens: Array.isArray(itens) ? itens : (itens.data || []) };
        return cp;
      });
      setExpandido(e => ({ ...e, [idx]: true }));
    } catch {
      setExpandido(e => ({ ...e, [idx]: true }));
    }
  };

  const federais = resultados.filter(r => r.isFederal);
  const todos = resultados;

  return (
    <div style={{
      minHeight: "100vh",
      background: "linear-gradient(160deg, #050d1a 0%, #0a1f3a 50%, #050d1a 100%)",
      fontFamily: "'IBM Plex Sans', 'Segoe UI', sans-serif",
      color: "#c8d8f0",
      padding: "0 0 60px 0"
    }}>
      {/* Header */}
      <div style={{
        background: "linear-gradient(90deg, #0d2246 0%, #102b58 100%)",
        borderBottom: "2px solid #1b4080",
        padding: "20px 32px 16px",
        display: "flex", alignItems: "center", gap: 16
      }}>
        <div style={{
          background: "#1b4080", borderRadius: 8,
          width: 44, height: 44, display: "flex", alignItems: "center",
          justifyContent: "center", fontSize: 22, flexShrink: 0
        }}>🪵</div>
        <div>
          <div style={{ fontSize: "1.15rem", fontWeight: 700, color: "#fff", letterSpacing: "-0.02em" }}>
            Buscador de ATAs SRP — Carpintaria
          </div>
          <div style={{ fontSize: "0.78rem", color: "#6e9acf", marginTop: 2 }}>
            PNCP · Atas com Adesão · Órgãos Federais · RJ
          </div>
        </div>
        <div style={{ marginLeft: "auto", display: "flex", gap: 8 }}>
          {[
            { k: "atas", label: "Busca por ATAs" },
            { k: "contratacoes", label: "Via Pregões SRP" }
          ].map(({ k, label }) => (
            <button key={k} onClick={() => setModo(k)} style={{
              padding: "6px 14px", borderRadius: 6, border: "1.5px solid",
              borderColor: modo === k ? "#4a90d9" : "#1b3560",
              background: modo === k ? "#1b3d7a" : "transparent",
              color: modo === k ? "#fff" : "#6e9acf",
              cursor: "pointer", fontSize: "0.78rem", fontWeight: 600
            }}>{label}</button>
          ))}
        </div>
      </div>

      {/* Filtros */}
      <div style={{
        margin: "20px 32px", background: "#0a1e3d",
        border: "1px solid #1b3560", borderRadius: 10, padding: "18px 20px",
        display: "flex", flexWrap: "wrap", gap: 16, alignItems: "flex-end"
      }}>
        {[
          { label: "Data inicial", val: dataIni, set: setDataIni, type: "date" },
          { label: "Data final", val: dataFim, set: setDataFim, type: "date" },
        ].map(({ label, val, set, type }) => (
          <label key={label} style={{ display: "flex", flexDirection: "column", gap: 4 }}>
            <span style={{ fontSize: "0.7rem", color: "#6e9acf", fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.08em" }}>{label}</span>
            <input type={type} value={val} onChange={e => set(e.target.value)}
              style={{
                background: "#071226", border: "1.5px solid #1b3560", color: "#c8d8f0",
                borderRadius: 6, padding: "6px 10px", fontSize: "0.88rem", width: 150,
                colorScheme: "dark"
              }} />
          </label>
        ))}

        <label style={{ display: "flex", flexDirection: "column", gap: 4 }}>
          <span style={{ fontSize: "0.7rem", color: "#6e9acf", fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.08em" }}>UF</span>
          <select value={uf} onChange={e => setUf(e.target.value)} style={{
            background: "#071226", border: "1.5px solid #1b3560", color: "#c8d8f0",
            borderRadius: 6, padding: "6px 10px", fontSize: "0.88rem"
          }}>
            {["RJ","SP","ES","MG","RJ,SP",""].map(v => (
              <option key={v} value={v}>{v || "Todos os estados"}</option>
            ))}
          </select>
        </label>

        <div style={{ display: "flex", gap: 20, alignItems: "center", paddingBottom: 2 }}>
          {[
            { val: somenteCarona, set: setSomenteCarona, label: "Somente com adesão/carona" },
            { val: somenteKeyword, set: setSomenteKeyword, label: "Filtrar palavras-chave carpintaria" },
          ].map(({ val, set, label }) => (
            <label key={label} style={{ display: "flex", alignItems: "center", gap: 8, cursor: "pointer" }}>
              <div onClick={() => set(!val)} style={{
                width: 36, height: 20, borderRadius: 10,
                background: val ? "#1b6ecf" : "#1b3560",
                position: "relative", transition: "background 0.2s", cursor: "pointer",
                border: "1.5px solid " + (val ? "#4a90d9" : "#1b3560")
              }}>
                <div style={{
                  position: "absolute", top: 2, left: val ? 17 : 2,
                  width: 14, height: 14, borderRadius: "50%",
                  background: val ? "#fff" : "#6e9acf",
                  transition: "left 0.2s"
                }} />
              </div>
              <span style={{ fontSize: "0.78rem", color: "#a0b8d8", userSelect: "none" }}>{label}</span>
            </label>
          ))}
        </div>

        <button onClick={buscar} disabled={status === "buscando"} style={{
          background: status === "buscando" ? "#0d2246" : "linear-gradient(135deg, #1b5ecf 0%, #0d3d9e 100%)",
          border: "none", borderRadius: 7, padding: "9px 24px",
          color: status === "buscando" ? "#4a6a9a" : "#fff",
          fontWeight: 700, fontSize: "0.9rem", cursor: "pointer",
          boxShadow: status === "buscando" ? "none" : "0 2px 12px #1b5ecf44",
          letterSpacing: "0.02em"
        }}>
          {status === "buscando" ? "⏳ Buscando…" : "🔍 Buscar ATAs"}
        </button>

        {status === "buscando" && (
          <button onClick={() => { abortRef.current = true; }} style={{
            background: "transparent", border: "1.5px solid #6e2020",
            color: "#ff8080", borderRadius: 6, padding: "7px 14px",
            cursor: "pointer", fontSize: "0.78rem"
          }}>⏹ Parar</button>
        )}
      </div>

      {/* Progresso */}
      {status === "buscando" && (
        <div style={{ margin: "0 32px 16px", background: "#071226", border: "1px solid #1b3560", borderRadius: 8, padding: "12px 16px" }}>
          <div style={{ fontSize: "0.8rem", color: "#6e9acf", marginBottom: 8 }}>{progresso.msg}</div>
          {progresso.total > 0 && (
            <div style={{ background: "#0a1e3d", borderRadius: 4, height: 6, overflow: "hidden" }}>
              <div style={{
                height: "100%", borderRadius: 4,
                background: "linear-gradient(90deg, #1b5ecf, #4a90d9)",
                width: `${Math.min(100, (progresso.atual / progresso.total) * 100)}%`,
                transition: "width 0.3s"
              }} />
            </div>
          )}
        </div>
      )}

      {/* Erro */}
      {status?.erro && (
        <div style={{ margin: "0 32px 16px", background: "#1a0808", border: "1px solid #6e2020", borderRadius: 8, padding: "14px 18px" }}>
          <div style={{ color: "#ff8080", fontWeight: 700, marginBottom: 4 }}>❌ Erro na consulta</div>
          <div style={{ fontSize: "0.82rem", color: "#e08080" }}>{status.erro}</div>
          <div style={{ fontSize: "0.75rem", color: "#a04040", marginTop: 8 }}>
            Verifique se o CORS está habilitado no navegador para pncp.gov.br.
            Tente abrir <code style={{ background: "#2a0c0c", padding: "2px 5px", borderRadius: 3 }}>
              https://pncp.gov.br/api/consulta/v1/atas?dataInicial=20250101&dataFinal=20261231&uf=RJ&pagina=1&tamanhoPagina=5
            </code> diretamente e verificar o retorno.
          </div>
        </div>
      )}

      {/* Resumo */}
      {status === "ok" && (
        <div style={{ margin: "0 32px 16px", display: "flex", gap: 12, flexWrap: "wrap" }}>
          {[
            { label: "Total encontrado", val: todos.length, cor: "#4a90d9" },
            { label: "Órgãos Federais", val: federais.length, cor: "#2ec07a" },
            { label: "c/ Adesão confirmada", val: todos.filter(r => r.permiteCarona === true).length, cor: "#f5c518" },
            { label: "Informação pendente", val: todos.filter(r => r.permiteCarona === null).length, cor: "#a0a0a0" },
          ].map(({ label, val, cor }) => (
            <div key={label} style={{
              background: "#0a1e3d", border: `1.5px solid ${cor}33`,
              borderRadius: 8, padding: "10px 18px", minWidth: 140
            }}>
              <div style={{ fontSize: "1.6rem", fontWeight: 800, color: cor }}>{val}</div>
              <div style={{ fontSize: "0.72rem", color: "#6e9acf", marginTop: 2 }}>{label}</div>
            </div>
          ))}
          {todos.length === 0 && (
            <div style={{ color: "#ffcc44", fontSize: "0.85rem", padding: "10px 0" }}>
              ⚠️ Nenhum resultado encontrado. Tente ampliar o período ou desativar os filtros.
            </div>
          )}
        </div>
      )}

      {/* Resultados */}
      <div style={{ margin: "0 32px" }}>
        {resultados.length > 0 && (
          <div style={{ marginBottom: 10, fontSize: "0.75rem", color: "#4a6a9a", display: "flex", gap: 16 }}>
            <span>🟢 Com adesão</span><span>🟡 Não informado</span><span>🔴 Sem adesão</span>
            <span style={{ marginLeft: "auto" }}>
              {federais.length} federal(is) · {todos.length - federais.length} estadual/municipal
            </span>
          </div>
        )}

        {resultados.map((r, i) => {
          const corAdesao = r.permiteCarona === true ? "#2ec07a" : r.permiteCarona === false ? "#e05050" : "#a0a020";
          const iconeAdesao = r.permiteCarona === true ? "✅" : r.permiteCarona === false ? "❌" : "❓";
          const isExp = expandido[i];

          return (
            <div key={r.id} style={{
              background: "#071226",
              border: `1px solid ${r.isFederal ? "#1b3d7a" : "#1b2a40"}`,
              borderLeft: `3px solid ${corAdesao}`,
              borderRadius: 8, marginBottom: 10, overflow: "hidden",
              transition: "box-shadow 0.2s",
            }}>
              <div style={{ padding: "14px 18px", display: "flex", gap: 12, alignItems: "flex-start" }}>
                {/* Indicador */}
                <div style={{ fontSize: "1.2rem", marginTop: 2, flexShrink: 0 }}>{iconeAdesao}</div>

                <div style={{ flex: 1, minWidth: 0 }}>
                  {/* Org + badges */}
                  <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 6, marginBottom: 5 }}>
                    {r.isFederal && badge("FEDERAL", "azul")}
                    {badge(r.uf, "cinza")}
                    {r.permiteCarona === true && badge("ADESÃO PERMITIDA", "verde")}
                    {r.permiteCarona === false && badge("SEM ADESÃO", "vermelho")}
                    {r.permiteCarona === null && badge("ADESÃO: NÃO INFORMADO", "amarelo")}
                    <span style={{ fontWeight: 700, fontSize: "0.88rem", color: "#d8e8ff" }}>{r.orgao}</span>
                  </div>

                  {/* Objeto */}
                  <div style={{ fontSize: "0.82rem", color: "#8ab0d8", marginBottom: 8, lineHeight: 1.5 }}>
                    {r.objeto || "— objeto não informado —"}
                  </div>

                  {/* Meta */}
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 16, fontSize: "0.72rem", color: "#4a6a9a" }}>
                    <span>📋 ATA {r.numAta}</span>
                    <span>🏷️ {r.numControle || `${r.cnpj}-${r.anoCompra}`}</span>
                    <span>📅 Vigência: {formatData(r.vigIni)} → {formatData(r.vigFim)}</span>
                    {r.valorTotal && <span>💰 {formatValor(r.valorTotal)}</span>}
                    {r.linkPNCP && (
                      <a href={r.linkPNCP} target="_blank" rel="noreferrer"
                        style={{ color: "#4a90d9", textDecoration: "none" }}>🔗 Ver no PNCP</a>
                    )}
                    {r.numControle && (
                      <a href={`https://pncp.gov.br/app/atas/${r.numControle}`}
                        target="_blank" rel="noreferrer"
                        style={{ color: "#4a90d9", textDecoration: "none" }}>📄 ATA no PNCP</a>
                    )}
                  </div>
                </div>

                {/* Botão expandir itens */}
                <button onClick={() => carregarItens(i)} style={{
                  background: "#0d2246", border: "1px solid #1b3560",
                  color: "#6e9acf", borderRadius: 6, padding: "5px 12px",
                  cursor: "pointer", fontSize: "0.75rem", flexShrink: 0, whiteSpace: "nowrap"
                }}>
                  {isExp ? "▲ Fechar" : "▼ Ver Itens"}
                </button>
              </div>

              {/* Itens expandidos */}
              {isExp && (
                <div style={{
                  background: "#050e1e", borderTop: "1px solid #1b2a40",
                  padding: "12px 18px"
                }}>
                  {r.itens === null ? (
                    <div style={{ color: "#4a6a9a", fontSize: "0.8rem" }}>⏳ Carregando itens…</div>
                  ) : r.itens.length === 0 ? (
                    <div style={{ color: "#6e9acf", fontSize: "0.8rem" }}>Nenhum item retornado pela API.</div>
                  ) : (
                    <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.78rem" }}>
                      <thead>
                        <tr style={{ color: "#4a6a9a", textAlign: "left" }}>
                          {["#", "Descrição", "UN", "Qtd", "Vl. Unit.", "Vl. Total", "Catmat"].map(h => (
                            <th key={h} style={{ padding: "4px 10px", borderBottom: "1px solid #1b2a40", fontWeight: 600 }}>{h}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {r.itens.map((it, j) => (
                          <tr key={j} style={{
                            background: j % 2 === 0 ? "transparent" : "#071226",
                            color: temCarpintaria(it.descricao) ? "#a8ffc8" : "#8ab0d8"
                          }}>
                            <td style={{ padding: "5px 10px" }}>{it.numeroItem || j + 1}</td>
                            <td style={{ padding: "5px 10px", maxWidth: 320 }}>{it.descricao || it.descricaoItem || "—"}</td>
                            <td style={{ padding: "5px 10px" }}>{it.unidadeMedida || "—"}</td>
                            <td style={{ padding: "5px 10px" }}>{it.quantidade ?? "—"}</td>
                            <td style={{ padding: "5px 10px" }}>{formatValor(it.valorUnitarioEstimado)}</td>
                            <td style={{ padding: "5px 10px" }}>{formatValor(it.valorTotal)}</td>
                            <td style={{ padding: "5px 10px", fontFamily: "monospace" }}>{it.codigoCatalogo || "—"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Keywords info */}
      <div style={{ margin: "20px 32px 0", fontSize: "0.7rem", color: "#2a4060", lineHeight: 2 }}>
        Palavras-chave buscadas: {PALAVRAS_CHAVE.join(" · ")}
      </div>
    </div>
  );
}
