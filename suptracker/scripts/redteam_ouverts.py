"""Red team of the defects the A1 red team left open (2026-12-05), fixed on 2026-12-12.

    python scripts/redteam_ouverts.py [--db PATH] [--real] [--browser] [--checks OV1,OV3]

  OV1 the « privé payant », « frais » and « L.AS » badges explained themselves by a `title` only, which a phone cannot show (no
      hover): each now carries the site's « i » button (`tipTxt`) with THE SAME text as its title, escaped; no badge, no button
  OV2 320 px: the phone tab bar is a <nav>, which wraps (`nav { flex-wrap: wrap }`): « Plus » fell to a second row (134 px of bar);
      the phone block sets `nowrap` and lets items shrink, a 360 px block drops the gaps; a toolbar badge (« Votre situation : … »,
      30 px past the screen) may wrap
  OV3 « Compléter ma liste » when only SOME filières have no solid sécurité: `cpPartiel` (run with Node) counts the filières with a
      suggestion in the heading and says where to look for the others (« Où je me situe »); all empty = the A1 heading; none
      empty = the plain heading; no chance, no tutoiement, sentences <= 30 words
  OV4 a L.AS is named in the reorientation list of Mes vœux: the route serves `fili`, the row prints `filiTxt` (« Licence
      (L.AS) »), as the terminale list does; on real data a L.AS code comes back with its `fili`
  OV5 the stacked bac techno / pro filières table of « Où je me situe » keeps the estimate's « i » on a phone: the header row is
      hidden there, so the access cell carries `tip("serie_offer")` in a `.tip-stack` shown only where the table stacks
  OV6 browser (--browser, nightly): a 320 px phone, a reorientation and a bac techno profile: no page scrolls sideways, the tab bar
      is ONE row with every label inside the screen; Mes vœux with a paid formation: a tap on the « i » after « privé payant »
      shows its text; « Où je me situe » (bac techno) shows the estimate's « i » in the stacked cells; 0 JS error
  OV7 docs and wiring: test file and CI duration, README section, CLAUDE.md rule, nightly browser suite
  OV8 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
import nodefile  # noqa: E402

CHECKS = []
STATIC = ROOT / "suptracker" / "static"
PKG = ROOT / "suptracker"
HOSTILE = '<img src=x onerror="alert(1)">'
PAID = ("Privé enseignement supérieur", "Privé hors contrat")          # the paid rule, typed here on purpose (independent)


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path, real: bool = False, js: str | None = None, css: str | None = None, py: dict | None = None,
                 browser: bool = False):
        self.db, self.real, self.browser = db, real, browser
        self.js = js if js is not None else (STATIC / "app.js").read_text()
        self.css = css if css is not None else (STATIC / "style.css").read_text()
        self.py = py or {}

    def src(self, name: str) -> str:
        return self.py.get(name) or apitext.chemin(PKG / f"{name}.py").read_text()


def top(js: str, name: str) -> str:
    import redteam_lecture as RL
    return RL.top(js, name)


def node(prog: str, data=None):
    r = nodefile.run(["node", "-e", "const IN = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n" + prog],
                     input=json.dumps(data), capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


def blocks(css: str, query: str) -> list[str]:
    """The bodies of every `@media <query>` block of the stylesheet (brace-matched)."""
    out, i = [], 0
    while True:
        i = css.find(f"@media {query}", i)
        if i < 0:
            return out
        j = css.index("{", i) + 1
        depth, k = 1, j
        while depth:
            depth += {"{": 1, "}": -1}.get(css[k], 0)
            k += 1
        out.append(css[j:k - 1])
        i = k


# ------------------------------------------------------------------------------------------------------- OV1 badges
OV1_PROG = r"""
const fmt = (v) => String(v);
let FRAIS = { lu: true, frais: { "1": 4500, "2": 0, "3": -1 } };
const fraisLoad = () => {};
OUT = {};
OUT.las = lasBadge(true); OUT.lasNo = lasBadge(false);
OUT.paid = paidBadge({ paid: true }); OUT.payant = paidBadge({ payant: true });
OUT.fee = paidBadge({ cod_aff_form: 1 }); OUT.lire = paidBadge({ cod_aff_form: 2 }); OUT.none = paidBadge({ cod_aff_form: 3 });
OUT.hostile = tipTxt(IN.hostile);
OUT.help = { las: LAS_HELP, paid: PAID_HELP, fee: FRAIS_HELP, lire: FRAIS_LIRE_HELP };
console.log(JSON.stringify(OUT));
"""


def ov1_eval(js: str):
    names = ["esc", "tipTxt", "LAS_HELP", "lasBadge", "PAID_TXT", "PAID_HELP", "paidBadge", "FRAIS_HELP", "FRAIS_LIRE_HELP", "fraisBadge"]
    pre = "let OUT;\n" + "\n".join(top(js, n) for n in names)
    return node(pre + "\n" + OV1_PROG, {"hostile": HOSTILE})


def unesc(s: str) -> str:
    return s.replace("&quot;", '"').replace("&#39;", "'").replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


@check("OV1 « privé payant », « frais » and « L.AS » badges: a tap-readable « i » with the title's own text")
def ov1(c: Ctx):
    bad = []
    o = ov1_eval(c.js)
    for k, help_k in (("las", "las"), ("paid", "paid"), ("payant", "paid"), ("fee", "fee"), ("lire", "lire")):
        h = o[k]
        m = re.search(r'<span class="badge[^"]*" title="([^"]*)">[^<]+</span><button type="button" class="tip" aria-label="i : explication" aria-description="([^"]*)" '
                      r'data-tip="([^"]*)">i</button>$', h)
        want = o["help"][help_k]
        # audit 8 ninth pass (A1, WCAG 2.5.3): the button's name starts with its visible « i »; audit 10, PR 9: the badge's own text is its description
        if not m or not (unesc(m.group(1)) == unesc(m.group(2)) == unesc(m.group(3)) == want):
            bad.append((k, h[-160:]))
    for k in ("lasNo", "none"):
        if o[k]:
            bad.append((k, "a badge or button where there is none", o[k][:80]))
    if "<img" in o["hostile"] or "&lt;img" not in o["hostile"]:
        bad.append(("unescaped", o["hostile"][:80]))
    return not bad, f"5 badges read; problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------- OV2 320 px
@check("OV2 320 px: the phone tab bar keeps one row; a toolbar badge may wrap")
def ov2(c: Ctx):
    bad = []
    css = c.css
    if not re.search(r"^nav \{[^}]*flex-wrap: wrap", css, re.M):
        bad.append("the nav rule no longer wraps: re-read why the override exists")
    phone = blocks(css, "(max-width: 720px)")
    if not any(re.search(r"\.tabbar \{ flex-wrap: nowrap; \}", b) for b in phone):
        bad.append("no nowrap on the phone tab bar")
    if not any(re.search(r"\.tabbar a, \.tabbar button \{ min-width: 0; \}", b) for b in phone):
        bad.append("tab items cannot shrink")
    narrow = blocks(css, "(max-width: 360px)")
    if not any(re.search(r"\.tabbar \{ gap: 0;", b) and re.search(r"\.tabbar a, \.tabbar button \{[^}]*white-space: normal", b) for b in narrow):
        bad.append("no narrow-phone block for the tab bar")
    # the narrow block must come after every rule it overrides (same specificity: the later one wins)
    last_nowrap = css.rfind(".tabbar a, .tabbar button { white-space: nowrap; }")
    nb = css.rfind("@media (max-width: 360px)")
    if last_nowrap > nb:
        bad.append("the narrow block is overridden by a later nowrap")
    if not re.search(r"^\.toolbar \.badge \{ white-space: normal; max-width: 100%; \}", css, re.M):
        bad.append("toolbar badge cannot wrap")
    return not bad, f"{len(phone)} phone blocks, {len(narrow)} narrow; problems {bad}"


# ------------------------------------------------------------------------------------------------------- OV3 Compléter
OV3_PROG = r"""
const fmt = (v) => String(v);
const g = (n) => ({ formations: Array.from({ length: n }, (_, i) => ({ cod_aff_form: String(i) })) });
console.log(JSON.stringify({
  all: cpPartiel([g(0), g(0)]), none: cpPartiel([g(2), g(1)]), one: cpPartiel([g(2), g(0)]),
  two: cpPartiel([g(0), g(1), g(0)]), empty: cpPartiel([]), single: cpPartiel([g(0)]) }));
"""


@check("OV3 « Compléter ma liste »: a heading that counts the filières with a suggestion, and where to look for the others")
def ov3(c: Ctx):
    bad = []
    o = node(top(c.js, "cpPartiel") + OV3_PROG)
    if o["all"]["head"] != "pas de sécurité solide dans ces filières" or o["all"]["note"] or o["single"]["head"] != o["all"]["head"]:
        bad.append(("all empty", o["all"]))
    # audit 11, PR 4: a list of new formations with no comparable filière promises nothing
    if o["none"] != {"head": "des vœux de sécurité possibles", "note": ""} or o["empty"] != {"head": "pas de filière à lire", "note": ""}:
        bad.append(("none empty", o["none"], o["empty"]))
    if o["one"]["head"] != "des vœux de sécurité possibles dans 1 des 2 filières de vos vœux":
        bad.append(("one head", o["one"]["head"]))
    if o["two"]["head"] != "des vœux de sécurité possibles dans 1 des 3 filières de vos vœux":
        bad.append(("two head", o["two"]["head"]))
    n1, n2 = o["one"]["note"], o["two"]["note"]
    if "une filière de vos vœux" not in n1 or "elle est indiquée" not in n1 or "2 filières de vos vœux" not in n2 or "elles sont indiquées" not in n2:
        bad.append(("count words", n1[:90], n2[:90]))
    for n in (n1, n2):
        if 'href="#/parcours"' not in n or 'id="cp-partiel"' not in n:
            bad.append(("way out", n[:90]))
        plain = re.sub(r"<[^>]+>", " ", n)
        if re.search(r"\b(chance|probabilit)", plain, re.I) or re.search(r"\b(tu|ton|ta|tes|toi)\b", plain):
            bad.append(("words", plain[:90]))
        if any(len(s.split()) > 30 for s in re.split(r"(?<=[.!?])\s+", plain)):
            bad.append("sentence over 30 words")
    fn = top(c.js, "loadCompleter")
    if "const { head: cpHead, note: partielNote } = cpPartiel(d.filieres);" not in fn or "<h2>Compléter ma liste : ${cpHead}</h2>" not in fn \
            or "${ailleurs}${proches}${autour}${partielNote}${groups}" not in fn:
        bad.append("the card does not print cpPartiel")
    return not bad, f"6 cases; problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------- OV4 L.AS, reorientation list
@check("OV4 a L.AS is named in the reorientation list of Mes vœux")
def ov4(c: Ctx):
    bad = []
    api_src = c.src("api")
    m = re.search(r'def reorientation_voeux\(.*?\n(?=@app\.|\ndef )', api_src, re.S)
    body = m.group(0) if m else ""
    if not re.search(r"contrat_etab, fili\b[^\n]*\n?[^\n]*FROM core\.formation_year", body):
        bad.append("the route does not serve fili")
    fn = top(c.js, "viewReorientationVoeux") if re.search(r"^(async )?function viewReorientationVoeux\(", c.js, re.M) else ""
    if not fn:
        # the list lives inside the reorientation branch of Mes vœux: find the row template by its anchor
        i = c.js.find("absente de la campagne ${esc(d.session)}</span>`\n      : `<a href=\"#/f/${esc(v.cod_aff_form)}\">${esc(noms[v.cod_aff_form] || v.etablissement)}</a><div class=\"muted small\">${filiTxt(v)}${titreHtml(v.formation)}")
        if i < 0:
            bad.append("the reorientation row does not print filiTxt")
    if '"Licence_Las": "Licence (L.AS)"' not in top(c.js, "FILI_TXT"):
        bad.append("FILI_TXT no longer names the L.AS")
    n_real = None
    if c.real:
        import duckdb
        con = duckdb.connect(str(c.db), read_only=True)
        last = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        codes = [r[0] for r in con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND fili = 'Licence_Las' ORDER BY 1 LIMIT 3", [last]).fetchall()]
        plain = con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND fili = 'Licence' ORDER BY 1 LIMIT 1", [last]).fetchone()[0]
        con.close()
        from suptracker import api
        d = api.reorientation_voeux(ids=",".join(codes + [plain]))
        got = {v["cod_aff_form"]: v.get("fili") for v in d["voeux"]}
        n_real = len(codes)
        if not codes or any(got.get(x) != "Licence_Las" for x in codes) or got.get(plain) != "Licence":
            bad.append(("real rows", got))
    return not bad, f"real L.AS read: {n_real}; problems {bad}"


# ------------------------------------------------------------------------------------------------------- OV5 stacked « i »
@check("OV5 « Où je me situe », bac techno / pro: the estimate's « i » stays in the stacked cells on a phone")
def ov5(c: Ctx):
    bad = []
    fn = top(c.js, "stage1SeriesMatrix")
    head = fn.split("</tr>")[0]
    if 'Accès estimé ${sl} (médiane) ${tip("serie_offer")}</th>' not in head:
        bad.append("the header lost its « i »")
    if not re.search(r'data-label="Accès estimé \$\{sl\} \(médiane\)"><strong>[^\n]*?</strong><span class="tip-stack"> \$\{tip\("serie_offer"\)\}</span></td>', fn):
        bad.append("the cell has no stacked « i »")
    css = c.css
    if not re.search(r"^\.tip-stack \{ display: none; \}", css, re.M):
        bad.append("shown on a wide screen too (two « i » per column)")
    if not any(re.search(r"table\.stack \.tip-stack \{ display: inline; \}", b) for b in blocks(css, "(max-width: 720px)")):
        bad.append("never shown where the table stacks")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------------------------------------------- OV6 browser
BROWSER = r"""
const { chromium } = require('playwright');
const [base, P] = [process.argv[1], JSON.parse(process.argv[2])];
(async () => {
  const b = await chromium.launch();
  const out = {}, errs = [];
  for (const [name, prof, list] of [['reo', { statut: 'reorientation', academie: 'Reims' }, [P.las]], ['bt', { statut: 'terminale', serie: 'bt', mention: 'ab', academie: '' }, [P.paid]]]) {
    const ctx = await b.newContext({ viewport: { width: 320, height: 640 }, isMobile: true, hasTouch: true });
    await ctx.addInitScript(([p, l]) => { localStorage.setItem('profile', p); localStorage.setItem('voeux', l); }, [JSON.stringify(prof), JSON.stringify(list)]);
    const page = await ctx.newPage();
    await page.route(/tile\.openstreetmap\.org/, (r) => r.abort());
    page.on('pageerror', (e) => errs.push(name + ' ' + String(e).slice(0, 160)));
    for (const r of ['#/', '#/reorientation', '#/voeux', '#/parcours', '#/profil', '#/calendrier']) {
      await page.goto(base + '/' + r);
      await page.waitForLoadState('networkidle').catch(() => {});
      await page.waitForTimeout(1200);
      out[name + r] = await page.evaluate(() => {
        const W = document.documentElement.clientWidth;
        const items = [...document.querySelectorAll('.tabbar > a, .tabbar > button')].filter((x) => !x.hidden);
        return { w: [document.documentElement.scrollWidth, W], tops: [...new Set(items.map((x) => Math.round(x.getBoundingClientRect().top)))],
          labels: items.map((x) => { const r = x.getBoundingClientRect(); return [x.textContent.trim(), r.left >= -1 && r.right <= W + 1]; }) };
      });
      if (name === 'reo' && r === '#/voeux') { await page.waitForSelector('#view a[href^="#/f/"]', { timeout: 15000 }).catch(() => {}); out.reoList = await page.evaluate(() => document.querySelector('#view').innerText); }
      if (name === 'bt' && r === '#/voeux') {
        const btn = page.locator('.badge.warnb + .tip').first();
        out.paidTip = { n: await btn.count() };
        if (out.paidTip.n) {
          await btn.scrollIntoViewIfNeeded(); await btn.tap();
          out.paidTip.text = await btn.evaluate((x) => [getComputedStyle(x, '::after').content, x.getAttribute('data-tip'), document.activeElement === x]);
        }
      }
      if (name === 'bt' && r === '#/parcours') out.stack = await page.evaluate(() => {
        const t = [...document.querySelectorAll('table.stack')].find((x) => x.querySelector('.tip-stack'));
        if (!t) return null;
        const s = t.querySelector('.tip-stack'), head = t.querySelector('tr.stack-head');
        return { shown: getComputedStyle(s).display !== 'none' && !!s.querySelector('button.tip'), headHidden: getComputedStyle(head).display === 'none' };
      });
    }
    await ctx.close();
  }
  await b.close();
  console.log(JSON.stringify({ out, errs }));
})();
"""


@check("OV6 browser: a 320 px phone, no sideways scroll, one-row tab bar, the « i » of a badge readable by a tap")
def ov6(c: Ctx):
    import os
    import socket
    import subprocess
    if not c.browser:
        return True, "skipped (run with --browser)"
    import duckdb
    con = duckdb.connect(str(c.db), read_only=True)
    last = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    paid = con.execute(f"SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND contrat_etab IN ({','.join('?' * len(PAID))}) "
                       "ORDER BY 1 LIMIT 1", [last, *PAID]).fetchone()[0]
    las = con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND fili = 'Licence_Las' ORDER BY 1 LIMIT 1", [last]).fetchone()[0]
    con.close()
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"],
                           cwd=str(ROOT), env={**os.environ, "SUPTRACKER_DB": str(c.db)})
    try:
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), 0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        r = nodefile.run(["node", "-e", BROWSER, f"http://127.0.0.1:{port}", json.dumps({"paid": str(paid), "las": str(las)})],
                         capture_output=True, text=True, timeout=600)
    finally:
        srv.terminate()
    if r.returncode:
        return False, r.stderr[-400:]
    o = json.loads(r.stdout)
    v, bad = o["out"], list(o["errs"])
    for k, m in v.items():
        if not isinstance(m, dict) or "w" not in m:
            continue
        if m["w"][0] > m["w"][1] + 1:
            bad.append((k, "sideways scroll", m["w"]))
        if len(m["tops"]) != 1 or not all(x[1] for x in m["labels"]) or len(m["labels"]) < 5:
            bad.append((k, "tab bar", m["tops"], m["labels"]))
    if "Licence (L.AS)" not in (v.get("reoList") or ""):
        bad.append(("reo list", (v.get("reoList") or "")[:120]))
    t = v.get("paidTip") or {}
    if not t.get("n") or not t.get("text") or len(t["text"][0]) < 40 or t["text"][1] not in t["text"][0] or not t["text"][2]:
        bad.append(("paid « i »", t))
    st = v.get("stack")
    if not st or not st["shown"] or not st["headHidden"]:
        bad.append(("stacked « i »", st))
    return not bad, f"{sum(1 for m in v.values() if isinstance(m, dict) and 'w' in m)} pages at 320 px; problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------- OV7 docs
@check("OV7 docs and wiring: test file, CI duration, README, CLAUDE.md, nightly suite")
def ov7(c: Ctx):
    bad = []
    if not (ROOT / "tests" / "test_ouverts.py").exists():
        bad.append("test file")
    if "tests/test_ouverts.py" not in json.loads((ROOT / "tests" / "durations.json").read_text()):
        bad.append("durations.json")
    if "redteam_ouverts.py" not in (ROOT / "README.md").read_text():
        bad.append("README")
    if "redteam_ouverts.py" not in memoire.texte():
        bad.append("CLAUDE.md")
    bn = (ROOT / "scripts" / "browser_nightly.py").read_text()
    if '"ouverts": ("OV6",)' not in bn or '"ouverts":' not in bn.split("SECONDS = ", 1)[1]:
        bad.append("nightly suite")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------------------------------------------- OV8 mutation test
def _mut(s: str, old: str, new: str) -> str:
    assert s.count(old) >= 1, old
    return s.replace(old, new, 1)


def mutants(c: Ctx):
    js, css, api_src = c.js, c.css, c.src("api")
    yield "OV1", "the paid badge's « i » gone", dict(js=_mut(js, "${PAID_TXT}</span>${tipTxt(PAID_HELP)}`", "${PAID_TXT}</span>`"))
    yield "OV1", "the L.AS « i » gone", dict(js=_mut(js, "L.AS · option accès santé</span>${tipTxt(LAS_HELP)}`", "L.AS · option accès santé</span>`"))
    yield "OV1", "the fee « i » says another text", dict(js=_mut(js, "frais : ${fmt(m)} € par an</span>${tipTxt(FRAIS_HELP)}`", "frais : ${fmt(m)} € par an</span>${tipTxt(PAID_HELP)}`"))
    yield "OV1", "the « à lire » « i » gone", dict(js=_mut(js, "frais à lire sur la fiche</span>${tipTxt(FRAIS_LIRE_HELP)}`", "frais à lire sur la fiche</span>`"))
    yield "OV1", "the « i » unescaped", dict(js=_mut(js, 'aria-description="${esc(t)}" data-tip="${esc(t)}">i</button>` : "");', 'aria-description="${t}" data-tip="${t}">i</button>` : "");'))
    yield "OV1", "an « i » without a badge", dict(js=_mut(js, 'L.AS · option accès santé</span>${tipTxt(LAS_HELP)}` : "");', 'L.AS · option accès santé</span>${tipTxt(LAS_HELP)}` : tipTxt(LAS_HELP));'))
    yield "OV2", "the tab bar wraps again", dict(css=_mut(css, "  .tabbar { flex-wrap: nowrap; }\n", ""))
    yield "OV2", "items cannot shrink", dict(css=_mut(css, "  .tabbar a, .tabbar button { min-width: 0; }\n", ""))
    yield "OV2", "no narrow block", dict(css=_mut(css, "@media (max-width: 360px) {\n  .tabbar { gap: 0;", "@media (max-width: 360px) {\n  .tabbar { gap: 4px;"))
    yield "OV2", "the badge cannot wrap", dict(css=_mut(css, ".toolbar .badge { white-space: normal; max-width: 100%; }", ".toolbar .badge { max-width: 100%; }"))
    yield "OV3", "the plain heading above an empty filière", dict(js=_mut(js, "  if (!vides) return { head: \"des vœux de sécurité possibles\", note: \"\" };", "  return { head: \"des vœux de sécurité possibles\", note: \"\" };"))
    yield "OV3", "counts the empty filières", dict(js=_mut(js, "possibles dans ${fmt(n - vides)} des ${fmt(n)}", "possibles dans ${fmt(vides)} des ${fmt(n)}"))
    yield "OV3", "the note not printed", dict(js=_mut(js, "${ailleurs}${proches}${autour}${partielNote}${groups}", "${ailleurs}${groups}"))
    yield "OV3", "no way out", dict(js=_mut(js, 'plus bas. Pour en trouver ailleurs, <a href="#/parcours">« Où je me situe »</a> montre les filières qui recrutent le plus votre bac.</p>`', 'plus bas.</p>`'))
    yield "OV3", "the all-empty heading lost", dict(js=_mut(js, '  if (n && vides === n) return { head: "pas de sécurité solide dans ces filières", note: "" };\n', ""))
    yield "OV4", "the route without fili", dict(py={"api": _mut(api_src, "contrat_etab, fili,\n        form_lib_voe_acc", "contrat_etab,\n        form_lib_voe_acc")})
    yield "OV4", "the row without filiTxt", dict(js=_mut(js, '<div class="muted small">${filiTxt(v)}${titreHtml(v.formation)} · ${esc(v.ville)}', '<div class="muted small">${titreHtml(v.formation)} · ${esc(v.ville)}'))
    yield "OV5", "the cell's « i » gone", dict(js=_mut(js, '<span class="tip-stack"> ${tip("serie_offer")}</span></td>', "</td>"))
    yield "OV5", "two « i » on a wide screen", dict(css=_mut(css, ".tip-stack { display: none; }", ".tip-stack { display: inline; }"))
    yield "OV5", "never shown on a phone", dict(css=_mut(css, "  table.stack .tip-stack { display: inline; }", "  table.stack .tip-stack { display: none; }"))


@check("OV8 mutation test")
def ov8(c: Ctx):
    missed, n = [], 0
    for target, name, kw in mutants(c):
        n += 1
        py = kw.get("py")
        m = Ctx(c.db, False, js=kw.get("js", c.js), css=kw.get("css", c.css), py=py)
        fn = next(f for f in CHECKS if f.check_name.split()[0] == target)
        try:
            ok, _ = fn(m)
        except Exception:  # noqa: BLE001
            ok = False
        if ok:
            missed.append(f"{target}: {name}")
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(db: Path | None = None, real: bool = False, checks: set | None = None, browser: bool = False) -> list[dict]:
    c = Ctx(db or ROOT / "data" / "suptracker.duckdb", real, browser=browser)
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t, 1)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(a.db, a.real, set(filter(None, a.checks.split(","))) or None, a.browser)
    for r in res:
        print(("PASS" if r["ok"] else "FAIL"), r["check"], "—", r["detail"], f"({r['s']} s)")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
