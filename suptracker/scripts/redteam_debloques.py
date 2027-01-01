"""Red team of sprint A1 « Parcours débloqués » (audit of 2026-12-05): six journeys that stopped a student are open again.

    python scripts/redteam_debloques.py [--db PATH] [--real] [--browser] [--checks PD1,PD2]

  PD1 « Où je me situe » for a bac techno or pro: the filières table is a stacked table (table.stack, stack-head, every figure
      cell its data-label), as the bac général one: it was 798 px wide on a 393 px phone
  PD2 Plan B with NO profile: nothing is read for a default profile (no request, no « profil par défaut », no « pour votre
      profil »); the card says what a profile adds and links « Mon profil »
  PD3 « Compléter ma liste »: the alert no longer promises suggestions; when no filière of the list has a solid sécurité the card's
      heading says so and points elsewhere (no figure, links the router has); on real data the case exists for a bac pro
      (voeux.completer, the page's own source)
  PD4 fees outside « privé payant » (vie.signal, /api/frais): independent re-derivation on the warehouse (own reading of the
      « Par année » line): only the latest campaign, never a paid contract, the amount ONLY when the fiche line is a plain sum,
      else 0 (to read), never under the threshold; the paid rule is unchanged; the badge escapes and ignores anything but a number;
      the route takes no parameter and is shared-cached
  PD5 a licence « accès santé » (L.AS) is named as such: the search card (the layer's own type label), the formation page, the
      indexable page's title and heading; a plain licence never is; on real data same-name twins exist
  PD6 the indexable job page counts what the app counts: `n_depart` and the routes of parcours.for_metier, for every job; its
      description and body print that count; a hostile name is escaped
  PD7 docs and wiring: test file and CI duration, README section, CLAUDE.md rule, nightly browser suite
  PD8 browser (--browser): a phone, bac pro: « Où je me situe » has no horizontal scroll; a formation page with no profile shows
      the Plan B prompt and no table; a bac pro list with no solid sécurité gets the honest card; a fee badge and a L.AS badge on
      the search; 0 JS error
  PD9 mutation test: every seeded bug is caught by the check it targets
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
    """`py`: sources of the modules a mutant changes ({"vie": ..., "seo": ...}); the checks then load them in memory
    (never a source file written from a test)."""

    def __init__(self, db: Path, real: bool = False, js: str | None = None, py: dict | None = None, browser: bool = False):
        self.db, self.real, self.browser = db, real, browser
        self.js = js if js is not None else (STATIC / "app.js").read_text()
        self.py = py or {}

    def src(self, name: str) -> str:
        return self.py.get(name) or apitext.chemin(PKG / f"{name}.py").read_text()

    def module(self, name: str):
        """The package module, or the mutant's source executed as a module of the package (relative imports work)."""
        import importlib
        real = importlib.import_module(f"suptracker.{name}")
        if name not in self.py:
            return real
        import types
        m = types.ModuleType(f"suptracker.{name}")
        m.__package__ = "suptracker"
        m.__file__ = real.__file__
        exec(compile(self.py[name], real.__file__, "exec"), m.__dict__)  # noqa: S102  a mutant, in memory
        return m


def top(js: str, name: str) -> str:
    import redteam_lecture as RL
    return RL.top(js, name)


def defs(js: str, names) -> str:
    return "\n".join(top(js, n) for n in names)


def node(prog: str, data=None):
    r = nodefile.run(["node", "-e", "const IN = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n" + prog],
                     input=json.dumps(data), capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


def con_of(c: Ctx):
    import duckdb
    return duckdb.connect(str(c.db), read_only=True)


# ------------------------------------------------------------------------------------------------------- PD1 stacked table
@check("PD1 « Où je me situe », bac techno / pro: the filières table is stacked, every figure cell labelled")
def pd1(c: Ctx):
    bad = []
    fn = top(c.js, "stage1SeriesMatrix")
    if '<table class="stack"><tr class="stack-head">' not in fn:
        bad.append("not a stacked table")
    if re.search(r"<table>", fn):
        bad.append("a bare table")
    heads = re.findall(r"<th[^>]*>", fn.split("</tr>")[0])
    cells = re.findall(r"<td[^>]*>", fn)
    labelled = [t for t in cells if "data-label=" in t]
    # the first cell (the filière's name) and the actions cell carry no label, as in the bac général table
    if len(cells) != len(heads) or len(labelled) != len(cells) - 2:
        bad.append(("cells", len(heads), len(cells), len(labelled)))
    if 'class="acts"' not in fn:
        bad.append("actions cell")
    return not bad, f"{len(cells)} cells, {len(labelled)} labelled; problems {bad}"


# ------------------------------------------------------------------------------------------------------- PD2 Plan B, no profile
PB_FAKE = r"""
const calls = [];
const box = { innerHTML: "", dataset: {}, isConnected: true, querySelector: () => null, querySelectorAll: () => [] };
const document = { getElementById: () => box };
const voieParam = () => "";   // audit 8 lot B: the route key (none in these profiles)
const store = { get: (k, d) => (k === "profile" ? IN.profile : d) };
const api = async (u) => { calls.push(u); throw new Error("no server"); };
const fraisLoad = () => Promise.resolve();
const isReo = (p) => !!p && p.statut === "reorientation";
const tip = () => "";
const esc = (s) => String(s ?? "");
const REO_NO_ZONE = "";
const panneHtml = (t) => t, panneBind = () => {};   // audit 10, PR 8: the failed part and its « Réessayer »
const MENTION_CODES = ["sansmention", "ab", "b", "tb", "tbf", "rattrapage"];
const vxProfile = (p) => ({ ...p, serie: ["bg", "bt", "bp"].includes(p.serie) ? p.serie : "bg", moyenne: typeof p.moyenne === "number" ? p.moyenne : null }), mentionParams = (q) => q, lectureOf = () => ({ g: null }), fillZoneTile = () => {};
let planbSeq = 0;
"""


@check("PD2 Plan B with no profile: no request, no default profile, a prompt to « Mon profil »")
def pd2(c: Ctx):
    bad = []
    fn = top(c.js, "loadPlanB")
    if "profil par défaut" in c.js or '"MATHS"' in fn or '"SES"' in fn or 'mention: "ab"' in fn:
        bad.append("a default profile is still read")
    # audit 8 pass 8: loadPlanB asks through planbAsk (the request sent beside the fiche), which calls api()
    prog = PB_FAKE + "let planbEarly = null;\n" + top(c.js, "planbAsk") + fn + """
(async () => {
  await loadPlanB("1234");
  process.stdout.write(JSON.stringify({ calls, html: box.innerHTML }));
})();"""
    o = node(prog, {"profile": None})
    if o["calls"]:
        bad.append(("a request with no profile", o["calls"][:1]))
    if 'href="#/profil"' not in o["html"] or "<table" in o["html"] or "Pour votre profil" in o["html"] or "pour votre profil" in o["html"]:
        bad.append(("the prompt", o["html"][:160]))
    if "Sans profil" not in o["html"]:
        bad.append("does not say why")
    # a stored profile that cannot be read is no profile either (red team of A1): never Maths + SES, assez bien in its place
    for name, prof in (("bac général without specialties", {"statut": "terminale", "serie": "bg", "mention": "ab"}),
                       ("twice the same specialty", {"serie": "bg", "mention": "b", "spe1": "MATHS", "spe2": "MATHS"}),
                       ("no mention", {"serie": "bt"}), ("an unknown series", {"serie": "zz", "mention": "ab"}),
                       ("an unknown mention", {"serie": "bp", "mention": "zz"}), ("not an object", "x"), ("an empty object", {})):
        o1 = node(prog, {"profile": prof})
        if o1["calls"] or 'href="#/profil"' not in o1["html"]:
            bad.append(("an unreadable profile is read", name, o1["calls"][:1]))
    o3 = node(prog, {"profile": {"mention": "tb", "spe1": "MATHS", "spe2": "PC"}})        # an older profile: no series = bac général
    if len(o3["calls"]) != 1 or "spe1=MATHS" not in o3["calls"][0] or "spe2=PC" not in o3["calls"][0]:
        bad.append(("an older bac général profile is no longer read", o3["calls"]))
    # with a profile the request leaves, as before
    o2 = node(prog, {"profile": {"statut": "terminale", "serie": "bt", "mention": "ab", "academie": ""}})
    # audit 8 lot G: Plan B is a private route, the vœu's code in the query (never in the path)
    if len(o2["calls"]) != 1 or not o2["calls"][0].startswith("/api/planb?") or "cod=1234" not in o2["calls"][0]:
        bad.append(("with a profile", o2["calls"]))
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------------------------------------------- PD3 Compléter
def bp_dead_end(con, n: int = 2):
    """A bac pro list whose filières have NO solid sécurité (own reading of journey.stage2's rows): [(code, filière)]."""
    from suptracker import journey as J
    out = []
    for (tk,) in con.execute("""SELECT r.spe_type_key FROM core.taxonomy_rule r JOIN core.taxonomy_link t USING (rule_id)
            JOIN core.formation_year fy USING (session, cod_aff_form)
            WHERE fy.session = (SELECT max(session) FROM core.formation_year) AND fy.fili = 'BTS' AND r.spe_type_key IS NOT NULL
            GROUP BY 1 ORDER BY count(*) DESC LIMIT 2""").fetchall():
        rows = J.stage2(con, None, "ab", tk, None, serie="bp")["formations"]
        solid = {f["filiere"] for f in rows if f["zone"] == "securite" and not f["uncertain"] and not f.get("small_cohort")
                 and not f.get("rate_fragile") and f.get("taux_acces_ens") is not None}
        seen = set()
        for f in rows:
            if f["filiere"] not in solid and f["filiere"] not in seen and f["zone"] in ("cible", "ambitieux"):
                seen.add(f["filiere"])
                out.append((f["cod_aff_form"], f["filiere"]))
                if len(out) >= n:
                    return out
    return out


@check("PD3 « Compléter ma liste »: no promise in the alert; an honest heading and a way out when no filière has a solid sécurité")
def pd3(c: Ctx):
    bad = []
    msg = re.search(r'aucune_securite: "([^"]+)"', top(c.js, "VX_MSG"))
    if not msg or "Ajoutez au moins une formation plus sûre, et parlez-en à votre professeur principal." not in msg.group(1) or "en propose" in msg.group(1):
        bad.append(("alert", msg and msg.group(1)[-90:]))
    fn = top(c.js, "loadCompleter")
    if 'const none = d.filieres.length > 0 && d.filieres.every((g) => !g.formations.length);' not in fn:
        bad.append("the empty case is not read from the answer")
    # 2026-12-12 (A1 left open): the heading is cpPartiel's (redteam_ouverts OV3 runs it); the all-empty case keeps this heading
    if '  if (n && vides === n) return { head: "pas de sécurité solide dans ces filières", note: "" };' not in top(c.js, "cpPartiel") \
            or "<h2>Compléter ma liste : ${cpHead}</h2>" not in fn:
        bad.append("heading")
    m = re.search(r'const ailleurs = none \? `(.*?)` : "";', fn, re.S)
    txt = (m.group(1) if m else "") + "".join(f" <p>{x}</p>" for x in re.findall(r'(?:= |return )[`"]([^`"]{40,})[`"]', top(c.js, "cpAucunePourquoi")))      # sprint 13.1: the reason, a function of its own
    if not m or 'href="#/parcours"' not in txt or 'href="#/carte"' not in txt or "${ailleurs}${proches}${autour}${partielNote}${groups}" not in fn:
        bad.append("way out")
    plain = re.sub(r"\$\{[^{}]*(\{[^{}]*\}[^{}]*)*\}", " x ", re.sub(r"<[^>]+>", " ", txt))
    if re.search(r"\d", plain) or re.search(r"\b(chance|probabilit)", plain, re.I):
        bad.append("a figure or a chance in the message")
    if re.search(r"\b(tu|ton|ta|tes|toi)\b", plain):
        bad.append("tutoiement")
    long = [s for s in re.split(r"(?<=[.!?])\s+", plain) if len(s.split()) > 30]
    if long:
        bad.append(("sentence over 30 words", long[0][:60]))
    n_real = None
    if c.real:
        from suptracker import voeux as V
        con = con_of(c)
        dead = bp_dead_end(con)
        if len(dead) < 2:
            bad.append("no bac pro dead end found on real data (the case the fix is for)")
        else:
            d = V.completer(con, [x[0] for x in dead], serie="bp", mention="ab")
            n_real = len(d["filieres"])
            if not d["needed"] or not d["filieres"] or any(g["formations"] for g in d["filieres"]):
                bad.append(("the page's source disagrees", d["needed"], [len(g["formations"]) for g in d["filieres"]]))
        con.close()
    return not bad, f"real dead-end filières read: {n_real}; problems {bad}"


# ------------------------------------------------------------------------------------------------------- PD4 fees
OWN_EURO = re.compile(r"(\d[\d   .,]*)\s*(?:€|euro)", re.I)      # the red team's own reading: a run of digits and
                                                                            # separators before the sign, cents cut off after


def own_cited(texte: str) -> list[int]:
    out = []
    for m in OWN_EURO.finditer(texte or ""):
        run = re.sub(r"[.,]\d{1,2}$", "", m.group(1).strip("   .,"))      # « 1 970.00 » -> « 1 970 », « 12,50 » -> « 12 »
        last = re.search(r"(?<![\d.,])(?:\d{1,3}(?:[   .]\d{3})+|\d+)$", run)   # the number right before the sign
        if last:
            out.append(int(re.sub(r"\D", "", last.group(0))))
    return out


OWN_NE = re.compile(r"non[\s-]+[ée]ligibles?\b[^€]{0,120}?(\d[\d\s.\u202f\u00a0]{2,})\s*(?:€|euros?)", re.I)


def own_non_eligible(texte):
    """An amount of 1,000 € or more that the line gives for students not eligible to the Region's funding (own reading)."""
    for m in OWN_NE.finditer(texte or ""):
        n = re.sub(r"[\s.\u202f\u00a0]", "", m.group(1))
        if n.isdigit() and int(n) >= 1000:
            return True
    return False


OWN_EXCUSE = re.compile(r"hors|extra|trang|internationa|CFP|XPF|\d\s*F\b|franc|heure|r[ée]gion|opco|allocation|couverts?|dossier"
                        r"|non ressortissants de l.UE\b|[ée]tudiants de l.UE\b[^€\d]{0,60}pour les autres", re.I)
# owner's list of 2026-12-13: a one-off application fee never lifts a plain sum over the threshold (own reading, independent)
OWN_DOSSIER = re.compile(r"(\d[\d \u00a0]*)\s*(?:€|euros?)\s*(?:de\s+)?frais\s+de\s+dossier|frais\s+de\s+dossier\s*:\s*(\d[\d \u00a0]*)\s*(?:€|euros?)", re.I)


def own_dossier(texte: str | None) -> int:
    return sum(int(re.sub(r"\D", "", a or b)) for a, b in OWN_DOSSIER.findall(texte or ""))


def own_large(texte: str) -> bool:
    """The red team's loose reading: the line carries a number of 1,000 or more that is not a year or a school year."""
    t = re.sub(r"\b(?:19|20)\d{2}\s*[/-]\s*(?:19|20)?\d{2}\b", " ", texte or "")[:2000]
    if any(a >= 1000 for a in own_cited(t)):
        return True
    for m in re.finditer(r"(?<![\d.,/-])\d{1,3}(?:[ \u00a0\u202f.,]\d{3})+(?![\d/-])|(?<![\d.,/-])\d{4,6}(?![\d/-])", t):
        n = int(re.sub(r"\D", "", m.group(0)))
        year = re.fullmatch(r"\d{4}", m.group(0)) and 1900 <= n <= 2100 and m.start() > 0 and not re.match(r"[.,]\d", t[m.end():])
        if n >= 1000 and not year:
            return True
    return False


# real « Par année » lines the two red-team agents of sprint A1 read: (line, is a fee of 1,000 EUR or more for every student)
A_LIRE = [
    ("CVEC 105 € + Droits inscription 628 € (2895 € pour les élèves hors Union Européenne) (tarifs 2025)", False),
    ("178 euros (2 895 € pour les étudiants internationaux) (Montant pour 2025/2026)", False),
    ("Droits d'inscription 178 euros ou 2895 €pour les étudiants étrangers+ 105 euros CVEC", False),
    ("178 € (étudiants UE) / 2 895 € (étudiants hors UE) (Montant pour 2025/2026)", False),
    ("628 € - Etudiants extracommunautaires (droits d'inscription différenciés) : 1182.30 € (Montant pour 2025/2026)", False),
    ("Droits d'inscription:178€ + CVEC: 105€ ( 2025). Droits d'inscription candidats extra communautaires : 2850 € /an (arrêté du 19 avril 2019)", False),
    ("175 euros/an (2850 euros/an si nationalité hors UE) + 103 euros de CVEC + 20 euros achat tenue", False),
    ("178 € frais inscription universitaire+103€ cotisation CVEC exonérés sur justificatif de bourse, + 2770 € uniquement pour les candidats hors Union Européenne.", False),
    ("Frais de scolarité 178€ CVEC 105€ Tarifs notés sur les sites des IFSI. Étudiants étrangers < 2ans sur le territoire Français 2770€", False),
    ("Droits d'inscription: 178 €. Candidats non ressortissants de l'UE, de l'EEE ou de la Suisse: frais différenciés de 2 902 €. (montants 2026-2027)", False),
    ("178 € pour les étudiants de l’UE, de l’EEE ou de Suisse. Pour les autres, 2 909 €, avec un tarif réduit à 178 € selon la situation.", False),
    # 30 December 2026: 20 formations at the national fee still carried the badge (23250, 14 at one university, six more at 920 €)
    ("178 € (étudiants UE) / 2 895 € (étudiants hors UE) et 770 euros de contribution forfaitaire par année de formation", False),
    ("178 € inscription à l'UPJV + 105 € CVEC Attention l'UPJV applique les droits différenciés pour les candidats étrangers Hors UE (2902€ pour 2026/2027)", False),
    ("920 € (origine Zone Européenne) / 1500 € (origine hors Zone Européenne) (Montant pour 2026/2027)", False),
    ("10 900€ (UE) / 11 650€ (Hors UE) + Pack pédagogique : 1080€* (*1ère année uniquement)", True),
    ("178 € + 105 € CVEC, étudiants étrangers : 2 902 €. Frais de laboratoire : 1 400 €", True),
    ("300 € pour les boursiers. Pour les autres, 2 500 €", True),
    ("Français et UE : 2650 € / an - Hors UE : 4850 € / an", True),
    ("1600€ étudiants UE - 8000€ étudiants hors UE", True),
    ("1990 € (4835 € pour les étudiants de nationalité extra-communautaire)", True),
    ("Etudiants UE : 5800€ (tarif de base), 6800€ (tarif hauts revenus) / Hors UE : 10000€", True),
    ("de 566 à 2573 € suivant les revenus familiaux + frais supplémentaires (EPI, séjour international, livres,...).", True),
    ("2100 euros + 600 euros pour un voyage à l'étranger", True),
    ("7150€ + frais de dossier 650€ en première année, années suivantes : 7800€", True),
    ("Entre 2 500 et 11 700 selon les revenus des familles", True), ("1408.30 (Montant pour 2025/2026)", True), ("2200,00", True),
    ("1559 EUR (Montant pour 2025/2026)", True), ("1950 (inscription universitaire comprise)", True), ("2040 - annuel", True),
    ("3100 + 300 euros sorties scolaires", True), ("Contributions différenciées : de 1100 à 2250", True),
    ("178 euros. Des frais spécifiques de 1 216 s'ajoutent aux frais d'inscription de Licence.", True),
    ("10 700 £ (Montant pour 2025/2026)", True), ("£10,965 par an", True), ("environ 10.600£ par année universitaire", True),
    ("71 500 F", False), ("150 000 CFP", False), ("178 euros (Montant pour 2025/2026)", False), ("Gratuit (arrêté du 19 avril 2019)", False),
    ("970 (Montant pour 2025/2026)", False), ("Tarif 2025 : 600", False), ("2019.60 (Montant pour 2025/2026)", True), ("1200 heures de cours, 170 €", False), ("", False), (None, False),
    # owner's list of 2026-12-13: what someone else pays, the non-eligible fee, an allowance, a one-off application fee
    ("8200 € frais de formation (pris en charge généralement par la région Grand Est) + 170 € frais d’inscription par année + 100 € CVEC", False),
    ("178€ Droits inscription. coût de la formation: 7200 euros/an pris en charge par le Conseil Régional ou les OPCO", False),
    ("Droits d'inscription IFSI : 178 € - Acquittement CVEC : 105 € - Etudiants non éligibles au financement Région : 9700 € tarif 2026/2027", False),
    ("Les frais de formation (990 € + 130 € de frais administratifs) sont couverts par l'allocation de stage versée par l'état (1 200 €).", False),
    ("65€ frais de dossier et 1625€ pour un externe /année", True), ("1500 euros (frais de dossier d'inscription : 100 euros)", True),
    ("Frais de dossier : 55 euros, Contribution familiale : 1 500 euros", True),
    ("Candidats financés par la Région : 1ère année : 1070 €, 2ème et 3ème année : 920 € + Droits d'inscription : 175 €/an", True),
    ("9" * 50000 + " euro", False), ("1 111 " * 20000 + "€", True), (HOSTILE + " 1200€", True),
]


@check("PD4 fees outside « privé payant »: re-derived on the warehouse; a figure only from a plain sum; the paid rule unchanged; badge escaped")
def pd4(c: Ctx):
    bad = []
    V = c.module("vie")
    from suptracker import planb as PB
    if tuple(PB.PAID_CONTRACTS) != PAID:
        bad.append("the paid rule changed")
    cases = [("7150€ + frais de dossier 650€, années suivantes : 7800€", 7800), ("1 415 € - en plusieurs fois", 1415), ("2.500 euros", 2500),
             ("12,50 € par repas", 12), ("178 euros (Montant pour 2025/2026)", 178), ("Aucun frais", None), ("", None), (None, None),
             ("frais de 3 000 euro", 3000), ("1 970.00 euros (paiement en 8 prélèvements)", 1970), ("119.40 € par mois sur 10 mois", 119), ("160.00€ + 105.00€", 160), ("2026/2027", None), (HOSTILE + " 1200€", 1200),
             ("628 € (2895 € pour les élèves hors Union Européenne)", 628), ("Français et UE : 2650 € / an - Hors UE : 4850 € / an", 2650)]
    for t, want in cases:
        if V.plus_grand_montant(t) != want:
            bad.append(("plus_grand_montant", t, V.plus_grand_montant(t)))
    import time as _t
    t0 = _t.monotonic()
    for t, want in A_LIRE:
        try:
            got = V.frais_a_lire(t)
        except Exception as e:                                          # third-party text must never raise
            got = repr(e)[:40]
        if got is not want:
            bad.append(("frais_a_lire", (t or "")[:50], got))
    if _t.monotonic() - t0 > 2:
        bad.append(("reading a long line takes seconds", round(_t.monotonic() - t0, 1)))
    n = n_lire = 0
    if c.real:
        con = con_of(c)
        d = V.signal(con)
        seuil = d["seuil"]
        if seuil != 1000 or set(d) != {"seuil", "frais", "non_eligibles"}:
            bad.append(("payload", seuil, sorted(d)))
        last = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        rows = {}
        for cod, contrat, texte, montant in con.execute("""SELECT fy.cod_aff_form, fy.contrat_etab, f.texte, f.montant
                FROM core.formation_year fy JOIN core.vie_frais f USING (cod_aff_form)
                WHERE fy.session = ? AND lower(trim(f.rubrique)) = 'par année' ORDER BY fy.cod_aff_form, f.rang DESC""", [last]).fetchall():
            rows[cod] = (contrat, texte, montant)                       # the first line by rank wins (DESC, overwritten)
        # January 2027, sprint 1: the formations new on the newest map too, their status read in the map's own file
        if con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'core' AND table_name = 'carto_nouvelle'").fetchone()[0]:
            seen = 0
            for cod, types_etab, texte, montant in con.execute("""SELECT n.cod_aff_form, n.types_etab, f.texte, f.montant
                    FROM core.carto_nouvelle n JOIN core.vie_frais f USING (cod_aff_form)
                    WHERE NOT n.apprentissage AND lower(trim(f.rubrique)) = 'par année'
                      AND n.cod_aff_form NOT IN (SELECT cod_aff_form FROM core.formation_year WHERE session = ?)
                    ORDER BY n.cod_aff_form, f.rang DESC""", [last]).fetchall():
                rows[cod] = (PAID[0] if (types_etab or "").strip() == "Privés" else types_etab, texte, montant)
                seen += 1
            if con.execute("SELECT count(*) FROM core.carto_nouvelle").fetchone()[0] and seen < 100:
                bad.append(("new formations not read", seen))
        want = {}
        for cod, (contrat, texte, montant) in rows.items():
            if contrat in PAID:
                continue
            if montant is not None:
                if montant >= 1000 and montant - own_dossier(texte) >= 1000:
                    want[cod] = montant
            elif own_large(texte):
                want[cod] = 0
        got = d["frais"]
        # owner, 2026-12-13: the fee of students the Region does not fund keeps « à lire », listed apart so the page says whom it concerns
        ne = d["non_eligibles"]
        own_ne = sorted(k for k, (contrat, texte, montant) in rows.items()
                        if contrat not in PAID and montant is None and own_non_eligible(texte))
        if ne != own_ne:
            bad.append(("non-eligible list differs from the independent reading", ne[:5], own_ne[:5]))
        for k in own_ne:
            want[k] = 0
        if ne != sorted(set(ne)) or any(got.get(k) != 0 or not re.search(r"non[\s-]+[ée]ligible", rows.get(k, (0, "", 0))[1] or "", re.I) for k in ne):
            bad.append(("non-eligible list", ne[:5]))
        n, n_lire = len(got), sum(1 for v in got.values() if v == 0)
        diff = [(k, got.get(k), want.get(k)) for k in set(got) | set(want) if got.get(k) != want.get(k)]
        # the looser reading (any number of 1,000 or more that is not a year) sees amounts the module rightly leaves out:
        # each such line must name students from outside the EU, francs or hours; a few dozen at most
        extra = [x for x in diff if x[1] is None and x[2] == 0]
        unexplained = [x[0] for x in extra if not OWN_EXCUSE.search(rows[x[0]][1] or "")]
        if [x for x in diff if x not in extra] or len(extra) > max(5, n // 15) or len(unexplained) > 3:
            bad.append(("differs from the independent reading", len(diff), len(extra), unexplained[:3], [x for x in diff if x not in extra][:3]))
        if any(not isinstance(v, int) or isinstance(v, bool) or (v != 0 and v < seuil) for v in got.values()):
            bad.append("an amount under the threshold or not an integer")
        if n < 500 or n_lire < 100 or n - n_lire < 100:
            bad.append(("unexpectedly few", n, n_lire))
        con.close()
    # the page: escapes, ignores what is not a number, never a figure for 0
    prog = defs(c.js, ["esc", "fmt", "tipTxt", "FRAIS", "FRAIS_HELP", "FRAIS_LIRE_HELP", "FRAIS_NE_HELP", "fraisBadge", "PAID_TXT", "PAID_HELP", "paidBadge"]) + """
const wait = fraisBadge(IN.H, " · ");                  // before the answer: an empty hidden mark, escaped, no figure
Object.assign(FRAIS, IN.F, { lu: true, ne: new Set(["5"]) });
process.stdout.write(JSON.stringify({ wait, a: fraisBadge("1"), z: fraisBadge("2"), ne: fraisBadge("5"), h: fraisBadge("3"), neg: fraisBadge("4"), none: fraisBadge("9"),
  proto: fraisBadge("constructor"), paid: paidBadge({ paid: true, cod_aff_form: "1" }), free: paidBadge({ paid: false, cod_aff_form: "1" }, " · "),
  nocode: paidBadge({ paid: false }) }));"""
    o = node(prog, {"H": HOSTILE, "F": {"seuil": 1000, "frais": {"1": 7800, "2": 0, "3": HOSTILE, "4": -5, "5": 0}}})
    if "selon le financement" not in o["ne"] or "non éligibles au financement de la Région" not in o["ne"] or "selon le financement" in o["z"]:
        bad.append(("the non-eligible fee badge does not say whom it concerns", o["ne"][-80:]))
    if "7\u202f800 € par an" not in o["a"] and "7 800 € par an" not in o["a"].replace("\u00a0", " ").replace("\u202f", " "):
        bad.append(("amount badge", o["a"][-60:]))
    if not re.fullmatch(r'<span data-frais="[^"<>]*" data-sep=" · " hidden></span>', o["wait"]) or "<img" in o["wait"]:
        bad.append(("the mark drawn before the answer", o["wait"][:80]))
    # no page waits for /api/frais (red team of A1): the router asks and fills after each page, nothing awaits it
    after = re.search(r"function a11yAfterRoute\(\) \{\n([^\n]*)", c.js)
    badge = re.search(r"function fraisBadge\(cod, sep = \"\"\) \{\n(.*?)\n\}", c.js, re.S)
    if not after or "fraisFill()" not in after.group(1) or "fraisLoad()" in after.group(1) \
            or not badge or not re.search(r"if \(!FRAIS\.lu\) \{[^}]*fraisLoad\(\);[^}]*data-frais", badge.group(1)):
        bad.append("the fees are no longer asked by the first row that needs them (never before a page's first screen), or the router no longer fills the marks")
    if re.search(r"await\s+frais|fraisLoad\(\)\s*\]|,\s*fraisLoad\(\)\s*\)", c.js) or "FRAIS.lu = true;\n    fraisFill();" not in c.js:
        bad.append("a page waits for /api/frais, or the answer no longer fills the marks")
    if "à lire sur la fiche" not in o["z"] or re.search(r"\d", re.sub(r"<[^>]+>", "", o["z"])):
        bad.append(("to-read badge", o["z"][-60:]))
    if o["h"] or o["neg"] or o["none"] or o["proto"] or o["nocode"]:
        bad.append(("a badge from a non-number", o["h"], o["neg"], o["none"], o["proto"], o["nocode"]))
    if "privé payant" not in o["paid"] or "frais-b" in o["paid"] or not o["free"].startswith(" · ") or "frais : " not in o["free"]:
        bad.append(("paidBadge", o["paid"][-40:], o["free"][:40]))
    if "<img" in "".join(o.values()):
        bad.append("unescaped")
    api = c.src("api")
    m = re.search(r'@app\.get\("/api/frais"\)\ndef (\w+)\(\):', api)
    if not m:
        bad.append("the route takes a parameter or is gone")
    from suptracker import cache as CACHE
    pol = [p for p in CACHE.RULES if p[0] == r"/api/frais"] if hasattr(CACHE, "RULES") else None
    if '(r"/api/frais", PUBLIC,' not in (PKG / "cache.py").read_text():
        bad.append(("cache policy", pol))
    return not bad, f"{n} formations flagged, {n_lire} to read; problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------- PD5 L.AS
@check("PD5 L.AS named: search card, formation page, indexable page; never a plain licence; same-name twins exist")
def pd5(c: Ctx):
    bad = []
    from suptracker import carte as CA
    label = CA.diplome_of("Licence_Las", "Licence - Droit-économie-gestion", "Droit", "Licence - Portail Droit")[0]
    cc = top(c.js, "carteCard")
    if f'lasBadge(f.diplome === "{label}")' not in cc:
        bad.append(("the search card reads another label than the layer's", label))
    vf = top(c.js, "viewFormation")
    if 'lasBadge(r.fili === "Licence_Las")' not in vf:
        bad.append("formation page")
    o = node(defs(c.js, ["esc", "tipTxt", "LAS_HELP", "lasBadge"]) + "\nprocess.stdout.write(JSON.stringify([lasBadge(true), lasBadge(false), lasBadge(undefined)]));")
    if "L.AS" not in o[0] or "accès santé" not in o[0] or o[1] or o[2]:
        bad.append(("badge", o))
    S = c.module("seo")
    base = {"lib_for_voe_ins": "Licence - Portail Droit", "fil_lib_voe_acc": "Droit", "ville_etab": "Lyon", "g_ea_lib_vx": "Université X",
            "session": 2025, "acad_mies": "Lyon", "contrat_etab": "Public", "select_form": "formation non sélective", "cod_aff_form": "1",
            "taux_acces_ens": 50.0, "acc_tot": 10, "capa_fin": 10, "metiers": [], "related": [], "admis": {}, "rapport": None}
    t_las, t_lic = S.formation_title({**base, "fili": "Licence_Las"}), S.formation_title({**base, "fili": "Licence"})
    if "L.AS" not in t_las or "L.AS" in t_lic or t_las == t_lic:
        bad.append(("titles", t_las[:70], t_lic[:70]))
    try:
        b_las, b_lic = S.formation_body({**base, "fili": "Licence_Las"}), S.formation_body({**base, "fili": "Licence"})
        if "L.AS" not in b_las or "L.AS" in b_lic:
            bad.append("indexable body")
    except Exception as e:  # noqa: BLE001  the body needs more keys than this record: read the source then
        if "las(r)" not in c.src("seo").split("def formation_body")[1].split("def ")[0]:
            bad.append(("indexable body", type(e).__name__))
    twins = None
    if c.real:
        con = con_of(c)
        twins = con.execute("""SELECT count(*) FROM core.formation_year a JOIN core.formation_year b
            ON a.session = b.session AND a.cod_uai = b.cod_uai AND a.lib_for_voe_ins = b.lib_for_voe_ins
            WHERE a.session = (SELECT max(session) FROM core.formation_year) AND a.fili = 'Licence_Las' AND b.fili = 'Licence'""").fetchone()[0]
        if twins < 50:
            bad.append(("few twins: check the rule still applies", twins))
        con.close()
    return not bad, f"same-name licence / L.AS twins: {twins}; problems {bad}"


# ------------------------------------------------------------------------------------------------------- PD6 job page
@check("PD6 the indexable job page counts what the app counts (n_depart, routes), for every job; hostile names escaped")
def pd6(c: Ctx):
    bad = []
    S = c.module("seo")
    fake = {"id": "MET.1", "nom": HOSTILE, "niveau_acces_min": "bac + 5", "diplomes": [{"libelle": HOSTILE, "niveau": "bac + 5", "parcoursup": False}],
            "n_formations": 0, "parcours": {"statut": "postbac", "n_depart": 1234, "routes": [
                {"entree_info": {"libelle": HOSTILE, "n_formations": 1234, "places": 5678}, "etapes": [{"libelle": HOSTILE}],
                 "formations": [["77", HOSTILE, HOSTILE], ["78", HOSTILE, HOSTILE], ["79", "B", "Ville"]]}]}}
    body, desc = S.metier_body(fake), S.metier_description(fake)
    if "<img" in body or "1\u202f234" not in body.replace("\u00a0", "\u202f") and "1 234" not in body.replace("\u202f", " ").replace("\u00a0", " "):
        bad.append(("body", "<img" in body))
    if "1 234" not in desc.replace("\u202f", " ").replace("\u00a0", " "):
        bad.append(("description", desc[:120]))
    if body.count('href="/formation/7') != 2:
        bad.append(("an establishment is listed once", body.count('href="/formation/7')))
    for statut, want in (("sans_postbac", "ne demande pas d’études"), ("hors_parcoursup", None)):
        b = S.metier_body({**fake, "parcours": {"statut": statut, "n_depart": 0, "routes": []}})
        if (want and want not in b) or "Pour commencer sur Parcoursup" in b:
            bad.append(("statut", statut))
    # a job « sans études après le bac » WITH routes: the sentence, then the app's count and routes (red team of A1)
    b = S.metier_body({**fake, "parcours": {**fake["parcours"], "statut": "sans_postbac"}})
    d2 = S.metier_description({**fake, "parcours": {**fake["parcours"], "statut": "sans_postbac"}})
    if "ne demande pas d’études" not in b or "Pour commencer sur Parcoursup" not in b or "1 234" not in d2.replace("\u202f", " ").replace("\u00a0", " "):
        bad.append("a job without studies and with routes: the page and the app disagree")
    # the rows are a sample, said; a paid formation carries the app's words (planb.paid, the row's 10th value)
    paid = {**fake, "parcours": {"statut": "postbac", "n_depart": 2, "routes": [{"entree_info": {"libelle": "X", "n_formations": 2},
            "formations": [["81", "École A", "Aix", "Aix-Marseille", 10, "L", 50.0, 1.0, 2.0, True],
                           ["82", "Lycée B", "Lyon", "Lyon", 10, "L", 50.0, 1.0, 2.0, False]]}]}}
    b = S.metier_body(paid)
    if b.count("privé payant") != 1 or b.index("privé payant") > b.index("Lycée B") or "Par exemple" not in b:
        bad.append("the job page's rows: no paid mark, or not said to be examples")
    if "Pour commencer" in S.metier_body({**fake, "parcours": None}):
        bad.append("no routes table: a count was invented")
    n = zero = 0
    if c.real:
        from suptracker import metiers as MT
        con = con_of(c)
        ids = [r[0] for r in con.execute("SELECT met_id FROM core.onisep_metier ORDER BY met_id").fetchall()]
        step = max(1, len(ids) // 180)
        for mid in ids[::step]:
            d = MT.detail(con, mid)
            if d is None:
                continue
            n += 1
            p = d.get("parcours") or {}
            want = (p.get("n_depart") or 0) if p.get("routes") else 0     # whatever the status: what the app's tile prints
            got, routes = S.metier_depart(d)
            txt = (S.metier_description(d) + S.metier_body(d)).replace("\u202f", " ").replace("\u00a0", " ")
            if got != want or len(routes) != (len(p.get("routes") or []) if want else 0):
                bad.append(("count", mid, got, want))
            elif want and (f"{want:,}".replace(",", " ") + (" formations Parcoursup" if want > 1 else " formation Parcoursup")) not in txt:
                bad.append(("the page does not print the app's count", mid, want))
            if p.get("statut") == "sans_postbac" and "ne demande pas d’études" not in txt:
                bad.append(("a job without studies no longer says so", mid))
            zero += not want
        con.close()
        if n < 40 or zero == n:
            bad.append(("sample", n, zero))
    return not bad, f"{n} jobs compared ({zero} without a Parcoursup start); problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------- PD7 docs
@check("PD7 docs and wiring: test file and CI duration, README section, CLAUDE.md rule, nightly browser suite")
def pd7(c: Ctx):
    bad = []
    if not (ROOT / "tests" / "test_debloques.py").exists():
        bad.append("test file")
    if "tests/test_debloques.py" not in json.loads((ROOT / "tests" / "durations.json").read_text()):
        bad.append("CI duration")
    if "Parcours débloqués" not in (ROOT / "README.md").read_text():
        bad.append("README")
    if "Parcours débloqués" not in memoire.texte():
        bad.append("CLAUDE.md")
    import browser_nightly as BN
    if "debloques" not in BN.SUITE or "PD8" not in BN.SUITE.get("debloques", ()):
        bad.append("nightly browser suite")
    if "debloques" not in BN.SECONDS:
        bad.append("browser seconds")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------------------------------------------- PD8 browser
BROWSER = r"""
const { chromium } = require('playwright');
const base = process.argv[1], P = JSON.parse(process.argv[2]);
(async () => {
  const b = await chromium.launch(); const errs = []; const out = {};
  const open = async (name, profile, codes, hash, wait) => {
    const ctx = await b.newContext({ viewport: { width: 393, height: 851 }, isMobile: true, hasTouch: true });
    await ctx.route(/tile\.openstreetmap\.org/, (r) => r.abort());
    await ctx.addInitScript(([pr, cs]) => { try { if (pr) localStorage.setItem('profile', JSON.stringify(pr)); if (cs) localStorage.setItem('voeux', JSON.stringify(cs)); } catch (e) {} }, [profile, codes]);
    const p = await ctx.newPage(); p.on('pageerror', (e) => errs.push(name + ': ' + e.message));
    await p.goto(base + '/' + hash);
    await p.waitForSelector(wait, { timeout: 90000 }).catch(() => {});
    await p.waitForTimeout(1200);
    return [ctx, p];
  };
  const width = (p) => p.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
  let [ctx, p] = await open('parcours', P.bp, null, '#/parcours', 'table.stack');
  out.parcours = { w: await width(p), stack: await p.$$eval('table.stack tr.stack-head', (t) => t.length), labels: await p.$$eval('table.stack td[data-label]', (t) => t.length) };
  await ctx.close();
  [ctx, p] = await open('planb', null, null, '#/f/' + P.formation, '#planb-sans-profil');
  out.planb = await p.evaluate(() => { const e = document.getElementById('planb'); return { prompt: !!document.getElementById('planb-sans-profil'), link: !!(e && e.querySelector('a[href="#/profil"]')), table: !!(e && e.querySelector('table')), text: e ? e.textContent : '' }; });
  out.planb.w = await width(p);
  await ctx.close();
  [ctx, p] = await open('completer', P.bp, P.dead, '#/voeux', '#cp-aucune');
  out.completer = await p.evaluate(() => { const e = document.getElementById('vx-completer'); return { none: !!document.getElementById('cp-aucune'), h2: e && e.querySelector('h2') ? e.querySelector('h2').textContent : '', add: e ? [...e.querySelectorAll('[data-vxadd]')].filter((x) => !x.closest('.cp-acces')).length : -1, acces: e ? [...e.querySelectorAll('.cp-acces')].map((x) => x.textContent) : [],
    alert: (document.querySelector('.vx-alert') || { textContent: '' }).textContent }; });
  out.completer.w = await width(p);
  await ctx.close();
  [ctx, p] = await open('frais', null, null, '#/s/' + encodeURIComponent(P.fraisWords), '.rc');
  await p.waitForSelector('.frais-b', { timeout: 30000 }).catch(() => {});
  out.frais = { badges: await p.$$eval('.frais-b', (t) => t.map((x) => x.textContent)), w: await width(p) };
  await ctx.close();
  if (P.lasCode) {
  [ctx, p] = await open('las', null, null, '#/s/' + encodeURIComponent(P.lasWords), '.rc');
  await p.waitForTimeout(1500);
  out.las = { cards: await p.$$eval('.rc', (t) => t.map((x) => [x.dataset.rdip, !!x.querySelector('.las-b')])), w: await width(p) };
  await p.goto(base + '/#/f/' + P.lasCode);
  await p.waitForSelector('.fhead-lib', { timeout: 60000 }).catch(() => {});
  await p.waitForFunction(() => !/Chargement/.test(document.querySelector('.fhead').textContent), null, { timeout: 60000 }).catch(() => {});
  out.las.page = await p.$eval('.fhead-lib', (e) => !!e.querySelector('.las-b')).catch(() => false);
  await ctx.close();
  }
  await b.close();
  process.stdout.write(JSON.stringify({ out, errs }));
})();
"""


@check("PD8 browser (--browser): bac pro phone journeys, Plan B with no profile, the fee and L.AS badges; 0 JS error, no horizontal scroll")
def pd8(c: Ctx):
    import os
    import socket
    import subprocess
    if not c.browser:
        return True, "skipped (run with --browser)"
    con = con_of(c)
    dead = [x[0] for x in bp_dead_end(con)]
    V = c.module("vie")
    sig = V.signal(con)["frais"]
    last = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    # owner, 2026-12-22 (PR 288): from the 2027 map on, a formation off the newest map leaves the lists: the journeys pick
    # formations still on it (core.carto_nouvelle), else nothing changes
    newest = con.execute("""SELECT count(*) FROM information_schema.tables WHERE table_schema = 'core'
                            AND table_name = 'carto_nouvelle'""").fetchone()[0] and con.execute("SELECT count(*) FROM core.carto_nouvelle").fetchone()[0]
    onmap = " AND {c} IN (SELECT cod_aff_form FROM core.carto_nouvelle)" if newest else ""
    # an establishment whose every formation of the campaign is flagged, found by its own name (two distinctive words)
    fr = con.execute(f"""SELECT g_ea_lib_vx, count(*) n, count(*) FILTER (WHERE cod_aff_form IN ({",".join("?" * len(sig))})) k
        FROM core.formation_year WHERE session = ?{onmap.format(c="cod_aff_form")} GROUP BY 1 HAVING n = k AND n BETWEEN 2 AND 8 ORDER BY 1 LIMIT 1""", [*sig, last]).fetchone()
    las = con.execute("""SELECT a.cod_aff_form, a.g_ea_lib_vx, a.fil_lib_voe_acc FROM core.formation_year a JOIN core.formation_year b
        ON a.session = b.session AND a.cod_uai = b.cod_uai AND a.lib_for_voe_ins = b.lib_for_voe_ins
        WHERE a.session = ? AND a.fili = 'Licence_Las' AND b.fili = 'Licence'""" + onmap.format(c="a.cod_aff_form")
        + onmap.format(c="b.cod_aff_form") + " ORDER BY 1 LIMIT 1", [last]).fetchone()
    form = con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND fili = 'BTS'" + onmap.format(c="cod_aff_form")
                       + " ORDER BY 1 LIMIT 1", [last]).fetchone()[0]
    con.close()
    P = {"bp": {"statut": "terminale", "serie": "bp", "mention": "ab", "academie": ""}, "dead": dead, "formation": form,
         "fraisWords": fr[0], "lasWords": f"{las[1]} {las[2]}" if las else None, "lasCode": las[0] if las else None}
    # PR 288: the 2027 map lists no L.AS (the reform's « Licence Portail Santé » replace them): the L.AS journey has nothing to
    # open then, said in the result; the badge's code stays checked by PD5. Without the newest map, still required
    if las is None and not newest:
        return False, "no L.AS paired with a licence in the latest campaign"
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
        r = nodefile.run(["node", "-e", BROWSER, f"http://127.0.0.1:{port}", json.dumps(P)], capture_output=True, text=True, timeout=600)
    finally:
        srv.terminate()
    if r.returncode:
        return False, r.stderr[-400:]
    o = json.loads(r.stdout)
    v, bad = o["out"], list(o["errs"])
    for k in v:
        if v[k]["w"][0] > v[k]["w"][1] + 1:
            bad.append((k, "horizontal scroll", v[k]["w"]))
    if not v["parcours"]["stack"] or v["parcours"]["labels"] < 4:
        bad.append(("parcours", v["parcours"]))
    pb = v["planb"]
    if not pb["prompt"] or not pb["link"] or pb["table"] or "votre profil (" in pb["text"]:
        bad.append(("planb", pb["text"][:120]))
    cp = v["completer"]
    if not cp["none"] or "pas de sécurité solide" not in cp["h2"] or cp["add"] != 0 or "en propose" in cp["alert"] or any(
            "Ce ne sont pas des sécurités solides" not in t for t in cp["acces"]):      # owner, 27 December 2026: the most reachable ones, said for what they are
        bad.append(("completer", cp))
    if not v["frais"]["badges"] or any(not re.match(r"frais(\s: [\d\s\u202f\u00a0]+\s€ par an| à lire sur la fiche)$", t) for t in v["frais"]["badges"]):
        bad.append(("frais", v["frais"]["badges"][:3]))
    if P["lasCode"] is None:
        return not bad, f"4 journeys on a phone (no L.AS on the newest map: the L.AS journey has nothing to open); problems {bad[:4]}"
    cards = v["las"]["cards"]
    if not cards or not any(x[1] for x in cards) or any(x[1] != (x[0] == "Licence Accès Santé (L.AS)") for x in cards) or not v["las"]["page"]:
        bad.append(("las", cards[:4], v["las"]["page"]))
    return not bad, f"5 journeys on a phone; problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------- PD9 mutation test
def _mut(s: str, old: str, new: str) -> str:
    assert s.count(old) >= 1, old
    return s.replace(old, new, 1)


def mutants(c: Ctx):
    js, vie, seo = c.js, c.src("vie"), c.src("seo")
    yield "PD1", "bare table", dict(js=_mut(js, '<div class="scroll"><table class="stack"><tr class="stack-head"><th>Filière</th><th>Où vont les ${sl} admis</th>', '<div class="scroll"><table><tr><th>Filière</th><th>Où vont les ${sl} admis</th>'))
    yield "PD1", "a cell without its label", dict(js=_mut(js, '<td class="num" data-label="Part des ${sl} parmi les admis">', '<td class="num">'))
    yield "PD2", "default profile back", dict(js=_mut(js, "  if (!lisible) {\n    if (opts.early) return;\n    box.innerHTML = opts.inline", "  if (false) {\n    if (opts.early) return;\n    box.innerHTML = opts.inline").replace("  const prof = p;\n", '  const prof = p || { serie: "bg", spe1: "MATHS", spe2: "SES", mention: "ab", academie: "" };\n', 1).replace("const pv = p && typeof p === \"object\" ? vxProfile(p) : null;", "const pv = vxProfile(p && typeof p === \"object\" ? p : { serie: \"bg\", spe1: \"MATHS\", spe2: \"SES\", mention: \"ab\" });", 1))
    yield "PD2", "a bac général without specialties read", dict(js=_mut(js, "    && (pv.serie !== \"bg\" || (typeof p.spe1 === \"string\" && typeof p.spe2 === \"string\" && !!p.spe1 && !!p.spe2 && p.spe1 !== p.spe2));", "    ;"))
    yield "PD2", "a profile without a mention read", dict(js=_mut(js, "    && (MENTION_CODES.includes(p.mention) || pv.moyenne !== null)\n", "\n"))
    yield "PD2", "the prompt without its link", dict(js=_mut(js, '<p class="toolbar"><a class="btnlink" href="#/profil">Créer mon profil</a></p></div>`;\n    return;', '</div>`;\n    return;'))
    yield "PD2", "says « pour votre profil » with none", dict(js=_mut(js, "Sans profil, il n'y a rien à comparer : aucun plan B n'est affiché.", "Pour votre profil, aucun plan B."))
    yield "PD3", "the alert promises", dict(js=_mut(js, "une formation plus sûre, et parlez-en", "une formation plus sûre : « Compléter ma liste » en propose, et parlez-en"))
    yield "PD3", "heading always promises", dict(js=_mut(js, '  if (n && vides === n) return { head: "pas de sécurité solide dans ces filières", note: "" };', '  if (n && vides === n) return { head: "des vœux de sécurité possibles", note: "" };'))
    yield "PD3", "no way out", dict(js=_mut(js, "${ailleurs}${proches}${autour}${partielNote}${groups}${paidBox}", "${autour}${partielNote}${groups}${paidBox}"))
    yield "PD3", "a chance in the message", dict(js=_mut(js, "Ce n'est pas un jugement sur votre dossier.", "Vos chances y sont faibles."))
    yield "PD4", "the largest amount shown as the fee", dict(py={"vie": _mut(vie, '                out["frais"][cod] = 0\n', '                out["frais"][cod] = plus_grand_montant(texte)\n')})
    yield "PD4", "the fee of students outside the EU read", dict(py={"vie": _mut(vie, "    amounts = [a for a, hors in montants_cites(texte) if not hors]", "    amounts = [a for a, hors in montants_cites(texte)]")})
    yield "PD4", "the words always with the amount before", dict(py={"vie": _mut(vie, "            after = i == 0 or (i < len(ms) and not (p and h.start() < p.end())\n"
                                                                                               "                               and (_CLAUSE.search(gap[:h.start()]) is not None or _CVEC_APRES.match(gap) is not None))", "            after = i == 0")})
    yield "PD4", "a parenthesis about the amount before given to the next", dict(py={"vie": _mut(vie, " and not (p and h.start() < p.end())", "")})
    yield "PD4", "the CVEC said to be for foreign students", dict(py={"vie": _mut(vie, " or _CVEC_APRES.match(gap) is not None", "")})
    yield "PD4", "« hors zone européenne » not read", dict(py={"vie": _mut(vie, "|(?:de\\s+la\\s+)?zone\\s+)?(?:ue", ")?(?:ue")})
    yield "PD4", "amounts without a euro sign missed", dict(py={"vie": _mut(vie, "or any(a >= FRAIS_SEUIL for a in montants_nus(t))\n", "\n")})
    yield "PD4", "pounds missed", dict(py={"vie": _mut(vie, '("£" in t and any(', '(False and any(')})
    yield "PD4", "a year read as a fee", dict(py={"vie": _mut(vie, " or (re.fullmatch(r\"\\d{4}\", m.group(0)) and 1900 <= int(digits) <= 2100 and m.start() > 0)", "")})
    yield "PD4", "a long line read whole", dict(py={"vie": _mut(vie, "    ms = [m for m in _EUROS.finditer(t) if len(re.sub(r\"\\D\", \"\", m.group(1))) <= 9]", "    ms = list(_EUROS.finditer(t))").replace("FRAIS_TEXTE_MAX = 2000", "FRAIS_TEXTE_MAX = 10 ** 9", 1)})
    yield "PD4", "the search list waits for the fees", dict(js=_mut(js, 'RECO_P = api("/api/reconnaissance").then(async (d) => {', 'RECO_P = Promise.all([api("/api/reconnaissance"), fraisLoad()]).then(async ([d]) => {'))
    yield "PD4", "the fees asked by nobody", dict(js=_mut(js, '    if (typeof fraisLoad === "function") fraisLoad();\n', ""))
    yield "PD4", "the fees asked before every page's first screen", dict(js=_mut(js, "  fraisFill();                                                       // sprint A1", "  fraisLoad(); fraisFill();                                                       // sprint A1"))
    yield "PD4", "the marks never filled", dict(js=_mut(js, "FRAIS.lu = true;\n    fraisFill();", "FRAIS.lu = true;"))
    yield "PD4", "the mark unescaped", dict(js=_mut(js, '`<span data-frais="${esc(cod)}" data-sep="${esc(sep)}" hidden></span>`', '`<span data-frais="${cod}" data-sep="${sep}" hidden></span>`'))
    yield "PD4", "paid contracts flagged too", dict(py={"vie": _mut(vie, '(contrat in planb.PAID_CONTRACTS if vue else', '(False if vue else')})
    yield "PD4", "the new formations of the map forgotten", dict(py={"vie": _mut(vie, 'if vue else cod not in new or new[cod]["payant"])', 'if vue else True)')})
    yield "PD4", "a new fee-charging school flagged twice", dict(py={"vie": _mut(vie, 'cod not in new or new[cod]["payant"])', 'cod not in new)')})
    yield "PD4", "a formation off the campaign and off the map", dict(py={"vie": _mut(vie, 'if vue else cod not in new or new[cod]["payant"])', 'if vue else cod in new and new[cod]["payant"])')})
    yield "PD4", "no threshold on a read amount", dict(py={"vie": _mut(vie, "                if montant >= FRAIS_SEUIL and montant - dossier >= FRAIS_SEUIL:\n", "                if montant >= 0:\n")})
    yield "PD4", "a Region-paid amount read as a fee", dict(py={"vie": _mut(vie, "        why = (\"couvert\" if _COUVERT.search(after) else ", "        why = (None if _COUVERT.search(after) else ")})
    yield "PD4", "the non-eligible fee dropped (owner: kept)", dict(py={"vie": _mut(vie, '            elif any(a >= FRAIS_SEUIL and why == "non_eligible" for a, why in pas_frais_annuels(texte)):', '            elif False:')})
    yield "PD4", "the non-eligible badge unexplained", dict(js=_mut(js, '  if (m === 0 && FRAIS.ne && FRAIS.ne.has(String(cod))) return', '  if (false) return'))
    yield "PD4", "the non-eligible fee read", dict(py={"vie": _mut(vie, "\"non_eligible\" if _NON_ELIGIBLE.search(before)", "None if _NON_ELIGIBLE.search(before)")})
    yield "PD4", "an allowance read as a fee", dict(py={"vie": _mut(vie, "\"allocation\" if _ALLOCATION.search(before)", "None if _ALLOCATION.search(before)")})
    yield "PD4", "the application fee lifts a plain sum", dict(py={"vie": _mut(vie, " and montant - dossier >= FRAIS_SEUIL:", ":")})
    yield "PD4", "« dossier » anywhere before an amount", dict(py={"vie": _mut(vie, "\"dossier\" if _DOSSIER_AVANT.search(dbefore)", "\"dossier\" if _DOSSIER.search(dbefore)")})
    yield "PD4", "older campaigns", dict(py={"vie": _mut(vie, "LEFT JOIN core.formation_year fy ON fy.cod_aff_form = f.cod_aff_form AND fy.session = ?\n                WHERE lower", "LEFT JOIN core.formation_year fy ON fy.cod_aff_form = f.cod_aff_form AND fy.session <= ?\n                WHERE lower")})
    yield "PD4", "decimals read as euros", dict(py={"vie": _mut(vie, r"(?:[.,]\d{1,2})?\s*(?:€|euros?\b)", r"\s*(?:€|euros?\b)")})
    yield "PD4", "badge unescaped number check", dict(js=_mut(js, "if (m === null || !Number.isFinite(m) || m < 0) return \"\";", "if (m === null) return \"\";"))
    yield "PD4", "a figure for a line to read", dict(js=_mut(js, '>frais à lire sur la fiche</span>${tipTxt(FRAIS_LIRE_HELP)}`;', '>frais : ${fmt(FRAIS.seuil)} € ou plus</span>${tipTxt(FRAIS_LIRE_HELP)}`;'))
    yield "PD4", "paid rows get the fee badge too", dict(js=_mut(js, "\n  : x && x.cod_aff_form != null ? fraisBadge(String(x.cod_aff_form), sep) : \"\");", " + (x && x.cod_aff_form != null ? fraisBadge(String(x.cod_aff_form), sep) : \"\"));").replace('<span class="badge warnb" title="${esc(PAID_HELP)}">${PAID_TXT}</span>${tipTxt(PAID_HELP)}`\n', '<span class="badge warnb" title="${esc(PAID_HELP)}">${PAID_TXT}</span>${tipTxt(PAID_HELP)}` : "")\n', 1))
    yield "PD5", "badge on every licence", dict(js=_mut(js, 'lasBadge(f.diplome === "Licence Accès Santé (L.AS)")', "lasBadge(/Licence/.test(f.diplome))"))
    yield "PD5", "formation page silent", dict(js=_mut(js, '${lasBadge(r.fili === "Licence_Las")}', ""))
    yield "PD5", "same title for the twin", dict(py={"seo": _mut(seo, '        return "L.AS " + re.sub(', '        return re.sub(')})
    yield "PD5", "L.AS on a licence", dict(py={"seo": _mut(seo, 'return LAS if r.get("fili") == "Licence_Las" else ""', 'return LAS if (r.get("fili") or "").startswith("Licence") else ""')})
    yield "PD6", "the diplomas' count again", dict(py={"seo": _mut(seo, '    return (p.get("n_depart") or 0, p.get("routes") or []) if p.get("routes") else (0, [])', '    return (d.get("n_formations") or 0, p.get("routes") or []) if p.get("routes") else (0, [])')})
    yield "PD6", "postbac jobs only", dict(py={"seo": _mut(seo, '    return (p.get("n_depart") or 0, p.get("routes") or []) if p.get("routes") else (0, [])', '    return (p.get("n_depart") or 0, p.get("routes") or []) if p.get("statut") == "postbac" else (0, [])')})
    yield "PD6", "no paid mark on the job page", dict(py={"seo": _mut(seo, '{paid if len(f) > 9 and f[9] else ""}', '')})
    yield "PD6", "an unescaped entry", dict(py={"seo": _mut(seo, """return (f'<li>{esc(e.get("libelle") or "")}<span""", """return (f'<li>{e.get("libelle") or ""}<span""")})
    yield "PD6", "establishments repeated", dict(py={"seo": _mut(seo, "            firsts.setdefault((f[1], f[2]), f)", "            firsts.setdefault(f[0], f)")})
    yield "PD6", "a start invented without routes", dict(py={"seo": _mut(seo, '    if not n:\n        return f', '    if False:\n        return f')})


@check("PD9 mutation test")
def pd9(c: Ctx):
    missed, n = [], 0
    for target, name, kw in mutants(c):
        n += 1
        m = Ctx(c.db, c.real, js=kw.get("js", c.js), py=kw.get("py"))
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
