"""Red team of the owner's rule 8 (2026-12-19, « Ok »): the three years of contributions that open the continuing-education
route into an IFSI are QUOTED from Parcoursup's own FAQ (no IFSI fiche writes them: 0 of 339 stored, 0 of 38 live fiches read on
2026-12-19), verbatim, with its link, on an IFSI page only. The site never writes the condition in its own words; until the FAQ's
page is read (parcoursup.gouv.fr refuses robots: the owner's saved copy in data/aides/depot/), nothing is shown and the audit says so.

    python scripts/redteam_regle8.py [--checks R81,R82]

  R81 the reading rule on hand-made FAQ texts: the one sentence naming three years AND a social protection scheme, verbatim;
      nothing from a page that only gives the length of the studies, a foreign subject or another duration
  R82 the module: the FAQ's URL is a waiting page (official host, listed for the fetcher); its absence is said in the audit; the
      sentence reaches an IFSI only, never another formation
  R83 the card in Node: the quote and its FAQ link only with a parcoursup.gouv.fr/faq source, escaped; nothing otherwise; the
      footer says the sentences come from the official pages
  R84 words: no page string writes the condition itself (« trois ans » / « 3 ans » with « cotis » outside the quote)
  R85 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from redteam_audit8j import node  # noqa: E402
from redteam_audit8k import body, code  # noqa: E402

CHECKS = []
PKG = ROOT / "suptracker"
STATIC = PKG / "static"
FAQ = "https://www.parcoursup.gouv.fr/faq/thematiques/fonctionnement-de-parcoursup/formuler-ses-voeux"
SENT = ("Les titulaires du diplôme d’État d’aide-soignant justifiant d’une durée minimum de trois ans de cotisation à un régime "
        "de protection sociale relèvent de la formation professionnelle continue et ne passent pas par Parcoursup.")
FAQ_TEXT = ("Formuler ses vœux | Parcoursup\nJe souhaite entrer en IFSI (soins infirmiers).\nJe suis aide-soignant en "
            "exercice.\n" + SENT + "\nLes dates sont fixées par votre région.\n")


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, **over):
        self.js = over.get("js", (STATIC / "app.js").read_text())
        self.aides = over.get("aides", (PKG / "aides.py").read_text())
        self.request = over.get("request", (ROOT / "data" / "aides" / "request.json").read_text())

    def mod(self):
        m = types.ModuleType("suptracker.aides_r8")
        m.__package__ = "suptracker"
        m.__file__ = str(PKG / "aides.py")
        sys.modules["suptracker.aides_r8"] = m
        exec(compile(self.aides, str(PKG / "aides.py"), "exec"), m.__dict__)  # noqa: S102
        return m


@check("R81 the reading rule: the one sentence with three years AND a social protection scheme, verbatim; nothing otherwise")
def r81(c: Ctx):
    ai, bad = c.mod(), []
    got = ai.r_ifsi_3ans(FAQ_TEXT, [])
    if not got or got.get("texte") != SENT or got.get("source") != FAQ:
        bad.append(("the FAQ's sentence", got))
    variants = {
        "digits": (FAQ_TEXT.replace("trois ans", "3 ans"), SENT.replace("trois ans", "3 ans")),
        "split lines": (FAQ_TEXT.replace("trois ans de cotisation", "trois ans\nde cotisation"), SENT),
    }
    for k, (t, want) in variants.items():
        g = ai.r_ifsi_3ans(t, [])
        if not g or g["texte"] != want:
            bad.append((k, g))
    nots = {
        "length of studies": "IFSI. La formation dure trois ans. Elle est en alternance.",
        "no protection sociale": "IFSI. Il faut trois ans d’expérience professionnelle dans les soins.",
        "another duration": "IFSI. Deux ans de cotisation à un régime de protection sociale suffisent.",
        "another subject": "Un BTS. Trois ans de cotisation à un régime de protection sociale ouvrent ce droit.",
        "word inside a word": "IFSI. Les septrois ansibles de protection sociale.",
    }
    for k, t in nots.items():
        g = ai.r_ifsi_3ans(t, [])
        if g is not None:
            bad.append(("read from " + k, g))
    return not bad, f"{len(variants) + len(nots) + 1} texts, {len(bad)} problems {bad[:3]}"


@check("R82 the module: a waiting official page, listed for the fetcher, absence said; the sentence reaches an IFSI only")
def r82(c: Ctx):
    ai, bad = c.mod(), []
    if ai.PAGES.get("ifsi_3ans") != FAQ or not FAQ.startswith("https://www.parcoursup.gouv.fr/"):
        bad.append("the FAQ's URL")
    if "ifsi_3ans" not in ai.EN_ATTENTE or "ifsi_3ans" not in ai.RULES:
        bad.append("not a waiting page with its rule")
    if FAQ not in json.loads(c.request).get("urls", []):
        bad.append("the fetcher does not ask for the FAQ page")
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        A = ai.read(d)
        if A.get("ifsi_3ans") is not None or f"ifsi_3ans: waiting ({ai.EN_ATTENTE['ifsi_3ans']})" not in A["audit"]:
            bad.append("an absent FAQ page is not said")
        (d / ai._file(FAQ)).write_text(FAQ_TEXT)
        A = ai.read(d)
        if not A.get("ifsi_3ans") or A["ifsi_3ans"]["texte"] != SENT:
            bad.append(("the saved FAQ page is not read", A.get("ifsi_3ans")))
        (d / ai._file(FAQ)).write_text("Formuler ses vœux. Une FAQ sans la phrase.\n")
        A = ai.read(d)
        if A.get("ifsi_3ans") is not None or "ifsi_3ans: the rule no longer matches the official page" not in A["audit"]:
            bad.append("a FAQ page without the sentence is not said")
    f = code(body(c.aides, "for_formation"))
    if 'out["ifsi_3ans"] = A.get("ifsi_3ans") if fili == "IFSI" else None' not in f:
        bad.append("the sentence is not limited to an IFSI")
    return not bad, f"{len(bad)} problems {bad[:3]}"


@check("R83 the card: the quote and its FAQ link only with a parcoursup.gouv.fr/faq source, escaped; nothing otherwise")
def r83(c: Ctx):
    fpc = {"texte": "Les professionnels relèvent de la formation professionnelle continue, hors Parcoursup.",
           "source": "https://www.parcoursup.gouv.fr/trouver-une-formation/x"}
    cases = {
        "ok": {"ifsi_fpc": fpc, "ifsi_3ans": {"texte": SENT, "source": FAQ}},
        "none": {"ifsi_fpc": fpc, "ifsi_3ans": None},
        "foreign": {"ifsi_fpc": fpc, "ifsi_3ans": {"texte": SENT, "source": "https://faq.example.com/"}},
        "notfaq": {"ifsi_fpc": fpc, "ifsi_3ans": {"texte": SENT, "source": "https://www.parcoursup.gouv.fr/autre"}},
        "hostile": {"ifsi_fpc": fpc, "ifsi_3ans": {"texte": "<img src=x onerror=alert(1)> trois ans", "source": FAQ}},
        "empty": {"ifsi_fpc": fpc, "ifsi_3ans": {"texte": "", "source": FAQ}},
        "nofpc": {"ifsi_fpc": None, "ifsi_3ans": {"texte": SENT, "source": FAQ}},
    }
    pre = """const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const IFSI_PTP = "x";"""
    out = node(c.js, ["ifsi3ansQuote", "ifsiFpcCard"], "Object.fromEntries(Object.entries(C).map(([k, a]) => [k, ifsiFpcCard(a)]))",
               pre + "\nconst C = " + json.dumps(cases) + ";")
    bad = []
    ok = out["ok"]
    if "ifsi-3ans" not in ok or SENT not in ok or f'href="{FAQ}"' not in ok or "FAQ officielle de Parcoursup" not in ok:
        bad.append("the quote or its link is missing")
    if "des pages officielles, qui font foi" not in ok:
        bad.append("the footer does not say the sentences come from the official pages")
    for k in ("none", "foreign", "notfaq", "empty"):
        if "ifsi-3ans" in out[k] or "FAQ officielle" in out[k]:
            bad.append(("a quote without a FAQ source", k))
    if "de la page officielle, qui fait foi" not in out["none"]:
        bad.append("the one-page footer changed without the quote")
    if "<img" in out["hostile"] or "&lt;img" not in out["hostile"]:
        bad.append("the quote is not escaped")
    if out["nofpc"]:
        bad.append("a card without the route's own sentence")
    return not bad, f"{len(cases)} cards, {len(bad)} problems {bad[:3]}"


@check("R84 words: the site never writes the condition in its own words")
def r84(c: Ctx):
    bad = []
    for src, txt in (("app.js", c.js), ("aides.py", c.aides)):
        for line in code(txt).splitlines():
            if re.search(r"(?i)\b(trois|3) ans\b", line) and re.search(r"(?i)cotis", line):
                bad.append((src, line.strip()[:80]))
    return not bad, f"{len(bad)} problems {bad[:3]}"


def mutants(c: Ctx):
    js, ai = c.js, c.aides

    def m(text, a, b):
        assert text.count(a) == 1, (a[:70], text.count(a))
        return text.replace(a, b)
    yield "R81", "any three years", {"aides": m(ai, 'if THREE_YEARS.search(s) and re.search(r"protection sociale", s, re.I) and', "if THREE_YEARS.search(s) and")}
    yield "R81", "any protection", {"aides": m(ai, 'if THREE_YEARS.search(s) and re.search(r"protection sociale", s, re.I) and', 'if re.search(r"protection sociale", s, re.I) and')}
    yield "R81", "no word bounds", {"aides": m(ai, 'THREE_YEARS = re.compile(r"\\b(?:trois|3) ans\\b", re.I)', 'THREE_YEARS = re.compile(r"(?:trois|3) ans", re.I)')}
    yield "R81", "any subject", {"aides": m(ai, ' and re.search(r"infirmi|IFSI|soins", flat, re.I):', ":")}
    yield "R81", "rewritten", {"aides": m(ai, 'return {"texte": s, "source": PAGES["ifsi_3ans"]}', 'return {"texte": s.replace("relèvent", "peuvent relever"), "source": PAGES["ifsi_3ans"]}')}
    yield "R82", "not waiting", {"aides": m(ai, '''              "ifsi_3ans": "parcoursup.gouv.fr refuse les robots : la phrase des trois ans attend la copie de la page de la FAQ",\n''', "")}
    yield "R82", "every formation", {"aides": m(ai, 'out["ifsi_3ans"] = A.get("ifsi_3ans") if fili == "IFSI" else None', 'out["ifsi_3ans"] = A.get("ifsi_3ans")')}
    yield "R82", "not fetched", {"request": c.request.replace('"' + FAQ + '",', "").replace('"' + FAQ + '"', '""')}
    yield "R83", "any source", {"js": m(js, '!/^https:\\/\\/www\\.parcoursup\\.gouv\\.fr\\/faq\\//.test(y.source || "")', "false")}
    yield "R83", "not escaped", {"js": m(js, "<blockquote class=\"small ifsi-3ans\">« ${esc(y.texte)} »</blockquote>", "<blockquote class=\"small ifsi-3ans\">« ${y.texte} »</blockquote>")}
    yield "R83", "quote dropped", {"js": m(js, "    ${trois}\n", "\n")}
    yield "R83", "footer unchanged", {"js": m(js, '${trois ? "des pages officielles, qui font foi" : "de la page officielle, qui fait foi"}', "de la page officielle, qui fait foi")}
    yield "R84", "condition typed", {"js": m(js, "const IFSI_PTP = ", 'const IFSI_TROIS = "Il faut trois ans de cotisation.";\nconst IFSI_PTP = ')}


@check("R85 mutation test: every seeded bug is caught by the check it targets")
def r85(c: Ctx):
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    missed, n = [], 0
    for chk, label, over in mutants(c):
        n += 1
        mc = Ctx(js=over.get("js", c.js), aides=over.get("aides", c.aides), request=over.get("request", c.request))
        try:
            ok, _ = by[chk](mc)
        except Exception:  # noqa: BLE001  (a crash is a catch)
            ok = False
        if ok:
            missed.append((chk, label))
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(checks: set | None = None) -> list[dict]:
    c = Ctx()
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t0 = time.time()
        try:
            ok, detail = fn(c)
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"error {type(exc).__name__}: {exc}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t0, 1)})
        print(f"{'PASS' if ok else 'FAIL'} {fn.check_name} — {detail} ({out[-1]['s']} s)", flush=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--checks", default="")
    a = ap.parse_args()
    res = run({x for x in a.checks.split(",") if x} or None)
    sys.exit(0 if all(r["ok"] for r in res) else 1)
