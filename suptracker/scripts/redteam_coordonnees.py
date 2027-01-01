"""Red team of the contacts rule (owner, 2026-12-18: « récolter les emails et numéros de téléphone quand ceux-ci sont
accessibles publiquement, partout sur le site », click to call, click to e-mail with a pre-filled text; the owner chose « Tous
les contacts » after being told that the repository is public and that some addresses name a person).

    python scripts/redteam_coordonnees.py [--real] [--browser]

  CO1 the rule (suptracker/coordonnees.py): every contact kept as printed; a contact in RETIRES (its owner asked for its
      removal) masked with its own words (RETIRE_MASK, never an older reader's mask, which marks a text to read again), in a
      string, a list, a dict; a phone in any printed form (« 06 12 34 56 78 », « +33 6 12 34 56 78 », « 0612345678 ») and an
      address in any case; figures, dates, codes untouched
  CO2 every reader goes through the rule: the fiche reader, the jury reports' harvest and build, the open days, the ranking
      criteria, the shared fiche-text reader of the build; one pattern for all (the same objects)
  CO3 the page's linkifier (Node): its patterns find exactly what the Python patterns find on crafted texts (accents, a trailing
      dot, a phone inside a longer number, a date, a postal code, a code); tel: in the international form; mailto: with a subject
      and a text naming the page's title, encoded
  CO4 browser (--browser / --real): a page with the linkifier: addresses and phones become links (tel:, mailto: with the
      prefilled subject and text), inside a link, a button, a field, code or the student's own text nothing changes, a block
      added later is linked too (the router renders after load), no JS error, the link wraps on a phone (no horizontal scroll)
  CO5 mutation test of CO1-CO3 (mutants built in memory)
  CO6 wiring and docs: README section, the memory's rule, test file and its CI duration, nightly browser suite
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
import nodefile  # noqa: E402  lot 1, PR 9: Node programs through a file

CHECKS = []
STATIC = ROOT / "suptracker" / "static"


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def load(path: Path, name: str, src: str, package: str | None = None):
    m = types.ModuleType(name)
    m.__file__ = str(path)
    if package:
        m.__package__ = package
    exec(compile(src, str(path), "exec"), m.__dict__)
    return m


class Ctx:
    def __init__(self, real: bool = False, browser: bool = False):
        self.real, self.browser = real, browser
        self.src = {"co": (ROOT / "suptracker" / "coordonnees.py").read_text(encoding="utf-8")}
        self.js = (STATIC / "app.js").read_text(encoding="utf-8")
        self.files = {k: (ROOT / p).read_text(encoding="utf-8") for k, p in (
            ("fp", "scripts/fiche_parse.py"), ("rh", "scripts/rapports_harvest.py"), ("rp", "suptracker/rapports.py"),
            ("jpo", "suptracker/jpo.py"), ("cc", "scripts/criteres_classement.py"), ("gr", "suptracker/grilles.py"),
            ("ha", "suptracker/handicap.py"))}

    def co(self):
        return load(ROOT / "suptracker" / "coordonnees.py", "suptracker.coordonnees_co", self.src["co"], package="suptracker")


# ------------------------------------------------------------------ CO1 the rule
@check("CO1 rule: contacts kept as printed, a removed one masked with its own words everywhere in a value; figures untouched")
def co1(c: Ctx):
    co, bad = c.co(), []
    t = "Écrire à Jeanne.Martin@Univ-Exemple.fr ou appeler le 06 12 34 56 78, +33 6 12 34 56 78 ou 0612345678 ; le 06/02/2027, 75013"
    if co.garde(t) != t:
        bad.append(f"a printed contact changed: {co.garde(t)}")
    r = frozenset({"jeanne.martin@univ-exemple.fr", "0612345678"})
    m = co.garde(t, r)
    if "Martin@" in m or "12 34 56 78" in m or "0612345678" in m:
        bad.append(f"a removed contact kept: {m}")
    if m.count(co.RETIRE_MASK) != 4 or "06/02/2027" not in m or "75013" not in m:
        bad.append(f"removal: {m}")
    if co.RETIRE_MASK in ("[adresse sur la fiche Parcoursup]", "[numéro sur la fiche Parcoursup]", "[adresse masquée]"):
        bad.append("the removal mask is an older reader's mask (those texts are read again)")
    other = "autre@univ-exemple.fr 05 61 55 66 77"
    if co.garde(other, r) != other:
        bad.append("a contact not removed is masked")
    deep = co.garde({"a": [t, None, 3], "b": {"c": t}}, r)
    if "Martin@" in json.dumps(deep, ensure_ascii=False) or deep["a"][1:] != [None, 3]:
        bad.append(f"inside a list or a dict: {deep}")
    if co.garde(None, r) is not None or co.garde(12, r) != 12:
        bad.append("a non-text value changed")
    if any(not re.fullmatch(r"h:[0-9a-f]{64}", x) for x in co.RETIRES):      # audit 11, PR 7: never a contact in clear
        bad.append("RETIRES holds something else than keyed digests")
    if co.RETIRES and "Retrait de coordonnées" not in (ROOT / "README.md").read_text(encoding="utf-8"):
        bad.append(f"RETIRES holds {len(co.RETIRES)} contact(s): log each removal in the README")
    return not bad, f"kept, removed (4 forms), nested, other contacts; {bad[:3]}"


# ------------------------------------------------------------------ CO2 every reader
@check("CO2 readers: fiches, reports (harvest and build), open days, ranking criteria, fiche texts at build go through the rule")
def co2(c: Ctx):
    bad = []
    f = c.files
    need = {"fp": ("from suptracker import coordonnees as CO", "EMAIL, PHONE = CO.EMAIL, CO.PHONE", "return CO.garde(s)"),
            "rh": ("return FP.CO.garde(v)",),
            "rp": ("from . import coordonnees as CO", "CONTACT_EMAIL, CONTACT_PHONE = CO.EMAIL, CO.PHONE", "return CO.garde(v)"),
            "jpo": ("return CO.garde(text)",),
            "cc": ("FP.mask(",),
            "gr": ("CO.garde(r[\"texte\"])",),
            "ha": ("CO.garde((v or \"\").strip())",)}
    for k, words in need.items():
        for w in words:
            if w not in f[k]:
                bad.append(f"{k}: {w!r} missing")
    from suptracker import coordonnees as CO
    import fiche_parse as FP
    from suptracker import rapports as RP
    if FP.EMAIL is not CO.EMAIL or FP.PHONE is not CO.PHONE or RP.CONTACT_EMAIL is not CO.EMAIL:
        bad.append("a reader has its own pattern")
    old = CO.RETIRES
    CO.RETIRES = frozenset({"x@y.fr"})
    try:
        from suptracker import jpo as JP
        got = [FP.mask("a x@y.fr"), RP.mask_contacts("a x@y.fr"), JP.mask("a x@y.fr")]
    finally:
        CO.RETIRES = old
    if any("x@y.fr" in g for g in got):
        bad.append(f"a reader keeps a removed contact: {got}")
    return not bad, f"{len(need)} readers; {bad[:4]}"


# ------------------------------------------------------------------ CO3 the page's linkifier (Node)
def linkifier(js: str) -> str:
    a = js.index("const CT_RE")
    b = js.index("contactLinks(document.body);", a)
    return js[a:b + len("contactLinks(document.body);")]


TEXTS = ["écrire à jeanne.martin@univ-exemple.fr.", "Tél. 05 61 55 66 77 ou +33 6 12 34 56 78 / 0612345678",
         "élève.été@lycée-éxemple.fr", "le 06/02/2027 à 14h, 75013 Paris, code 0912408Y, 1 234 567 places",
         "n° 12345678901 et 061234567890", "contact : scolarite@univ.fr ; 03.20.54.32.32", "rien à voir 2026",
         "réf. 90612345678 et 4+33612345678, puis 06 12 34 56 78 07 12 34 56 78"]
PY_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PY_PHONE = re.compile(r"(?<!\d)(?:\+33\s?|0)[1-9](?:[\s.-]?\d{2}){4}(?!\d)")

NODE = r"""
const src = require('fs').readFileSync(process.argv[2], 'utf8');
const doc = { title: '', querySelector: () => ({ textContent: 'Lycée Y', dataset: { title: '  BTS  Management  commercial & co  ' } }) };
const f = new Function('document', 'NodeFilter', 'MutationObserver', src.replace(/new MutationObserver[\s\S]*$/, '') +
  '; return { ctTrouve, ctTel, ctMailto };');
const { ctTrouve, ctTel, ctMailto } = f(doc, {}, function () {});
const texts = JSON.parse(process.argv[3]);
const found = texts.map((t) => ctTrouve(t).map((m) => m[0]));
console.log(JSON.stringify({ found, tel: ['05 61 55 66 77', '+33 6 12 34 56 78', '0612345678', '03.20.54.32.32'].map(ctTel),
  mail: ctMailto('a@b.fr') }));
"""


def node_run(js: str):
    exe = shutil.which("node")
    if not exe:
        return None
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "ct.js"
        p.write_text(linkifier(js), encoding="utf-8")
        prog = Path(d) / "run.js"
        prog.write_text(NODE, encoding="utf-8")
        r = subprocess.run([exe, str(prog), str(p), json.dumps(TEXTS)], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


@check("CO3 linkifier (Node): finds what the Python patterns find; tel: international; mailto: subject and text naming the page")
def co3(c: Ctx):
    try:
        out = node_run(c.js)
    except (ValueError, RuntimeError) as e:
        return False, f"the linkifier does not run: {e}"
    if out is None:
        return True, "skipped (node not installed)"
    bad = []
    for t, got in zip(TEXTS, out["found"]):
        want = sorted([m.start(), m.group(0)] for m in list(PY_EMAIL.finditer(t)) + list(PY_PHONE.finditer(t)))
        if got != [w[1] for w in want]:
            bad.append(f"{t!r}: page {got} != python {[w[1] for w in want]}")
    if out["tel"] != ["tel:+33561556677", "tel:+33612345678", "tel:+33612345678", "tel:+33320543232"]:
        bad.append(f"tel {out['tel']}")
    m = out["mail"]
    from urllib.parse import parse_qs, urlsplit
    q = parse_qs(urlsplit(m).query)
    subj, body = (q.get("subject") or [""])[0], (q.get("body") or [""])[0]
    if not m.startswith("mailto:a@b.fr?") or subj != "Question sur « BTS Management commercial & co »" \
            or "« BTS Management commercial & co »" not in body or not body.startswith("Bonjour,") or "Cordialement" not in body:
        bad.append(f"mailto {m[:200]}")
    if re.search(r"\b(tu|ton|ta|tes|toi)\b", body, re.I):
        bad.append("the pre-filled text says « tu »")
    if "&" in m.split("&body=")[0].split("subject=")[1]:
        bad.append("the subject is not encoded")
    return not bad, f"{len(TEXTS)} texts, 4 phones, 1 mailto; {bad[:3]}"


# ------------------------------------------------------------------ CO4 browser
BROWSER = r"""
const { chromium } = require('playwright');
const src = require('fs').readFileSync(process.argv[2], 'utf8');
(async () => {
  const b = await chromium.launch();
  const out = {};
  for (const [name, vp] of [['desktop', { width: 1200, height: 800 }], ['phone', { width: 360, height: 740 }]]) {
    const p = await b.newPage({ viewport: vp });
    const errors = [];
    p.on('pageerror', (e) => errors.push(e.message));
    await p.setContent(`<!doctype html><html><body><div id="view"><h1 data-title="Licence Droit · Université X">Université X</h1>
      <p id="t1">Écrire à jeanne.martin.tres-longue-adresse@universite-exemple-de-tres-loin.fr ou appeler le 05 61 55 66 77.</p>
      <p id="t2">Le 06/02/2027, 75013 Paris, 1 234 places, code 0912408Y.</p>
      <a id="t3" href="https://x.fr">deja@lien.fr</a><button id="t4">06 12 34 56 78</button>
      <input id="t5" value="moi@eleve.fr"><textarea id="t6">moi@eleve.fr</textarea><code id="t7">code@x.fr</code>
      <div id="t8" data-ct-non>note@eleve.fr</div></div></body></html>`);
    await p.addScriptTag({ content: src });
    await p.evaluate(() => { const d = document.createElement('p'); d.id = 't9'; d.textContent = 'Plus tard : 03 20 54 32 32'; document.getElementById('view').appendChild(d); });
    await p.waitForTimeout(100);
    out[name] = await p.evaluate(() => {
      const links = (id) => [...document.querySelectorAll(`#${id} a.ct-link`)].map((a) => [a.textContent, a.getAttribute('href'), a.getAttribute('aria-label')]);
      return { t1: links('t1'), t2: links('t2'), t3: document.getElementById('t3').innerHTML, t4: document.getElementById('t4').innerHTML,
        t5: document.getElementById('t5').value, t6: document.getElementById('t6').value, t7: document.getElementById('t7').innerHTML,
        t8: document.getElementById('t8').innerHTML, t9: links('t9'), scroll: document.documentElement.scrollWidth > window.innerWidth };
    });
    out[name].errors = errors;
    await p.close();
  }
  await b.close();
  console.log(JSON.stringify(out));
})().catch((e) => { console.error(e.message); process.exit(1); });
"""


@check("CO4 browser: links made in the page (tel:, mailto: pre-filled), nothing inside a link, button, field or code; later blocks; no error")
def co4(c: Ctx):
    if not c.browser:
        return True, "skipped (run with --browser or --real)"
    exe = shutil.which("node")
    probe = nodefile.run([exe, "-e", "require('playwright')"], capture_output=True, text=True) if exe else None
    if not exe or probe.returncode:
        return True, "skipped (node or playwright not installed)"
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "ct.js"
        src.write_text(linkifier(c.js), encoding="utf-8")
        prog = ROOT / ".coordonnees_probe.js"
        prog.write_text(BROWSER, encoding="utf-8")
        try:
            r = subprocess.run([exe, str(prog), str(src)], capture_output=True, text=True, timeout=300, cwd=str(ROOT))
        finally:
            prog.unlink(missing_ok=True)
    if r.returncode:
        return False, r.stderr[-800:]
    d = json.loads(r.stdout)
    bad = []
    for name, o in d.items():
        t1 = o["t1"]
        if len(t1) != 2 or not t1[0][1].startswith("mailto:jeanne.martin.tres-longue-adresse@universite-exemple-de-tres-loin.fr?subject=") \
                or "Licence%20Droit%20%C2%B7%20Universit%C3%A9%20X" not in t1[0][1] or t1[1][1] != "tel:+33561556677" or not t1[1][2].startswith("Appeler"):
            bad.append(f"{name}: links {t1}")
        if o["t2"]:
            bad.append(f"{name}: a date, a postal code or a code made a link {o['t2']}")
        if "ct-link" in o["t3"] + o["t4"] + o["t7"] + o["t8"] or o["t5"] != "moi@eleve.fr" or o["t6"] != "moi@eleve.fr":
            bad.append(f"{name}: a link, a button, a field, code or a marked block changed")
        if [x[1] for x in o["t9"]] != ["tel:+33320543232"]:
            bad.append(f"{name}: a block added later not linked {o['t9']}")
        if o["errors"]:
            bad.append(f"{name}: JS errors {o['errors'][:2]}")
        if o["scroll"]:
            bad.append(f"{name}: horizontal scroll")
    return not bad, f"desktop and phone; {bad[:3]}"


# ------------------------------------------------------------------ CO5 mutation test
MUTANTS = [
    ("co", "removed contacts kept", "        if not r:\n            return v", "        return v", "CO1"),
    ("co", "case of an address", "return c.lower() if \"@\" in c else norm_phone(c)", "return c if \"@\" in c else norm_phone(c)", "CO1"),
    ("co", "phone forms", "return c.lower() if \"@\" in c else norm_phone(c)", "return c.lower() if \"@\" in c else c", "CO1"),
    ("co", "international form", 'return "0" + d[2:] if d.startswith("33") and len(d) == 11 else d', "return d", "CO1"),
    ("co", "lists left alone", "        return [garde(x, r) for x in v]", "        return v", "CO1"),
    ("co", "dicts left alone", "        return {k: garde(x, r) for k, x in v.items()}", "        return v", "CO1"),
    ("co", "every address masked", "EMAIL.sub(lambda m: RETIRE_MASK if _dedans(m.group(0), r) else m.group(0), v)", "EMAIL.sub(RETIRE_MASK, v)", "CO1"),
    ("co", "old mask reused", 'RETIRE_MASK = "[coordonnée retirée à la demande de son titulaire]"', 'RETIRE_MASK = "[adresse masquée]"', "CO1"),
    ("js", "phone pattern too wide", r"((?:\+33\s?|0)[1-9](?:[\s.-]?\d{2}){4}(?!\d))", r"((?:\+33\s?|0)[1-9](?:[\s.-]?\d{2}){4})", "CO3"),
    ("js", "a phone right after a digit", "if (m[2] && /\\d/.test(v.charAt(m.index - 1)))", "if (false)", "CO3"),
    ("js", "address without accents", r"([\p{L}\p{N}_.+-]+@[\p{L}\p{N}_-]+(?:\.[\p{L}\p{N}_-]+)+)", r"([A-Za-z0-9_.+-]+@[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)+)", "CO3"),
    ("js", "national tel form", 'return `tel:+33${d.startsWith("33") ? d.slice(2) : d.slice(1)}`;', "return `tel:${d}`;", "CO3"),
    ("js", "subject not encoded", "?subject=${encodeURIComponent(subject)}", "?subject=${subject}", "CO3"),
    ("js", "no page title", 'const subject = t ? `Question sur « ${t} »` : "Question sur votre formation";', 'const subject = "Question";', "CO3"),
    ("js", "header's text, not the formation", "(h.dataset.title || h.textContent).replace(/\\s+/g, \" \").trim().slice(0, 140)",
     "(h.textContent).replace(/\\s+/g, \" \").trim().slice(0, 140)", "CO3"),
    ("js", "tutoiement", "Je m'intéresse ${t ?", "Je m'intéresse et tu ${t ?", "CO3"),
]


@check("CO5 mutation test: every seeded rule and linkifier bug is caught")
def co5(c: Ctx):
    base = [fn.check_name.split()[0] for fn in CHECKS[:3] if not fn(c)[0]]
    if base:
        return False, f"the unmutated code fails {base}: mutants not counted"
    if shutil.which("node") is None:
        return True, "skipped (node not installed)"
    missed, caught = [], 0
    for kind, name, old, new, target in MUTANTS:
        m = Ctx.__new__(Ctx)
        m.__dict__.update(c.__dict__)
        if kind == "co":
            if old not in c.src["co"]:
                missed.append(f"{name} (anchor gone)")
                continue
            m.src = {"co": c.src["co"].replace(old, new, 1)}
        else:
            if old not in c.js:
                missed.append(f"{name} (anchor gone)")
                continue
            m.js = c.js.replace(old, new, 1)
        fn = next(f for f in CHECKS if f.check_name.startswith(target + " "))
        try:
            ok = fn(m)[0]
        except Exception:  # noqa: BLE001  a crash is a catch
            ok = False
        caught += not ok
        if ok:
            missed.append(name)
    return not missed, f"{caught}/{len(MUTANTS)} caught; missed {missed}"


# ------------------------------------------------------------------ CO6 wiring
@check("CO6 wiring: README section, the memory's rule, test file, CI duration, nightly browser suite")
def co6(c: Ctx):
    bad = []
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    if "redteam_coordonnees.py" not in readme or "coordonnees.py" not in readme:
        bad.append("README")
    mem = memoire.texte()
    if "redteam_coordonnees.py" not in mem or "RETIRES" not in mem:
        bad.append("memory")
    if not (ROOT / "tests" / "test_coordonnees.py").exists():
        bad.append("test file")
    if "tests/test_coordonnees.py" not in json.loads((ROOT / "tests" / "durations.json").read_text()):
        bad.append("durations.json")
    import browser_nightly as BN
    if BN.SUITE.get("coordonnees") != ("CO4",):
        bad.append("nightly browser suite")
    if ".ct-link" not in (STATIC / "style.css").read_text(encoding="utf-8"):
        bad.append("the link's wrapping rule")
    return not bad, f"{bad}"


def run(real: bool = False, browser: bool = False, checks: set | None = None) -> list[dict]:
    c = Ctx(real, browser)
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t0 = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"crashed: {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail, "s": round(time.time() - t0, 1)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))   # the nightly passes it; nothing here reads it
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(a.real, a.browser or a.real, set(a.checks.split(",")) - {""} or None)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + f" ({r['s']} s)\n       " + str(r["detail"])[:1500])
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
