// Regera os PNG e PDF da identidade visual a partir dos SVG/HTML.
// Uso: node docs/assets/gerar_assets.cjs   (requer Playwright + Chromium)
const { chromium } = require('playwright');
const path = require('path'), fs = require('fs');
const A = __dirname, DOCS = path.join(A, '..');
const url = p => 'file://' + path.resolve(p);
(async () => {
  const b = await chromium.launch();
  const svgPng = async (svg, out, w, h, bg = 'transparent') => {
    const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
    const tmp = path.join(require('os').tmpdir(), 'pncp_svg_render.html');
    fs.writeFileSync(tmp, `<html><body style="margin:0;background:${bg}"><img src="${url(svg)}" style="width:${w}px;height:${h}px;display:block"></body></html>`);
    await p.goto(url(tmp)); await p.waitForTimeout(150);
    await p.screenshot({ path: out, omitBackground: bg === 'transparent' });
    await p.close();
  };
  const png = path.join(A, 'png'); fs.mkdirSync(png, { recursive: true });
  for (const s of [16, 32, 48, 180, 192, 512, 1024]) await svgPng(path.join(A, 'brand/icone.svg'), path.join(png, `icone_${s}.png`), s, s);
  await svgPng(path.join(A, 'brand/logo_mono.svg'), path.join(png, 'logo_mono_512.png'), 512, 512);
  await svgPng(path.join(A, 'brand/logo_horizontal.svg'), path.join(png, 'logo_horizontal.png'), 1100, 256);
  await svgPng(path.join(A, 'brand/logo_horizontal_negativo.svg'), path.join(png, 'logo_horizontal_negativo.png'), 1100, 256);
  const shot = async (html, out, w, h, full = false) => {
    const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
    await p.goto(url(html)); await p.waitForTimeout(300);
    await p.screenshot({ path: out, fullPage: full }); await p.close();
  };
  await shot(path.join(A, 'social_preview.html'), path.join(png, 'social_preview.png'), 1280, 640);
  await shot(path.join(A, 'variacoes.html'), path.join(png, 'variacoes_logo.png'), 1500, 600, true);
  const pdf = async (html, out) => {
    const p = await b.newPage(); await p.goto(url(html)); await p.waitForTimeout(400);
    await p.pdf({ path: out, format: 'A4', printBackground: true, preferCSSPageSize: true }); await p.close();
  };
  for (const [h, o] of [['manual/manual_pncp_assistant.html', 'manual/manual_pncp_assistant.pdf'], ['brochura/brochura_pncp_assistant.html', 'brochura/brochura_pncp_assistant.pdf']])
    if (fs.existsSync(path.join(DOCS, h))) await pdf(path.join(DOCS, h), path.join(DOCS, o));
  await b.close(); console.log('assets gerados');
})();
