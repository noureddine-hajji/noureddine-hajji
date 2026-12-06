// sprint A4 (owner, 2026-12-06): the link preview image (og:image) of SupCompass, drawn once from this page with the site's own
// font and tokens, then committed as suptracker/static/og.png (1200 x 630). Run: node scripts/og_image.js (Playwright preinstalled).
const { chromium } = require("playwright");
const path = require("path");
const fs = require("fs");
const os = require("os");
const root = path.resolve(__dirname, "..", "suptracker", "static");
const font = (f) => `url("file://${path.join(root, "fonts", f)}") format("woff2")`;
const html = `<!doctype html><meta charset="utf-8"><style>
@font-face { font-family: SG; src: ${font("space-grotesk-latin-wght-normal.woff2")}; font-weight: 300 700; }
@font-face { font-family: SG; src: ${font("space-grotesk-latin-ext-wght-normal.woff2")}; font-weight: 300 700; unicode-range: U+0100-02BA, U+2020, U+20A0-20C0; }
html, body { margin: 0; width: 1200px; height: 630px; background: #fffdf5; font-family: SG, sans-serif; color: #000; }
.card { position: absolute; inset: 56px 72px 72px 56px; background: #fff; border: 6px solid #000; box-shadow: 16px 16px 0 #000; padding: 56px 64px; box-sizing: border-box; }
.brand { display: flex; align-items: center; gap: 28px; }
.brand svg { width: 112px; height: 112px; }
h1 { font-size: 96px; margin: 0; letter-spacing: -1px; }
p { font-size: 44px; line-height: 1.2; margin: 44px 0 0; font-weight: 600; max-width: 960px; }
.tag { position: absolute; left: 64px; bottom: 52px; display: flex; gap: 18px; }
.tag span { font-size: 28px; font-weight: 700; border: 4px solid #000; padding: 6px 18px; background: #c4b5fd; transform: rotate(-2deg); }
.tag span:nth-child(2) { background: #ffd93d; transform: rotate(1.5deg); }
.tag span:nth-child(3) { background: #ffb38a; transform: rotate(-1deg); }
</style><div class="card"><div class="brand"><svg viewBox="0 0 32 32"><rect x="5" y="5" width="25" height="25" fill="#000"/><rect x="2" y="2" width="25" height="25" fill="#c4b5fd" stroke="#000" stroke-width="2.5"/><path d="M14.5 6l4 8.5-4 8.5-4-8.5z" fill="#ff6b6b" stroke="#000" stroke-width="1.5"/><circle cx="14.5" cy="14.5" r="2" fill="#000"/></svg><h1>SupCompass</h1></div>
<p>Les chiffres officiels de Parcoursup, expliqués simplement.</p>
<div class="tag"><span>Formations</span><span>Taux d'accès</span><span>Métiers</span></div></div>`;
(async () => {
  const b = await chromium.launch();
  const pg = await b.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 });
  const tmp = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "og-")), "og.html");   // a file:// page may load the file:// fonts
  fs.writeFileSync(tmp, html);
  await pg.goto(`file://${tmp}`);
  await pg.evaluate(async () => { await document.fonts.load("700 96px SG"); await document.fonts.load("600 44px SG"); await document.fonts.ready; });
  if (!(await pg.evaluate(() => document.fonts.check("700 96px SG")))) throw new Error("Space Grotesk not loaded");
  await pg.screenshot({ path: path.join(root, "og.png") });
  await b.close();
})();
