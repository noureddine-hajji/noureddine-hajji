"""Red team: « viser plus haut » in Mes vœux (owner, 29 December 2026, the sentence word for word).

  VI1 the owner's sentence, word for word, with the list's real number of vœux left; plural and singular forms
  VI2 said only with a solid sécurité and vœux left: never without one, nor on a full list, nor with a single vœu left while a second
      sécurité is still advised, nor to a list already mostly ambitious; sub-wishes of one vœu multiple count once
  VI3 after the official last day it leaves the page; that day, before it, or without the calendar it stays
  VI4 wired once in Mes vœux, removed by the official calendar's date, even when the checklist below did not load; no promise, no probability, sentences of 30 words at most
  VI5 mutation test

Run: python scripts/redteam_viser.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402
from redteam_chiffres import top  # noqa: E402

JS = ROOT / "suptracker" / "static" / "app.js"
PHRASE = "Votre liste a une sécurité solide. Il vous reste 4 vœux : une formation qui vous attire vraiment, même ambitieuse, ne retire rien aux autres."
NOMS = ("fmt", "vmKey", "vxCompte", "plusHautTxt", "plusHautClos", "listeDate")


def node(js: str, corps: str, data):
    prog = "const VOEUX_PARCOURSUP_MAX = 10;\nlet $view;\n" + "\n".join(top(js, n) for n in NOMS) + (
        "\nconst D = JSON.parse(require('fs').readFileSync(0, 'utf8'));\nprocess.stdout.write(JSON.stringify(" + corps + "));")
    r = nodefile.run(["node", "-e", prog], input=json.dumps(data), capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return json.loads(r.stdout)


def dit(js, cas):
    return node(js, "D.map(([s, n, m, vm]) => plusHautTxt({ securite_sure: s, messages: m.map((code) => ({ code })) }, "
                    "Array.from({ length: n }, (_, i) => (i < vm ? { voeu_multiple: { nom: 'BTS X', formation: 'BTS X', session: 2026 } } : {}))))", cas)


def nu(t):
    return t.replace("\u00a0", " ").replace("\u202f", " ")


def vi1(js):
    o = [nu(x) for x in dit(js, [[1, 6, [], 0], [2, 9, [], 0], [3, 2, [], 0], [1, 8, ["une_seule_securite"], 0]])]
    queue = " : une formation qui vous attire vraiment, même ambitieuse, ne retire rien aux autres."
    want = [PHRASE, "Votre liste a 2 sécurités solides. Il vous reste 1 vœu" + queue, "Votre liste a 3 sécurités solides. Il vous reste 8 vœux" + queue,
            "Votre liste a une sécurité solide. Il vous reste 2 vœux" + queue]
    return [x for x in zip(o, want) if x[0] != x[1]]


def vi2(js):
    cas = [[0, 3, [], 0], [0, 3, ["filet_ouvert"], 0], [1, 10, [], 0], [2, 10, [], 0], [2, 13, [], 0], [1, 9, ["une_seule_securite"], 0], [2, 5, ["majorite_ambitieuse"], 0]]
    bad = [(c, t[:60]) for c, t in zip(cas, dit(js, cas)) if t]
    vm = nu(dit(js, [[2, 11, [], 5]])[0])                          # five sub-wishes of one vœu: 7 vœux, 3 left
    return bad + ([] if "Il vous reste 3 vœux" in vm else [("sub-wishes counted apart", vm[:80])])


def vi3(js):
    cal = {"evenements": [{"key": "fin_voeux", "verifie": True, "debut": "2027-03-11"}]}
    corps = "D.map(([cal, jour]) => { let ote = 0; $view = { querySelector: (q) => (q === '[data-plus-haut]' ? { remove: () => { ote += 1; } } : null) }; plusHautClos(cal, jour); return ote; })"
    o = node(js, corps, [[cal, "2027-01-20"], [cal, "2027-03-11"], [cal, "2027-03-12"], [None, "2027-05-01"], [{"evenements": []}, "2027-05-01"]])
    return [] if o == [0, 0, 1, 0, 0] else [("removed on", o)]


def vi4(js):
    vue, charge = top(js, "viewVoeux"), top(js, "loadVerifier")
    lit = "if (haut) calLoad().then((cal) => { if ($view.dataset.rendered === marker) plusHautClos(cal, localIso()); }, () => {});"
    bad = [m for m, ok in (("computed from the list read", "const haut = plusHautTxt(L, d.voeux);" in vue),
                           ("shown under the count of sécurités", vue.count('${haut ? `<div class="info" data-plus-haut>${haut}</div>` : ""}') == 1),
                           ("the official date, whatever happens to the checklist", vue.count(lit) == 1 and "plusHautClos" not in charge), ("one place", js.count("plusHautTxt(") == 2)) if not ok]
    if re.search(r"de chances|chances d'être|probabilit|garanti", PHRASE):
        bad.append("a promise")
    return bad + [("long sentence", p) for p in PHRASE.split(". ") if len(re.findall(r"[\w'’-]+", p)) > 30]


CHECKS = [("VI1 the owner's sentence, word for word, with the real number left", vi1), ("VI2 said only when it is true and useful", vi2),
          ("VI3 gone after the official last day", vi3), ("VI4 wired once, no promise, short sentences", vi4)]
MUTANTS = [("VI1", "the sentence changed", "ne retire rien aux autres", "n'enlève rien aux autres"), ("VI1", "always plural", 'vœu${reste > 1 ? "x" : ""} : une', "vœux : une"),
           ("VI2", "without a sécurité", "if (!solides || reste", "if (reste"), ("VI2", "one vœu left, second sécurité advised", "(solides > 1 ? 1 : 2)", "1"),
           ("VI2", "a full list", "reste < (solides > 1 ? 1 : 2)", "false"), ("VI2", "a mostly ambitious list", 'm.code === "majorite_ambitieuse"', "false"),
           ("VI2", "sub-wishes counted apart", "VOEUX_PARCOURSUP_MAX - vxCompte(vx)", "VOEUX_PARCOURSUP_MAX - vx.length"),
           ("VI3", "gone on the last day", "today > fin) el.remove", "today >= fin) el.remove"), ("VI3", "never gone", "if (el && fin && today > fin)", "if (false)"),
           ("VI4", "not shown", "const haut = plusHautTxt(L, d.voeux);", 'const haut = "";'), ("VI4", "the date forgotten", "  if (haut) calLoad()", "  if (false) calLoad()"),
           ("VI4", "another page changed", "if ($view.dataset.rendered === marker) plusHautClos", "plusHautClos")]


def run() -> list:
    js, out = JS.read_text(encoding="utf-8"), []
    for name, fn in CHECKS:
        bad = fn(js)
        out.append({"check": name, "ok": not bad, "detail": str(bad)[:600]})
    fns, bad = {n.split()[0]: f for n, f in CHECKS}, []
    for cid, what, a, b in MUTANTS:
        if js.count(a) != 1:
            bad.append((cid, what, "anchor", js.count(a)))
            continue
        try:
            seen = bool(fns[cid](js.replace(a, b)))
        except Exception:  # noqa: BLE001  a crash is a mutant caught
            seen = True
        if not seen:
            bad.append((cid, what, "survived"))
    out.append({"check": "VI5 mutation test", "ok": not bad, "detail": f"{len(MUTANTS)} mutants; {bad}"})
    return out


if __name__ == "__main__":
    res = run()
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "" if r["ok"] else "\n     " + r["detail"])
    sys.exit(0 if all(r["ok"] for r in res) else 1)
