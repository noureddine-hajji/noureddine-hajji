"""Red team of the 3114 block, first on « Se faire aider » (PR 17.2, owner, 1 January 2027).

    python scripts/redteam_urgence.py [--db data/suptracker.duckdb] [--browser]

UR1  the words: the owner's own sentences, letter for letter, at most 30 words each, and nothing else to read before dialling
UR2  the official page the robot read (data/aides, F33954) says it: the number, free, 24 h a day, 7 days a week, for a close one too; 15 and 112; the 114 by SMS for a deaf person
UR3  the numbers: 3114, 15 and 112, each a tel: link that dials what it shows, and the 114, an sms: link; no fifth number; one official https address
UR4  the place: once, right after the title, before « Financer ses études », every service and the adults' block
UR5  the style: finger-sized numbers, tokens only, so light and dark both hold
UR6  browser: 320 and 390 px, light and dark, without a profile and as an adult; /aide without JavaScript and #/info/aide
UR7  mutants, in memory

The red team holds its own copy of the numbers and of the sentences; it never reads them from aide.py.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402

# the red team's own copy: the sheet of PR 17.2 and the line on the 114, accepted by the owner on 1 January 2027, and Service Public's page read that day
TEXTE = ("Vous avez des idées noires, ou vous vous inquiétez pour un proche ?",
         "Appelez le 3114, le numéro national de prévention du suicide. L'appel est gratuit, jour et nuit.",
         "En danger immédiat : appelez le 15 ou le 112.",
         "Sourd ou malentendant : en cas d'urgence, contactez le 114 par SMS.")
NUMEROS = [("tel", "3114"), ("tel", "15"), ("tel", "112"), ("sms", "114")]
HORAIRES = "Sauf pour les numéros d'urgence, les horaires changent pendant l'année : consultez le site de chaque service avant d'appeler."
SOURCE = "Service Public : les numéros d'urgence et d'écoute, page lue le 1er janvier 2027."
PAGE_OFFICIELLE = "https://www.service-public.gouv.fr/particuliers/vosdroits/F33954"
DEPOT = ROOT / "data" / "aides" / "www.service-public.gouv.fr_particuliers_vosdroits_F33954.txt"
CHECKS: list = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db=None, browser=False, **src):
        self.db, self.browser = db, browser
        self.py = src.get("py") or (ROOT / "suptracker" / "aide.py").read_text(encoding="utf-8")
        self.css = src.get("css") or (ROOT / "suptracker" / "static" / "style.css").read_text(encoding="utf-8")
        m = types.ModuleType("suptracker.aide")
        m.__package__, m.__file__ = "suptracker", str(ROOT / "suptracker" / "aide.py")
        sys.modules.setdefault("suptracker.aide", m)
        exec(compile(self.py, m.__file__, "exec"), m.__dict__)  # noqa: S102 - the repository's own code
        self.page = m.page()
        b = re.search(r'<section class="aide-urgence".*?</section>', self.page, re.S)
        self.bloc = b.group(0) if b else ""


def lu(h: str) -> str:
    """What a reader sees of a piece of HTML, with plain spaces."""
    return re.sub(r"[\s\u00a0\u202f]+", " ", html.unescape(re.sub(r"<[^>]+>", "", h))).strip()


@check("UR1 the owner's sentences, letter for letter, short, first thing to read")
def ur1(c: Ctx):
    parts = [lu(x) for x in re.findall(r"<(?:h2|p)\b[^>]*>(.*?)</(?:h2|p)>", c.bloc, re.S)]
    bad = [] if tuple(parts[:4]) == TEXTE else [f"read: {parts[:4]}"]
    # the whole block, whatever its tags: nothing added before, between or after
    if lu(re.sub(r"(</(?:h2|p)>)", r"\1 ", c.bloc)) != " ".join((*TEXTE, SOURCE)):
        bad.append(f"something else to read: {lu(c.bloc)[:200]}")
    if c.bloc.count("muted") != 1:
        bad.append("another line than the source in small grey text")
    if lu(c.page).count("horaires changent") != 1 or HORAIRES not in lu(c.page):
        bad.append("the last line says that the emergency numbers' hours change, or says it twice")
    bad += [f"{len(s.split())} words" for p in parts for s in re.split(r"(?<=[.?!])\s", p) if len(s.split()) > 30]
    return not bad, f"{len(parts)} lines; {bad}"


@check("UR2 the official page read by the robot says each word of it")
def ur2(c: Ctx):
    t = DEPOT.read_text(encoding="utf-8")
    log = json.loads((DEPOT.parent / "fetch_log.json").read_text(encoding="utf-8"))
    rows = log if isinstance(log, list) else next(v for v in log.values() if isinstance(v, list))
    row = next((r for r in rows if r["url"] == PAGE_OFFICIELLE), {})
    bad = [] if row.get("status") == 200 and row.get("fetched", "") >= "2027-01-01" else [f"not read: {row.get('status')} {row.get('fetched')}"]
    i = t.find("Prévention du suicide : 31 14")
    passage = re.sub(r"\s+", " ", t[i:i + 900]) if i >= 0 else ""
    for need in ("gratuit", "7 jours sur 7 et 24 heures sur 24", "inquiet pour un proche", "31 14"):
        if need not in passage:
            bad.append(f"the official passage does not say «{need}»")
    for need in ("Urgence médicale : le 15", "le 112 Europe", "numéro national de prévention du suicide"):
        if need not in t:
            bad.append(f"the official page does not say «{need}»")
    i = t.find("Si vous êtes sourd ou malentendant")
    sourd = re.sub(r"\s+", " ", t[i:i + 600]) if i >= 0 else ""
    bad += [f"the official page does not say «{need}» of the 114" for need in ("contacter gratuitement le 114", "24 heures sur 24", "SMS") if need not in sourd]
    return not bad, f"{len(passage)} characters read; {bad}"


@check("UR3 the numbers dial what they show; one official address")
def ur3(c: Ctx):
    liens = re.findall(r'<a href="(tel|sms):([^"]*)">([^<]*)</a>', c.bloc)
    bad = [] if liens == [(s, n, n) for s, n in NUMEROS] else [f"links {liens}"]
    # the title and the source line hold no number to read: every digit of the three sentences is inside a link
    nus = re.sub(r"<a\b.*?</a>", "", c.bloc.split('<p class="muted')[0], flags=re.S)
    if re.search(r"\d", lu(nus)):
        bad.append("a number without its link")
    urls = re.findall(r'href="(https?:[^"]*)"', c.bloc)
    if urls != [PAGE_OFFICIELLE]:
        bad.append(f"addresses {urls}")
    return not bad, f"{liens}; {bad}"


@check("UR4 once, right after the title, before everything")
def ur4(c: Ctx):
    bad = []
    if c.page.count('id="aide-urgence"') != 1:
        bad.append(f"{c.page.count('id=\"aide-urgence\"')} blocks")
    if not re.match(r"\s*<h1>[^<]*</h1>\s*<section class=\"aide-urgence\"", c.page):
        bad.append("something stands between the title and the block")
    for other in ('id="aide-financer"', 'class="aide-service"', 'id="aide-adultes"', 'id="aide-associations"'):
        if other not in c.page or c.page.index(other) < c.page.find('id="aide-urgence"'):
            bad.append(f"{other} first, or lost")
    if 'class="aide-service" id="aide-ecoute"' not in c.page:
        bad.append("Fil Santé Jeunes lost its place")
    if c.bloc and 'aria-labelledby="aide-urgence-t"' not in c.bloc or '<h2 id="aide-urgence-t">' not in c.bloc:
        bad.append("the block has no name for a screen reader")
    if re.search(r'\saria-hidden|\shidden\b|\sinert\b|\srole="(?:none|presentation)"|\sstyle=|<details', c.bloc):
        bad.append("the block, or a part of it, is hidden from someone")
    return not bad, f"{bad}"


@check("UR5 finger-sized numbers, colours from the tokens")
def ur5(c: Ctx):
    rules = re.findall(r"^\s*(\.aide-urgence[^{]*)\{([^}]*)\}", c.css, re.M)
    tout = " ".join(b for _s, b in rules)
    tel = next((b for s, b in rules if s.strip() == '.aide-urgence a[href^="tel:"], .aide-urgence a[href^="sms:"]'), "")
    bad = [f"no «{n}» on the numbers" for n in ("min-height: 44px", "min-width: 44px", "inline-block", "padding: 10px 14px", "margin: -10px -14px", "position: relative") if n not in tel]
    if re.search(r"display: none|visibility|opacity|clip|pointer-events", tout):
        bad.append("the block is hidden by the sheet, or closed to a finger")
    if re.search(r"#[0-9a-f]{3,8}\b|rgb|hsl", tout, re.I):
        bad.append("a colour outside the tokens: one of the two themes would not hold")
    if "background: var(--accent-soft)" not in tout:
        bad.append("the block does not stand out")
    if not any("outline-offset: -8px" in b and all(f'a[href^="{k}:"]:focus-visible' in s for k in ("tel", "sms")) for s, b in rules) or re.search(r"outline: *(0|none)", tout):
        bad.append("a number without its keyboard frame")
    if re.search(r"font-size:(?! *var\(--fs-(md|lg)\))", tout):
        bad.append("a text smaller than the page's")
    if c.css.count('.aide-urgence a[href^="sms:"]') != 2:
        bad.append("another rule on the 114")
    return not bad, f"{len(rules)} rules; {bad}"


BROWSER = r"""
const { chromium } = require("playwright");
(async () => {
  const B = process.argv[1], b = await chromium.launch(), out = { errs: [], o: {} };
  const adulte = { statut: "reorientation" };
  const cas = [["téléphone", 390, false, null, true, "/#/info/aide"], ["sombre", 390, true, null, true, "/#/info/aide"], ["adulte", 390, false, adulte, true, "/#/info/aide"],
               ["320 px", 320, false, null, true, "/#/info/aide"], ["320 px sombre", 320, true, adulte, true, "/#/info/aide"],
               ["sans JavaScript", 390, false, null, false, "/aide"], ["ordinateur", 1280, false, null, true, "/aide"]];
  for (const [nom, w, dark, prof, js, url] of cas) {
    const c = await b.newContext({ viewport: { width: w, height: w > 600 ? 800 : 844 }, colorScheme: dark ? "dark" : "light", javaScriptEnabled: js, isMobile: w < 600, hasTouch: w < 600 });
    const p = await c.newPage(); p.on("pageerror", (e) => out.errs.push(nom + " " + e));
    if (js && prof) await c.addInitScript((x) => localStorage.setItem("profile", JSON.stringify(x)), prof);
    await p.goto(B + url); await p.locator("#aide-urgence").waitFor({ timeout: 60000 }); await p.waitForTimeout(400);
    const boite = async (s) => { const x = await p.locator(s).boundingBox(); return x && { x: x.x, y: x.y, w: x.width, h: x.height }; };
    const r = { larg: w, haut: w > 600 ? 800 : 844, tel: [] };
    if (js) r.police = await p.evaluate(() => [...document.querySelectorAll("#aide-urgence p:not(.muted), #aide-urgence a[href^='sms:']")].map((e) => parseFloat(getComputedStyle(e).fontSize)));
    for (const n of ["tel:3114", "tel:15", "tel:112", "sms:114"]) r.tel.push(await boite(`#aide-urgence a[href="${n}"]`));
    r.fin = await boite("#aide-financer"); r.adultes = await boite("#aide-adultes"); r.service = await boite("section.aide-service >> nth=0"); r.bloc = await boite("#aide-urgence");
    if (js) {
      // what a finger really reaches: every 2 px of each number's box, the link must answer, not the line beside it
      r.doigt = await p.evaluate(() => [...document.querySelectorAll('#aide-urgence a[href^="tel:"], #aide-urgence a[href^="sms:"]')].map((a) => {
        const z = a.getBoundingClientRect(); let n = 0, ok = 0;
        for (let x = z.left + 1; x < z.right - 1; x += 2) for (let y = z.top + 1; y < z.bottom - 1; y += 2) { n++; ok += document.elementFromPoint(x, y) === a; }
        return ok / n;
      }));
      r.scrollY = await p.evaluate(() => scrollY); r.large = await p.evaluate(() => document.scrollingElement.scrollWidth);
      r.contraste = await p.evaluate(() => {
        const cv = document.createElement("canvas").getContext("2d", { willReadFrequently: true }), rgb = (v) => { cv.clearRect(0, 0, 1, 1); cv.fillStyle = v; cv.fillRect(0, 0, 1, 1); return [...cv.getImageData(0, 0, 1, 1).data].slice(0, 3); };
        const L = (v) => { const [a, g, d] = rgb(v).map((x) => { x /= 255; return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; }); return 0.2126 * a + 0.7152 * g + 0.0722 * d; };
        const z = document.querySelector("#aide-urgence"), f = L(getComputedStyle(z).backgroundColor);
        return [...z.querySelectorAll("h2, p, a")].map((e) => { const t = L(getComputedStyle(e).color); return (Math.max(t, f) + 0.05) / (Math.min(t, f) + 0.05); });
      });
    }
    if (process.argv[2]) await p.screenshot({ path: `${process.argv[2]}/${nom.replace(/ /g, "_")}.png` });
    out.o[nom] = r; await c.close();
  }
  console.log(JSON.stringify(out)); await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


@check("UR6 browser: seen without scrolling, first for an adult too, no sideways scroll, readable in light and dark")
def ur6(c: Ctx):
    node_ = shutil.which("node")
    if not c.browser or not node_ or c.db is None or not Path(c.db).is_file():
        return True, "skipped (run with --browser, node and the warehouse)"
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"], cwd=str(ROOT),
                           env={**os.environ, "SUPTRACKER_DB": str(c.db)})
    try:
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), 0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        r = nodefile.run([node_, "-e", BROWSER, f"http://127.0.0.1:{port}", os.environ.get("URGENCE_SHOTS", "")], capture_output=True, text=True, timeout=300, cwd=str(ROOT))
    finally:
        srv.terminate()
        srv.wait()
    if r.returncode:
        return False, r.stderr[-400:]
    m = json.loads(r.stdout.strip().splitlines()[-1])
    bad = [("errors", m["errs"][:2])] if m["errs"] else []
    for nom, x in m["o"].items():
        bas = x["haut"] - 64                          # the tab bar covers the last pixels of a phone
        if any(t is None or t["h"] < 43.5 or t["w"] < 43.5 for t in x["tel"]):
            bad.append((nom, "a number too small", x["tel"]))
        elif x["tel"][0]["y"] + x["tel"][0]["h"] > bas:
            bad.append((nom, "the 3114 is under the fold", round(x["tel"][0]["y"])))
        aires = [t for t in x["tel"] if t]
        if any(a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"] and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"]
               for i, a in enumerate(aires) for b in aires[i + 1:]):
            bad.append((nom, "two numbers under one finger", x["tel"]))
        if "doigt" in x and min(x["doigt"]) < 0.98:
            bad.append((nom, "a finger on the number does not reach it", [round(d, 2) for d in x["doigt"]]))
        if any(z is None or z["y"] < x["bloc"]["y"] + x["bloc"]["h"] for z in (x["fin"], x["adultes"], x["service"])):
            bad.append((nom, "something stands before the block"))
        if nom in ("adulte", "320 px sombre") and x["adultes"]["y"] > x["fin"]["y"]:
            bad.append((nom, "the adults' block no longer moves up: the case proves nothing"))
        if "police" in x and min(x["police"]) < 16:
            bad.append((nom, "a text under 16 px", x["police"]))
        if "scrollY" in x and (x["scrollY"] or x["large"] > x["larg"]):
            bad.append((nom, "scrolled", x["scrollY"], x["large"]))
        if "contraste" in x and min(x["contraste"]) < 4.5:
            bad.append((nom, "contrast", round(min(x["contraste"]), 2)))
    return not bad and len(m["o"]) == 7, f"{[(k, round(x['tel'][0]['y']) if x['tel'][0] else None) for k, x in m['o'].items()]}; problems {bad[:4]}"


MUTANTS = [
    ("UR3", "a wrong number", "py", '"appel": ("Appelez le ", "3114"', '"appel": ("Appelez le ", "3141"'),
    ("UR3", "a number that dials another", "py", ':{p}">{p}</a>', ':15">{p}</a>'),
    ("UR3", "the 114 called, by someone who cannot hear", "py", '"sms" if p == "114" else "tel"', '"tel"'),
    ("UR3", "every number written to, not called", "py", '"sms" if p == "114" else "tel"', '"sms"'),
    ("UR1", "the line on the 114 lost", "py", '<p>{_numeros(u["sourd"])}</p>', ""),
    ("UR1", "the emergency numbers' hours said to change", "py", "Sauf pour les numéros d'urgence, les horaires", "Les horaires"),
    ("UR5", "the 114 too small for a finger", "css", '.aide-urgence a[href^="tel:"], .aide-urgence a[href^="sms:"] {', '.aide-urgence a[href^="tel:"] {'),
    ("UR3", "no link to dial", "py", "if p.isdigit() else esc(p)", "if False else esc(p)"),
    ("UR3", "the 112 forgotten", "py", '"15", " ou le ", "112", "."', '"15", "."'),
    ("UR3", "an address that is not official", "py", '"url": "https://www.service-public.gouv.fr/particuliers/vosdroits/F33954"', '"url": "https://www.service-public.example/F33954"'),
    ("UR4", "the block lost", "py", "{urgence_html()}\n", ""),
    ("UR4", "the block under « Financer »", "py", [("{urgence_html()}\n", ""), ("{financer_html()}\n", "{financer_html()}\n{urgence_html()}\n")]),
    ("UR4", "the block after the adults' services", "py", [("{urgence_html()}\n", ""), ("{adultes_html()}\n", "{adultes_html()}\n{urgence_html()}\n")]),
    ("UR4", "the block after the introduction", "py", "</h1>\n{urgence_html()}", "</h1>\n<p>Bonjour</p>{urgence_html()}"),
    ("UR4", "no name for a screen reader", "py", ' aria-labelledby="aide-urgence-t"', ""),
    ("UR1", "« gratuit » lost", "py", "L'appel est gratuit, jour et nuit.", "Jour et nuit."),
    ("UR1", "a word changed in the question", "py", "ou vous vous inquiétez pour un proche ?", "ou un proche va mal ?"),
    ("UR1", "the day it was read, lost", "py", ", page lue le {URGENCE_LUE}.", "."),
    ("UR1", "words added before the number", "py", "</h2>'\n            f'<p class=\"aide-urgence-appel\">", "</h2><div>Respirez.</div>'\n            f'<p class=\"aide-urgence-appel\">"),
    ("UR1", "another name for the official page", "py", "les numéros d'urgence et d'écoute", "des conseils pour choisir"),
    ("UR4", "hidden from a screen reader", "py", '<section class="aide-urgence" id', '<section class="aide-urgence" aria-hidden="true" id'),
    ("UR5", "hidden on a small screen", "css", ".aide-urgence p { margin: 10px 0; }", ".aide-urgence p { margin: 10px 0; }\n  .aide-urgence { display: none; }"),
    ("UR5", "numbers a finger cannot press", "css", ".aide-urgence p { margin: 10px 0; }", ".aide-urgence p { margin: 10px 0; pointer-events: none; }"),
    ("UR5", "small numbers", "css", "min-width: 44px; min-height: 44px; font-weight: 700; }\n.aide-urgence-appel", "font-weight: 700; }\n.aide-urgence-appel"),
    ("UR5", "the 114 without its keyboard frame", "css", ', .aide-urgence a[href^="sms:"]:focus-visible {', " {"),
    ("UR5", "no keyboard frame at all", "css", "{ outline-offset: -8px; }   /* the frame", "{ outline: none; outline-offset: -8px; }   /* the frame"),
    ("UR5", "the 114 in tiny letters", "css", ".aide-urgence p { margin: 10px 0; }", '.aide-urgence p { margin: 10px 0; }\n.aide-urgence a[href^="sms:"] { font-size: 6px; }'),
    ("UR1", "the 114 in small grey text", "py", '<p>{_numeros(u["sourd"])}</p>', '<p class="muted small">{_numeros(u["sourd"])}</p>'),
    ("UR5", "a fixed colour", "css", ".aide-urgence { border: 2px solid var(--accent);", ".aide-urgence { border: 2px solid #c00;"),
]


@check("UR7 mutation test: every seeded bug is caught by the check it targets")
def ur7(c: Ctx):
    par = {fn.check_name.split()[0]: fn for fn in CHECKS}
    missed = []
    for cid, nom, ou, *geste in MUTANTS:
        src = getattr(c, ou)
        paires = geste[0] if len(geste) == 1 else [tuple(geste)]          # one replacement, or a move (taken out here, put there)
        if any(src.count(a) != 1 for a, _b in paires):
            missed.append((nom, "anchor not found once"))
            continue
        for a, b in paires:
            src = src.replace(a, b)
        if par[cid](Ctx(**{ou: src}))[0]:
            missed.append((cid, nom))
    propre = [k for k in ("UR1", "UR2", "UR3", "UR4", "UR5") if not par[k](c)[0]]
    return not missed and not propre, f"{len(MUTANTS)} mutants; missed {missed}; red without a mutant {propre}"


def run(db: Path | None = None, browser: bool = False, checks: set | None = None) -> list[dict]:
    c, out = Ctx(db or ROOT / "data" / "suptracker.duckdb", browser), []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {str(e)[-400:]}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t, 1)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(a.db, a.browser, set(filter(None, a.checks.split(","))) or None)
    for r in res:
        print(("PASS" if r["ok"] else "FAIL"), r["check"], "—", r["detail"], f"({r['s']} s)")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
