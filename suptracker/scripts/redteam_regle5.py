"""Red team of the owner's rule 5 (2026-12-19, « Oui »): the average travels in the shared link of a list ONLY when the student
ticks « Joindre aussi ma moyenne », which needs « Joindre mon profil » ticked too. The reader reads it through validMoyenne (an
unreadable one is dropped and said) and reads the zones with it, in the browser: the average still never reaches the server.
The académie, the town and the lycée never travel. Outside terminale no average travels (no zone is read there).

    python scripts/redteam_regle5.py [--checks R51,R52]

  R51 round trip in Node: shareLink then shareProfile, on hand-made profiles and hostile links
  R52 Mes vœux's share card: the second box only with a stored average and never outside terminale; it is disabled and unticked
      while the profile box is not ticked; the link follows both boxes
  R53 the one-page list: the QR code and « Copier le lien » carry the average only with both boxes; the printed caption says what
      the code carries in its three states
  R54 the words: the shared list says whether the average was joined, unreadable or absent; the parents' page, the guide, the
      in-page privacy summary and the privacy page say it travels only when ticked; no « ne voyage jamais » promise is left
  R55 the server never gets the average: the shared list reads with vxQuery (the band only) and voeuxLocal (in the browser)
  R56 mutation test: every seeded bug is caught by the check it targets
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

from redteam_audit8j import node  # noqa: E402
from redteam_audit8k import body, code  # noqa: E402

CHECKS = []
PKG = ROOT / "suptracker"
STATIC = PKG / "static"

# the values the page gets at run time: the vocabulary, the location, the stored profile
PRE = """const JV = { specialties: [{ code: "maths" }, { code: "pc" }, { code: "ses" }],
  voies: { bt: [{ code: "STI2D", label: "STI2D" }], bp: [{ code: "MELEC", label: "Métiers de l'électricité" }] } };
const location = { origin: "https://x.example", pathname: "/" };
const voeuxApp = { get: () => [] }, partageAppHtml = () => "";   // audit 10, PR 7: the apprenticeship vœux left out of the link (PV9)
const voeux = { MAX: 10 };
let STORED = null;
const store = { get: (k, d) => k === "profile" ? STORED : d };
const esc = (s) => String(s);
const vxLastRows = [], filetSiSecteur = () => false;   // 2026-12-26: the « Accès très ouvert » note, red team ouvert
"""
NAMES = ["MENTION_CODES", "BANDS", "validMoyenne", "bandOf", "vxProfile", "isReo", "SHARE_KEYS", "SHARE_VAL_MAX", "shareCodes",
         "shareProfile", "shareLink"]


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, **over):
        self.js = over.get("js", (STATIC / "app.js").read_text())
        self.legal = over.get("legal", (PKG / "legal.py").read_text())


def _q(link: str) -> dict:
    tail = link.split("#/liste/", 1)[1]
    parts = tail.split("/", 1)
    return dict(x.split("=", 1) for x in parts[1].split("&")) if len(parts) > 1 and parts[1] else {}


@check("R51 round trip: the average travels only when asked, valid, in terminale; the reader keeps only a valid one")
def r51(c: Ctx):
    bg = {"serie": "bg", "spe1": "maths", "spe2": "pc", "mention": "b", "moyenne": 13.47, "academie": "A12", "ville": "Lyon", "lycee": "X"}
    cases = {
        "off": ("shareLink(['1','2'], vxProfile(" + json.dumps(bg) + "), false)"),
        "on": ("shareLink(['1','2'], vxProfile(" + json.dumps(bg) + "), true)"),
        "undef": ("shareLink(['1','2'], vxProfile(" + json.dumps(bg) + "))"),
        "noavg": ("shareLink(['1'], vxProfile({serie: 'bt', mention: 'ab', voie: 'STI2D'}), true)"),
        "reo": ("shareLink(['1'], vxProfile({statut: 'reorientation', moyenne: 14}), true)"),
        "noprof": ("shareLink(['1'], null, true)"),
        "bt": ("shareLink(['1'], vxProfile({serie: 'bt', mention: 'ab', voie: 'STI2D', moyenne: 12.04}), true)"),
    }
    reads = {
        "ok": "shareProfile('s=bg&a=maths&b=pc&m=b&y=13.5')",
        "comma": "shareProfile('s=bg&a=maths&b=pc&m=b&y=12,5')",
        "high": "shareProfile('s=bg&a=maths&b=pc&m=b&y=25')",
        "low": "shareProfile('s=bg&a=maths&b=pc&m=b&y=7')",
        "word": "shareProfile('s=bg&a=maths&b=pc&m=b&y=abc')",
        "none": "shareProfile('s=bg&a=maths&b=pc&m=b')",
        "nomention": "shareProfile('s=bg&a=maths&b=pc&y=13')",
        "reo": "shareProfile('t=r&y=14')",
    }
    expr = "{" + ",".join(f"{k}: {v}" for k, v in cases.items()) + ",r: {" + ",".join(f"{k}: {v}" for k, v in reads.items()) + "}}"
    out = node(c.js, NAMES, expr, PRE)
    bad = []
    if "y" in _q(out["off"]) or "y" in _q(out["undef"]):
        bad.append("the average travels without the box")
    if _q(out["on"]).get("y") != "13.5":
        bad.append(("the ticked average", _q(out["on"])))
    if "y" in _q(out["noavg"]) or "y" in _q(out["reo"]) or out["noprof"] != "https://x.example/#/liste/1":
        bad.append(("an average without one, outside terminale or without a profile", out["noavg"], out["reo"], out["noprof"]))
    if _q(out["bt"]).get("y") != "12":
        bad.append(("a bac techno average", out["bt"]))
    for k in ("on", "off", "bt"):
        q = _q(out[k])
        if set(q) - {"s", "a", "b", "m", "v", "y"}:
            bad.append(("a key beyond the profile and the average", k, sorted(q)))
        if re.search(r"A12|Lyon|lycee|academie", out[k]):
            bad.append(("the académie, the town or the lycée travel", k))
    r = out["r"]
    if not r["ok"] or r["ok"]["moyenne"] != 13.5 or r["ok"]["mention"] != "ab":
        bad.append(("the reader's average (and its band)", r["ok"]))
    if not r["comma"] or r["comma"]["moyenne"] != 12.5:
        bad.append(("a comma average", r["comma"]))
    for k in ("high", "low", "word", "none"):
        if not r[k] or r[k]["moyenne"] is not None or r[k]["mention"] != "b":
            bad.append(("an unreadable or absent average is kept, or drops the profile", k, r[k]))
    if r["nomention"] is not None:
        bad.append("a link without a mention gives a profile")
    if not r["reo"] or r["reo"].get("moyenne") not in (None,) or r["reo"]["statut"] != "reorientation":
        bad.append(("outside terminale", r["reo"]))
    return not bad, f"{len(cases) + len(reads)} links, {len(bad)} problems {bad[:4]}"


@check("R52 Mes vœux's share card: the second box only with an average, disabled until the profile box, the link follows both")
def r52(c: Ctx):
    names = NAMES + ["shareCard"]
    prof = {"serie": "bg", "spe1": "maths", "spe2": "pc", "mention": "b", "moyenne": 14.2}
    out = node(c.js, names, """{
      avg: (STORED = P, shareCard(["1"], true)), noprof: (STORED = P, shareCard(["1"], false)),
      none: (STORED = { ...P, moyenne: null }, shareCard(["1"], true)), reo: (STORED = { statut: "reorientation", moyenne: 14 }, shareCard(["1"], true)) }""",
               PRE + "const P = " + json.dumps(prof) + ";")
    bad = []
    if 'id="share-moy" disabled' not in out["avg"]:
        bad.append("no disabled second box with an average")
    for k in ("noprof", "none", "reo"):
        if "share-moy" in out[k]:
            bad.append(("a second box without a profile box, an average or in terminale", k))
    if "votre moyenne si vous cochez aussi la seconde" not in out["avg"] or "jamais l'académie ni le lycée" not in out["avg"]:
        bad.append("the card does not say what the link carries")
    b = code(body(c.js, "bindShare"))
    for need in ('const mbox = document.getElementById("share-moy");', "mbox.disabled = !(box && box.checked); if (mbox.disabled) mbox.checked = false;",
                 "url.value = shareLink(ids, box && box.checked ? prof : null, !!(mbox && mbox.checked));", "if (mbox) mbox.onchange = refresh;"):
        if need not in b:
            bad.append(("bindShare", need[:50]))
    # the refresh order: the second box is disabled BEFORE the link is built
    if b.find("mbox.disabled = ") > b.find("url.value = shareLink("):
        bad.append("the link is built before the second box is reset")
    return not bad, f"{len(bad)} problems {bad[:4]}"


@check("R53 the one-page list: the QR code and the copied link carry the average only with both boxes; the caption follows")
def r53(c: Ctx):
    v = code(body(c.js, "viewUnePage"))
    bad = []
    for need in ("${moy ? '<label class=\"small no-print\"><input type=\"checkbox\" id=\"up-pmoy\" disabled> Joindre aussi ma moyenne au QR code</label>' : \"\"}",
                 "if (pm) { pm.disabled = !(pb && pb.checked); if (pm.disabled) pm.checked = false; }",
                 "const withAvg = !!(pm && pm.checked);",
                 "shareLink(ids, pb && pb.checked ? prof : reo ? prof : null, withAvg)",
                 "shareLink(ids, reo || (pb && pb.checked) ? prof : null, !!(pm && pm.checked && pb && pb.checked))",
                 "if (pmb) pmb.onchange = drawQr;",
                 'withAvg ? "Scannez : la liste, votre profil et votre moyenne." : pb && pb.checked ? "Scannez : la liste et votre profil, sans votre moyenne." : "Scannez : la liste, sans votre profil."'):
        if need not in v:
            bad.append(need[:60])
    if "votre moyenne seulement si vous cochez aussi la seconde" not in v:
        bad.append("the one-page sentence beside the QR code")
    # moy is false outside terminale: the second box never shows there
    if "moy = !reo && validMoyenne(prof.moyenne) !== null" not in v:
        bad.append("the one-page average box outside terminale")
    return not bad, f"{len(bad)} problems {bad[:4]}"


@check("R54 the words: the shared list says what it read; the parents' page, guide and privacy say the average travels only when ticked")
def r54(c: Ctx):
    js, bad = c.js, []
    v = code(body(js, "viewListe"))
    for need in ("L'élève a joint sa moyenne : les zones sont lues avec elle.",
                 "new URLSearchParams(rawProfile).get(\"y\") ? \" La moyenne du lien n'a pas pu être lue : les zones sont lues avec la mention seule",
                 "L'élève n'a pas joint sa moyenne : les zones sont lues avec la mention seule et peuvent donc différer de celles de sa liste.",
                 # 2026-12-26: the link never carries the académie, so « comme dans sa liste » was not always true
                 "Son académie n'est pas dans le lien : une licence « Accès très ouvert » dans sa liste peut se lire autrement ici."):
        if need not in v:
            bad.append(("the shared list", need[:50]))
    if "Sa moyenne n'y est que s'il a coché la case « Joindre aussi ma moyenne »" not in js:
        bad.append("the parents' page")
    if "votre profil si vous cochez la case, et votre moyenne si vous le choisissez aussi." not in js:
        bad.append("the guide's step")
    if "le lien de partage de la liste, seulement si l'élève coche « Joindre aussi ma moyenne »" not in js:
        bad.append("the in-page privacy summary")
    if "votre moyenne seulement si vous cochez aussi « Joindre aussi ma moyenne »" not in c.legal \
            or "la page qui l'ouvre garde la moyenne dans le navigateur" not in c.legal:
        bad.append("the privacy page")
    for src, txt in (("app.js", js), ("legal.py", c.legal)):
        for old in ("ne voyage jamais", "le lien ne contient jamais la moyenne", "jamais votre moyenne\"", "jamais la moyenne, l'académie"):
            if old in code(txt):
                bad.append((src, "old promise left", old))
    for s in re.findall(r"Joindre aussi ma moyenne[^<`\"]*", js):
        if re.search(r"\btu\b|\bton\b|\bta\b|\btes\b", s):
            bad.append(("tutoiement", s[:40]))
    return not bad, f"{len(bad)} problems {bad[:4]}"


@check("R55 the server never gets the average: the shared list reads the band (vxQuery) and the zones in the browser (voeuxLocal)")
def r55(c: Ctx):
    v, q, bad = code(body(c.js, "viewListe")), code(body(c.js, "vxQuery")), []
    if "voeuxLocal(await api(`/api/voeux?${vxQuery(ids, prof)}`), prof)" not in v:
        bad.append("the shared list does not read through vxQuery + voeuxLocal")
    if "moyenne" in q or "mentionParams(" not in q:
        bad.append("vxQuery may send the average")
    if "moyenne" in code(body(c.js, "mentionParams")):
        bad.append("mentionParams may send the average")
    if re.search(r"api\([^)]*moyenne", v):
        bad.append("the shared list sends the average")
    return not bad, f"{len(bad)} problems {bad[:4]}"


def mutants(c: Ctx):
    js, lg = c.js, c.legal

    def m(text, a, b):
        assert text.count(a) == 1, (a[:70], text.count(a))
        return text.replace(a, b)
    yield "R51", "average always", {"js": m(js, "const avg = withAvg ? validMoyenne(prof.moyenne) : null;", "const avg = validMoyenne(prof.moyenne);")}
    yield "R51", "raw average", {"js": m(js, 'if (avg !== null) q.set("y", String(avg));', 'if (withAvg) q.set("y", String(prof.moyenne));')}
    yield "R51", "reader keeps any average", {"js": m(js, "  const moyenne = validMoyenne(p.moyenne);\n  const mention = moyenne", "  const moyenne = p.moyenne === undefined ? null : Number(p.moyenne);\n  const mention = moyenne")}
    yield "R51", "average key dropped", {"js": m(js, 'v: "voie", y: "moyenne" };', 'v: "voie" };')}
    yield "R52", "second box always", {"js": m(js, "avg = withProfile && !isReo(sp) && validMoyenne(sp && sp.moyenne) !== null;", "avg = true;")}
    yield "R52", "second box live alone", {"js": m(js, "mbox.disabled = !(box && box.checked); if (mbox.disabled) mbox.checked = false;", "")}
    yield "R52", "card ignores the box", {"js": m(js, "url.value = shareLink(ids, box && box.checked ? prof : null, !!(mbox && mbox.checked));", "url.value = shareLink(ids, box && box.checked ? prof : null, true);")}
    yield "R53", "QR always with average", {"js": m(js, "const withAvg = !!(pm && pm.checked);", "const withAvg = true;")}
    yield "R53", "copy without profile box", {"js": m(js, "!!(pm && pm.checked && pb && pb.checked)), m = document", "!!(pm && pm.checked)), m = document")}
    yield "R53", "caption lies", {"js": m(js, 'withAvg ? "Scannez : la liste, votre profil et votre moyenne." : ', "")}
    yield "R54", "old reader promise", {"js": m(js, "L'élève n'a pas joint sa moyenne : les zones sont lues avec la mention seule et peuvent donc différer de celles de sa liste.", "Les zones sont lues avec la mention seule : le lien ne contient jamais la moyenne, elles peuvent donc différer de celles de l'élève.")}
    yield "R54", "privacy page silent", {"legal": m(lg, "la page qui l'ouvre garde la moyenne dans le navigateur", "la page qui l'ouvre lit la liste")}
    yield "R55", "average sent", {"js": m(js, '  qs.set("mention", bandParam(p));\n', '  qs.set("mention", bandParam(p));\n  if (p.moyenne) qs.set("moyenne", p.moyenne);\n')}


@check("R56 mutation test: every seeded bug is caught by the check it targets")
def r56(c: Ctx):
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    missed, n = [], 0
    for chk, label, over in mutants(c):
        n += 1
        mc = Ctx(js=over.get("js", c.js), legal=over.get("legal", c.legal))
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
