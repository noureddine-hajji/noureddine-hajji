"""Red team: a formation new on the 2027 map says what it costs (sprint 1 of January 2027; audit of 27 December 2026, pedagogy B1).

The Licence Portail Santé of the Institut catholique de Lille (56536) read « Privé sous contrat » and nothing about money, while the
fiche stored by the site prints 6 547 € to 11 407 € a year; 305 new formations outside « privé payant » were in that case.

    python scripts/redteam_frais_nouvelles.py [--checks FN1,FN3]

  FN1 the answer (nouvelle.page): `vie` holds the fiche's own fee lines, word for word and in order, for every new formation that has
      them (non-vacuous); no rent, no total; an existing formation's card is unchanged by the refactoring (frais_de)
  FN2 every new formation whose fiche prints a large fee outside « privé payant » carries the badge AND the card it sends to; the two
      examples of the audit; the rule itself is re-derived by redteam_debloques.py PD4
  FN3 the card (Node): every line printed, escaped, a bare number in euros, « Combien ça coûte » (the words the badge's help cites), the
      source, the link to the aids; no tile, no estimate, no empty card
  FN4 /lps: the words of the page's badge, once, never beside « privé payant »
  FN5 wiring and wording: README, test, journal; no chance, vouvoiement
  FN6 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import re
import sys
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from redteam_audit8g import con, node, top  # noqa: E402  (the same Node and warehouse helpers)

CHECKS = []
PKG = ROOT / "suptracker"
X = '<img src=x onerror="a">'
CARD = ("esc", "fmt", "euros", "eurosRange", "isNum", "fraisALire", "fraisTexte", "coutFraisValue", "coutFraisNote", "FC_RE", "hasFc", "FC_NOTE", "fcNote",
        "CVEC_AMT_RE", "cvecFicheNote", "estimTag", "coutCard")


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, **over):
        self.over = over
        self.js = over.get("js", (PKG / "static" / "app.js").read_text(encoding="utf-8"))
        self._mods = {}

    def src(self, name):
        return self.over.get(name, (PKG / f"{name}.py").read_text(encoding="utf-8"))

    def mod(self, name):
        """The package module, or the mutant's source run in memory; lps and nouvelle then read this context's vie."""
        import importlib
        real = importlib.import_module(f"suptracker.{name}")
        if name in self._mods:
            return self._mods[name]
        if not {"vie", name} & set(self.over):
            return real
        m = types.ModuleType(f"suptracker.{name}")
        m.__package__, m.__file__ = "suptracker", real.__file__
        src = self.src(name)
        if name != "vie":
            src = src.replace("from . import vie as VIE", "VIE = __VIE__")
            m.__dict__["__VIE__"] = self.mod("vie")
        exec(compile(src, real.__file__, "exec"), m.__dict__)  # noqa: S102  a mutant, in memory
        self._mods[name] = m
        return m


def fiches(cn):
    """{new code: [(rubrique, texte)]} straight from the warehouse (own query)."""
    from suptracker import nouvelle as NV
    new = set(NV.par_code(cn))
    out = {}
    for cod, r, t in cn.execute("SELECT cod_aff_form, rubrique, texte FROM core.vie_frais WHERE rang > 0 ORDER BY cod_aff_form, rang").fetchall():
        if cod in new:
            out.setdefault(cod, []).append((r, t))
    return new, out


@check("FN1 the answer: the fiche's own fee lines, word for word; fees alone; the other pages' card unchanged")
def fn1(c: Ctx):
    cn = con()
    if cn is None:
        return True, "no warehouse"
    V, N, bad = c.mod("vie"), c.mod("nouvelle"), []
    new, want = fiches(cn)
    if not new:
        return True, "no newest map in this warehouse"
    for cod in sorted(new)[::9]:
        s = V.seuls(cn, cod)
        got = [(x["rubrique"], x["texte"]) for x in s["frais"]["lignes"]] if s else None
        if got != want.get(cod):
            bad.append((cod, got, want.get(cod)))
        elif s and (s.get("seuls") is not True or set(s) != {"seuls", "frais", "cvec"} or s["cvec"] is not V.CVEC):
            bad.append((cod, "more than the fees", sorted(s)))
    if V.seuls(cn, "0") is not None or V.seuls(cn, "x' OR 1=1 --") is not None:
        bad.append("a code with no fiche gets a card")
    p = N.page(cn, "56536") if "56536" in new else None
    if "56536" in new and (not p or not p.get("vie") or "11 407" not in str(p["vie"]["frais"]["lignes"])):
        bad.append(("the page's answer", p and p.get("vie")))
    n = 0
    for cod, titre in cn.execute("""SELECT f.cod_aff_form, any_value(f.titre) FROM core.vie_frais f JOIN core.formation_year y USING (cod_aff_form)
            GROUP BY 1 ORDER BY hash(f.cod_aff_form) LIMIT 40""").fetchall():
        full, alone = V.for_formation(cn, cod), V.frais_de(cn, cod)
        n += 1
        if not full or full["frais"] != alone or not alone["lignes"] or alone["titre"] != titre:
            bad.append((cod, "the existing card changed"))
    if len(want) < 100 or n < 30:
        bad.append(("vacuous", len(want), n))
    return not bad, f"{len(want)} new formations with fee lines, {n} existing cards; {len(bad)} problems {str(bad[:2])[:300]}"


@check("FN2 a new formation with a large fee outside « privé payant » carries the badge and the card it sends to")
def fn2(c: Ctx):
    cn = con()
    if cn is None:
        return True, "no warehouse"
    V, bad = c.mod("vie"), []
    new, want = fiches(cn)
    if not new:
        return True, "no newest map in this warehouse"
    sig = V.signal(cn)["frais"]
    mine = sorted(new & set(sig))
    if len(mine) < 100:
        bad.append(("few new formations flagged", len(mine)))
    from suptracker import nouvelle as NV
    par = NV.par_code(cn)
    bad += [(k, "privé payant flagged twice") for k in mine if par[k]["payant"]][:3]
    bad += [(k, "a badge without its card") for k in mine[::7] if not V.seuls(cn, k)][:3]
    for k in ("56536", "50564"):                                  # the audit's two examples
        if k in new and k not in sig:
            bad.append((k, "still silent"))
    return not bad, f"{len(mine)} of {len(new)} new formations flagged; {len(bad)} problems {bad[:3]}"


@check("FN3 the card: every line, escaped, a bare number in euros, the badge's own words, the source, the aids; nothing computed")
def fn3(c: Ctx):
    fr = {"titre": "Frais " + X, "montant": None, "cvec": True, "lignes": [
        {"rubrique": "Par année " + X, "texte": "Les frais s'échelonnent entre 6 547 € et 11 407 € " + X}, {"rubrique": "Par année pour les étudiants boursiers", "texte": "9000"}]}
    cv = {"texte": "La CVEC " + X, "url": "https://cvec.etudiant.gouv.fr/", "montant": 105, "annee": "2026-2027"}
    names = tuple(n for n in CARD if top(c.js, n))
    a, b, none, fc = node(c.js, names, "[coutCard(IN.a, {}), coutCard(IN.b, {}), coutCard(IN.n, {}), coutCard(IN.f, {})]", {
        "a": {"seuls": True, "frais": fr, "cvec": cv}, "b": {"seuls": True, "frais": {**fr, "cvec": False}, "cvec": cv}, "n": {"seuls": True, "frais": None, "cvec": cv},
        "f": {"seuls": True, "cvec": cv, "frais": {**fr, "lignes": [{"rubrique": "Frais pour les inscrits de la formation continue", "texte": "9 000 €"}]}}})
    bad = []
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", a).replace("\u00a0", " ").replace("\u202f", " "))
    if "<img" in a + b + fc:
        bad.append("unescaped")
    for w in ("Combien ça coûte", "entre 6 547 € et 11 407 €", "9 000 €", "Recopié de la fiche Parcoursup, qui fait foi", "La CVEC", "Financer ses études"):
        if w not in t:
            bad.append(("missing", w))
    if "La CVEC" in b:
        bad.append("the CVEC on a fiche that does not cite it")
    if re.search(r"estimation|Par mois|Sur une année|Loyer|sum-tile|undefined|NaN|—", a):
        bad.append("something computed or empty on a fees-only card")
    if none != "":
        bad.append(("an empty card", none[:80]))
    if "Formation continue : ces frais concernent" not in fc:
        bad.append("the formation continue fee does not say whom it concerns")
    if 'id="nv-cout"' not in a or 'href="#/info/aide"' not in a:
        bad.append("the card's anchor or the link to the aids")
    vn = top(c.js, "viewNouvelle")
    if '${d.vie ? coutCard(d.vie, r) : ""}' not in vn or 'paidBadge(n, " · ")' not in vn:
        bad.append("the page of a new formation does not draw the card or the badge")
    for k in ("FRAIS_HELP", "FRAIS_LIRE_HELP"):
        if "« Combien ça coûte » sur la page de la formation" not in top(c.js, k):
            bad.append((k, "sends elsewhere"))
    return not bad, f"4 cards, {len(bad)} problems {str(bad[:3])[:300]}"


@check("FN4 /lps: the words of the page's badge, once, never beside « privé payant », escaped")
def fn4(c: Ctx):
    V, L, bad = c.mod("vie"), c.mod("lps"), []
    sig = {"frais": {"1": 7800, "2": 0, "3": 0, "4": 12345}, "non_eligibles": ["3"]}
    got = [V.frais_mot(sig, k) for k in ("1", "2", "3", "4", "9")]
    js = node(c.js, tuple(n for n in ("esc", "fmt", "tipTxt", "FRAIS", "FRAIS_HELP", "FRAIS_LIRE_HELP", "FRAIS_NE_HELP", "fraisBadge") if top(c.js, n)),
              "(Object.assign(FRAIS, { lu: true, frais: { 1: 7800, 2: 0, 3: 0, 4: 12345 }, ne: new Set(['3']) }), ['1', '2', '3', '4', '9'].map((k) => fraisBadge(k)))")
    nu = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", (re.search(r'<span class="badge[^>]*>(.*?)</span>', h) or ["", ""])[1]).replace("\u202f", " ").replace("\u00a0", " "))  # noqa: E731
    if [nu(h) for h in js] != [g.replace("\u202f", " ").replace("\u00a0", " ") for g in got] or got[4] != "":
        bad.append(("not the page's words", got, [nu(h) for h in js]))
    n = {"cod_aff_form": "1", "etablissement": "E", "formation": "Licence Portail Santé - Droit", "ville": "V", "academie": "Lyon", "session_carte": 2027, "paid": False}
    h = L.body([{**n, "frais": "frais " + X}, {**n, "cod_aff_form": "2", "frais": ""}])
    if "<img" in h or h.count(" · frais ") != 1:
        bad.append("unescaped, or said for a formation with no large fee")
    cn = con()
    k = 0
    if cn is not None:
        ls = L.lignes(cn)
        for x in ls:
            want = V.frais_mot(V.signal(cn), x["cod_aff_form"])
            k += bool(want)
            if x["frais"] != want or (want and x["paid"]):
                bad.append((x["cod_aff_form"], x["frais"], want, x["paid"]))
        if ls and not k:
            bad.append("no LPS says its fee")
    return not bad, f"5 words = the page's, {k} LPS with a fee; {len(bad)} problems {str(bad[:2])[:300]}"


@check("FN5 wiring and wording: README, test, journal; no chance, vouvoiement")
def fn5(c: Ctx):
    bad = []
    words = top(c.js, "coutCard") + c.src("lps") + c.src("vie")[-900:]
    if re.search(r"de chances|chances d'être|probabilit|\btu\b|\btes\b", words):
        bad.append("a forbidden word")
    if "redteam_frais_nouvelles.py" not in (ROOT / "README.md").read_text(encoding="utf-8"):
        bad.append("README section")
    if not (ROOT / "tests" / "test_frais_nouvelles.py").exists() or '"tests/test_frais_nouvelles.py"' not in (ROOT / "tests" / "durations.json").read_text():
        bad.append("test file or its duration")
    if "redteam_frais_nouvelles" not in (REPO / ".claude" / "decisions.md").read_text(encoding="utf-8"):
        bad.append("journal entry")
    return not bad, f"{len(bad)} problems {bad}"


def mutants(c: Ctx):
    def m(text, a, b):
        assert a in text, a
        return text.replace(a, b, 1)
    js, vie, lps, nv = c.js, c.src("vie"), c.src("lps"), c.src("nouvelle")
    yield "FN1", "the lines out of order", {"vie": m(vie, "WHERE cod_aff_form = ?\n        ORDER BY rang\"\"\"", "WHERE cod_aff_form = ?\n        ORDER BY rang DESC\"\"\"")}
    yield "FN1", "one line only", {"vie": m(vie, "for _ti, rg, r, t, _m, _c in fr if rg]\n    par_an", "for _ti, rg, r, t, _m, _c in fr if rg == 1]\n    par_an")}
    yield "FN1", "the page without its fees", {"nouvelle": m(nv, ', "vie": VIE.seuls(con, cod)}', "}")}
    yield "FN1", "a total invented", {"vie": m(vie, 'return {"seuls": True, "frais": f, "cvec": CVEC}', 'return {"seuls": True, "frais": f, "cvec": CVEC, "annuel": {"min": 1, "max": 2}}')}
    yield "FN2", "the new formations forgotten", {"vie": m(vie, 'if vue else cod not in new or new[cod]["payant"])', "if vue else True)")}
    yield "FN2", "a fee-charging school flagged twice", {"vie": m(vie, 'cod not in new or new[cod]["payant"])', "cod not in new)")}
    yield "FN3", "a line unescaped", {"js": m(js, "<li><strong>${esc(l.rubrique)}</strong> : ${esc(fraisTexte(l.texte))}</li>", "<li><strong>${esc(l.rubrique)}</strong> : ${fraisTexte(l.texte)}</li>")}
    yield "FN3", "the whole card, empty tiles included", {"js": m(js, "  if (v.seuls) return fr ?", "  if (v.nope) return fr ?")}
    yield "FN3", "an empty card", {"js": m(js, "« Financer ses études »</a></p></div>` : \"\";", "« Financer ses études »</a></p></div>` : \"<div></div>\";")}
    yield "FN3", "a title the badge does not cite", {"js": m(js, 'id="nv-cout"><h2>Combien ça coûte</h2>', 'id="nv-cout"><h2>Tarifs</h2>')}
    yield "FN3", "the page forgets the card", {"js": m(js, '${d.vie ? coutCard(d.vie, r) : ""}', "")}
    yield "FN4", "other words than the page", {"vie": m(vie, 'return "frais à lire : selon le financement" if cod in sig["non_eligibles"] else', 'return "payant" if cod in sig["non_eligibles"] else')}
    yield "FN4", "the list silent", {"lps": m(lps, '"frais": VIE.frais_mot(sig, c)}', '"frais": ""}')}
    yield "FN4", "the list unescaped", {"lps": m(lps, 'e(n["frais"]) if n.get("frais")', 'n["frais"] if n.get("frais")')}


@check("FN6 mutation test: every seeded bug is caught by the check it targets")
def fn6(c: Ctx):
    missed, n = [], 0
    for target, name, over in mutants(c):
        n += 1
        fn = next(f for f in CHECKS if f.check_name.split()[0] == target)
        try:
            ok, _ = fn(Ctx(**over))
        except Exception:  # noqa: BLE001
            ok = False
        if ok:
            missed.append(f"{target}: {name}")
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(checks: set | None = None) -> list[dict]:
    c, out = Ctx(), []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t0 = time.time()
        try:
            ok, detail = fn(c)
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"error {type(exc).__name__}: {str(exc)[:500]}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t0, 1)})
        print(f"{'PASS' if ok else 'FAIL'} {fn.check_name} — {detail} ({out[-1]['s']} s)", flush=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--checks", default="")
    a = ap.parse_args()
    res = run({x for x in a.checks.split(",") if x} or None)
    sys.exit(0 if all(r["ok"] for r in res) else 1)
