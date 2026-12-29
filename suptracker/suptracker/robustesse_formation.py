"""Robustesse 2035 per FORMATION (owner's PRD 2026-11-16, decisions validated 2026-11-17): built on the per-job model
(robustesse.py), as an ESTIMATION OF THE MODEL, never a forecast for a person, a promise or a chance.

A formation is read through three things (owner, 2026-11-17: « une formation est le résultat des compétences développées par la
théorie, la pratique et l'expérience en entreprise »):

1. Its OUTLETS ω (sum 1), one method per formation, said on the page:
   - « direct »: the jobs of the diploma's Onisep sheet (all at the diploma's level or below: « avec ce diplôme seul »), equal
     weights (Onisep gives none);
   - « poursuite » (licence, LAS; decision 4): the masters of the same university and discipline (sprint 16), weighted by their
     MonMaster admits (people), then the jobs of each master's Onisep sheet, equal within a master; the licence-only jobs are
     shown apart;
   - « famille » (CPGE, PASS, schools, others: no Onisep sheet): the jobs whose route (parcours.py) enters through this
     formation's Parcoursup group, equal weights, a less sure link.
2. Its SKILLS: the RNCP fiche of the diploma (France Compétences: Onisep's own link for licences and DE, the national title for
   BTS and BUT) gives the ROME codes of the jobs it targets; the ROME 4.0 (France Travail) gives each job's competences, which
   France Travail itself classes « technique », « technique expert » or « transverse », and how many job sheets share each one.
   Portable = transverse, or shared by >= PORTABLE_SHEETS job sheets. No text matching (the RNCP blocks are shown verbatim).
3. Its PRACTICE: apprenticeship possible (RNCP access routes); the insertion of the exit diploma where published (InserSup,
   masters of a licence; BTS insertion is at 6 months and stays apart: decision 2).

Score per scenario s (decisions 3 and 5): R(f,s) = 0.60 x Σ ω R_job(m,s) + 0.10 Ins + 0.15 Div + 0.15 Comp, renormalised over
the terms available (a missing term lowers the coverage, never a typed value). R_job = (0.35 IA + 0.25 Dem) / 0.60 per job, so the
first term is the PRD's Σ ω (0.35 IA + 0.25 Dem). Div = normalised Shannon entropy of ω over ISCO major groups (100 x H / ln 10);
Comp = 100 x portable share. Shown: the median of the three scenarios, min-max under it. Confidence = the lowest of freshness,
observed links (method x the jobs' own), agreement (the jobs' own) and coverage; < 0.4 = « données insuffisantes ».
What a student reads (pre-registration v62, December 2026): one of THREE MESSAGES or a silence, from the jobs alone, given only when it holds
under every weight and source tested (robustesse_message; `message`, `cause`, `ocde_confirme` on each block). The five levels
(`echelle`) stay stored for the frozen versions and the diagnostics; no formation screen receives them.
Before v62 the page led with a REPÈRE among the formations of the same filière (decision 1; top / bottom 20 %, cut points measured at
build) and three plain facts; the score is in « Détail du calcul » only.

Apprenticeship offers (owner, 2026-11-20): an offer of the cartographie that SIES does not publish takes the block of its DIPLOMA
(`inherit`) only when every formation of the latest campaign with the same type and mention (`carte.diplome_of`, the offer's own
voted pair) has a block and all those blocks are identical: the score then belongs to the diploma, not to an establishment.
It carries `herite` (how many formations share it) and never enters a repère's ranking (computed before, among SIES rows only).
An offer whose diploma SIES never publishes (titres professionnels, most CSA, the DEUST préparateur en pharmacie) is read through
its OWN national Onisep sheet (`onisep.match_offer`: acronym + exact title) like a « direct » formation (`offer_blocks`); its
national repère is PLACED among the SIES formations' national scores (never added to them), it has no filière repère (no SIES
formation of its filière), and it carries `diplome_offre` (the rule).
A few formations with no outlets of their own lead DIRECTLY to a scored one (owner, 2026-11-20, one explicit rule each in
NEIGHBOUR_RULES): they BORROW its block (`voisine` names it), with the confidence x VOISIN_WEIGHT (below the floor = no score), no
filière repère and a national repère PLACED among the SIES formations' own scores, never added to them.
"""
from __future__ import annotations

import bisect
import csv
import io
import json
import math
import re
import statistics
import unicodedata
import zipfile
from pathlib import Path

import duckdb

from . import robustesse as RJ

MODEL_VERSION = "2027.13-f"
DIR = Path(__file__).resolve().parents[1] / "data" / "rncp"
RNCP_ZIP, ROME_ZIP = "export-fiches-csv.zip", "rome_toutes_donnees.zip"
W_JOBS, W_INS, W_DIV, W_COMP = 0.60, 0.10, 0.15, 0.15
METHOD_WEIGHT = {"direct": 1.0, "poursuite": 0.8, "famille": 0.5, "certification": 0.5}
PORTABLE_SHEETS = 20
REPERE_SHARE = RJ.REPERE_SHARE
MIN_FILIERE = 20                   # fewer scored formations in a filière: the repère is read among all formations
# Owner, 2026-11-22 (model 2027.8-f): what a student and a parent read is a LEVEL, not a score: five levels among the Parcoursup
# formations scored on the common terms (their jobs and their diversity, the national basis), the top 10 %, the next 20 %, the
# 40 % in the middle, then 20 % and 10 %. Each scenario places the formation among that scenario's own scores (ties never above or
# below, `place`'s rule); when the three scenarios disagree (13 % on 2026-11-22, always two NEIGHBOUR levels) both are said.
# The score and the filière repère stay in « Détail du calcul ». Never a chance of admission, never a promise of a job.
ECHELLE = ("tres_robuste", "robuste", "moyenne", "plus_exposee", "tres_exposee")
ECHELLE_PARTS = (0.10, 0.30)       # the top level holds the best 10 %, the first two the best 30 % (and the same at the bottom)
MIN_ECHELLE = 100                  # fewer scored formations nationally: no level (a synthetic warehouse, never the real one)
# owner, 2026-11-18 (thresholds re-set the same day): a licence is scored through its university's masters when they cover at
# least MIN_MASTERS masters or MIN_MASTER_JOBS jobs; otherwise on the licence's own jobs, the masters still shown, the reason said
MIN_MASTERS, MIN_MASTER_JOBS = 1, 1
TOP_JOBS = 8                       # the main outlets listed, only when the cut is not inside a tie (equal weights)
ISCO_GROUPS = 10


def fold(s: str | None) -> str:
    s = unicodedata.normalize("NFKD", (s or "").replace("œ", "oe").replace("Œ", "oe")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def head(title: str | None) -> str:
    """A BTS national title before its options or parcours (RNCP prints the options after the title)."""
    return re.split(r" options? | parcours | specialite ", " " + fold(title) + " ")[0].strip()


# ---------------------------------------------------------------------------------------------------------- sources
def _csv(z: zipfile.ZipFile, part: str, optional: bool = False) -> list[dict]:
    name = next((n for n in z.namelist() if part in n), None)
    if name is None:
        if optional:                                    # an export without that table (the crafted fixture): nothing read
            return []
        raise KeyError(f"RNCP export without its {part} table")
    raw = z.read(name)
    for enc in ("utf-8-sig", "cp1252"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    sep = ";" if text.split("\n", 1)[0].count(";") > text.split("\n", 1)[0].count(",") else ","
    return list(csv.DictReader(io.StringIO(text), delimiter=sep))


def read_rncp(path: Path) -> dict:
    """{fiche: {intitule, abrege, actif, decision, blocs [labels], rome {codes}, apprentissage bool}}."""
    with zipfile.ZipFile(path) as z:
        out = {r["Numero_Fiche"]: {"intitule": r["Intitule"], "abrege": r["Abrege_Libelle"], "actif": r["Actif"] == "ACTIVE",
                                   "decision": r.get("Date_Decision") or "", "blocs": [], "rome": set(), "voies": set()}
               for r in _csv(z, "_Standard_")}
        for r in _csv(z, "_Blocs_"):
            if r["Numero_Fiche"] in out and (r["Bloc_Competences_Libelle"] or "").strip():
                out[r["Numero_Fiche"]]["blocs"].append(r["Bloc_Competences_Libelle"].strip())
        for r in _csv(z, "_Rome_"):
            if r["Numero_Fiche"] in out and r["Codes_Rome_Code"]:
                out[r["Numero_Fiche"]]["rome"].add(r["Codes_Rome_Code"].strip())
        for r in _csv(z, "VoixdAcc"):
            if r["Numero_Fiche"] in out:
                out[r["Numero_Fiche"]]["voies"].add(r["Si_Jury"])
        for r in _csv(z, "_Ancienne_Nouvelle_", optional=True):     # France Compétences' « nouvelle certification »
            if r["Numero_Fiche"] in out and (r.get("Nouvelle_Certification") or "").strip():
                out[r["Numero_Fiche"]].setdefault("suivantes", set()).add(r["Nouvelle_Certification"].strip())
    for v in out.values():
        v["apprentissage"] = any("apprentissage" in x.lower() for x in v["voies"])
        v["suivantes"] = sorted(v.get("suivantes") or ())
    return out


def read_rome(path: Path) -> dict:
    """{competences {ogr: {libelle, sous_cat, eco, num}}, fiche {rome: {ogr}}, partage {ogr: n sheets}, mobilite {rome: {rome}}}."""
    with zipfile.ZipFile(path) as z:
        comp = {r["code_ogr"]: {"libelle": r["libelle_competence"], "sous_cat": r["sous_cat_comp"],
                                "eco": r["transition_eco"] == "O", "num": r["transition_num"] == "O"}
                for r in _csv(z, "referentiel_competence")}
        fiche: dict = {}
        for r in _csv(z, "liens_rome_referentiels"):
            if r["code_ogr"] in comp:
                fiche.setdefault(r["code_rome"], set()).add(r["code_ogr"])
        mob: dict = {}
        for r in _csv(z, "rubrique_mobilite"):
            mob.setdefault(r["code_rome"], set()).add(r["code_rome_cible"])
    partage: dict = {}
    for s in fiche.values():
        for o in s:
            partage[o] = partage.get(o, 0) + 1
    return {"competences": comp, "fiche": fiche, "partage": partage, "mobilite": mob}


def onisep_rncp(sources: dict | None = None) -> dict:
    """{Onisep for_id: RNCP fiche} from each sheet's France Compétences link (licences, DE)."""
    from . import onisep as ON
    src = (ON.find_sources() if sources is None else sources).get("formations")
    if not src:
        return {}
    out = {}
    for f in ON._xml_root(src).iter("formation"):
        m = re.search(r"francecompetences\.fr/recherche/rncp/(\d+)", f.findtext("url") or "")
        if m:
            out[f.findtext("identifiant")] = "RNCP" + m.group(1)
    return out


def tight(s: str | None) -> str:
    """fold() without spaces: « éco-conception » = « Ecoconception », « l’industrie » = « l'industrie » (format only)."""
    return fold(s).replace(" ", "")


def title_index(rncp: dict) -> dict:
    """{("BTS", head): [fiches]} and {("BUTsp", spécialité): {parcours: [fiches]}} (spellings folded by tight())."""
    idx: dict = {}
    for k, v in rncp.items():
        if v["abrege"] == "BTS":
            idx.setdefault(("BTS", head(v["intitule"])), []).append(k)
        elif v["abrege"] == "BUT":
            sp, _, pa = v["intitule"].partition(":")
            idx.setdefault(("BUTsp", tight(sp)), {}).setdefault(tight(pa), []).append(k)
    return idx


def but_parcours(parcours: dict, pa: str) -> list:
    """Codex (PR #82): the fiches of the SAME parcours only, never another parcours of the specialty. Same title once
    folded; else the one parcours whose title is a prefix of the other (« … des matériaux » = « … des matériaux et des
    produits »), only when exactly one parcours of the specialty matches; else nothing."""
    t = tight(pa)
    if not t:
        return []
    if t in parcours:
        return parcours[t]
    hits = [k for k in parcours if k and (k.startswith(t) or t.startswith(k))]
    return parcours[hits[0]] if len(hits) == 1 else []


def pick(fiches: list, rncp: dict) -> str | None:
    """The fiche to read among several of one title: one with content, the ACTIVE one first, then the latest decision."""
    ok = [k for k in fiches or () if rncp[k]["blocs"] or rncp[k]["rome"]]

    def date(k):
        p = rncp[k]["decision"].split("/")
        return "".join(reversed(p)) if len(p) == 3 else rncp[k]["decision"]
    return max(ok, key=lambda k: (rncp[k]["actif"], date(k), k)) if ok else None


def rncp_of(for_id: str | None, label: str | None, on_link: dict, idx: dict, rncp: dict) -> tuple[str | None, str | None]:
    """(fiche, method): Onisep's own link first, else the national BTS / BUT title."""
    if not for_id:
        return None, None
    if on_link.get(for_id) in rncp:
        return on_link[for_id], "onisep"
    lab = fold(label)
    if lab.startswith("bts "):
        f = pick(idx.get(("BTS", head(lab[4:]))), rncp)
        return (f, "titre") if f else (None, None)
    if lab.startswith("but "):
        sp, _, pa = lab[4:].partition(" parcours ")
        f = pick(but_parcours(idx.get(("BUTsp", tight(sp)), {}), pa), rncp)
        return (f, "titre") if f else (None, None)
    return None, None


def skills(fiche: dict | None, rome: dict) -> dict | None:
    """The competences of the jobs the diploma targets (its RNCP ROME codes), as counts and shares (never a score of a person)."""
    if not fiche or not rome:
        return None
    codes = sorted(c for c in fiche["rome"] if c in rome["fiche"])
    comp = set().union(*(rome["fiche"][c] for c in codes)) if codes else set()
    if not comp:
        return None
    C = rome["competences"]
    port = [o for o in comp if C[o]["sous_cat"] == "Transverse" or rome["partage"].get(o, 0) >= PORTABLE_SHEETS]
    mob = set().union(*(rome["mobilite"].get(c, set()) for c in codes)) - set(codes)
    return {"rome": codes, "n": len(comp), "portables": len(port), "part_portable": round(len(port) / len(comp), 4),
            "transverses": sum(1 for o in comp if C[o]["sous_cat"] == "Transverse"),
            "numeriques": sum(1 for o in comp if C[o]["num"]), "ecologiques": sum(1 for o in comp if C[o]["eco"]),
            "metiers_proches": len(mob)}


# ---------------------------------------------------------------------------------------------------------- scoring
def entropy(weights: dict) -> float | None:
    """100 x Shannon entropy of the weights over the ISCO major groups / ln 10 (fixed bound: versions stay comparable)."""
    p = [w for w in weights.values() if w > 0]
    s = sum(p)
    if not s:
        return None
    return 100 * -sum((w / s) * math.log(w / s) for w in p) / math.log(ISCO_GROUPS)


def major_groups(omega: dict, jobs: dict) -> dict:
    out: dict = {}
    for m, w in omega.items():
        lines = (jobs.get(m) or {}).get("isco") or []
        tot = sum(x.get("poids") or 0 for x in lines)
        for x in lines:
            if tot and x.get("isco"):
                out[x["isco"][0]] = out.get(x["isco"][0], 0) + w * x["poids"] / tot
    return out


def _wmean(pairs):
    s = sum(w for _, w in pairs)
    return sum(v * w for v, w in pairs) / s if s else None


def formation(omega: dict, method: str, jobs: dict, ins: float | None, comp: dict | None) -> dict:
    """One formation's block from its outlets ω, the per-job blocks, the insertion term and the skills."""
    tot = sum(omega.values())
    omega = {m: w / tot for m, w in omega.items()} if tot else {}
    scored = {m: w for m, w in omega.items() if (jobs.get(m) or {}).get("score")}
    cov_jobs = sum(scored.values())
    s_tot = sum(scored.values())
    sw = {m: w / s_tot for m, w in scored.items()} if s_tot else {}
    div = entropy(major_groups(omega, jobs))
    comp_term = 100 * comp["part_portable"] if comp else None
    terms = {"metiers": None, "insertion": ins, "diversite": div, "competences": comp_term}
    scen, common = {}, {}
    for s in ("S1", "S2", "S3"):
        a = sum(w * jobs[m]["scenarios"][s] for m, w in sw.items()) if sw else None
        parts = [(v, wt) for v, wt in ((a, W_JOBS), (ins, W_INS), (div, W_DIV), (comp_term, W_COMP)) if v is not None]
        scen[s] = round(_wmean(parts), 1) if a is not None and parts else None
        # national basis (owner, 2026-11-17): only the terms EVERY formation has (its jobs and their diversity), so that
        # formations of all filières are compared on the same terms
        common[s] = round(_wmean([(a, W_JOBS), (div, W_DIV)]), 1) if a is not None and div is not None else None
        if s == "S2":
            terms["metiers"] = round(a, 1) if a is not None else None
    vals = [v for v in scen.values() if v is not None]
    # confidence: the lowest of four
    fresh = _wmean([(jobs[m]["confiance"]["fraicheur"], w) for m, w in sw.items()]) if sw else 0.0
    observed = METHOD_WEIGHT[method] * (_wmean([(jobs[m]["confiance"]["donnees_observees"], w) for m, w in sw.items()]) or 0.0)
    accord = _wmean([(jobs[m]["confiance"]["accord_sources"], w) for m, w in sw.items()]) if sw else 0.0
    avail = W_JOBS * cov_jobs + sum(wt for v, wt in ((ins, W_INS), (div, W_DIV), (comp_term, W_COMP)) if v is not None)
    comps = {"fraicheur": round(fresh, 3), "donnees_observees": round(observed, 3), "accord_sources": round(accord, 3),
             "couverture": round(avail, 3)}
    conf = min(comps.values())
    shown = len(vals) == 3 and conf >= RJ.CONF_LOW
    ranked = sorted(omega.items(), key=lambda kv: (-kv[1], kv[0]))
    lack = None if shown else manque(omega, sw, jobs, comps)
    lv = {m: (jobs.get(m) or {}).get("repere") or {} for m in omega}
    return {
        "model_version": MODEL_VERSION, "methode": method,
        "score": {"median": statistics.median(vals), "min": min(vals), "max": max(vals),
                  "dependance_scenario": max(vals) - min(vals) > RJ.BADGE_SPREAD} if shown else None,
        "scenarios": scen if shown else None,
        "score_national": statistics.median(common.values()) if shown and None not in common.values() else None,
        "nationaux": dict(common) if shown and None not in common.values() else None,
        "composantes": {k: (round(v, 1) if v is not None else None) for k, v in terms.items()},
        "metiers": {"n": len(omega), "n_notes": len(scored),
                    "n_haut": sum(1 for m in omega if lv[m].get("niveau") == "haut"),
                    "n_bas": sum(1 for m in omega if lv[m].get("niveau") == "bas"),
                    "part_haut_pondere": round(sum(w for m, w in omega.items() if lv[m].get("niveau") == "haut"), 4),
                    "principaux": [[m, round(w, 4)] for m, w in main_jobs(ranked)]},
        "competences": comp,
        "confiance": {"niveau": RJ.level(conf), "valeur": round(conf, 3), **comps},
        "manque": lack,
    }


# owner, 2026-11-29: a formation with a block but no level says WHY, by fixed rules: when none of its jobs has a level, the
# jobs' own reasons (robustesse.MANQUE; one shared by all of them, else « plusieurs » with the count of each); else its lowest
# confidence component under CONF_LOW, in a fixed order. Never a figure, never a level borrowed.
MANQUE_COMPOSANTE = (("couverture", "peu_estimes"), ("donnees_observees", "liens_indirects"),
                     ("accord_sources", "demande_desaccord"), ("fraicheur", "sources_anciennes"))
MANQUE = tuple(RJ.MANQUE) + ("plusieurs", "non_lu", "sans_metiers", "peu_estimes")


def manque(omega: dict, sw: dict, jobs: dict, comps: dict) -> dict:
    if not omega:
        return {"cle": "sans_metiers", "metiers": {}}
    if not sw:
        n: dict = {}
        for m in omega:
            k = (jobs.get(m) or {}).get("manque") or "non_lu"
            n[k] = n.get(k, 0) + 1
        return {"cle": next(iter(n)) if len(n) == 1 else "plusieurs", "metiers": dict(sorted(n.items()))}
    return {"cle": next((name for key, name in MANQUE_COMPOSANTE if comps.get(key, 1.0) < RJ.CONF_LOW), "peu_estimes"),
            "metiers": {}}


def enough_masters(n_masters: int, n_jobs: int) -> bool:
    """Owner, 2026-11-18: a licence is scored through its masters only when they cover enough jobs."""
    return n_masters >= MIN_MASTERS or n_jobs >= MIN_MASTER_JOBS


def main_jobs(ranked: list) -> list:
    """The first TOP_JOBS outlets by weight, only when the cut does not split a tie: equal weights (Onisep gives none, a family
    route neither) never show an arbitrary pick of « main » jobs."""
    if len(ranked) <= TOP_JOBS:
        return ranked
    return ranked[:TOP_JOBS] if ranked[TOP_JOBS - 1][1] > ranked[TOP_JOBS][1] else []


def facts_jobs(ids: list[str], jobs: dict) -> dict:
    """The jobs of a list (e.g. « avec ce diplôme seul »): counts and the median of their medians, never a chance."""
    lv = [(jobs.get(m) or {}).get("repere") or {} for m in ids]
    med = [jobs[m]["score"]["median"] for m in ids if (jobs.get(m) or {}).get("score")]
    return {"n": len(ids), "n_notes": len(med), "n_haut": sum(1 for x in lv if x.get("niveau") == "haut"),
            "n_bas": sum(1 for x in lv if x.get("niveau") == "bas"),
            "mediane": round(statistics.median(med), 1) if med else None}


MIN_DISTINCT = 5                   # a filière whose formations share fewer distinct scores says nothing: read among all formations


def place(v: float, others: list[float]) -> str:
    """« haut » when the score is above at least 1 - REPERE_SHARE of the others, « bas » when below at least as many; ties never
    count as above or below (formations of one group share their outlets, hence their score). `others` is SORTED."""
    n = len(others)
    below = bisect.bisect_left(others, v) / n
    above = (n - bisect.bisect_right(others, v)) / n
    return "haut" if below >= 1 - REPERE_SHARE else "bas" if above >= 1 - REPERE_SHARE else "moyen"


def niveau5(v: float, ref: list[float]) -> str:
    """The level of a national score among `ref` (SORTED scores of one scenario): ties never count as above or below."""
    n = len(ref)
    below = bisect.bisect_left(ref, v) / n
    above = (n - bisect.bisect_right(ref, v)) / n
    for i, part in enumerate(ECHELLE_PARTS):
        if below >= 1 - part:
            return ECHELLE[i]
    for i, part in enumerate(ECHELLE_PARTS):
        if above >= 1 - part:
            return ECHELLE[-1 - i]
    return ECHELLE[len(ECHELLE) // 2]


def own_block(d: dict) -> bool:
    """A block computed for the formation itself (never inherited, borrowed, an offer's sheet or a certification)."""
    return not (d.get("herite") or d.get("diplome_offre") or d.get("voisine") or d.get("certification"))


def with_echelle(rows: dict) -> dict:
    """Owner, 2026-11-22: every scored block's LEVEL(S) on the national five-level scale. The reference is the formations' OWN
    blocks (a borrowed, inherited or offer block is placed, never counted); per scenario, its own sorted scores."""
    own = [d for d in rows.values() if d.get("score") and d.get("nationaux") and own_block(d)]
    refs = {s: sorted(d["nationaux"][s] for d in own) for s in ("S1", "S2", "S3")}
    for d in rows.values():
        d["echelle"] = None
        if not (d.get("score") and d.get("nationaux")) or len(own) < MIN_ECHELLE:
            continue
        idx = sorted({ECHELLE.index(niveau5(d["nationaux"][s], refs[s])) for s in ("S1", "S2", "S3")})
        d["echelle"] = {"niveaux": [ECHELLE[idx[0]]] if len(idx) == 1 else [ECHELLE[idx[0]], ECHELLE[idx[-1]]],
                        "n_formations": len(own), "parts": list(ECHELLE_PARTS)}
    return rows


def terms_key(d: dict) -> str:
    """The terms a formation's score was computed with: only formations scored with the same terms are compared (a missing term is
    renormalised away, so mixing term sets would favour the formations with fewer data)."""
    return "+".join(k for k in ("metiers", "insertion", "diversite", "competences") if d["composantes"].get(k) is not None)


def with_repere(rows: dict, fili: dict) -> dict:
    """The repère of each scored formation among the scored formations of its filière computed with the same terms (decision 1),
    and its NATIONAL repère (owner, 2026-11-17) among every formation on the common terms (jobs + diversity, `score_national`).
    Fewer than MIN_FILIERE of them, or fewer than MIN_DISTINCT distinct scores (the formations of a filière that share their
    outlets share their score): no repère, said on the page, never a comparison with other filières."""
    by: dict = {}
    for cod, d in rows.items():
        if d["score"]:
            by.setdefault((fili.get(cod), terms_key(d)), []).append(d["score"]["median"])
    for ref in by.values():
        ref.sort()
    for cod, d in rows.items():
        d["repere"] = None
        if not d["score"]:
            continue
        ref = by[(fili.get(cod), terms_key(d))]
        if len(ref) >= MIN_FILIERE and len(set(ref)) >= MIN_DISTINCT:
            d["repere"] = {"niveau": place(d["score"]["median"], ref), "filiere": fili.get(cod), "n_formations": len(ref),
                           "part": REPERE_SHARE}
        else:
            d["repere"] = {"niveau": None, "filiere": fili.get(cod), "n_formations": len(ref), "raison": "memes_debouches"
                           if len(ref) >= MIN_FILIERE else "trop_peu"}
    nat = sorted(d["score_national"] for d in rows.values() if d.get("score_national") is not None)
    for d in rows.values():
        v = d.get("score_national")
        d["repere_national"] = None if v is None else {
            "niveau": place(v, nat), "n_formations": len(nat), "part": REPERE_SHARE,
            # the outlets counted come after more studies (a licence's masters, a family route): said beside the level
            "apres_etudes": {"poursuite": "master", "famille": "autres"}.get(d["methode"])}
    return rows


# ---------------------------------------------------------------------------------------------------------- build
def _family_jobs(con, session: int) -> dict:
    """{cod: {met_id}}: the jobs whose route (parcours.py) enters through a Parcoursup group (ps: entries only)."""
    from . import parcours as PA
    out: dict = {}
    cache: dict = {}
    for mid, data in con.execute("SELECT met_id, data FROM core.parcours_metier WHERE statut = 'postbac'").fetchall():
        for r in (json.loads(data).get("routes") or []):
            key = r.get("entree") or ""
            if not key.startswith("ps:"):
                continue
            if key not in cache:
                sql, args = PA.entry_codes_sql(key)
                cache[key] = [c for (c,) in con.execute(sql, [session, *args]).fetchall()]
            for c in cache[key]:
                out.setdefault(c, set()).add(mid)
    return out


def _jobs(con, textes: Path | None) -> dict:
    """The per-job blocks robustesse.build has just written (beside the warehouse, else in core)."""
    if textes is not None and Path(textes).exists():
        import duckdb
        tc = duckdb.connect(str(textes), read_only=True)
        try:
            return {m: json.loads(v) for m, v in tc.execute("SELECT met_id, data FROM r35_metier").fetchall()}
        except duckdb.OutOfMemoryException:
            raise
        except Exception:  # noqa: BLE001
            return {}
        finally:
            tc.close()
    try:
        return {m: json.loads(v) for m, v in con.execute("SELECT met_id, data FROM core.r35_metier").fetchall()}
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001
        return {}


def build(con, jobs: dict | None = None, d: Path = DIR, textes: Path | None = None, sources: dict | None = None,
          trace: dict | None = None) -> dict:
    """r35_formation (one JSON per formation of the latest campaign) and r35_rncp (the RNCP fiches read), beside the warehouse.
    jobs: the per-job blocks (default: read where robustesse.build wrote them). trace: when given, filled with each OWN block's
    outlets ω (code -> {job: weight}), as `formation` received them, for the diagnostics (robustesse_diagnostics, shadow)."""
    from . import licence_master as LM
    if jobs is None:
        jobs = _jobs(con, textes)
    have = {t for (t,) in con.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'core'").fetchall()}
    rows, rncp_rows, fili, diplomes = {}, {}, {}, {}
    trace = {} if trace is None else trace             # the messages (v62) read the outlets too
    if "formation_year" in have and jobs:
        session = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        forms = con.execute("""SELECT cod_aff_form, any_value(fili), any_value(contrat_etab) FROM core.formation_year
                               WHERE session = ? GROUP BY 1""", [session]).fetchall()
        sheet: dict = {}
        if "onisep_link" in have:
            for cod, fid in con.execute("SELECT DISTINCT cod_aff_form, for_id FROM core.onisep_link WHERE session = ? AND for_id IS NOT NULL",
                                        [session]).fetchall():
                sheet.setdefault(cod, set()).add(fid)
        sheet_jobs: dict = {}
        if "onisep_formation_metier" in have:
            for fid, mid in con.execute("SELECT for_id, met_id FROM core.onisep_formation_metier").fetchall():
                sheet_jobs.setdefault(fid, set()).add(mid)
        labels = dict(con.execute("SELECT for_id, libelle FROM core.onisep_formation").fetchall()) if "onisep_formation" in have else {}
        family = _family_jobs(con, session) if "parcours_metier" in have else {}
        rncp = read_rncp(d / RNCP_ZIP) if (d / RNCP_ZIP).exists() else {}
        rome = read_rome(d / ROME_ZIP) if (d / ROME_ZIP).exists() else {}
        on_link = onisep_rncp(sources) if rncp else {}
        idx = title_index(rncp)
        for cod, fl, contrat in forms:
            fili[cod] = fl
            fids = sorted(sheet.get(cod, ()))
            direct = sorted(set().union(*(sheet_jobs.get(f, set()) for f in fids))) if fids else []
            fiche = method_r = None
            for f in fids:
                fiche, method_r = rncp_of(f, labels.get(f), on_link, idx, rncp)
                if fiche:
                    break
            sk = skills(rncp.get(fiche), rome) if fiche else None
            ins = master = master_seul = None
            if fl in ("Licence", "Licence_Las"):
                lic = LM.for_licence(con, cod, fl, contrat) if {"monmaster", "master_onisep", "metier_axes"} <= have else None
                if lic and lic.get("status") == "ok":
                    mentions = [mm for mm in lic["mentions"] if (mm.get("metiers") or {}).get("metiers") and (mm.get("n_accept") or 0) > 0]
                    tot = sum(mm["n_accept"] for mm in mentions)
                    if tot:
                        omega = {}
                        for mm in mentions:
                            ids = [j["id"] for j in mm["metiers"]["metiers"]]
                            for j in ids:
                                omega[j] = omega.get(j, 0) + mm["n_accept"] / tot / len(ids)
                        stable = [(mm["insertion"]["taux_stable"], mm["n_accept"]) for mm in mentions
                                  if mm.get("insertion") and mm["insertion"].get("taux_stable") is not None]
                        ins = _wmean(stable)
                        master = {"n_masters": len(mentions), "n_admis": tot, "insertion_masters": len(stable),
                                  "apres_master": facts_jobs(sorted(omega), jobs)}
                        if enough_masters(len(mentions), len(omega)):
                            block = formation(omega, "poursuite", jobs, ins, sk)
                            trace[cod] = dict(omega)
                            block["master"] = master
                            block["diplome_seul"] = facts_jobs(direct, jobs)
                            rows[cod] = block
                        else:
                            # too few documented masters to score the licence through them: kept for display, said
                            master["insuffisant"] = True
                            master_seul = master
            if cod in rows:
                pass
            elif direct:
                rows[cod] = formation({m: 1.0 for m in direct}, "direct", jobs, None, sk)
                trace[cod] = {m: 1.0 for m in direct}
                rows[cod]["diplome_seul"] = facts_jobs(direct, jobs)
            elif family.get(cod):
                rows[cod] = formation({m: 1.0 for m in family[cod]}, "famille", jobs, None, sk)
                trace[cod] = {m: 1.0 for m in family[cod]}
            else:
                continue
            if master_seul:
                rows[cod]["master"] = master_seul
            r = rows[cod]
            r["rncp"] = {"fiche": fiche, "lien": method_r, "apprentissage": rncp[fiche]["apprentissage"]} if fiche else None
            if fiche and fiche not in rncp_rows:
                f = rncp[fiche]
                rncp_rows[fiche] = json.dumps({"intitule": f["intitule"], "blocs": f["blocs"], "rome": sorted(f["rome"]),
                                               "actif": f["actif"]}, ensure_ascii=False, sort_keys=True)
        with_repere(rows, fili)
        sies_latest = [tuple(r) for r in con.execute("""SELECT cod_aff_form, any_value(fili), any_value(form_lib_voe_acc),
            any_value(fil_lib_voe_acc), any_value(cod_uai), any_value(g_ea_lib_vx || ' · ' || fil_lib_voe_acc) FROM core.formation_year
            WHERE session = ? GROUP BY 1 ORDER BY 1""", [session]).fetchall()]
        titres = dict(con.execute("""SELECT cod_aff_form, any_value(lib_for_voe_ins) FROM core.formation_year WHERE session = ?
            GROUP BY 1""", [session]).fetchall())
        rows.update(neighbours(sies_latest, rows, titres))
        rome_jobs: dict = {}
        if "onisep_metier_rome" in have:
            for mid, code in con.execute("SELECT met_id, rome FROM core.onisep_metier_rome").fetchall():
                rome_jobs.setdefault(code, set()).add(mid)
        if rome_jobs:                                      # pre-registration 59, section 3: the « préparations au professorat »
            rows.update(pppe_blocks(sorted(titres.items()), rows, rome_jobs, jobs))
        if rncp and rome_jobs:                             # owner, 2026-12-09: national diplomas through their RNCP fiche
            scert = sies_cert_blocks(sies_latest, typed_index(rncp), rncp, rome_jobs, jobs, rome, rows)
            for b in scert.values():
                fiche = (b.get("rncp") or {}).get("fiche")
                if fiche and fiche not in rncp_rows:
                    f = rncp[fiche]
                    rncp_rows[fiche] = json.dumps({"intitule": f["intitule"], "blocs": f["blocs"], "rome": sorted(f["rome"]),
                                                   "actif": f["actif"]}, ensure_ascii=False, sort_keys=True)
            rows.update(scert)
        rows.update(inherit(con, rows, session, diplomes))          # after the neighbours: an offer of a borrowing diploma inherits it too
        def skills_of(fids):
            for f in fids:
                fiche, lien = rncp_of(f, labels.get(f), on_link, idx, rncp)
                if fiche:
                    return fiche, lien, skills(rncp.get(fiche), rome)
            return None, None, None
        offers = offer_list(con, rows)
        if offers:
            from . import onisep as ON
            forms_on = con.execute("SELECT for_id, libelle, type, niveau_certification, niveau_etudes FROM core.onisep_formation").fetchall() \
                if "onisep_formation" in have else []
            extra = offer_blocks(offers, ON.index(forms_on), sheet_jobs, jobs, skills_of, rows)
            for cod, b in extra.items():
                fiche = (b.get("rncp") or {}).get("fiche")
                if fiche:
                    b["rncp"]["apprentissage"] = rncp[fiche]["apprentissage"]
                if fiche and fiche not in rncp_rows:
                    f = rncp[fiche]
                    rncp_rows[fiche] = json.dumps({"intitule": f["intitule"], "blocs": f["blocs"], "rome": sorted(f["rome"]),
                                                   "actif": f["actif"]}, ensure_ascii=False, sort_keys=True)
            rows.update(extra)
        offers = offer_list(con, rows)                     # after the offers' own Onisep sheets: the RNCP certification
        if offers and rncp and rome_jobs:
            cert = cert_blocks(offers, cert_index(rncp), rncp, rome_jobs, jobs, rome, rows)
            for b in cert.values():
                fiche = (b.get("rncp") or {}).get("fiche")
                if fiche and fiche not in rncp_rows:
                    f = rncp[fiche]
                    rncp_rows[fiche] = json.dumps({"intitule": f["intitule"], "blocs": f["blocs"], "rome": sorted(f["rome"]),
                                                   "actif": f["actif"]}, ensure_ascii=False, sort_keys=True)
            rows.update(cert)
    with_echelle(rows)                                     # owner, 2026-11-22: after every block exists
    from . import robustesse_message as RM                 # build only (NumPy): the site reads the stored message
    RM.with_message(rows, jobs, trace, fili, diplomes)     # pre-registration v62: three messages or a silence
    out_rows = [(c, json.dumps(v, ensure_ascii=False, sort_keys=True)) for c, v in sorted(rows.items())]

    def write(c, p):
        c.execute(f"CREATE OR REPLACE TABLE {p}r35_formation (cod_aff_form VARCHAR, data VARCHAR)")
        if out_rows:
            c.executemany(f"INSERT INTO {p}r35_formation VALUES (?, ?)", out_rows)
        c.execute(f"CREATE OR REPLACE TABLE {p}r35_rncp (fiche VARCHAR, data VARCHAR)")
        if rncp_rows:
            c.executemany(f"INSERT INTO {p}r35_rncp VALUES (?, ?)", sorted(rncp_rows.items()))

    if textes is None or not Path(textes).exists():
        write(con, "core.")
    else:
        import duckdb
        from . import rapports as RP
        for t in ("r35_formation", "r35_rncp"):
            con.execute(f"DROP TABLE IF EXISTS core.{t}")
        RP._texts_con.cache_clear()
        tc = duckdb.connect(str(textes))
        try:
            write(tc, "")
            tc.execute("CHECKPOINT")
        finally:
            tc.close()
    return {"formations": len(rows), "formations_score": sum(1 for v in rows.values() if v["score"]),
            "avec_competences": sum(1 for v in rows.values() if v["competences"]), "fiches_rncp": len(rncp_rows),
            "methodes": {m: sum(1 for v in rows.values() if v["methode"] == m) for m in METHOD_WEIGHT},
            "herites": sum(1 for v in rows.values() if v.get("herite")),
            "offres_fiche": sum(1 for v in rows.values() if v.get("diplome_offre")),
            "voisines": sum(1 for v in rows.values() if v.get("voisine")),
            "certifications": sum(1 for v in rows.values() if v.get("certification")),
            "messages": {m: sum(1 for v in rows.values() if v.get("message") == m) for m in RM.MESSAGES}}


# the cartographie writes some apprenticeship mentions with the diploma's acronym first (« BTS - Management en hôtellerie
# restauration »): that prefix alone is dropped before comparing with the SIES mention (a closed list of acronyms)
MENTION_PREFIX = re.compile(r"^(?:BTSA|BTSM|BTS|BUT|DCG|DEUST|DE|D\.E)\s+-\s+")


def diploma_key(diplome: str | None, mention: str | None) -> tuple[str, str]:
    return (diplome or "", fold(MENTION_PREFIX.sub("", mention or "")))


def inherited(offers: list[tuple], sies: dict, rows: dict, diplomes: dict | None = None) -> dict:
    """The rule alone. offers: (code, type, mention) of the apprenticeship offers; sies: code -> (type, mention) of every
    formation of the latest campaign; rows: their blocks. An offer gets its diploma's block when EVERY SIES formation of the
    same (type, mention) has a scored block and all those blocks are identical; `herite` says how many share it. diplomes: when
    given, filled with each inheriting offer's source formations (robustesse_message copies their message)."""
    groups: dict = {}
    for cod, (d, m) in sies.items():
        groups.setdefault(diploma_key(d, m), []).append(cod)
    out = {}
    for cod, d, m in offers:
        cods = groups.get(diploma_key(d, m), [])
        blocks = [rows.get(c) for c in cods]
        if not cods or any(b is None or not b.get("score") for b in blocks):
            continue
        dumped = {json.dumps(b, ensure_ascii=False, sort_keys=True) for b in blocks}
        if len(dumped) == 1:
            out[cod] = {**json.loads(dumped.pop()), "herite": {"source": "diplome", "formations": len(cods)}}
            if diplomes is not None:
                diplomes[cod] = list(cods)
    return out


# owner, 2026-11-20: the formations that lead directly to another one, which they borrow the block of (one explicit rule each)
VOISIN_WEIGHT = 0.8
NEIGHBOUR_RULES = {
    # a Cursus Master en Ingénierie is built on the licence of the same mention at the same establishment (same UAI)
    "cmi_licence": "le CMI s'appuie sur la licence de même mention du même établissement",
    # the « mise à niveau » year prepares the entry into the BTS Management en hôtellerie restauration (every one shares its block)
    "mise_a_niveau_bts_mhr": "l'année de mise à niveau prépare l'entrée en BTS Management en hôtellerie-restauration",
    # owner, 2026-12-09 (reverses 2026-11-20): an engineering school's bachelor (« Formation Bac + 3 / 4 ») borrows the engineering
    # cycle of the SAME school (same UAI), every cycle scored and identical; read « si vous poursuivez dans le cycle ingénieur »
    "bachelor_cycle_ingenieur": "le bachelor peut mener au cycle ingénieur de la même école, si vous y poursuivez",
    # pre-registration 59, section 2 (owner, 2026-12-17): a scientific CUPGE without a block takes the block of the classe
    # préparatoire of its discipline (CUPGE_CPGE, read in its title), every class of that filière scored and identical
    "cupge_cpge": "le cycle préparatoire universitaire prépare aux mêmes écoles que la classe préparatoire de sa discipline",
    # pre-registration 59, section 3: a « préparation au professorat » without a block gets the block of the job « Professeur des
    # écoles » (ROME K2106), the only route after a master and a concours
    "pppe_professeur_ecoles": "la préparation au professorat mène au métier de professeur des écoles, après un master et un concours",
}
# pre-registration 59, section 2: the discipline read in the CUPGE's title, first rule that applies (folded words), else MPSI
CUPGE_CPGE = (("BCPST", ("vie", "agro", "veto")), ("MP2I", ("informatique",)), ("PCSI", ("chimie",)),
              ("PTSI", ("sciences pour l ingenieur",)))
CUPGE_DEFAUT = "MPSI"
PPPE_ROME = "K2106"
# The confidence a borrowed block keeps. A bachelor keeps the engineering cycle's value (that block already reads the engineering
# FAMILY at half weight: any further cut sends it under the floor) and its level reads « réduite » instead (owner, 2026-12-09).
VOISIN_WEIGHTS = {"cmi_licence": VOISIN_WEIGHT, "mise_a_niveau_bts_mhr": VOISIN_WEIGHT, "bachelor_cycle_ingenieur": 1.0,
                  "cupge_cpge": 1.0, "pppe_professeur_ecoles": 1.0}      # pre-registration 59, section 4: confidence kept
VOISIN_REDUITE = ("bachelor_cycle_ingenieur", "cupge_cpge", "pppe_professeur_ecoles")


def is_bachelor(fili, fil) -> bool:
    return (fili or "") == "Ecole d'Ingénieur" and bool(re.match(r"Formation Bac \+ [34]\b", fil or ""))


# owner, 2026-11-20: a formation left WITHOUT a block on purpose says why on its page, by one fixed rule per case; it never
# borrows a figure. Since 2026-12-09 a bachelor borrows its school's engineering cycle (NEIGHBOUR_RULES); one whose school has no
# scored engineering cycle at the same address on Parcoursup still has no block, and the page says why.
ABSENT_RULES = ("bachelor_ecole_ingenieur",)


def absent(rec: dict) -> dict | None:
    """The reason a formation has no block when a fixed rule names it, else None (the page then says « pas d'estimation »)."""
    if is_bachelor(rec.get("fili"), rec.get("fil_lib_voe_acc")):
        return {"absent": "bachelor_ecole_ingenieur"}
    return None


def neighbour_of(rule: str, form, fil, fili=None, code=None) -> bool:
    return (rule == "cmi_licence" and (form or "").startswith("C.M.I")) or \
        (rule == "mise_a_niveau_bts_mhr" and fold(form) == "mise a niveau" and fold(fil) == "hotellerie restauration") or \
        (rule == "bachelor_cycle_ingenieur" and is_bachelor(fili, fil)) or \
        (rule == "cupge_cpge" and re.sub(r"[^a-z]+", " ", fold(form)).startswith("cupge sciences"))


def cupge_cpge(*titres) -> str:
    """Pre-registration 59, section 2: the classe préparatoire of a CUPGE's discipline, read in its titles (first rule wins)."""
    t = " " + re.sub(r"[^a-z]+", " ", " ".join(fold(x) for x in titres if x)) + " "
    for cpge, mots in CUPGE_CPGE:
        if any(f" {m} " in t for m in mots):
            return cpge
    return CUPGE_DEFAUT


def is_pppe(lib) -> bool:
    return "professorat" in fold(lib) or bool(re.search(r"\bpppe\b", fold(lib)))


def neighbours(sies: list[tuple], rows: dict, titres: dict | None = None) -> dict:
    """sies: (code, fili, form_lib_voe_acc, fil_lib_voe_acc, cod_uai, label) of the latest campaign; rows: their blocks.
    A formation of a NEIGHBOUR_RULES rule with no block borrows its neighbour's (every neighbour scored and identical)."""
    nat = own_national(rows)
    out = {}
    cpge = None
    for cod, fili, form, fil, uai, lib in sies:
        if cod in rows:
            continue
        rule = next((r for r in NEIGHBOUR_RULES if neighbour_of(r, form, fil, fili, str(cod))), None)
        if rule == "cmi_licence":
            cands = [c for c, fi, fo, fl, u, _ in sies if fi == "Licence" and u and u == uai and fold(fl) == fold(fil)]
        elif rule == "mise_a_niveau_bts_mhr":
            cands = [c for c, fi, fo, fl, u, _ in sies if fi == "BTS" and fold(fl) == "management en hotellerie restauration"]
        elif rule == "bachelor_cycle_ingenieur":
            cands = [c for c, fi, fo, fl, u, _ in sies if fi == "Ecole d'Ingénieur" and u and u == uai and not is_bachelor(fi, fl)]
        elif rule == "cupge_cpge":
            cpge = cupge_cpge(fil, (titres or {}).get(cod))
            cands = [c for c, fi, fo, fl, u, _ in sies if fi == "CPGE" and fl == cpge]
        else:
            continue
        blocks = [rows.get(c) for c in sorted(cands)]
        if not cands or any(b is None or not b.get("score") for b in blocks):
            continue
        dumped = {json.dumps(b, ensure_ascii=False, sort_keys=True) for b in blocks}
        if len(dumped) != 1:
            continue
        src = sorted(cands)[0]
        out[cod] = emprunt(json.loads(dumped.pop()), rule, nat, {
            "regle": rule, "code": src if rule not in ("mise_a_niveau_bts_mhr", "cupge_cpge") else None, "formations": len(cands),
            "libelle": f"Classe préparatoire {cpge}" if rule == "cupge_cpge" else next((l for c, *_r, l in sies if c == src), None)})
    return out


def own_national(rows: dict) -> list:
    own = {c: d for c, d in rows.items() if d.get("score") and not (d.get("herite") or d.get("diplome_offre") or d.get("voisine"))}
    return sorted(d["score_national"] for d in own.values() if d.get("score_national") is not None)


def emprunt(b: dict, rule: str, nat: list, voisine: dict) -> dict:
    """A borrowed block: the confidence x the rule's weight (under the floor = no score), the national repère placed again."""
    k = dict(b["confiance"])
    w = VOISIN_WEIGHTS[rule]
    k["valeur"] = round(k["valeur"] * w, 3)
    k["niveau"], k["voisine"] = RJ.level(k["valeur"]), w
    if rule in VOISIN_REDUITE and k["valeur"] >= RJ.CONF_LOW:
        k["niveau"] = "reduite"
    b["confiance"] = k
    if k["valeur"] < RJ.CONF_LOW:
        b["score"], b["score_national"] = None, None
        b["manque"] = {"cle": "liens_indirects", "metiers": {}}      # the neighbour's link costs too much confidence
    b["repere"] = None
    v = b.get("score_national")
    apres = (b.get("repere_national") or {}).get("apres_etudes")      # the borrowed score keeps its later studies (a master)
    b["repere_national"] = None if v is None or not nat else {"niveau": place(v, nat), "n_formations": len(nat),
                                                                "part": REPERE_SHARE, "apres_etudes": apres}
    b["voisine"] = voisine
    return b


def pppe_blocks(sies_lib: list[tuple], rows: dict, rome_jobs: dict, jobs: dict) -> dict:
    """Pre-registration 59, section 3: a « préparation au professorat » (its Parcoursup title says so) without a block gets the
    block of the jobs of ROME K2106 « Professeur des écoles », borrowed (confidence kept, said « réduite »). sies_lib: (code, title)."""
    mids = sorted(rome_jobs.get(PPPE_ROME) or ())
    if not mids:
        return {}
    nat = own_national(rows)
    out = {}
    for cod, lib in sies_lib:
        if cod in rows or not is_pppe(lib):
            continue
        b = formation({m: 1.0 for m in mids}, "direct", jobs, None, None)
        if not b.get("score"):
            continue
        out[cod] = emprunt(b, "pppe_professeur_ecoles", nat, {
            "regle": "pppe_professeur_ecoles", "code": None, "formations": 0, "libelle": "Professeur des écoles"})
    return out


def offer_list(con, rows: dict) -> list[tuple]:
    """(code, mention) of the apprenticeship offers listed apart (not attached) that have no block yet."""
    from . import carte as CA
    try:
        return [(a["cod_aff_form"], a["mention"]) for a in CA.apprentissage(con) if not a["rattachee"] and a["cod_aff_form"] not in rows]
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001
        return []


def offer_blocks(offers: list[tuple], idx: dict, sheet_jobs: dict, jobs: dict, skills_of, rows: dict) -> dict:
    """The block of each offer read through its OWN national Onisep sheet (`onisep.match_offer`), as a « direct » formation;
    its national repère placed among the SIES formations' national scores (`rows`, never changed), no filière repère."""
    from . import onisep as ON
    nat = sorted(d["score_national"] for d in rows.values() if d.get("score_national") is not None
                 and not (d.get("herite") or d.get("voisine") or d.get("certification")))
    out = {}
    for cod, mention in offers:
        fids, rule = ON.match_offer(idx, mention)
        direct = sorted(set().union(*(sheet_jobs.get(f, set()) for f in fids))) if fids else []
        if not direct:
            continue
        fiche, lien, sk = skills_of(fids)
        b = formation({m: 1.0 for m in direct}, "direct", jobs, None, sk)
        b["diplome_seul"] = facts_jobs(direct, jobs)
        b["rncp"] = None
        b["repere"] = None
        v = b.get("score_national")
        b["repere_national"] = None if v is None or not nat else {"niveau": place(v, nat), "n_formations": len(nat),
                                                                    "part": REPERE_SHARE, "apres_etudes": None}
        b["diplome_offre"] = rule
        out[cod] = b
        if fiche:
            out[cod]["rncp"] = {"fiche": fiche, "lien": lien, "apprentissage": None}
    return out


# owner, 2026-11-20 (model 2027.7-f): an apprenticeship offer « FP - … » with no Onisep sheet is read through the RNCP
# certification of the SAME title (France Compétences export): only when every ACTIVE fiche of that title carries the SAME ROME
# codes (several certifiers of one title with other codes = ambiguous, no figure; an expired fiche alone = no figure). Its jobs
# are the Onisep jobs of those ROME codes (method « certification », observed links x 0.5 like a family route: a ROME sheet groups
# more jobs than a diploma's own list); no filière repère; the national repère is PLACED among the SIES formations' own scores.
CERT_PREFIX = re.compile(r"^\s*FP\s*-\s*")
CERT_KIND = re.compile(r"^(?:titre professionnel|formation professionnelle)\s*-?\s*", re.I)


def cert_key(title: str | None) -> str:
    """A certification title compared on its words only: brackets (« Administrateur(trice) ») dropped, then tight()."""
    return tight(re.sub(r"\([^)]*\)", " ", (title or "").replace("\xa0", " ")))


def cert_title(mention: str | None) -> str | None:
    """The certification title of a cartographie mention « FP - [Titre professionnel - ]X (Bac +n) », else None (closed prefix)."""
    s = (mention or "").replace("\xa0", " ")
    if not CERT_PREFIX.match(s):
        return None
    s = CERT_KIND.sub("", CERT_PREFIX.sub("", s))           # the level « (Bac +2) » goes with the brackets (cert_key)
    return cert_key(re.sub(r"\s*-\s*$", "", s)) or None


def cert_index(rncp: dict) -> dict:
    idx: dict = {}
    for k, v in rncp.items():
        idx.setdefault(cert_key(v["intitule"]), []).append(k)
    return idx


def cert_fiches(key: str | None, cidx: dict, rncp: dict) -> tuple[list, str]:
    """(fiches, reason): the ACTIVE fiches of the title when they all carry the same ROME codes."""
    fs = cidx.get(key or "", [])
    if not fs:
        return [], "sans_fiche"
    act = sorted(f for f in fs if rncp[f]["actif"] and rncp[f]["rome"])
    if not act:
        return [], "fiche_inactive"
    if len({frozenset(rncp[f]["rome"]) for f in act}) != 1:
        return [], "intitule_ambigu"
    return act, "ok"


def cert_blocks(offers: list[tuple], cidx: dict, rncp: dict, rome_jobs: dict, jobs: dict, rome: dict, rows: dict) -> dict:
    """The block of each offer (code, mention) read through its RNCP certification (see CERT_PREFIX)."""
    nat = sorted(d["score_national"] for d in rows.values() if d.get("score_national") is not None
                 and not (d.get("herite") or d.get("voisine") or d.get("diplome_offre") or d.get("certification")))
    out = {}
    for cod, mention in offers:
        fs, why = cert_fiches(cert_title(mention), cidx, rncp)
        if not fs:
            continue
        codes = sorted(rncp[fs[0]]["rome"])
        ids = sorted(set().union(*(rome_jobs.get(c, set()) for c in codes)))
        if not ids:
            continue
        b = formation({m: 1.0 for m in ids}, "certification", jobs, None, skills(rncp[fs[0]], rome) if rome else None)
        b["repere"] = None
        v = b.get("score_national")
        b["repere_national"] = None if v is None or not nat else {"niveau": place(v, nat), "n_formations": len(nat),
                                                                    "part": REPERE_SHARE, "apres_etudes": None}
        b["certification"] = {"fiches": fs, "rome": codes, "intitule": rncp[fs[0]]["intitule"]}
        b["rncp"] = {"fiche": fs[0], "lien": "certification", "apprentissage": rncp[fs[0]]["apprentissage"]} if len(fs) == 1 else None
        out[cod] = b
    return out


# owner, 2026-12-09: a SIES formation with no block whose diploma is a NATIONAL one registered at France Compétences is read through
# the RNCP fiche of the SAME TYPE and the same title (one rule per type, below), as an apprenticeship offer's certification: only
# when every active fiche of that type and title carries the same ROME codes. A title whose fiches are all inactive follows France
# Compétences' own « nouvelle certification » link to the active fiche(s) that replace them (never a near title). FCIL, diplômes
# d'université / d'établissement, licences, CPGE and preparatory years are never read this way (no national fiche of their own).
SIES_CERT = (
    # (form_lib_voe_acc prefix, fili, RNCP types, how the title is read)
    ("BTS - ", "BTS", ("BTS", "BTSA", "BTSMarit"), "titre"),
    ("Certificat de Spécialisation", "Autre formation", ("CS",), "titre"),
    ("BPJEPS", "Autre formation", ("BPJEPS",), "jeps"),
    ("DEJEPS", "Autre formation", ("DEJEPS",), "jeps"),
    ("DEUST", "Autre formation", ("DEUST",), "titre"),
    ("Diplôme de spécialisation professionnelle", "Autre formation", ("DSP",), "dsp"),
    ("D.E secteur sanitaire", "Autre formation", ("DE",), "de"),
)
SUCCESSION_MAX = 10
_JEPS = re.compile(r"sp[ée]cialit[ée]\s*[«\"“]?\s*(.+?)\s*[»\"”]?\s*[-–,]?\s*mention\s*[«\"“]?\s*(.+?)\s*[»\"”]?\s*$", re.I)


def jeps_key(title: str | None) -> str | None:
    """« Spécialité Educateur sportif - Mention Activités de la forme » and France Compétences' « … spécialité « éducateur
    sportif » mention « activités de la forme » » to one key (spécialité|mention, format only), else None."""
    m = _JEPS.search((title or "").replace("\xa0", " "))
    return f"{cert_key(m.group(1))}|{cert_key(m.group(2))}" if m else None


def sies_cert_key(fili, form, fil) -> tuple | None:
    """(RNCP types, title key) of a SIES formation by its SIES_CERT rule, else None."""
    for prefix, fi, types, how in SIES_CERT:
        if (fili or "") != fi or not (form or "").startswith(prefix):
            continue
        t = (fil or "").replace("\xa0", " ")
        if how == "jeps":
            k = jeps_key(t)
        elif how == "dsp":
            k = cert_key(re.sub(r"^\s*DSP\s*-\s*", "", t))
        elif how == "de":
            k = cert_key(re.sub(r"^\s*D\.\s*E\.?\s+", "", t))
        else:
            k = cert_key(t)
        return (types, k) if k else None
    return None


def typed_index(rncp: dict) -> dict:
    """{(RNCP type, title key): [fiches]}; a JEPS fiche under its spécialité|mention key."""
    idx: dict = {}
    for f, v in rncp.items():
        ab = v.get("abrege") or ""
        k = jeps_key(v["intitule"]) if ab in ("BPJEPS", "DEJEPS") else cert_key(v["intitule"])
        if k:
            idx.setdefault((ab, k), []).append(f)
    return idx


def successors(f: str, rncp: dict) -> set:
    """The ACTIVE fiches France Compétences names as replacing f (its « nouvelle certification », followed step by step)."""
    seen, todo, out = {f}, [f], set()
    for _ in range(SUCCESSION_MAX):
        nxt = []
        for x in todo:
            for y in (rncp.get(x) or {}).get("suivantes") or []:
                if y in seen or y not in rncp:
                    continue
                seen.add(y)
                (out.add(y) if rncp[y]["actif"] else nxt.append(y))
        if not nxt:
            break
        todo = nxt
    return out


def typed_fiches(key: tuple | None, tidx: dict, rncp: dict) -> tuple[list, str]:
    """(fiches, reason) for (types, title key): the active fiches of those types and that title, else the active ones France
    Compétences names as replacing them; all with the same ROME codes."""
    if not key:
        return [], "sans_regle"
    types, k = key
    fs = sorted({f for t in types for f in tidx.get((t, k), [])})
    if not fs:
        return [], "sans_fiche"
    act = [f for f in fs if rncp[f]["actif"]]
    via = "titre"
    if not act:
        act, via = sorted(set().union(*(successors(f, rncp) for f in fs))), "succession"
    act = [f for f in act if rncp[f]["rome"]]
    if not act:
        return [], "fiche_inactive"
    if len({frozenset(rncp[f]["rome"]) for f in act}) != 1:
        return [], "intitule_ambigu"
    return act, via


def sies_cert_blocks(sies: list[tuple], tidx: dict, rncp: dict, rome_jobs: dict, jobs: dict, rome: dict, rows: dict) -> dict:
    """The block of each SIES formation with none yet, read through its RNCP fiche (SIES_CERT): method « certification », no
    filière repère, the national repère PLACED among the SIES formations' own scores (never added to them)."""
    nat = sorted(d["score_national"] for d in rows.values() if d.get("score_national") is not None
                 and not (d.get("herite") or d.get("voisine") or d.get("diplome_offre") or d.get("certification")))
    out = {}
    for cod, fili, form, fil, _uai, _lib in sies:
        if cod in rows:
            continue
        fs, via = typed_fiches(sies_cert_key(fili, form, fil), tidx, rncp)
        if not fs:
            continue
        codes = sorted(rncp[fs[0]]["rome"])
        ids = sorted(set().union(*(rome_jobs.get(c, set()) for c in codes)))
        if not ids:
            continue
        b = formation({m: 1.0 for m in ids}, "certification", jobs, None, skills(rncp[fs[0]], rome) if rome else None)
        b["repere"] = None
        v = b.get("score_national")
        b["repere_national"] = None if v is None or not nat else {"niveau": place(v, nat), "n_formations": len(nat),
                                                                    "part": REPERE_SHARE, "apres_etudes": None}
        b["certification"] = {"fiches": fs, "rome": codes, "intitule": rncp[fs[0]]["intitule"], "via": via, "sies": True}
        b["rncp"] = {"fiche": fs[0], "lien": "certification", "apprentissage": rncp[fs[0]]["apprentissage"]} if len(fs) == 1 else None
        out[cod] = b
    return out


def inherit(con, rows: dict, session: int, diplomes: dict | None = None) -> dict:
    """Blocks for the apprenticeship offers SIES does not publish (carte.apprentissage, not attached to an initial formation)."""
    from . import carte as CA
    try:
        offers = [(a["cod_aff_form"], a["diplome"], a["mention"]) for a in CA.apprentissage(con) if not a["rattachee"]]
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001 - no cartographie: nothing to inherit
        return {}
    if not offers:
        return {}
    return inherited(offers, _groupes_sies(con, session), rows, diplomes)


def _src(con):
    """Where the tables are: core (no texts file) or beside the warehouse (rapport_textes.duckdb), as robustesse._src."""
    try:
        con.execute("SELECT 1 FROM core.r35_formation LIMIT 0")
        return con, "core."
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001
        pass
    try:
        from . import rapports as RP
        db = con.execute("SELECT path FROM duckdb_databases() WHERE database_name = current_database()").fetchone()
        f = RP.textes_path(Path(db[0])) if db and db[0] else None
        if f is None or not f.exists():
            return None, None
        c = RP._texts_con(str(f), f.stat().st_mtime_ns).cursor()
        c.execute("SELECT 1 FROM r35_formation LIMIT 0")
        return c, ""
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001
        return None, None


# The professions a diploma is made for: the job's exercise or title asks for that very diploma, or the diploma bears the job's name.
# A closed list (review of PR 322): Onisep listing ONE job is not enough. It lists « écrivain » alone for the licences of languages and
# « animateur du patrimoine » alone for Histoire, which open many others.
METIERS_DIPLOME = {
    "MET.64": "assistant/e de service social", "MET.276": "orthoprothésiste", "MET.280": "ergothérapeute", "MET.281": "opticien/ne-lunetier/ère",
    "MET.282": "podo-orthésiste", "MET.411": "prothésiste dentaire", "MET.416": "manipulateur/trice d'électroradiologie médicale",
    "MET.668": "éducateur/trice de jeunes enfants", "MET.672": "diététicien/ne", "MET.676": "audioprothésiste",
    "MET.711": "éducateur/trice technique spécialisé/e", "MET.765": "orthophoniste", "MET.771": "technicien/ne d'analyses biomédicales",
    "MET.868": "préparateur/trice en pharmacie", "MET.875": "pédicure-podologue", "MET.876": "psychomotricien/ne", "MET.877": "orthoptiste",
}


def metier_seul(d: dict) -> str | None:
    """The one profession a formation's diploma is made for (audit 10, PR 12): the page names it and shows its two answers, and gives
    no repère among formations. Never when Onisep merely lists a single job, nor when that job comes after other studies
    (« poursuite »). v62: such a diploma may carry a clear message with fewer than three jobs (robustesse_message)."""
    m = d.get("metiers") or {}
    un = m["principaux"][0][0] if d.get("score") and m.get("n") == 1 and m.get("principaux") else None
    return un if un in METIERS_DIPLOME and d.get("methode") != "poursuite" else None


# Pre-registration v62, section 4: each scored job of a formation's list gets two answers, on fixed cuts (never recomputed at build).
# 0.40 is robustesse.regime's own cut, read there before the rounding: a job « peu exposé » on its page is never « plus forte » here (v63, 3).
# 47.2 and 54.3: the thirds of the 1,010 scored jobs.
COUPES_EXPOSITION, COUPES_DEMANDE = (0.29, 0.40), (47.2, 54.3)


def reponses(job: dict | None) -> dict:
    """{"exposition_ia": "plus_faible" | "proche" | "plus_forte", "recrutement": "plus_faibles" | "proches" | "plus_forts"}, None
    for a job without a score."""
    c = (job or {}).get("composantes") or {}
    e, d = (c.get("exposition"), c.get("demande")) if (job or {}).get("score") else (None, None)
    if e is not None and (job or {}).get("regime_ia") == "peu_expose":
        e = min(e, COUPES_EXPOSITION[1] - 1e-9)

    def lit(v, cuts, mots):
        return None if v is None else mots[sum(v >= x for x in cuts)]
    return {"exposition_ia": lit(e, COUPES_EXPOSITION, ("plus_faible", "proche", "plus_forte")),
            "recrutement": lit(d, COUPES_DEMANDE, ("plus_faibles", "proches", "plus_forts"))}


def compact(con) -> dict:
    """What the lists read of every formation (sent inside /api/reconnaissance, no parameter, shared-cached): its message (v62),
    {"message": {favorable | favorable_un | regarder | pas_net | pas_net_un (« _un »: its one job) | non_calcule: "cod,cod"}}, and why there is none, {"manque": {reason: "cod,cod"}}.
    Mes vœux shows it BESIDE each vœu's zone, never merged with it (owner, 2026-11-17); no search card, filter or sort reads it."""
    c, p = _src(con)
    acc: dict = {"message": {}, "manque": {}}
    if c is None:
        return acc
    for cod, data in c.execute(f"SELECT cod_aff_form, data FROM {p}r35_formation").fetchall():
        d = json.loads(data)
        if d.get("message"):                                              # v62: one message per scored formation
            un = d["message"] in ("favorable", "pas_net") and (d.get("metiers") or {}).get("n") == 1        # « ses métiers » has no sense for one job
            acc["message"].setdefault(f"{d['message']}_un" if un else d["message"], []).append(cod)
        elif not d.get("score") and (d.get("manque") or {}).get("cle"):   # owner, 2026-11-29: why there is none
            acc["manque"].setdefault(d["manque"]["cle"], []).append(cod)
    return {k: {lv: ",".join(sorted(v)) for lv, v in sorted(m.items())} for k, m in acc.items()}


def fiche_metiers(con, cod: str, n: int) -> list[str]:
    """Every job of a « direct » formation, when the block lists none (more than `main_jobs` can cut without splitting a tie): the jobs
    of its Onisep sheets, as `build` read them. Another count than the block's = another warehouse: no list rather than a wrong one."""
    try:
        ids = [m for (m,) in con.execute("""SELECT DISTINCT fm.met_id FROM core.onisep_link l JOIN core.onisep_formation_metier fm USING (for_id)
            WHERE l.cod_aff_form = ? AND l.session = (SELECT max(session) FROM core.onisep_link) ORDER BY 1""", [cod]).fetchall()]
    except duckdb.CatalogException:
        return []
    return ids if len(ids) == n else []


_SOURCES: dict = {}


def _groupes_sies(con, session: int) -> dict:
    """code -> (type, mention) of every formation of the latest campaign, as `inherited` compares them."""
    from . import carte as CA
    return {cod: CA.diplome_of(fl, form, fil, lib) for cod, fl, form, fil, lib in con.execute(
        """SELECT cod_aff_form, any_value(fili), any_value(form_lib_voe_acc), any_value(fil_lib_voe_acc), any_value(lib_for_voe_ins)
           FROM core.formation_year WHERE session = ? GROUP BY 1""", [session]).fetchall()}


def sources_offres(con) -> dict:
    """offer -> one SIES formation of its diploma, by the rule that gave it its block (`inherit`): Onisep's sheets are linked to the
    SIES formations only, so an offer's jobs are read through that formation. Read once per warehouse."""
    from . import carte as CA

    def lire():
        premier: dict = {}
        session = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        for cod, (d, m) in sorted(_groupes_sies(con, session).items()):
            premier.setdefault(diploma_key(d, m), cod)
        cles = {a["cod_aff_form"]: diploma_key(a["diplome"], a["mention"]) for a in CA.apprentissage(con) if not a["rattachee"]}
        return {cod: premier[k] for cod, k in cles.items() if k in premier}
    try:
        return CA.once(_SOURCES, CA._fingerprint(con), lire)
    except duckdb.CatalogException:                # no cartographie: no offer
        return {}


def code_des_metiers(con, cod: str, bloc: dict) -> str:
    """The formation whose Onisep sheets a « direct » block was read from: its own, unless the block is its diploma's."""
    return sources_offres(con).get(cod, cod) if (bloc.get("herite") or {}).get("source") == "diplome" else cod


def for_formation(con, cod: str) -> dict | None:
    c, p = _src(con)
    if c is None:
        return None
    r = c.execute(f"SELECT data FROM {p}r35_formation WHERE cod_aff_form = ?", [cod]).fetchone()
    if not r:
        return None
    out = json.loads(r[0])
    seul = metier_seul(out)
    ids = [m for m, _ in out["metiers"]["principaux"]]
    tous = fiche_metiers(con, code_des_metiers(con, cod, out), out["metiers"].get("n") or 0) if out.get("methode") == "direct" and not ids else []
    ids = ids or tous
    names = dict(con.execute(f"SELECT met_id, nom FROM core.onisep_metier WHERE met_id IN ({','.join('?' * len(ids))})", ids).fetchall()) if ids else {}
    jc, jp = RJ._src(con)
    arb, rep = set(), {}
    if jc is not None and ids:
        for m, d in jc.execute(f"SELECT met_id, data FROM {jp}r35_metier WHERE met_id IN ({','.join('?' * len(ids))})", ids).fetchall():
            jd = json.loads(d)
            rep[m] = reponses(jd)
            if jd.get("arbitrage") and jd.get("score"):     # owner, 2026-12-09: demand arbitrated by the Dares, said
                arb.add(m)
    if tous:                                       # « regardez métier par métier »: the whole list, each job with its two answers
        out["metiers"]["liste"] = sorted(({"id": m, "nom": names.get(m), **(rep.get(m) or reponses(None)), "confiance_reduite": m in arb}
                                          for m in tous), key=lambda j: fold(j["nom"] or j["id"]))
    out["metiers"]["principaux"] = [{"id": m, "nom": names.get(m), "poids": w, **(rep.get(m) or reponses(None)), "confiance_reduite": m in arb}
                                    for m, w in out["metiers"]["principaux"]]
    for k in ("echelle", "repere", "repere_national", "score_national"):       # v62: the levels and ranks of the formations stay stored
        out.pop(k, None)                                                       # (frozen versions, diagnostics); no screen receives them
    if seul:
        out["metier_seul"] = out["metiers"]["principaux"][0]
    if out.get("rncp") and out["rncp"].get("fiche"):
        f = c.execute(f"SELECT data FROM {p}r35_rncp WHERE fiche = ?", [out["rncp"]["fiche"]]).fetchone()
        if f:
            out["rncp"].update(json.loads(f[0]))
    return out
