"""Red team of audit 11, PR 6 (owner, 2026-12-25): sentences that were false, and official rules that were missing.

    python scripts/redteam_textes11.py [--db data/suptracker.duckdb] [--real]

TX1 « La Licence Portail Santé en 5 règles »: every quoted sentence is in Parcoursup's stored page, word for word; the card is linked,
    on every new LPS page and under the health searches
TX2 a job page says « hors de Parcoursup » only when no diploma it names has a direct Parcoursup route
TX3 the licence success of the bacs techno and pro is the ministry's own figure, with its cohort; never for the bac général, never
    without a licence, and no zone reads it; when every solid sécurité is a licence, the owner's sentence (30 December 2026) replaces the
    usual note, right under the count, in Mes vœux and on the one-page list
TX4 the class kit: 45 minutes, plus 5 in option, erasing the computer last; « Pas d'idée ? »; the invented list is on the map and shows
    more than one zone
TX5 the false sentences are gone: ten vœux « et sous-vœux », a list « 10 au maximum », « Presque tous les métiers »
TX6 mutants, in memory
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import types
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402

PAGE = ROOT / "data" / "sources" / "Comment accéder aux études de santé _ La Licence Portail Santé (LPS) _ Parcoursup.html"
FILES = {"js": "static/app.js", "voeux": "voeux.py", "seo": "seo.py", "glossary": "glossary.py", "calendrier": "calendrier.py", "kit": "kit.py"}
CHECKS: list = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, db, real, **src):
        self.db, self.real = db, real
        self.src = {k: src.get(k) or (ROOT / "suptracker" / p).read_text(encoding="utf-8") for k, p in FILES.items()}
        self.js = self.src["js"]
        self.con = duckdb.connect(str(db), read_only=True) if real else None


def node(prog):
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return json.loads(r.stdout)


def top(js, name):
    i = re.search(rf"^(?:async )?function {name}\(", js, re.M).start()
    return js[i:js.index("\n}", i) + 2]


def const(js, name):
    i = re.search(rf"^const {name} = ", js, re.M).start()
    m = re.search(r";\n(?=\S)", js[i:])
    return js[i:i + m.end()]


ESC = r"""const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const isNum = (x) => typeof x === "number" && Number.isFinite(x);
const fmt = (x, d = 0) => String(x), pct1 = (x) => `${String(x).replace(".", ",")} %`;
"""


def plat(s):
    return re.sub(r"\s+", " ", html.unescape(s).replace("\u2019", "'").replace("\xa0", " ").replace("\u202f", " ")).strip()


@check("TX1 the six rules of the LPS are Parcoursup's own sentences, on every LPS page and under the health searches")
def tx1(c: Ctx):
    page = plat(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style).*?</\1>", " ", PAGE.read_text(encoding="utf-8", errors="replace"))))
    o = node(ESC + const(c.js, "LPS_URL") + const(c.js, "LPS_REGLES") + const(c.js, "lpsRegles")
                + 'process.stdout.write(JSON.stringify({ r: LPS_REGLES, h: lpsRegles(true), f: lpsRegles(false), u: LPS_URL }));')
    serre = page.replace(" )", ")").replace("( ", "(").replace("(L2)", " (L2)").replace("  ", " ")
    bad = [q[:60] for _t, q in o["r"] if q.replace("  ", " ") not in serre]
    if len(o["r"]) != 6 or o["h"].count("<li") != 6 or not o["u"].startswith("https://www.parcoursup.gouv.fr/") or o["u"] not in o["h"]:
        bad.append("not six linked rules")
    if "<details class=\"lps-regles\" open>" not in o["h"] or " open" in o["f"].split(">")[0]:
        bad.append("open on the page, folded in the search")
    if any(len(t.split()) > 14 for t, _q in o["r"]):
        bad.append("a title too long")
    nv = top(c.js, "viewNouvelle")
    if '/^Licence Portail Santé/.test(n.formation) ? `<div class="card" id="nv-lps">${lpsRegles(true)}</div>`' not in nv:
        bad.append("not on the LPS pages")
    if "kw.notes.some((n) => /Licence Portail Santé/.test(n)) ? lpsRegles(false)" not in c.js:
        bad.append("not under the health searches")
    if c.real:
        n = c.con.execute("SELECT count(*) FROM core.carte_nouvelle WHERE diplome LIKE 'Licence Portail Santé%'").fetchone()[0] if _table(c, "carte_nouvelle") else None
        if n == 0:
            bad.append("no LPS in the warehouse")
    return not bad, f"5 sentences; {bad}"


def _table(c, name):
    return bool(c.con.execute("SELECT 1 FROM information_schema.tables WHERE table_schema = 'core' AND table_name = ?", [name]).fetchone())


HEAD = r"""
const f = new Function("p", "esc", "fmt", SRC + "\nreturn head;");
process.stdout.write(JSON.stringify(IN.map((p) => f(p, esc, fmt))));
"""


@check("TX2 « hors de Parcoursup » only when no diploma has a direct route")
def tx2(c: Ctx):
    i = c.js.index("  const PA_CIBLES = 3;")
    j = c.js.index("  const voisins = (p.voisins", i)
    cible = [{"libelle": "<b>CAP</b>", "url": "https://www.onisep.fr/x", "niveau": "CAP"}]
    cas = [{"statut": "sans_postbac", "cibles": cible, "routes": r} for r in ([], [{"comment": "graphe"}], [{"comment": "graphe"}, {"comment": "direct"}])]
    reels = []
    if c.real:
        for (d,) in c.con.execute("SELECT data FROM core.parcours_metier").fetchall():
            p = json.loads(d)
            reels.append(p)
        statuts = dict(c.con.execute("SELECT met_id, statut FROM core.parcours_metier").fetchall()) if "statut" in [
            x[0] for x in c.con.execute("DESCRIBE core.parcours_metier").fetchall()] else {}
        ids = [r[0] for r in c.con.execute("SELECT met_id FROM core.parcours_metier").fetchall()]
        for k, p in zip(ids, reels):
            p["statut"] = p.get("statut") or statuts.get(k)
        reels = [{k: p.get(k) for k in ("statut", "cibles", "routes")} for p in reels if p["statut"] == "sans_postbac"]
    out = node(ESC + f"const SRC = {json.dumps(c.js[i:j])}; const IN = {json.dumps(cas + reels)};" + HEAD)
    hors = "se préparent hors de Parcoursup"
    bad = []
    if [hors in x for x in out[:3]] != [True, True, False] or "Parcoursup propose aussi des formations qui y préparent" not in out[2] or "Les autres" in out[2] or "<b>CAP" in out[2]:
        bad.append(("crafted", [hors in x for x in out[:3]]))
    n = 0
    for p, x in zip(reels, out[3:]):
        direct = any(r.get("comment") == "direct" for r in p["routes"] or [])
        n += direct
        if (hors in x) == direct:
            bad.append("real")
    if c.real and not n:
        bad.append("no real job with a direct route")
    return not bad, f"{len(reels)} real jobs without studies after the bac, {n} with a direct route; {bad[:3]}"


# owner, 2026-12-30: the approved words; the rate and the cohort are filled from the figure
SEULE = ("Votre seule sécurité solide est une licence.", "Vos {n} sécurités solides sont toutes des licences.")
SUITE = ("« Solide » décrit l'entrée, pas la réussite. En France, {t} % des bacheliers {b} entrés en licence en {y} l'ont obtenue en 3 ou 4 ans "
         "(ministère de l'Enseignement supérieur). Si possible, ajoutez aussi un vœu de sécurité en {d}. Demandez si {l} un accompagnement (« oui, si »).")


def voulu(n, serie, taux="6,4", cohorte=2017):
    b, d = {"bt": ("technologiques", "BTS ou en BUT"), "bp": ("professionnels", "BTS")}[serie]
    return (SEULE[0] if n == 1 else SEULE[1].format(n=n)) + " " + SUITE.format(
        t=taux, b=b, y=cohorte, d=d, l="la licence propose" if n == 1 else "ces licences proposent")


def seules(c, m):
    """The lists read by both readings (voeux.read_list, readList): the sentence, only when every SOLID sécurité is a licence."""
    def v(cod, fili, **k):
        return {"cod_aff_form": cod, "fili": fili, "status": "ok", "zone": "securite", "uncertain": False, "small_cohort": False, "absente_carte": False, "serie": "bt", **k}
    lic, las, bts, but = v("1", "Licence"), v("2", "Licence_Las"), v("3", "BTS"), v("4", "BUT")
    listes = [([lic], 1), ([lic, las], 2), ([lic, las, v("5", "Licence")], 3), ([lic, bts], 0), ([las, but, lic], 0), ([lic, v("6", "Autre formation")], 0),
              ([lic, {**bts, "uncertain": True}, {**but, "small_cohort": True}, {**bts, "cod_aff_form": "7", "absente_carte": True}, v("8", "BTS", zone="cible")], 1),
              ([{**lic, "uncertain": True}], 0), ([{**lic, "small_cohort": True}, bts], 0), ([bts], 0), ([v("9", "Licence", zone="ouvert")], 0), ([], 0)]
    prog = (ESC + "".join(const(c.js, k) for k in ("licencePhrase", "licenceDe", "VX_SITUATED")) + "".join(top(c.js, k) for k in ("licencesSeules", "licenceSeuleTxt", "readList"))
            + "const R = { taux: 6.4, cohorte: 2017 }, IN = " + json.dumps([x for x, _ in listes])
            + ";\nprocess.stdout.write(JSON.stringify(IN.map((vs) => { const L = readList(vs); return [L.solides_codes, ...['bt', 'bp', 'bg'].map((s) => licenceSeuleTxt(L, vs, R, s)),"
            + " licenceSeuleTxt(L, vs, null, 'bt'), licenceSeuleTxt({ ...L, solides_codes: undefined }, vs, R, 'bt')]; })));")
    bad = []
    for (vs, n), (codes, bt, bp, bg, sans, vieux) in zip(listes, node(prog)):
        lu = m.read_list(vs)
        if codes != lu["solides_codes"] or len(codes) != lu["securite_sure"]:
            bad.append(("the two readings", codes))
        if (plat(bt), plat(bp)) != ((voulu(n, "bt"), voulu(n, "bp")) if n else ("", "")):
            bad.append(("only licences", n, bt[:60], bp[:60]))
        if bg or sans or vieux:
            bad.append("said to a bac général, or without a figure")
    if any(len(s.split()) > 30 for n in (1, 3) for s in re.split(r"(?<=[.!?])\s", voulu(n, "bt"))):
        bad.append("a sentence over 30 words")
    for w in ("${solideCountTxt(L.securite_sure)}</div>` : \"\"}\n    ${seules ? `<div class=\"info small lic-note\" data-lic-seules>${seules}</div>` : \"\"}\n",
              "seules = licenceSeuleTxt(L, d.voeux, d.reussite_licence, serie);", 'seules = reo ? "" : licenceSeuleTxt(L, d.voeux, d.reussite_licence, serie);',
              "upZonesHtml(L, d.voeux, prof, seules)", 'autres ${fmt(other)}</p>${note ? `<p class="small lic-note">${note}</p>` : ""}${alert}'):
        if c.js.count(w) != 1:
            bad.append(("not wired", w[:60]))
    return bad


@check("TX3 the licence success is the ministry's figure, for the bacs techno and pro only, and no zone reads it")
def tx3(c: Ctx):
    js, bad = c.js, []
    prog = ESC + "".join(const(js, k) for k in ("licencePhrase", "licenceNote", "licenceDe")) + top(js, "ficheLic") + r"""
const R = { taux: 6.4, cohorte: 2017 };
const d = (dim) => ({ master: { chaine: [{ dim, code: "bp", licence34: 6.4, cohort: 2017 }, { dim: "bac", code: "bt", licence34: null, cohort: 2017 }] } });
process.stdout.write(JSON.stringify({ bp: licenceNote(R, "bp"), bt: licenceNote(R, "bt"), bg: licenceNote(R, "bg"), rien: licenceNote(null, "bp"), vide: licenceNote({ taux: null, cohorte: 2017 }, "bp"),
  de: [licenceDe([{ fili: "BTS" }]), licenceDe([{ fili: "Licence" }]), licenceDe(null),
    licenceDe([{ status: "nouvelle", formation: "Licence Portail Santé - Droit" }]), licenceDe([{ status: "nouvelle", formation: "Licence professionnelle" }, { status: "nouvelle", formation: "BTS - Licence" }])],
  fiche: [ficheLic(d("bac"), { serie: "bp" }), ficheLic(d("bac"), { serie: "bg" }), ficheLic(d("mention"), { serie: "bp" }), ficheLic(d("bac"), { serie: "bt" }), ficheLic({}, { serie: "bp" })] }));"""
    o = node(prog)
    if "6,4 % des bacheliers professionnels entrés en licence en 2017 l'ont obtenue en 3 ou 4 ans" not in o["bp"] or "technologiques" not in o["bt"]:
        bad.append("the sentence")
    if o["bg"] or o["rien"] or o["vide"] or o["de"] != [False, True, False, True, False]:
        bad.append("printed without a figure, a licence, or for the bac général")
    if "6.4|2017|bp" not in o["fiche"][0] or any(o["fiche"][1:]):
        bad.append("the formation page")
    if re.search(r"chance|risque|échec", o["bp"]):
        bad.append("a verdict")
    for w in ("${!seules && licenceDe(d.voeux) ? licenceNote(d.reussite_licence, serie) : \"\"}", '(target.zone === "securite" || target.zone === "ouvert") && el.dataset.lic',
              "!reo && !seules && licenceDe(d.voeux) && d.reussite_licence ?"):
        if w not in js:
            bad.append(("not wired", w[:40]))
    m = types.ModuleType("suptracker.voeux")
    m.__package__, m.__file__ = "suptracker", str(ROOT / "suptracker/voeux.py")
    exec(compile(c.src["voeux"], m.__file__, "exec"), m.__dict__)  # noqa: S102  (our own source, mutated in memory)
    bad += seules(c, m)
    vide = duckdb.connect()
    if m.reussite_licence(vide, "bp") is not None:
        bad.append("breaks on an old warehouse")
    if c.real:
        got = {s: m.reussite_licence(c.con, s) for s in ("bg", "bt", "bp")}
        want = {k: (v, int(y)) for k, v, y in c.con.execute(
            "SELECT code, licence34, cohort FROM core.poursuite_national WHERE source_kind = 'master_chain' AND dim = 'bac'").fetchall()}
        if got["bg"] is not None or any((got[s]["taux"], got[s]["cohorte"]) != want[s] for s in ("bt", "bp")):
            bad.append(("figure", got))
        lic = c.con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE fili = 'Licence' AND session = (SELECT max(session)
                               FROM core.formation_year) ORDER BY cod_aff_form LIMIT 5""").fetchall()
        rs = [m.evaluate(c.con, [r[0] for r in lic], serie=s, dkey=None, mention="ab") for s in ("bt", "bp")]
        if any(r["reussite_licence"] is None for r in rs) or any("reussite" in k for r in rs for v in r["voeux"] for k in v):
            bad.append("the list's answer")
        # the owner's two cases (AES at Agen for a STI2D, at Besançon for a bac pro), whole: the warehouse's rate and year, the server's solid ones
        for s, cod, voie in (("bt", "28197", "sti2d"), ("bp", "3542", None)):
            r = m.evaluate(c.con, [cod], serie=s, dkey=None, mention="ab")
            t, y = want[s]
            o = node(ESC + "".join(const(js, k) for k in ("licencePhrase", "licenceDe")) + top(js, "licencesSeules") + top(js, "licenceSeuleTxt")
                     + f"const D = {json.dumps({k: r[k] for k in ('lecture', 'voeux', 'reussite_licence')}, default=str)};\n"
                     + f"process.stdout.write(JSON.stringify(licenceSeuleTxt(D.lecture, D.voeux, D.reussite_licence, '{s}')));")
            if r["lecture"]["solides_codes"] != [cod] or plat(o) != voulu(1, s, str(t).replace(".", ","), y):
                bad.append(("the owner's case", s, r["lecture"]["solides_codes"], o[:80]))
    return not bad, f"{bad[:4]}"


@check("TX4 the kit lasts 45 minutes plus 5 in option, erases last, helps the undecided, and shows an invented list")
def tx4(c: Ctx):
    js, bad = c.js, []
    o = node(const(js, "KIT_SESSIONS") + "process.stdout.write(JSON.stringify(KIT_SESSIONS));")
    for k, s in o.items():
        ferme = [int(m.group(1)) for m in (re.fullmatch(r"(\d+) min", d) for d, _t, _x in s["steps"]) if m]
        option = [d for d, _t, _x in s["steps"] if d == "5 min en option"]
        if sum(ferme) != 45 or len(option) != 1 or len(ferme) + 1 != len(s["steps"]):
            bad.append((k, ferme, option))
        if k != "reponses" and "effacer le poste" not in s["steps"][-1][1]:
            bad.append((k, "the computer is not erased last"))
    if "« Je ne sais pas quoi faire »" not in o["decouvrir"]["steps"][2][2] or "MonProjetSup" not in o["decouvrir"]["steps"][2][2]:
        bad.append("nothing for the undecided")
    textes = "".join(c.src.values())
    if re.search(r"séance d'une heure|PT60M", textes) or '"PT45M"' not in c.src["kit"] or "séance de 45 minutes" not in c.src["kit"]:
        bad.append("one hour is still said")
    # sprint 6: two invented students now (KIT_LISTES); this check keeps the first, redteam_kit.py reads both
    m = re.search(r'^const KIT_LISTES = \[\n  \["bac général[^"]+", "#/liste/([\d,]+)/([^"]+)"\]', js, flags=re.M)
    if not m or "KIT_LISTES.map(" not in top(js, "viewKit") or 'href="#/interets"' not in top(js, "viewKit"):
        return False, "no example to project, or no way for the undecided"
    codes = m.group(1).split(",")
    if m.group(2) != "s=bg&m=ab&a=MATHS&b=SES" or len(codes) < 3:
        bad.append(("profile", m.group(2)))
    zones = []
    if c.real:
        from suptracker import voeux as V
        r = V.evaluate(c.con, codes, serie="bg", dkey="MATHS+SES", mention="ab")
        zones = [v.get("zone") for v in r["voeux"]]
        if any(v["status"] != "ok" or v.get("carte") for v in r["voeux"]) or len(set(zones)) < 2:
            bad.append(("the example is off the map, or shows one zone", [(v["status"], v.get("zone")) for v in r["voeux"]]))
    return not bad, f"{len(o)} sessions, example {zones}; {bad[:3]}"


FAUX = {"seo": r"10 vœux et sous-vœux", "glossary": r"10 au maximum, comme sur Parcoursup", "calendrier": r"\(10 vœux au plus\)", "js": r"Presque tous les métiers|\(10 vœux au plus\)"}


@check("TX5 the false sentences are gone, the right rule is written")
def tx5(c: Ctx):
    bad = [k for k, rx in FAUX.items() if re.search(rx, c.src[k])]
    if "jusqu'à 10 vœux, hors sous-vœux" not in c.src["seo"] or "Parcoursup accepte 10 vœux, hors sous-vœux et apprentissage." not in c.src["glossary"]:
        bad.append("the rule")
    if "Chacune mène à des métiers très variés" not in c.js:
        bad.append("the common routes")
    return not bad, f"{bad}"


def m_(s, a, b):
    assert s.count(a) >= 1, f"anchor {a[:60]}"
    return s.replace(a, b)


def mutants(c: Ctx):
    js = c.js
    yield "TX1", "a sentence reworded", {"js": m_(js, "sans compensation possible.", "sans aucune compensation.")}
    yield "TX1", "gone from the LPS page", {"js": m_(js, "${lpsRegles(true)}", "")}
    yield "TX1", "link lost", {"js": m_(js, '<a href="${LPS_URL}" target="_blank" rel="noopener">Lire la page officielle ↗</a>', "")}
    yield "TX1", "the condition of the second year dropped", {"js": m_(js, "Vous avez validé votre première année de LPS : vous pouvez", "Vous pouvez")}
    yield "TX2", "always outside Parcoursup", {"js": m_(js, '(p.routes || []).some((r) => r.comment === "direct")', "false")}
    yield "TX2", "never outside Parcoursup", {"js": m_(js, '(p.routes || []).some((r) => r.comment === "direct")', "true")}
    yield "TX3", "for every bac", {"js": m_(js, 'isNum(r.taux) && ["bt", "bp"].includes(serie)', "isNum(r.taux)")}
    yield "TX3", "without a licence", {"js": m_(js, '["Licence", "Licence_Las"].includes(v.fili) || (v.status', "true || (v.status")}
    yield "TX3", "a new licence forgotten", {"js": m_(js, 'const licenceDe = (vs) => (vs || []).some((v) => ["Licence", "Licence_Las"].includes(v.fili) || (v.status === "nouvelle" &&', "const licenceDe = (vs) => (vs || []).some((v) => [\"Licence\", \"Licence_Las\"].includes(v.fili) || (false &&")}
    yield "TX3", "another line of the table", {"js": m_(js, 'x.dim === "bac" && x.code === s', "x.code === s")}
    yield "TX3", "alone though a BTS is solid", {"js": m_(js, "codes.every((c) => licenceDe(", "codes.some((c) => licenceDe(")}
    yield "TX3", "read on every vœu, not the solid ones", {"js": m_(js, "const codes = (L && L.solides_codes) || [];", "const codes = L && L.solides_codes ? vs.map((v) => v.cod_aff_form) : [];")}
    yield "TX3", "a small cohort called solid by the page", {"js": m_(js, "!v.uncertain && !v.small_cohort && !v.absente_carte);   // audit 4 + SC-02: = voeux.read_list", "!v.uncertain && !v.absente_carte);")}
    yield "TX3", "a BUT advised to a bac pro", {"js": m_(js, 'serie === "bt" ? " ou en BUT" : ""', 'true ? " ou en BUT" : ""')}
    yield "TX3", "the singular for three", {"js": m_(js, 'n > 1 ? "ces licences proposent" : "la licence propose"', '"la licence propose"')}
    yield "TX3", "both notes at once", {"js": m_(js, "${!seules && licenceDe(d.voeux) ? licenceNote(", "${licenceDe(d.voeux) ? licenceNote(")}
    yield "TX3", "twice on paper", {"js": m_(js, "!reo && !seules && licenceDe(d.voeux)", "!reo && licenceDe(d.voeux)")}
    yield "TX3", "gone from the paper", {"js": m_(js, "upZonesHtml(L, d.voeux, prof, seules)", "upZonesHtml(L, d.voeux, prof)")}
    yield "TX3", "far from the count", {"js": m_(js, '\n    ${seules ? `<div class="info small lic-note" data-lic-seules>${seules}</div>` : ""}\n', "\n")}
    yield "TX3", "a typed rate", {"js": m_(js, "fait = licencePhrase(r, serie);", "fait = \"En France, 17,6 % des bacheliers technologiques entrés en licence en 2017 l'ont obtenue en 3 ou 4 ans\";")}
    yield "TX3", "server: another list of solid ones", {"voeux": m_(c.src["voeux"], '"solides_codes": [v.get("cod_aff_form") for v in ok]', '"solides_codes": [v.get("cod_aff_form") for v in voeux]')}
    yield "TX3", "server: every bac", {"voeux": m_(c.src["voeux"], 'if serie not in ("bt", "bp"):', "if False:")}
    yield "TX4", "a step longer", {"js": m_(js, '["15 min", "Explorer et choisir"', '["20 min", "Explorer et choisir"')}
    yield "TX4", "no idea, no help", {"js": m_(js, "Pas d'idée ? La page « Je ne sais pas quoi faire » part des centres d'intérêt : l'élève garde trois diplômes avec « Garder cette piste ». MonProjetSup en propose d'autres. ", "")}
    yield "TX4", "one hour in the page's address card", {"kit": m_(c.src["kit"], '"PT45M"', '"PT60M"')}
    yield "TX5", "sous-vœux counted", {"seo": m_(c.src["seo"], "jusqu'à 10 vœux, hors sous-vœux", "jusqu'à 10 vœux et sous-vœux")}
    yield "TX5", "the list capped at 10", {"glossary": m_(c.src["glossary"], "relue pour votre profil actuel. Parcoursup", "10 au maximum, comme sur Parcoursup. Parcoursup")}


@check("TX6 every mutant is caught by the check it targets")
def tx6(c: Ctx):
    fns, vus, rates = {n.split()[0]: f for n, f in CHECKS}, 0, []
    for cible, nom, over in mutants(c):
        if nom == "server: every bac" and not c.real:
            continue
        try:
            ok = fns[cible](Ctx(c.db, c.real, **{**c.src, **over}))[0]
        except Exception:  # noqa: BLE001  (a mutant that breaks the code is caught)
            ok = False
        vus += 1
        if ok:
            rates.append((cible, nom))
    return not rates, f"{vus} mutants; survivors {rates}"


def run(db, real=False):
    c, out = Ctx(db, real), []
    for name, fn in CHECKS:
        try:
            ok, d = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, d = False, f"{type(e).__name__}: {e}"
        out.append({"check": name, "ok": bool(ok), "detail": str(d)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args()
    res = run(a.db, a.real)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"][:900])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
