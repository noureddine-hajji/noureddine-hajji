"""Student profile -> programme positioning: a two-stage hierarchical funnel.

The two SIES sources are never multiplied together (no ecological inference):

Stage 1  national, per macro-filière, from the specialty dataset
         (fr-esr-parcoursup-enseignements-de-specialite-bacheliers-generaux-*):
         counts are *candidates* of the doublette (>=1 vœu / >=1 proposition /
         accepted), so offer rate, lift and destination share are computed
         within that one table.
Stage 2  per formation, from fr-esr-parcoursup: the admitted cohort's mention
         distribution, official taux_acces_ens, bac-général share, scholarship
         share and academic origin, pooled over the formation's 2022-2025
         lineage. Only the macro-filière chosen in Stage 1 links the stages,
         through a deterministic taxonomy table.

Nothing here produces an individual admission probability: every number is
an empirical share of a published cohort.
"""
from __future__ import annotations

import math
import functools
import re
import unicodedata
from dataclasses import dataclass

import duckdb

# --------------------------------------------------------------------------- specialties
# The 13 Terminale specialties as spelled in the SIES doublette strings. Several
# contain commas, so a doublette is parsed against this vocabulary, never split on ",".
SPECIALTIES: dict[str, str] = {
    "MATHS": "Mathématiques Spécialité",
    "PC": "Physique-Chimie Spécialité",
    "SVT": "Sciences de la vie et de la Terre Spécialité",
    "SES": "Sciences Economiques et Sociales Spécialité",
    "HGGSP": "Histoire-Géographie, Géopolitique et Sciences politiques",
    "LLCER": "Langues, littératures et cultures étrangères et régionales",
    "HLP": "Humanités, Littérature et Philosophie",
    "NSI": "Numérique et Sciences Informatiques",
    "SI": "Sciences de l'ingénieur et sciences physiques",
    "LLCA": "Littérature et langues et cultures de l'Antiquité",
    "EPPCS": "Éducation physique, pratiques et culture sportives",
    "ART": "Art",
    "BIOECO": "Biologie/Ecologie",
}
SPECIALTY_SHORT = {
    "MATHS": "Mathématiques", "PC": "Physique-Chimie", "SVT": "SVT", "SES": "SES", "HGGSP": "HGGSP",
    "LLCER": "LLCER", "HLP": "HLP", "NSI": "NSI", "SI": "Sciences de l'ingénieur", "LLCA": "LLCA",
    "EPPCS": "EPPCS", "ART": "Arts", "BIOECO": "Biologie-écologie",
}
SCIENTIFIC = {"MATHS", "PC", "SVT", "NSI", "SI", "BIOECO"}


@functools.lru_cache(maxsize=65536)          # sprint Q3: the same few labels are folded thousands of times per answer
def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s).replace("\xa0", " ")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


_SPE_BY_FOLD = sorted(((_fold(v), k) for k, v in SPECIALTIES.items()), key=lambda x: -len(x[0]))


def parse_doublette(label: str | None) -> tuple[str, str] | None:
    """'Mathématiques Spécialité,Sciences Economiques et Sociales Spécialité' -> ('MATHS', 'SES').

    Returns a sorted pair of codes (a doublette is unordered), or None if the label
    is not exactly two known specialties.
    """
    if not label:
        return None
    rest, found = _fold(label), []
    while rest:
        for f, code in _SPE_BY_FOLD:
            if rest == f or rest.startswith(f + " "):
                found.append(code)
                rest = rest[len(f):].strip()
                break
        else:
            return None
    if len(found) != 2:
        return None
    return tuple(sorted(found))  # type: ignore[return-value]


def doublette_key(a: str, b: str) -> str:
    return "+".join(sorted((a.upper(), b.upper())))


def type_key(label: str | None) -> str | None:
    """Normalise SIES formation-type labels across vintages (nbsp, apostrophes, accents)."""
    return _fold(label) if label else None


# --------------------------------------------------------------------------- taxonomy linker
@dataclass(frozen=True)
class Rule:
    spe_type: str          # SIES specialty-dataset formation type (as published)
    fili: str | None       # exact fili, or None for any
    form: str | None = None    # regex on form_lib_voe_acc
    fil: str | None = None     # regex on fil_lib_voe_acc
    quality: str = "exact"     # exact | approx (the SIES grouping is ambiguous for this branch)


# First matching rule wins; order goes from specific to generic.
TAXONOMY_RULES: tuple[Rule, ...] = (
    Rule("PASS", "PASS"),
    Rule("Licence L.AS", "Licence_Las"),
    Rule("CPGE ECG", "CPGE", r"conomique et commerciale", r"^ECG"),
    Rule("CPGE ECG", "CPGE", r"conomique et commerciale", None, "approx"),   # ECT, ENS D1/D2
    Rule("CPGE S", "CPGE", r"scientifique"),
    Rule("CPGE L", "CPGE", r"litt[ée]raire"),
    Rule("BUT Service", "BUT", r"Service"),
    Rule("BUT Production", "BUT", r"Production"),
    Rule("BTS Agricole", "BTS", r"Agricole"),
    Rule("BTS Service", "BTS", r"Services?"),
    Rule("BTS Production", "BTS", r"Production"),
    Rule("Ecoles d'ingénieurs", "Ecole d'Ingénieur"),
    Rule("Ecoles de Commerce", "Ecole de Commerce"),
    Rule("D.E sanitaire", None, r"D\.E secteur sanitaire"),
    Rule("D.E  social", None, r"D\.E secteur social"),
    Rule("DCG", None, r"^DCG$"),
    Rule("DEUST", None, r"^DEUST$"),
    Rule("CUPGE", None, r"^CUPGE"),
    Rule("Sciences po", "Autre formation", r"^Sciences politiques$"),
    Rule("Formations d'ART", "Autre formation", r"DN MADE|Diplôme National d'Art|écoles supérieures d'art"),
    Rule("Formations des écoles nationales vétérinaires", None, r"vétérinaires"),
    # Licences: the discipline is in fil_lib_voe_acc
    Rule("Licence STAPS", "Licence", None, r"Activités Physiques et Sportives"),
    Rule("Licence STAPS", "Licence", r"STAPS"),
    Rule("Licence Sciences juridiques", "Licence", None, r"^Droit$|^Droit français"),
    Rule("Licence Pluri Sciences économiques - Gestion", "Licence", None, r"^Economie et gestion$"),
    Rule("Licence Sciences économiques", "Licence", None, r"^(Economie|Économie)$"),
    Rule("Licence Sciences de gestion", "Licence", None, r"^Gestion$"),
    Rule("Licence AES", "Licence", None, r"^Administration économique et sociale$"),
    Rule("Licence Pluri Droit - Sciences éco - AES", "Licence", None,
         r"^Droit, |^Administration (et Echanges internationaux|publique)$|^Économie, Science politique$", "approx"),
    Rule("Licence Sciences politiques", "Licence", None, r"^Science politique$"),
    Rule("Licence MASS", "Licence", None, r"^Mathématiques et informatique appliquées aux sciences humaines"),
    Rule("Licence Mathématiques", "Licence", None, r"^Mathématiques$"),
    Rule("Licence Mathématiques et informatique", "Licence", None,
         r"^Informatique, Mathématiques$|^Mathématiques, physique, chimie, informatique$", "approx"),
    Rule("Licence Informatique", "Licence", None, r"^Informatique$"),
    Rule("Licence Physique et chimie", "Licence", None, r"^Physique, chimie$"),
    Rule("Licence Physique", "Licence", None, r"^Physique$"),
    Rule("Licence Chimie", "Licence", None, r"^Chimie$"),
    Rule("Licence Sciences de la vie, biologie, santé", "Licence", None,
         r"^Sciences de la vie$|^Sciences biomédicales$|^Sciences pour la santé$"),
    Rule("Licence Pluri Sciences de la vie, de la santé, de la terre et de l univers", "Licence", None,
         r"^Sciences de la vie et de la terre$"),
    Rule("Licence Sciences de l univers, de la terre, de l espace", "Licence", None, r"^Sciences de la (terre|Terre)"),
    Rule("Licence Formation générale aux métiers de l ingénieur", "Licence", None, r"^Sciences pour l'ingénieur$"),
    Rule("Licence Mécanique, Génie mécanique, Ingénierie mécanique", "Licence", None, r"^Mécanique$"),
    Rule("Licence Génie civil", "Licence", None, r"^Génie civil$"),
    Rule("Licence Electronique, Génie électrique, EEA", "Licence", None, r"^Electronique"),
    Rule("Licence Pluri Sciences", "Licence", None, r"^Sciences et technologies$", "approx"),
    Rule("Licence Histoire", "Licence", None, r"^Histoire$"),
    Rule("Licence Géographie", "Licence", None, r"^Géographie"),
    Rule("Licence Psychlogie, Sciences cognitives", "Licence", None, r"^Psychologie$|^Sciences cognitives$"),
    Rule("Licence Sociologie, Démographie", "Licence", None, r"^Sociologie$"),
    Rule("Licence Philosophie, Epistémologie", "Licence", None, r"^Philosophie$"),
    Rule("Licence Sciences de l éducation", "Licence", None, r"^Sciences de l'éducation"),
    Rule("Licence Sciences de l information et de la communication", "Licence", None, r"^Information et communication$"),
    Rule("Licence Sciences du langage - Linguistique", "Licence", None, r"^Sciences du langage$"),
    Rule("Licence Archéologie, Ethno, Préhistoire, Anthropologie", "Licence", None,
         r"archéologie|Anthropologie", "approx"),
    Rule("Licence Sciences religieuses", "Licence", None, r"^Théologie"),
    Rule("Licence LEA", "Licence", None, r"^Langues étrangères appliquées$"),
    Rule("Licence Langues et littératures étrangères", "Licence", None, r"^Langues, littératures et civilisations"),
    Rule("Licence Langues et littératures françaises", "Licence", None, r"^Lettres$"),
    Rule("Licence Arts", "Licence", None, r"^Arts|^Musicologie$|^Cinéma|^Etudes théâtrales$"),
    Rule("Licence Pluri Sciences humaines et sociales", "Licence", None, r"^Sciences sociales$", "approx"),
    Rule("Licence Pluri Lettres - Langues - Sciences humaines", "Licence", None, r"^Humanités$", "approx"),
)


def build_taxonomy_link(con: duckdb.DuckDBPyConnection) -> None:
    """core.taxonomy_link: one row per (session, cod_aff_form) -> SIES specialty-dataset type."""
    cases = []
    for i, r in enumerate(TAXONOMY_RULES):
        cond = ["TRUE"]
        if r.fili is not None:
            cond.append(f"fili = '{r.fili.replace(chr(39), chr(39) * 2)}'")
        if r.form:
            cond.append(f"regexp_matches(form_lib_voe_acc, '{r.form.replace(chr(39), chr(39) * 2)}')")
        if r.fil:
            cond.append(f"regexp_matches(fil_lib_voe_acc, '{r.fil.replace(chr(39), chr(39) * 2)}')")
        cases.append(f"WHEN {' AND '.join(cond)} THEN {i}")
    con.execute(f"""
    CREATE OR REPLACE TABLE core.taxonomy_link AS
    SELECT session, cod_aff_form, rule_id FROM (
      SELECT session, cod_aff_form, CASE {' '.join(cases)} END AS rule_id FROM core.formation_year)
    WHERE rule_id IS NOT NULL""")
    con.execute("CREATE OR REPLACE TABLE core.taxonomy_rule (rule_id INT, spe_type VARCHAR, spe_type_key VARCHAR,"
                " fili VARCHAR, form_regex VARCHAR, fil_regex VARCHAR, quality VARCHAR)")
    con.executemany("INSERT INTO core.taxonomy_rule VALUES (?, ?, ?, ?, ?, ?, ?)",
                    [(i, r.spe_type, type_key(r.spe_type), r.fili, r.form, r.fil, r.quality)
                     for i, r in enumerate(TAXONOMY_RULES)])


# --------------------------------------------------------------------------- group-label parser
_SPE_PATTERNS = {
    "MATHS": r"\bmath", "PC": r"physique[- ]?chimie|\bpc\b", "SVT": r"\bsvt\b|sciences de la vie",
    "SES": r"\bses\b|sciences [ée]conomiques et sociales", "NSI": r"\bnsi\b|num[ée]rique et sciences",
    "SI": r"sciences de l.ing[ée]nieur|\bsi\b", "HGGSP": r"\bhggsp\b|g[ée]opolitique",
    "HLP": r"\bhlp\b|humanit[ée]s", "LLCER": r"\bllcer\b|langues, litt", "BIOECO": r"biologie.?[ée]cologie",
}


SERIES = ("bg", "bt", "bp")
SERIES_LABEL = {"bg": "bac général", "bt": "bac technologique", "bp": "bac professionnel"}
# B4: SIES publishes no access rate by series (part_terminale_* is a composition: the three add up to
# 100 %). The series indicator is the proposal rate of the series, from official counts: candidates
# of the series who received a proposal (all phases) / candidates of the series (main + complementary).
MIN_SERIES_CANDIDATES = 20   # below this, the series rate of a formation is flagged as fragile


def series_rate_sql(serie: str, alias: str = "fy") -> str:
    return (f"100.0 * {alias}.prop_tot_{serie} / nullif({alias}.nb_voe_pp_{serie} + coalesce({alias}.nb_voe_pc_{serie}, 0), 0)")


def series_candidates_sql(serie: str, alias: str = "fy") -> str:
    return f"({alias}.nb_voe_pp_{serie} + coalesce({alias}.nb_voe_pc_{serie}, 0))"


def series_access_sql(serie: str, alias: str = "fy") -> str:
    """Estimated access rate for the series: the official taux d'accès scaled by how the series'
    proposal rate compares with all candidates' (same formation, same campaign), capped at 100.
    The proposal rate itself is not comparable with the zone thresholds, which are set on the
    taux d'accès: it counts proposals actually sent, fewer than candidates in a position to get one."""
    all_rate = f"1.0 * {alias}.prop_tot / nullif({alias}.nb_voe_pp + coalesce({alias}.nb_voe_pc, 0), 0)"
    est = f"{alias}.taux_acces_ens * ({series_rate_sql(serie, alias)} / 100.0) / nullif({all_rate}, 0)"
    # DuckDB's least() skips NULLs (least(100, NULL) = 100): an undefined estimate must stay unknown
    # audit 8 fourth pass (owner, F2): an official 100 % means every candidate was classed high enough, so every bac's too: the
    # estimate is 100, never « 87,8 % » beside an official 100 % (the ratio of proposals sent says who accepted, not who could)
    return (f"CASE WHEN ({est}) IS NULL THEN NULL WHEN {alias}.taux_acces_ens >= 100 THEN 100.0 "
            f"ELSE least(100.0, {est}) END")


def group_applies(label: str | None, spe: tuple[str, str] | None, sex: str | None = None,
                  serie: str = "bg") -> bool | None:
    """Sprint Q3: memoised. A pure function of its arguments, and the 2022-2025 exports have a few dozen distinct labels
    for tens of thousands of calls per map answer (the regexes were half of the zones' time)."""
    return _group_applies(label, tuple(spe) if spe is not None else None, sex, serie)


@functools.lru_cache(maxsize=8192)
def _group_applies(label: str | None, spe: tuple[str, str] | None, sex: str | None = None,
                   serie: str = "bg") -> bool | None:
    """Does a Parcoursup calling group (lib_grp*) apply to a *bac général* student?

    True / False when the label decides it, None when it depends on information we do
    not have (e.g. a gender-specific group without a sex input). Specialty-split labels
    ("... spécialité Maths + une spécialité non scientifique") are matched against the
    student's doublette. The 2022-2025 SIES exports contain no specialty-split label,
    so on real data this reduces to the series rules.
    """
    if not label:
        return None
    s = _fold(label)
    if serie != "bg":
        return _group_applies_other(s, sex, serie)
    named = {c for c, p in _SPE_PATTERNS.items() if re.search(p, label.lower())}
    if "specialit" in s and (named or "non scientifique" in s or "scientifique" in s):
        if spe is None:
            return None
        have = set(spe)
        if " ou " in f" {s} ":                      # "spécialité Maths ou NSI": any one suffices
            return bool(named & have)
        if not named <= have:                       # every named specialty is required
            return False
        rest = have - named
        if "non scientifique" in s:                 # "... + une spécialité non scientifique"
            return bool(rest) and not (rest & SCIENTIFIC)
        if re.search(r"une specialite scientifique|\bscientifique\b", s):
            return bool(rest & SCIENTIFIC) if rest else bool(have & SCIENTIFIC)
        return True
    if re.search(r"sauf les bac (technologiques|professionnels)", s):
        return True                       # excludes techno/pro only
    if re.search(r"^bacheliers (technologiques|professionnels)|^sti2d$|^st2s$|^stmg$", s):
        return False
    if re.search(r"^bacheliers generaux|^bac general|serie generale", s):
        return True
    if re.search(r"voie d acces cep|cep$", s):
        return False                      # Conventions éducation prioritaire: separate track
    if re.search(r"^tous les candidats|groupe par defaut|voie d acces generale", s):
        return True
    if re.search(r"^toutes les filles$", s):
        return None if sex is None else sex == "F"
    if re.search(r"^tous les garcons$", s):
        return None if sex is None else sex == "M"
    if s == "autres candidats":
        return None                       # resolved per formation: the residual group
    return None


def _group_applies_other(s: str, sex: str | None, serie: str) -> bool | None:
    """Same question for a bac technologique ('bt') or professionnel ('bp') student. SIES labels
    name the series only ('Bacheliers technologiques toutes series'), never STMG, STI2D, etc."""
    mine = r"technologique" if serie == "bt" else r"professionnel"
    other = r"professionnel" if serie == "bt" else r"technologique"
    if "sauf" in s:                       # "... sauf les Bac technologiques et Bac professionnels"
        excluded = s.split("sauf", 1)[1]
        if re.search(mine, excluded):
            return False
        if re.search(other, excluded):
            return True
    if re.search(rf"^bacheliers? {mine}|^bac {mine}", s):
        return True
    if re.search(rf"^bacheliers? {other}|^bac {other}", s):
        return False
    if re.search(r"^bacheliers generaux|^bac general|serie generale|specialit", s):
        return False                      # bac-général groups, incl. specialty-split ones
    if re.search(r"^sti2d$|^st2s$|^stmg$|^std2a$|^stl$|^sthr$|^stav$|^s2tmd$", s):
        # a single techno series: depends on which one the student has (SIES does not say)
        return None if serie == "bt" else False
    if re.search(r"voie d acces cep|cep$", s):
        return False
    # "voie d'accès générale" is the ordinary admission route (vs CEP), not the bac général
    if re.search(r"^tous les candidats|groupe par defaut|voie d acces generale", s):
        return True
    if re.search(r"^toutes les filles$", s):
        return None if sex is None else sex == "F"
    if re.search(r"^tous les garcons$", s):
        return None if sex is None else sex == "M"
    return None                           # incl. "Autres candidats": the residual group


def open_to_series(row: dict, spe: tuple[str, str] | None, serie: str = "bg") -> bool | None:
    """open_to_general for any series."""
    verdicts = [group_applies(row.get(f"lib_grp{i}"), spe, serie=serie) for i in (1, 2, 3) if row.get(f"lib_grp{i}")]
    if not verdicts:
        return None
    if any(v is True for v in verdicts):
        return True
    if all(v is False for v in verdicts):
        return False
    return None


def open_to_general(row: dict, spe: tuple[str, str] | None) -> bool | None:
    """False when every published calling group excludes bac général (e.g. CPGE ECT, which
    only ranks bacheliers technologiques); None when the groups do not decide it."""
    verdicts = [group_applies(row.get(f"lib_grp{i}"), spe) for i in (1, 2, 3) if row.get(f"lib_grp{i}")]
    if not verdicts:
        return None
    if any(v is True for v in verdicts):
        return True
    if all(v is False for v in verdicts):
        return False
    return None


def student_group(row: dict, spe: tuple[str, str] | None, sex: str | None = None,
                  serie: str = "bg") -> dict | None:
    """Pick the calling group the student falls in, with its last-called rank."""
    groups = [(i, row.get(f"lib_grp{i}"), row.get(f"ran_grp{i}")) for i in (1, 2, 3) if row.get(f"lib_grp{i}")]
    if not groups:
        return None
    verdicts = [(i, lib, ran, group_applies(lib, spe, sex, serie)) for i, lib, ran in groups]
    hits = [v for v in verdicts if v[3] is True]
    if not hits:  # "Autres candidats" is the residual group when no explicit group fits
        hits = [v for v in verdicts if v[3] is None and _fold(v[1]) == "autres candidats"]
    if len(hits) != 1:
        return {"group": None, "ambiguous": True, "labels": [g[1] for g in groups]}
    i, lib, ran, _ = hits[0]
    specialty_split = "specialit" in _fold(lib)
    return {"group": i, "label": lib, "last_called_rank": ran, "specialty_split": specialty_split,
            "ambiguous": False}


# --------------------------------------------------------------------------- statistics
MENTIONS = ("sansmention", "ab", "b", "tb", "tbf")      # ordered ladder; "non renseignée" excluded

# Sprint R5 (owner, 2026-11-12): the student's average ("moyenne visée", 8 to 20) places them INSIDE their mention band.
# SIES publishes how many admits hold each mention, never their marks: inside a band, the position is an ESTIMATION from a
# fixed model, shown as a RANGE between two hypotheses: a normal curve centred on the middle of the band (the owner's
# barycentre: 11, 13, 15, 17, 19; sigma = 1 point, truncated to the band) and a uniform spread. "Sans mention" covers the
# bac obtained without a mention, the rattrapage included (SIES does not publish it apart): its band is 8-12, centred on 11,
# so a rattrapage (8-10) sits at the bottom of the "sans mention" admits and the position stays continuous at 10.
# A profile without an average keeps the reading of its band's TOP (w = 1): the pre-R5 reading, unchanged.
BANDS = {"sansmention": (8.0, 12.0, 11.0), "ab": (12.0, 14.0, 13.0), "b": (14.0, 16.0, 15.0), "tb": (16.0, 18.0, 17.0),
         "tbf": (18.0, 20.0, 19.0)}
BAND_SIGMA = 1.0
RATTRAPAGE_TOP = 10.0          # a rattrapage profile without an average reads at the top of 8-10


def band_of(moyenne: float) -> str:
    """The mention band of an average (8 <= moyenne <= 20); 20 is in the TBF band."""
    if not 8.0 <= moyenne <= 20.0:
        raise ValueError("la moyenne doit être comprise entre 8 et 20")
    for m, (lo, hi, _) in BANDS.items():
        if lo <= moyenne < hi:
            return m
    return "tbf"


def within(moyenne: float | None, mention: str, model: str = "normale") -> float:
    """The share of the band's admits assumed below `moyenne` (0 at the band's floor, 1 at its top). None = 1 (pre-R5)."""
    if moyenne is None:
        return 1.0
    lo, hi, mid = BANDS[mention]
    g = min(max(moyenne, lo), hi)
    if model == "uniforme":
        return (g - lo) / (hi - lo)
    phi = lambda z: 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))  # noqa: E731
    a, b = phi((lo - mid) / BAND_SIGMA), phi((hi - mid) / BAND_SIGMA)
    return (phi((g - mid) / BAND_SIGMA) - a) / (b - a)


def resolve_mention(mention: str | None, moyenne: float | None) -> tuple[str, float | None]:
    """(band, average) from what the page sends: an average sets its band (a different mention is an error); the
    "rattrapage" choice is the "sans mention" band read at the top of 8-10 unless an average below 10 is given."""
    if mention == "rattrapage":
        if moyenne is not None and moyenne >= RATTRAPAGE_TOP:
            raise ValueError("une moyenne de rattrapage est inférieure à 10")
        return "sansmention", (moyenne if moyenne is not None else RATTRAPAGE_TOP)
    if moyenne is not None:
        band = band_of(moyenne)
        if mention is not None and mention != band:
            raise ValueError("la mention et la moyenne ne correspondent pas")
        return band, moyenne
    if mention not in MENTIONS:
        raise ValueError(f"mention must be one of {MENTIONS}")
    return mention, None
MENTION_LABEL = {"sansmention": "Sans mention", "ab": "Assez bien", "b": "Bien", "tb": "Très bien",
                 "tbf": "Très bien avec félicitations"}


def wilson(k: float, n: float, z: float = 1.959964) -> tuple[float | None, float | None]:
    """95% Wilson score interval for a binomial share k/n."""
    if not n:
        return None, None
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    lo = 0.0 if k == 0 else max(0.0, centre - half)
    hi = 1.0 if k == n else min(1.0, centre + half)
    return lo, hi


BG_KEYS = ("acc_bg", "acc_bt", "acc_bp", "acc_bg_mention", "acc_bt_mention", "acc_bp_mention",
           "acc_sansmention", "acc_ab", "acc_b", "acc_tb", "acc_tbf", "acc_mention_non_renseignee")


def bg_cdf_bounds(mention: str, c: dict) -> tuple[int, int] | None:
    return series_cdf_bounds("bg", mention, c)


def series_cdf_bounds(serie: str, mention: str, c: dict) -> tuple[int, int] | None:
    """Sharp bounds on K = number of bac-général admits whose mention is <= `mention`.

    SIES publishes the mention ladder for all néo-bacheliers (acc_sansmention ... acc_tbf, plus
    acc_mention_non_renseignee) and, by series, only how many admits hold *a* mention
    (acc_bg_mention, acc_bt_mention, acc_bp_mention). The bac-général row of the mention x series
    table is therefore partially identified. With
        g  = acc_bg, gm = acc_bg_mention, p = g - gm (bac général without a mention, or unknown),
        om = acc_bt_mention + acc_bp_mention (other series holding a mention),
        A  = all-series admits with a mention from AB up to `mention`,
        U  = admits whose mention is not reported,
    every table consistent with the published margins satisfies
        max(0, p - U) + x_lo  <=  K  <=  p + x_hi
    with x_lo = max(0, A - om) and x_hi = min(A, gm) (bac-général admits holding a
    mention between AB and `mention`); admits whose mention is not reported may hold any mention.
    The bounds are sharp: both ends are reached by some table (checked by brute force in
    scripts/redteam_mentions.py). Returns None when the counts needed are missing.
    """
    if mention not in MENTIONS:
        return None
    m = _bounds_margins(serie, c)
    return None if m is None else _bounds_upto(m, mention, c)


def _bounds_margins(serie: str, c: dict) -> tuple | None:
    """The part of series_cdf_bounds that does not depend on the mention: the campaign's margins, checked once (R6: the
    band and the band below are bounded from one check)."""
    # owner, 2026-12-18 (map speed): read 52,000 times per map answer; the same integer sums, written out (red team VT13)
    if None in map(c.get, BG_KEYS):
        return None
    o1, o2 = _OTHERS[serie]
    g, gm = c[_ACC[serie]], c[_ACC_M[serie]]
    if not g or gm > g:
        return None
    p, om, u = g - gm, c[_ACC_M[o1]] + c[_ACC_M[o2]], c["acc_mention_non_renseignee"]
    # a table exists only if both halves of the margins agree: admits holding a mention, and
    # admits without one (sans mention or not reported) across bac général and the other series (ladder: ab, b, tb, tbf)
    no_mention_other = c[_ACC[o1]] + c[_ACC[o2]] - om
    if (gm + om != c["acc_ab"] + c["acc_b"] + c["acc_tb"] + c["acc_tbf"] or no_mention_other < 0
            or p + no_mention_other != c["acc_sansmention"] + u):
        return None                              # the margins contradict each other upstream
    return p, om, u, gm


_OTHERS = {s: tuple(x for x in SERIES if x != s) for s in SERIES}
_ACC = {s: f"acc_{s}" for s in SERIES}
_ACC_M = {s: f"acc_{s}_mention" for s in SERIES}
# the ladder's keys up to each mention (sans mention: none), as _bounds_upto sums them
_UPTO_KEYS = {m: (tuple(f"acc_{x}" for x in MENTIONS[1:][: MENTIONS[1:].index(m) + 1]) if m != "sansmention" else ())
              for m in MENTIONS}


def _bounds_upto(m: tuple, mention: str, c: dict) -> tuple[int, int] | None:
    p, om, u, gm = m
    a = 0
    for k in _UPTO_KEYS[mention]:
        a += c[k]
    # gm - above would be a second lower bound, but it equals a - om once gm + om = a + above
    # (checked above): one constraint, stated once
    x_lo, x_hi = max(0, a - om), min(a, gm)
    if x_lo > x_hi:                              # margins inconsistent upstream: say nothing
        return None
    return max(0, p - u) + x_lo, p + x_hi


MIN_BG_FOR_BOUNDS = 10    # below this many bac-général admits (pooled), keep the all-series view


def bg_position(mention: str, margins: list[dict], cdf_all: float | None) -> dict | None:
    return series_position("bg", mention, margins, cdf_all)


def series_position(serie: str, mention: str, margins: list[dict], cdf_all: float | None, w: float = 1.0,
                    camps: list[list] | None = None) -> dict | None:
    """Where a bac-général student's mention sits among bac-général admits (A3).

    `margins`: one dict of BG_KEYS counts per campaign of the lineage.
    `bounds`: identified interval of the share (exact consequence of the published counts);
    `ci`: that interval widened by 95 % Wilson sampling error at each end;
    `cdf_used`: the all-series share projected into the identified interval (the closest value
    consistent with what is known about bac-général admits), used for the zone.
    """
    # Bounds are computed campaign by campaign and their ends added: pooling the margins first
    # would drop each campaign's own constraints and widen the interval. A campaign whose
    # margins contradict each other is left out (with its admits).
    # R5: inside the band, the bounds of "mention or lower" and of "the mention below or lower" are mixed with the same
    # within-band fraction w as the all-series share (w = 1: the pre-R5 bounds, unchanged)
    # R6: the per-campaign bounds (`lecture_bounds`, also served to the page) are computed once per row and reused here
    if camps is None:
        camps = lecture_bounds(serie, mention, margins)
    k_lo = k_hi = g = 0
    used = 0
    for b0, b1, p0, p1, g_c in camps:
        b = (b0, b1)
        if w < 1.0:
            if p0 is None:
                continue
            b = ((1.0 - w) * p0 + w * b[0], (1.0 - w) * p1 + w * b[1])
        k_lo, k_hi, g, used = k_lo + b[0], k_hi + b[1], g + g_c, used + 1
    if g < MIN_BG_FOR_BOUNDS:
        return None
    lo, hi = k_lo / g, k_hi / g
    ci_lo, ci_hi = wilson(k_lo, g)[0], wilson(k_hi, g)[1]
    proj = None if cdf_all is None else min(max(cdf_all, lo), hi)
    return {"bounds": [lo, hi], "ci": [ci_lo, ci_hi], "width": hi - lo, "n": g, "campaigns": used,
            "cdf_used": proj if proj is not None else (lo + hi) / 2,
            "projected": cdf_all is not None and not (lo <= cdf_all <= hi)}


def lecture_bounds(serie: str, mention: str, margins: list[dict]) -> list[list]:
    """R6: per campaign (in the order series_position reads them), [band lo, band hi, band-below lo, band-below hi, series
    admits] for every campaign whose band bounds exist; the band-below pair is None when it does not (series_position skips
    that campaign when it mixes, w < 1). The page's twin `relire` sums them exactly as series_position does."""
    prev = MENTIONS[MENTIONS.index(mention) - 1] if mention != MENTIONS[0] else None
    out = []
    for camp in margins:
        mg = _bounds_margins(serie, camp)          # the margins checked once for both bands (= series_cdf_bounds twice)
        b = None if mg is None else _bounds_upto(mg, mention, camp)
        if b is None:
            continue
        p = _bounds_upto(mg, prev, camp) if prev else (0, 0)
        out.append([b[0], b[1], None if p is None else p[0], None if p is None else p[1], camp[f"acc_{serie}"]])
    return out


def _position_serie(sp: dict, su: dict | None) -> dict | None:
    """audit 8 (second pass): the average's range among the admits of the student's bac, normal (sp) and uniform (su)."""
    # audit 8 ninth pass (Léa F1): the bac's own published interval, beside the value placed in it (the page prints it when wide)
    return None if not su else {"normale": sp["cdf_used"], "uniforme": su["cdf_used"], "n": sp["n"], "bornes": sp.get("bounds")}


def zone_reading(serie: str, mention: str, k: float, n: float, margins: list[dict], w: float = 1.0,
                 camps: list[list] | None = None) -> dict:
    """The mention share a zone is read from, shared by stage2 and the sprint-5 back-test so the
    stability printed next to a zone is measured with the very method that set it.
    k / n: pooled all-series admits with the mention or lower / with a known mention;
    margins: one dict of BG_KEYS counts per campaign. When the series bounds are usable (A3/B4),
    the student's series replaces the all-series view."""
    cdf = k / n if n else None
    lo, hi = wilson(k, n)
    spos = series_position(serie, mention, margins, cdf, w, camps)
    if spos:
        return {"cdf": cdf, "cdf_ci": (lo, hi), "spos": spos, "cdf_zone": spos["cdf_used"], "ci_zone": tuple(spos["ci"])}
    return {"cdf": cdf, "cdf_ci": (lo, hi), "spos": None, "cdf_zone": cdf, "ci_zone": (lo, hi)}


# Portfolio zones (thresholds are part of the method and shown in the UI).
ZONE_RULES = {
    "hors_profil_cdf": 0.02,     # < 2% of admits hold the expected mention or lower
    "ambitieux_access": 30.0,    # taux d'accès < 30 %
    "ambitieux_cdf": 0.15,       # expected mention in the bottom 15 % of the admitted cohort
    "securite_access": 70.0,     # taux d'accès >= 70 %
    "securite_cdf": 0.50,        # >= half the admits at or below the expected mention
    # owner, 2026-12-24 (docs/methode-securite-solide.md): a sécurité is « solide » from 80 %, ten points above the threshold.
    # A rate really moves by 11 to 15 points from one campaign to the next, whatever its number of candidates; between 70 and
    # 80 % it fell back under 70 % about one time in two. The zone itself does not change (journey.stage2: `uncertain`)
    "solide_access": 80.0,
    # owner, 2026-12-26 (docs/methode-securite-solide.md, 4 ter): a bac techno / pro sécurité read on the rate the fiche publishes for
    # the whole route, not on the student's own series row, is « solide » when that rate reaches 90 % at two campaigns running
    "solide_route": 90.0,
    # owner, 2026-12-27: a « cible » or « ambitieux » whose rate is under 5 points from the threshold it holds to is never « fiabilité
    # forte » (docs/methode-securite-solide.md, 4 quater: such a zone kept its category in 63 % / 48 % of cases, 86 % / 91 % far from it)
    "pres_seuil": 5.0,
    # owner, 28 December 2026 (tenue.py): comparable rates in 100 that still held a year later; under it a sécurité is not solid
    "tenue_min": 70.0,
    # owner, 30 December 2026 (tenue.muette): under it, a sécurité whose comparable rates were never measured is not solid either
    "mesure_access": 90.0,
    # owner, 2026-11-19: « sécurité large », a nuance of a SURE sécurité (never a zone of its own): a very high access rate AND,
    # even at the LOWER end of the 95 % interval of the share, a clear majority of admits at or below the student's level.
    # Chosen on the 2024-2025 back-test before use (README): 60 % of the sure safeties, 90 % still « sécurité » the next campaign
    "large_access": 85.0,        # taux d'accès >= 85 %
    "large_cdf_lo": 0.60,        # lower bound of the share's interval >= 60 %
    # owner, 2026-12-26: « Accès très ouvert » (tres_ouvert), read on the profile's PUBLISHED rate
    "ouvert_access": 90.0,       # taux d'accès >= 90 %
}


def _zone(taux: float, cdf: float, spe: bool = False) -> str:
    """spe (owner, 2026-12-18, rule 3): a bac pro zone read on the student's OWN specialty row (voie_rates): that row already says
    how far candidates like the student were called, so the sécurité needs the access threshold only, not the mention share."""
    z = ZONE_RULES
    if spe and taux >= z["securite_access"]:
        return "securite"                            # before every mention cutoff (Codex, PR 256)
    if cdf < z["hors_profil_cdf"]:
        return "hors_profil"
    if taux < z["ambitieux_access"] or cdf < z["ambitieux_cdf"]:
        return "ambitieux"
    if taux >= z["securite_access"] and cdf >= z["securite_cdf"]:
        return "securite"
    return "cible"


# owner, 2026-11-19: the zone's access axis read on the student's own pair of specialties (bac général), when the formation's
# own cross-checked report of the campaign publishes it: the pair's line, else the report's « Autres » line; never a line of
# fewer than PAIR_MIN_CONFIRMED candidates, never the « Autres » line when the detail carries a pair label no rule knows (it
# could be the student's: arts specialties are named by the report, « Art » in the profile). Otherwise the official rate.
PAIR_MIN_CONFIRMED = 20


def pick_pair(rows: list, dkey: str | None) -> dict | None:
    """rows: (doublette_key, autres, confirmes, en_position) of ONE report's bac général table. The student's line, or None."""
    if not dkey or not rows:
        return None
    mine = next((r for r in rows if not r[1] and r[0] == dkey), None)
    if mine is not None:
        chosen, source = mine, "paire"
    elif any(not r[1] and r[0] is None for r in rows):
        return None                                  # an unknown label may be the student's pair: never claim the bucket
    else:
        chosen = next((r for r in rows if r[1]), None)
        source = "autres"
        if chosen is None:
            return None
    _key, _autres, conf, pos = chosen
    if not conf or conf < PAIR_MIN_CONFIRMED or pos is None or pos > conf:
        return None
    # rounded at the source: the page reads the served value, the zone must be read on the very same number
    return {"taux": round(100.0 * pos / conf, 6), "source": source, "confirmes": int(conf), "en_position": int(pos)}


def pair_rates(con, codes: list[str], session: int, dkey: str | None, recoupe: bool = True) -> dict:
    """{cod: pick_pair(...) + session} for the formations' own cross-checked reports of `session` (bac général tables)."""
    if not dkey or not codes:
        return {}
    try:
        rows = con.execute(f"""SELECT d.cod_aff_form, d.doublette_key, d.autres, d.confirmes, d.en_position
            FROM core.rapport_doublette d JOIN core.rapport r USING (cod_aff_form, session)
            WHERE d.session = ? AND d.bac = 'bg' {'AND r.recoupe' if recoupe else ''} AND list_contains(?, d.cod_aff_form)""",
                           [session, list(codes)]).fetchall()
    except duckdb.CatalogException:                  # a warehouse built without the reports
        return {}
    by: dict = {}
    for cod, key, autres, conf, pos in rows:
        by.setdefault(cod, []).append((key, bool(autres), conf, pos))
    out = {}
    for cod, rs in by.items():
        x = pick_pair(rs, dkey)
        if x is not None:
            out[cod] = {**x, "session": session}
    return out


def voie_rates(con, codes: list[str], session: int, serie: str, voie: str | None, recoupe: bool = True) -> dict:
    """Audit 8 lot B (owner, 2026-12-14): {cod: the student's OWN series / specialty row} of the formations' cross-checked reports
    of `session` (bac techno / pro tables), like pair_rates for a pair: the row keyed like voies.pick_voie (voies.voie_key on its
    label), never the « Autres » bucket (the zone then reads the route's published rate), never a table holding a label no rule
    knows, never a rate over fewer than PAIR_MIN_CONFIRMED confirmed candidates. "source" "voie"."""
    if serie not in ("bt", "bp") or not voie or voie == "autre" or not codes:
        return {}
    from . import voies as VO
    try:
        rows = con.execute(f"""SELECT d.cod_aff_form, d.libelle, d.autres, d.confirmes, d.en_position
            FROM core.rapport_doublette d JOIN core.rapport r USING (cod_aff_form, session)
            WHERE d.session = ? AND d.bac = ? {'AND r.recoupe' if recoupe else ''} AND list_contains(?, d.cod_aff_form)""",
                           [session, serie, list(codes)]).fetchall()
    except duckdb.CatalogException:                  # a warehouse built without the reports
        return {}
    by: dict = {}
    for cod, lab, autres, conf, pos in rows:
        by.setdefault(cod, []).append((VO.voie_key(serie, lab, bool(autres)), bool(autres), conf, pos))
    out = {}
    for cod, rs in by.items():
        if any(k is None and not a for k, a, _, _ in rs):
            continue                                 # an unknown label may be the student's row: never claim another
        mine = next((r for r in rs if not r[1] and r[0] == voie), None)
        if mine is None:
            continue
        _k, _a, conf, pos = mine
        if not conf or conf < PAIR_MIN_CONFIRMED or pos is None or pos > conf:
            continue
        out[cod] = {"taux": round(100.0 * pos / conf, 6), "source": "voie", "confirmes": int(conf), "en_position": int(pos),
                    "session": session}
    return out


def rates_next(con, codes: list[str], latest: int, serie: str, dkey: str | None, voie: str | None) -> dict:
    """Owner, 2026-12-22 (« passe les zones sur les taux 2026 »): {cod: {"taux", "source", "session", ...}}, the profile's
    figure of the campaign AFTER the ministry's latest one, by the very chain of the latest one: the student's own report line
    (pair_rates / voie_rates), else the route's rate printed by the fiche, else the route's total in the report. Same formula, same
    floors (PAIR_MIN_CONFIRMED). One difference: the ministry has not published that campaign, so no report can be cross-checked
    with it (`recoupe`); on 2025 the same ratio gave the ministry's rate within a point for 99.9 % of 12,591 reports. A formation
    missing here keeps its figure of the ministry's latest campaign, with its year."""
    from . import profil_officiel as PO
    y, cods, out = int(latest) + 1, list(codes), {}
    if not cods:
        return out
    try:
        for cod, n, k in con.execute("""SELECT cod_aff_form, sum(confirmes), sum(en_position) FROM core.rapport_doublette
                WHERE session = ? AND bac = ? AND list_contains(?, cod_aff_form) GROUP BY 1
                HAVING count(confirmes) = count(*) AND count(en_position) = count(*)""", [y, serie, cods]).fetchall():
            if n >= PAIR_MIN_CONFIRMED and k <= n:
                out[cod] = {"source": "rapport_bac", "taux": round(100.0 * k / n, 6), "confirmes": int(n), "session": y}
    except duckdb.CatalogException:                  # a warehouse built without the reports
        pass
    if PO._has(con):
        # audit 11, PR 1: the fiche prints no rate under two proposals, only the counts (« Aucun candidat sur 83 »): such a row is the
        # worst news, never « no figure »: read by the fiche's own formula, with its count of proposals (said in words by the pages)
        for cod, t, n, p in con.execute("""SELECT cod_aff_form, taux, candidats, propositions FROM core.fiche_profil WHERE annee = ? AND bac = ?
                AND (taux IS NOT NULL OR propositions <= 1) AND candidats >= ? AND list_contains(?, cod_aff_form)""", [y, serie, PO.MIN_CANDIDATS, cods]).fetchall():
            out[cod] = {"source": "fiche", "taux": float(t if t is not None else 100 * p // n), "candidats": n, "session": y,
                        **({"propositions": p} if t is None else {})}
    out.update(pair_rates(con, cods, y, dkey, recoupe=False) if serie == "bg" and dkey else voie_rates(con, cods, y, serie, voie, recoupe=False))
    return out


def tous_next(con, codes: list[str], latest: int) -> dict:
    """{cod: {"taux", "session", "confirmes", "en_position"}}: the all-candidates rate of the campaign after the ministry's latest
    one, from the formation's report (rapports.taux_suivants' figure, unrounded), over at least PAIR_MIN_CONFIRMED candidates."""
    if not codes:
        return {}
    y = int(latest) + 1
    try:
        return {c: {"taux": round(100.0 * k / n, 6), "session": y, "confirmes": int(n), "en_position": int(k)}
                for c, n, k in con.execute("""SELECT cod_aff_form, confirmes, en_position FROM core.rapport WHERE session = ?
                    AND confirmes >= ? AND en_position <= confirmes AND list_contains(?, cod_aff_form)""", [y, PAIR_MIN_CONFIRMED, list(codes)]).fetchall()}
    except duckdb.CatalogException:                  # a warehouse built without the reports
        return {}


def zone_rate(pr: dict | None, taux: float | None, tous: dict | None, estime: bool = False) -> dict | None:
    """Audit 11, PR 1: the figure the zone reads. `pr` is the profile's (newest campaign first), `taux` the one read without it. When
    the profile has no figure of the new campaign and the older one is at the SÉCURITÉ threshold or above, while the new all-candidates
    rate is under it, that rate is read instead (source "tous", the figure left aside in "avant", `estime` when it is our estimate).
    The same rate for every mention of one formation: it never raises a zone; it takes a sécurité away, or lowers a cible whose new
    rate is under 30 %. Measured on 22,722 rates known both ways (README), false sécurités fall from 23-32 % to 1-8 %, while reading
    the all-candidates rate everywhere would have doubled the zones too good for the small bac pro groups."""
    lu = pr["taux"] if pr else taux
    seuil = ZONE_RULES["securite_access"]
    if not tous or lu is None or lu < seuil or tous["taux"] >= seuil or (pr and pr["session"] >= tous["session"]):
        return pr
    return {**tous, "source": "tous", "avant": {"taux": lu, "session": pr["session"] if pr else tous["session"] - 1, "estime": bool(estime and not pr)}}


OFFICIEL_SOURCES = ("fiche", "rapport_bac", "voie", "tous")


def profil_rates(con, codes: list[str], session: int, serie: str) -> dict:
    """PR 3 (owner, 2026-12-12: zones read the figure the pages show for the profile). {cod: {"source", "taux", "session",
    ...}} for the formations whose bac route `serie` has a PUBLISHED rate in `session`: the fiche Parcoursup's rate of the
    route (profil_officiel.route: usable rows only, lycéens of the route, main phase; "source" "fiche", with "candidats"),
    else the route's total in the formation's own cross-checked report, over at least PAIR_MIN_CONFIRMED confirmed candidates
    (carte.bac_lines; "source" "rapport_bac", with "confirmes"). Never an
    estimate, never a masked table. The stability of a zone read on these figures is not measured (the fiche exists for
    one campaign): calibration.persistence_key gives them no row, and the page says so."""
    if not codes:
        return {}
    from . import profil_officiel as PO, carte as CA, config
    out = {}
    try:
        for c, f in PO.route(con, codes, serie, session).items():
            out[c] = {"source": "fiche", "taux": float(f["taux"]), "candidats": f["candidats"], "session": session}
    except duckdb.CatalogException:                  # a warehouse built without the fiches' figures
        pass
    if session == config.YEARS[-1]:                  # bac_lines reads the latest campaign's reports only
        bl = CA.bac_lines(con)
        for c in codes:
            if c in out:
                continue
            b = ((bl.get(c) or {}).get("bacs") or {}).get(serie)
            # like a pair line: never a rate over fewer than PAIR_MIN_CONFIRMED confirmed candidates
            if (b and b.get("source") == "rapport" and not b.get("masque") and b.get("taux") is not None
                    and (b.get("n") or 0) >= PAIR_MIN_CONFIRMED):
                out[c] = {"source": "rapport_bac", "taux": float(b["taux"]), "confirmes": b["n"], "session": session}
    return out


def prev_route(con, pub: dict, codes: list[str], latest: int, serie: str = "bg") -> dict:
    """Audit 10, PR 5 (owner, 2026-12-24): {cod: taux}, the rate the fiche Parcoursup published for the student's route for the campaign
    BEFORE the one the zone is read on (every bac since 2026-12-26: the techno and pro read it in lec.route). For a bac général: Measured on the ministry's rates (redteam_solide80 SO9): a rate of 80 % or more whose previous
    campaign was under 70 % stays at 70 % or more clearly less often than the others. A formation missing here is not judged (no figure is not a low one)."""
    from . import profil_officiel as PO
    par = {}
    for c in codes:
        par.setdefault(int((pub.get(c) or {}).get("session") or latest) - 1, []).append(c)
    out = {}
    try:
        for y, cs in par.items():
            out.update({c: float(f["taux"]) for c, f in PO.route(con, cs, serie, y).items()})
    except duckdb.CatalogException:                  # a warehouse built without the fiches' figures
        pass
    return out


def tranche(taux: float | None) -> int | None:
    """0, 1, 2: under the « ambitieux » access threshold, between the two, from the sécurité one."""
    return None if taux is None else 0 if taux < ZONE_RULES["ambitieux_access"] else 1 if taux < ZONE_RULES["securite_access"] else 2


def saut(con, pub: dict, avant: dict, latest: int, serie: str = "bg") -> dict:
    """Owner, 28 December 2026 (audit 14): {code: {"taux", "avant", "session"}}, the formations whose fiche Parcoursup publishes a rate for the
    student's bac in another band (tranche) than the campaign before. The SAME figure at both campaigns: never a pair's or a specialty's
    line against the whole bac. A missing figure is not judged. Such a « cible » or « ambitieux » is never « fiabilité forte »."""
    from . import profil_officiel as PO
    par, out = {}, {}
    for code in avant:
        par.setdefault(int((pub.get(code) or {}).get("session") or latest), []).append(code)
    for annee, codes in par.items():
        # after the ministry's latest campaign, the fiche's rate as the zones read it (rates_next: « Aucun candidat sur 83 » included)
        now = rates_next(con, codes, latest, serie, None, None) if annee > latest else PO.route(con, codes, serie, annee)
        for c, f in now.items():
            if f.get("source", "fiche") == "fiche" and tranche(float(f["taux"])) != tranche(avant[c]):
                out[c] = {"taux": float(f["taux"]), "avant": avant[c], "session": annee, **{k: f[k] for k in ("propositions", "candidats") if f.get("propositions") is not None}}
    return out


def route_solide(lu: dict | None, avant: float | None) -> bool:
    """Owner, 2026-12-26: the zone reads (`lu`, zone_rate) the rate the fiche publishes for the whole techno or pro route, 90 % or more,
    and the fiche of the campaign before published 90 % or more too (`avant`, prev_route). Never the report's total, never an estimate."""
    z = ZONE_RULES["solide_route"]
    return bool(lu) and lu["source"] == "fiche" and lu["taux"] >= z and avant is not None and avant >= z


def _prev_route_ok(trend: list | None, latest: int, publie: float | None = None) -> bool:
    """Audit 8 sixth pass, owner's decision 2: the campaign before `latest` gave the student's route an access at or above the sécurité
    threshold. The rate its fiche published first (`publie`, prev_route; sprint 12), the estimate of the trend only without one.
    False when that campaign has neither, or one below the threshold."""
    if publie is not None:
        return publie >= ZONE_RULES["securite_access"]
    prev = next((t for t in (trend or []) if t and t.get("session") == latest - 1), None)
    v = prev.get("taux_acces_ens") if prev else None
    return v is not None and v >= ZONE_RULES["securite_access"]


def is_large(zone: str, uncertain: bool, taux: float | None, ci_lo: float | None) -> bool:
    """« Sécurité large »: a sure sécurité (not uncertain) whose access rate and the LOWER bound of whose share both clear the
    large thresholds. The bound, not the point: the nuance must hold in the least favourable reading the interval allows."""
    z = ZONE_RULES
    return (zone == "securite" and not uncertain and taux is not None and ci_lo is not None
            and taux >= z["large_access"] and ci_lo >= z["large_cdf_lo"])


def classify_zone(
    taux: float | None,
    cdf: float | None,
    lo: float | None,
    hi: float | None,
    spe: bool = False,
) -> dict:
    """Zone from the point estimate; 'uncertain' when another value inside the 95 % Wilson
    interval of the CDF would put the formation in a different zone."""
    if spe and taux is not None and taux >= ZONE_RULES["securite_access"]:
        return {"zone": "securite", "uncertain": False}   # rule 3: no mention data needed (Codex, PR 256)
    if cdf is None or taux is None:
        return {"zone": "indetermine", "uncertain": True}
    zone = _zone(taux, cdf, spe)
    probes = [cdf] + [v for v in (lo, hi) if v is not None]
    probes += [c for c in (ZONE_RULES["hors_profil_cdf"], ZONE_RULES["ambitieux_cdf"], ZONE_RULES["securite_cdf"])
               if lo is not None and hi is not None and lo <= c <= hi]
    uncertain = any(_zone(taux, v, spe) != zone for v in probes)
    return {"zone": zone, "uncertain": uncertain}


# Below this share of bacheliers généraux among 2022-2025 admits, a formation is treated as
# closed to bac général in practice, whatever its group labels say.
MIN_GENERAL_SHARE = 0.05

# A zone read on fewer admits of the student's bac in the latest campaign is flagged `small_cohort` ("moins de 5 admis de
# votre bac") everywhere it shows (PR T4), and is never a « sécurité solide » (voeux.read_list, planb.usable). Owner, 2026-12-24
# (audit 10, PR 5): 5 and no longer 10. The rates of formations with 5 to 9 admits of the bac hold as often as with 10 to 19
# (84 / 84 %, 70 / 72 %, 71 / 69 %), and 10 withheld « solide » from every small BTS (docs/methode-securite-solide.md)
SMALL_COHORT = 5

# Stage-1 gates
GATE_RULES = {"atypique_share": 0.02, "predilection_lift": 1.5, "min_candidates": 100}


def classify_gate(share: float | None, lift: float | None, rel_offer: float | None, n_cand: float | None) -> str:
    g = GATE_RULES
    if not n_cand or n_cand < g["min_candidates"]:
        return "insuffisant"
    if share is None or share < g["atypique_share"]:
        return "atypique"
    if lift is not None and lift >= g["predilection_lift"] and rel_offer is not None and rel_offer >= 1.0:
        return "predilection"
    return "accessible"


# --------------------------------------------------------------------------- build (materialised tables)
NATIONAL_TYPE = type_key("Ensemble des bacheliers")


def build_journey(con: duckdb.DuckDBPyConnection) -> None:
    """Materialise the journey layer: taxonomy link + doublette-level specialty facts."""
    build_taxonomy_link(con)
    rows = con.execute("SELECT DISTINCT doublette FROM core.specialites WHERE doublette IS NOT NULL").fetchall()
    con.execute("CREATE OR REPLACE TABLE core.spe_doublette (doublette VARCHAR, spe1 VARCHAR, spe2 VARCHAR,"
                " doublette_key VARCHAR)")
    parsed = [(d, *p, doublette_key(*p)) for (d,) in rows if (p := parse_doublette(d))]
    if parsed:
        con.executemany("INSERT INTO core.spe_doublette VALUES (?, ?, ?, ?)", parsed)
    # Read aggregation levels 0-1 only (the 2025 level-2 rows repeat level-1 totals). Rows of
    # the same unordered pair published in both orders are disjoint candidate groups: summing
    # them is a union, not a double count. Nothing is ever summed across formation types.
    labels = con.execute("""SELECT formation_type FROM core.specialites WHERE formation_type IS NOT NULL
                            GROUP BY 1 ORDER BY max(session)""").fetchall()
    con.execute("CREATE OR REPLACE TEMP TABLE _type_key (formation_type VARCHAR, type_key VARCHAR)")
    con.executemany("INSERT INTO _type_key VALUES (?, ?)", [(l, type_key(l)) for (l,) in labels])
    con.execute("""
    CREATE OR REPLACE TABLE mart.spe_filiere AS
    SELECT s.session, k.type_key, any_value(s.formation_type ORDER BY s.formation_type) AS type_label,
           d.doublette_key, sum(s.n_candidats) AS candidats, sum(s.n_proposition) AS propositions,
           sum(s.n_accepte) AS acceptations
    FROM core.specialites s
    JOIN _type_key k USING (formation_type)
    JOIN core.spe_doublette d USING (doublette)
    WHERE coalesce(s.aggregation_level, '1') IN ('0', '1')
    GROUP BY ALL""")


# --------------------------------------------------------------------------- stage 1
def stage1(con, dkey: str) -> dict:
    nat = NATIONAL_TYPE
    has_break = con.execute("""SELECT count(*) FROM information_schema.tables
                               WHERE table_schema = 'mart' AND table_name = 'spe_break'""").fetchone()[0] > 0
    # Codex (PR #37): a group's left-out campaigns are also left out of ITS national denominators, so a destination share
    # (and the national share behind the index) is computed over the same campaigns as its numerator
    brk = ("SELECT b.type_key, sum(n.a_d) AS a_d, sum(n.a_all) AS a_all FROM mart.spe_break b JOIN nat_s n USING (session) GROUP BY 1"
           if has_break else "SELECT NULL::VARCHAR AS type_key, 0 AS a_d, 0 AS a_all WHERE FALSE")
    rows = con.execute(f"""
    WITH f AS (
      SELECT type_key, session,
             sum(candidats) FILTER (WHERE doublette_key = $d) AS v_d,
             sum(propositions) FILTER (WHERE doublette_key = $d) AS p_d,
             sum(acceptations) FILTER (WHERE doublette_key = $d) AS a_d,
             sum(candidats) AS v_all, sum(propositions) AS p_all, sum(acceptations) AS a_all
      FROM mart.spe_filiere f
      -- sprint "Doublettes": a campaign with a counting break in a group (doublettes.BREAK_*) is left out, as on every page
      WHERE NOT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'mart' AND table_name = 'spe_break')
         OR (type_key, session) NOT IN (SELECT (type_key, session) FROM mart.spe_break)
      GROUP BY ALL),
    pooled AS (
      SELECT type_key, count(DISTINCT session) AS years, sum(v_d) v_d, sum(p_d) p_d, sum(a_d) a_d,
             sum(v_all) v_all, sum(p_all) p_all, sum(a_all) a_all,
             list({{'session': session, 'offer_rate': p_d / nullif(v_d, 0), 'share': a_d / nullif(a_all, 0),
                   'candidates': v_d}} ORDER BY session) AS trend
      FROM f GROUP BY 1),
    n AS (SELECT a_d AS nat_a_d, a_all AS nat_a_all, v_d AS nat_v_d, p_d AS nat_p_d FROM pooled WHERE type_key = '{nat}'),
    nat_s AS (SELECT session, a_d, a_all FROM f WHERE type_key = '{nat}'),
    brk AS ({brk}),
    d AS (SELECT p.*, n.*, n.nat_a_d - coalesce(b.a_d, 0) AS den_d, n.nat_a_all - coalesce(b.a_all, 0) AS den_all
          FROM pooled p CROSS JOIN n LEFT JOIN brk b ON b.type_key = p.type_key)
    SELECT p.type_key, (SELECT any_value(type_label ORDER BY session DESC) FROM mart.spe_filiere m
                        WHERE m.type_key = p.type_key) AS label,
           p.years, p.v_d, p.p_d, p.a_d, p.a_all,
           p.p_d / nullif(p.v_d, 0) AS offer_rate,
           p.p_all / nullif(p.v_all, 0) AS offer_rate_all,
           p.a_d / nullif(p.a_all, 0) AS share,
           (p.a_d / nullif(p.a_all, 0)) / nullif(p.den_d / nullif(p.den_all, 0), 0) AS lift,
           p.a_d / nullif(p.den_d, 0) AS destination_share,
           p.trend, p.nat_a_d, p.nat_a_all, p.nat_v_d, p.nat_p_d
    FROM d p
    ORDER BY destination_share DESC NULLS LAST""", {"d": dkey}).fetchall()
    linked = dict(con.execute("""SELECT r.spe_type_key, count(*) FROM core.taxonomy_link t
        JOIN core.taxonomy_rule r USING (rule_id)
        WHERE t.session = (SELECT max(session) FROM core.formation_year) GROUP BY 1""").fetchall())
    cols = ["type_key", "label", "years", "candidates", "offered", "accepted", "accepted_all", "offer_rate",
            "offer_rate_all", "share", "lift", "destination_share", "trend", "nat_a_d", "nat_a_all",
            "nat_v_d", "nat_p_d"]
    out, national = [], None
    for r in rows:
        x = dict(zip(cols, r))
        x["relative_offer"] = (x["offer_rate"] / x["offer_rate_all"]) if x["offer_rate"] is not None and x["offer_rate_all"] else None
        if x["type_key"] == nat:
            national = {"candidates": x["nat_v_d"], "offered": x["nat_p_d"], "accepted": x["nat_a_d"],
                        "accepted_all": x["nat_a_all"],
                        "national_share": (x["nat_a_d"] / x["nat_a_all"]) if x["nat_a_d"] is not None and x["nat_a_all"] else None,
                        "offer_rate": x["offer_rate"], "years": x["years"]}
            continue
        x["gate"] = classify_gate(x["share"], x["lift"], x["relative_offer"], x["candidates"])
        x["n_formations"] = linked.get(x["type_key"], 0)
        for k in ("nat_a_d", "nat_a_all", "nat_v_d", "nat_p_d"):
            x.pop(k)
        out.append(x)
    # sprint "Doublettes": when the student's doublette is rare in a group (< 20 candidates over the campaigns), the page
    # shows the group's "Autres doublettes" bucket as an estimation (doublettes.pick has the same rule)
    from . import doublettes as DB
    autres = DB.autres_by_type(con)
    for x in out:
        x["rare"] = (x["candidates"] or 0) < DB.THRESHOLD
        a = autres.get(x["type_key"])
        x["autres"] = {k: a[k] for k in ("taux", "candidats", "n_doublettes")} if a and x["rare"] else None
    return {"doublette": dkey, "national": national, "filieres": out}


# --------------------------------------------------------------------------- stage 2
# R9 (owner, 2026-11-12): formations the SIES specialty dataset types do not cover (CPES, CMI, licences pro, DU, FCIL...)
# still publish their own admits by mention and series, the only things a zone reads. They are read under this key, ONLY for
# listed codes (`only`): never a national list of unrelated formations. A row is the same whatever key it is read under.
SANS_TYPE = "sans_type"


def untyped_codes(con, filieres: list[str] | None = None) -> list[str]:
    """Latest-campaign formations with no SIES type, optionally of the given filières (fil_lib_voe_acc)."""
    return [r[0] for r in con.execute("""
        SELECT fy.cod_aff_form FROM core.formation_year fy
        LEFT JOIN core.taxonomy_link t USING (session, cod_aff_form)
        WHERE fy.session = (SELECT max(session) FROM core.formation_year) AND t.rule_id IS NULL
          AND (? IS NULL OR list_contains(?, fy.fil_lib_voe_acc)) ORDER BY 1""", [filieres, filieres]).fetchall()]


RELIABILITY_ZONES = ("securite", "cible", "ambitieux", "hors_profil")


# owner, 2026-12-26 (audit 12): in a non-selective licence the file cannot refuse a candidate: where nearly every candidate of the
# student's bac was called, few admits « at their mention or lower » does not make it « ambitieux » nor « hors-profil ». Such a licence
# of the student's own secteur reads « Accès très ouvert » instead of these zones and of « cible »; a sécurité stays a sécurité. The
# marker says how open the ENTRY was, never the success after it. Twin: app.js lire / OUVERT_REMPLACE.
OUVERT_FILI = ("Licence", "Licence_Las")
OUVERT_REMPLACE = ("cible", "ambitieux", "hors_profil")


def tres_ouvert(fili: str | None, select_form: str | None, lu: dict | None) -> bool:
    """The part of the rule that needs no académie: a non-selective licence whose rate PUBLISHED for the profile (`lu`, zone_rate; never
    the all-candidates rate, never an estimate) reaches ouvert_access over at least PAIR_MIN_CONFIRMED candidates."""
    if fili not in OUVERT_FILI or select_form != "formation non sélective" or not lu or lu.get("source") == "tous":
        return False
    n = lu.get("confirmes") if lu.get("confirmes") is not None else lu.get("candidats")
    return lu.get("taux") is not None and lu["taux"] >= ZONE_RULES["ouvert_access"] and (n or 0) >= PAIR_MIN_CONFIRMED


def bac_ouvert(con, pub: dict, latest: int) -> dict:
    """« Accès très ouvert » read on the line of two specialties: per code, the rate of the WHOLE bac général published
    for the same campaign. It is a net only where that rate reaches ouvert_access too: the evidence is measured on it (README); a missing one
    confirms nothing."""
    par, out = {}, {}
    for c, r in pub.items():
        if r.get("source") not in ("fiche", "rapport_bac", "tous") and (r.get("taux") or 0) >= ZONE_RULES["ouvert_access"]:
            par.setdefault(int(r.get("session") or latest), []).append(c)
    for y, cs in par.items():
        for c, r in (rates_next(con, cs, latest, "bg", None, None) if y > latest else profil_rates(con, cs, y, "bg")).items():
            if (r.get("confirmes") if r.get("confirmes") is not None else r.get("candidats") or 0) >= PAIR_MIN_CONFIRMED:
                out[c] = r["taux"]
    return out


def pres_seuil(zone: str | None, taux: float | None, part: float | None, spe: bool = False) -> bool:
    """Owner, 2026-12-27: is the rate this zone is read on under `pres_seuil` points from the access threshold that holds the zone?
    Only where the rate decides: an « ambitieux » from 30 % and a « cible » from 70 % hold to the admits' share, whatever the rate does.
    So does, under the threshold, a zone the rate would not leave by crossing it (sprint 12): `part`, the share the zone is read on, keeps
    a « cible » under half the admits and an « ambitieux » under 15 %. A sécurité has its own rule (`solide_access`). Twin: app.js presSeuilDe."""
    if taux is None or part is None:
        return False
    bas, haut, d = ZONE_RULES["ambitieux_access"], ZONE_RULES["securite_access"], ZONE_RULES["pres_seuil"]
    if zone == "ambitieux":
        return bas - d < taux < bas and _zone(bas, part, spe) != zone
    return zone == "cible" and (bas <= taux < bas + d or haut - d < taux < haut and _zone(haut, part, spe) != zone)


def fiabilite(zone: str | None, hesite: bool, uncertain: bool, small_cohort: bool, hors_secteur: bool = False, pres: bool = False) -> str | None:
    """Owner, 2026-12-16: the zone's reliability, apart from its category. « forte » = the reading is sure and the cohort is
    not small (for a sécurité: exactly « sécurité solide », the alert's rule, unchanged); « faible » = the reading itself
    hesitates between two zones; « moyenne » = every other uncertain or small-cohort zone (one campaign, the route's rate
    instead of the student's own series row, fewer than SMALL_COHORT admits of the student's bac, a fiche that caps the
    candidates of another sector when the student lives in another académie, or, `pres`, a « cible » or « ambitieux » whose rate is near the zone's threshold, pres_seuil, or changed band in one year, saut).
    None outside a reading zone."""
    if zone not in RELIABILITY_ZONES:
        return None
    if hesite:
        return "faible"
    return "moyenne" if uncertain or small_cohort or hors_secteur or pres else "forte"


def stage2(con, dkey: str | None, mention: str, type_key_: str, academie: str | None = None,
           sex: str | None = None, limit: int = 4000, serie: str = "bg", only: list[str] | None = None,
           moyenne: float | None = None, types: list[str] | None = None, voie: str | None = None,
           villes: bool = True) -> dict:
    """Formations of one type for a student. serie='bg' (doublette `dkey` used for calling groups)
    or 'bt' / 'bp' (B4: the series' official access rate, groups and mention position).
    `only` (sprint 11, "Mes vœux"): restrict to these formation codes. Every row is computed from its
    own lineage, so a restricted row is exactly the row of the full type (red team V2)."""
    if mention not in MENTIONS:
        raise ValueError(f"mention must be one of {MENTIONS}")
    if type_key_ == SANS_TYPE and only is None:
        raise ValueError("sans_type is read only for listed formations (`only`)")
    # sprint Q3: several types in ONE query (the map's zones: 101 queries became one per diploma). Every row is computed from
    # its own lineage, so a row read with `types` is exactly the row read under its own type (red team VT2)
    if types is not None and only is None:
        raise ValueError("types is read only for listed formations (`only`)")
    tlist = list(types) if types is not None else [type_key_]
    if moyenne is not None and band_of(moyenne) != mention and not (mention == "sansmention" and moyenne < RATTRAPAGE_TOP):
        raise ValueError("la mention et la moyenne ne correspondent pas")
    # R5: the within-band fraction of the average, normal (the reading) and uniform (the other end of the range)
    w, w_u = within(moyenne, mention), within(moyenne, mention, "uniforme")
    if serie not in SERIES:
        raise ValueError(f"serie must be one of {SERIES}")
    taux = (lambda a: f"{a}.taux_acces_ens") if serie == "bg" else (lambda a: series_access_sql(serie, a))
    n_cand = "NULL" if serie == "bg" else series_candidates_sql(serie, "t")
    upto = MENTIONS[: MENTIONS.index(mention) + 1]
    known = " + ".join(f"coalesce(fy.acc_{m}, 0)" for m in MENTIONS)
    cum = " + ".join(f"coalesce(fy.acc_{m}, 0)" for m in upto)
    spe = tuple(dkey.split("+")) if dkey and serie == "bg" else None
    bg_struct = "{" + ", ".join(f"'{k}': fy.{k}" for k in BG_KEYS) + "}"
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    from . import tenue as TE      # it reads this module's rules
    tenues = TE.lignes(con)
    rows = con.execute(f"""
    WITH target AS (
      SELECT l.lineage_id, fy.*
      FROM core.formation_year fy
      JOIN core.lineage l USING (session, cod_aff_form)
      LEFT JOIN core.taxonomy_link t USING (session, cod_aff_form)
      LEFT JOIN core.taxonomy_rule r USING (rule_id)
      WHERE fy.session = $latest
        AND (list_contains($types, r.spe_type_key) OR (list_contains($types, '{SANS_TYPE}') AND r.spe_type_key IS NULL))
        AND ($only IS NULL OR list_contains($only, fy.cod_aff_form))),
    hist AS (
      SELECT l.lineage_id,
             sum({known}) AS n_known, sum({cum}) AS k_cum, sum(coalesce(fy.acc_{mention}, 0)) AS k_exact,
             sum(fy.acc_neobac) AS neobac, sum(fy.acc_bg) AS bg, sum(fy.acc_brs) AS brs,
             sum(fy.acc_{serie}) AS s_sum,
             -- audit 8 lot L (owner, 2026-12-18): campaigns with candidates of the route, and those of them with no proposal
             {"NULL" if serie == "bg" else f"count(CASE WHEN {series_candidates_sql(serie, 'fy')} > 0 THEN 1 END)"} AS s_camps,
             {"NULL" if serie == "bg" else f"count(CASE WHEN {series_candidates_sql(serie, 'fy')} > 0 AND fy.prop_tot_{serie} = 0 THEN 1 END)"} AS s_zero_camps,
             -- A3: the margins of the mention x series table, campaign by campaign
             list({bg_struct} ORDER BY fy.session) AS bg_margins,
             count(*) AS years,
             list({{'session': fy.session, 'taux_acces_ens': {taux("fy")},
                   'cdf': ({cum} - {1.0 - w!r} * coalesce(fy.acc_{mention}, 0)) / nullif({known}, 0),
                   'acc_tot': fy.acc_tot,
                   -- R6: the counts the page re-reads the campaign's share from, with the average it keeps
                   'kt': {cum}, 'kb': coalesce(fy.acc_{mention}, 0), 'n': {known}}} ORDER BY fy.session) AS trend
      FROM core.lineage l JOIN core.formation_year fy USING (session, cod_aff_form)
      WHERE l.lineage_id IN (SELECT lineage_id FROM target) GROUP BY 1)
    SELECT t.cod_aff_form, t.g_ea_lib_vx, t.ville_etab, t.acad_mies, t.fil_lib_voe_acc, t.lib_comp_voe_ins,
           t.select_form, {taux("t")} AS taux, t.acc_bg, t.acc_neobac, t.pct_aca_orig, t.lat, t.lon, t.fiche_url,
           t.taux_acces_ens AS taux_all, t.acc_{serie} AS s_latest, {n_cand} AS s_candidates,
           {"NULL" if serie == "bg" else series_rate_sql(serie, "t")} AS s_rate,
           t.nb_voe_pp_bg AS bg_cand_latest, t.prop_tot_bg AS bg_prop_latest,
           t.lib_grp1, t.ran_grp1, t.lib_grp2, t.ran_grp2, t.lib_grp3, t.ran_grp3, t.subwish_flag,
           t.internat, t.distance, t.apprentissage, t.contrat_etab, t.fili, t.form_lib_voe_acc, t.detail_forma,
           t.cod_uai, t.pct_etab_orig, t.lib_for_voe_ins,
           h.n_known, h.k_cum, h.k_exact, h.neobac, h.bg, h.brs, h.years, h.trend, h.bg_margins, h.s_sum, h.s_camps, h.s_zero_camps
    FROM target t JOIN hist h USING (lineage_id)
    ORDER BY taux NULLS LAST, t.cod_aff_form LIMIT {int(limit)}""", {"latest": latest, "types": tlist,
                                                    "only": list(only) if only is not None else None}).fetchall()
    cols = ["cod_aff_form", "etablissement", "ville", "academie", "filiere", "complement", "select_form",
            "taux_acces_ens", "acc_bg_latest", "acc_neobac_latest", "pct_aca_orig", "lat", "lon", "fiche_url",
            "taux_acces_all", "acc_serie_latest", "serie_candidates", "serie_proposal_rate", "bg_cand_latest", "bg_prop_latest",
            "lib_grp1", "ran_grp1", "lib_grp2", "ran_grp2", "lib_grp3", "ran_grp3", "subwish_flag",
            "internat", "distance", "apprentissage", "contrat_etab", "fili", "form_lib_voe_acc", "detail_forma",
            "cod_uai", "pct_etab_orig", "formation",
            "n_known", "k_cum", "k_exact", "neobac", "bg", "brs", "years", "trend", "bg_margins", "s_sum", "s_camps", "s_zero_camps"]
    # owner, 2026-11-19: the zone reads the student's pair rate when the formation's own report publishes it (bac général)
    prates = (pair_rates(con, [r[0] for r in rows], latest, dkey) if serie == "bg" and dkey
              # audit 8 lot B (owner, 2026-12-14): bac techno / pro, the student's own series / specialty row (voie_rates)
              else voie_rates(con, [r[0] for r in rows], latest, serie, voie))
    # PR 3 (owner, 2026-12-12): without a pair line, the route's PUBLISHED rate (fiche, else the report's total), every bac
    orates = profil_rates(con, [r[0] for r in rows], latest, serie)
    # owner, 2026-12-22: the next campaign's figure of the same chain first, the ministry's latest campaign where it is missing
    pub = {**orates, **prates, **rates_next(con, [r[0] for r in rows], latest, serie, dkey, voie)}
    avant = prev_route(con, pub, [r[0] for r in rows], latest, serie)
    confirme = bac_ouvert(con, pub, latest) if serie == "bg" else {}
    sauts = saut(con, pub, avant, latest, serie)
    tous = tous_next(con, [r[0] for r in rows], latest)
    from . import quotas as QU             # audit 11, PR 2: the fiche's cap on candidates from another sector
    caps = QU.plafonds(con, [r[0] for r in rows])
    from . import carte as CA              # sprint 1: the town of the point (and of its distance): carte.ville_cours
    # owner, 2026-12-18 (map speed): the map's zones print no town; `villes=False` skips building the towns (a fresh instance's
    # first zones answer paid for them), every other field the same (red team VT13)
    vcours = CA.ville_cours(con) if villes else {}
    out = []
    for r in rows:
        x = dict(zip(cols, r))
        x["ville"] = vcours.get(x["cod_aff_form"], x["ville"])
        pr = pub.get(x["cod_aff_form"])
        lu = zone_rate(pr, x["taux_acces_ens"], tous.get(x["cod_aff_form"]), serie != "bg" and x["taux_acces_ens"] != x["taux_acces_all"])      # the profile's figure stays `pr` below (rare, own line)
        x["taux_zone"] = lu["taux"] if lu else x["taux_acces_ens"]
        x["taux_zone_source"] = lu
        x["plafond"] = caps.get(x["cod_aff_form"])
        x["hors_secteur"] = bool(x["plafond"]) and QU.ailleurs(x["academie"], academie)
        n, k_top = x["n_known"] or 0, x["k_cum"] or 0
        k_band = x["k_exact"] or 0
        k = k_top - (1.0 - w) * k_band                      # R5: the average inside its band (w = 1: the band's top)
        margins = x.pop("bg_margins") or []
        camps = lecture_bounds(serie, mention, margins)      # once per row: the reading, the uniform check and `lec`
        rd = zone_reading(serie, mention, k, n, margins, w, camps)
        cdf, (lo, hi), spos = rd["cdf"], rd["cdf_ci"], rd["spos"]
        cdf_zone, lo_zone, hi_zone = rd["cdf_zone"], *rd["ci_zone"]
        eligible = open_to_series(x, spe, serie)
        pct_bg = (x["bg"] / x["neobac"]) if x["neobac"] else None
        pct_serie = (x["s_sum"] / x["neobac"]) if x["neobac"] else None
        # bac général: a formation with ~0 % bac-général admits is closed in practice (CPGE ECT is
        # reserved to bac techno by regulation). Not for techno / pro students: a licence de droit
        # with 3 % of bac techno admits is open to them; it is flagged rare, and its estimated access
        # and the mention position say how it stands.
        # audit 8 third pass (owner, 2026-12-14, D2): « rare, never closed » for a bac général too when the formation's own
        # published figure for the profile (taux_zone_source) shows bac général candidates classés assez haut: no zone
        # (indéterminé), flagged rare; without one it stays « non ouvert » (CPGE ECT)
        rare_bg = False
        if (serie == "bg" and eligible is not False and pct_serie is not None
                and pct_serie < MIN_GENERAL_SHARE):
            # audit 8 fifth pass (owner, lot G: « jamais non ouvert quand un chiffre existe »): « non ouvert » only when bac
            # général candidates got NO proposal in the latest campaign (CPGE ECT); a formation whose bac général candidates
            # got proposals (licence LEA 23577: 18) is rare, never closed (the latest campaign's own published counts)
            if (pr and (pr.get("taux") or 0) > 0) or (x["bg_prop_latest"] or 0) > 0:
                rare_bg = True
            else:
                eligible = False
        own_line = bool(lu) and lu["source"] == "voie"
        own_spe = serie == "bp" and own_line
        x.update({
            "open_to_general": eligible, "open_to_serie": eligible, "serie": serie,
            "cdf": cdf, "cdf_ci": [lo, hi], "exact_share": (x["k_exact"] / n) if n else None,
            # R5: the position of the average among the admits, as a RANGE (normal / uniform hypotheses) inside the hard
            # bounds the published counts allow (bottom and top of the band); an estimation, never a chance
            "position": None if moyenne is None or not n else {
                "normale": k / n, "uniforme": (k_top - (1.0 - w_u) * k_band) / n,
                "bornes": [(k_top - k_band) / n, k_top / n]},
            # audit 8 (second pass): the same range among the admits of the student's own bac when the series bounds are
            # usable (the share the zone reads), each within-band hypothesis read the same way; twin of app.js lire
            "position_serie": None if moyenne is None or not n or not spos else _position_serie(
                spos, zone_reading(serie, mention, k_top - (1.0 - w_u) * k_band, n, margins, w_u, camps)["spos"]),
            "bg": spos if serie == "bg" else None, "spos": spos,
            "pct_bg": pct_bg, "pct_serie": pct_serie,
            "pct_boursiers": (x["brs"] / x["neobac"]) if x["neobac"] else None,
            "small_cohort": (x["acc_serie_latest"] or 0) < SMALL_COHORT,
            # mentions are published for all néo-bacheliers, not by series: flag cohorts mostly made
            # of other series, where the all-series CDF says little about the student's peers
            "limited_comparability": bool(x["neobac"]) and (pct_serie or 0) < 0.5,
            "home_academie": bool(academie) and x["academie"] == academie,
            "non_selective": x["select_form"] == "formation non sélective",
            **({"zone": "non_ouvert", "uncertain": False} if eligible is False
               else {"zone": "indetermine", "uncertain": True} if rare_bg
               else classify_zone(x["taux_zone"], cdf_zone, lo_zone, hi_zone, own_spe)),
            "rate_fragile": serie != "bg" and (x["serie_candidates"] or 0) < MIN_SERIES_CANDIDATES,
            "rare_for_serie": rare_bg or (serie != "bg" and pct_serie is not None and pct_serie < MIN_GENERAL_SHARE),
            # PR T4 (owner, 2026-12-02): the ministry published NO proposal to the route's candidates in the latest campaign: the
            # estimated access is 0 by construction; the page prints the published counts and « rare », never « 0 % » or « fermé »
            "zero_publie": ({"candidats": int(x["serie_candidates"]), "session": latest,
                             # how many published campaigns had candidates of the route, how many of them no proposal
                             "campagnes": int(x["s_camps"] or 0), "sans": int(x["s_zero_camps"] or 0)}
                            if serie != "bg" and (x["serie_candidates"] or 0) > 0 and x["serie_proposal_rate"] == 0 else None),
            "group": student_group(x, spe, sex, serie),
            # R6 (owner, 2026-11-12): what the page needs to read the zone with an average it never sends: the published
            # counts (all-series admits up to the band, in the band, with a known mention), each campaign's bounds of the
            # series reading for the band and for the band below, and the two rules that do not depend on the average
            "lec": {"n": n, "kt": k_top, "kb": k_band, "s": camps,
                    "ferme": eligible is False, "rare": rare_bg,
                    # audit 8 sixth pass, owner's decision 2 (2026-12-15): a bac techno / pro sécurité is solid only when the
                    # previous campaign's access of the route also reached the sécurité threshold (two campaigns); else « incertaine »
                    # sprint 12: that access is the rate its fiche published, our estimate only where it published none
                    # audit 10, PR 5: a bac général sécurité too, when the previous campaign's bac général rate is PUBLISHED under it
                    "une": (avant.get(x["cod_aff_form"], 100.0) < ZONE_RULES["securite_access"] if serie == "bg"
                            else not _prev_route_ok(x.get("trend"), (pr or {}).get("session") or latest, avant.get(x["cod_aff_form"]))),
                    # audit 8 seventh pass, owner's decision (2026-12-16): a bac techno / pro sécurité is solid only when it is read
                    # on the student's OWN series / specialty row (voie_rates); read on the whole route's rate it is « incertaine »,
                    # unless the fiche publishes 90 % or more for that route at two campaigns running (owner, 2026-12-26)
                    "route": serie != "bg" and not own_line and not route_solide(lu, avant.get(x["cod_aff_form"])),
                    # owner, 2026-12-18 (rule 3): a bac pro zone read on the student's own specialty row (see _zone)
                    "spe": own_spe,
                    # audit 11, PR 2: the fiche caps the candidates of another sector and the student lives in another académie: the
                    # rate read mixes both, so a sécurité is never solid
                    "sect": x["hors_secteur"],
                    # owner, 2026-12-26 (« Accès très ouvert »): the licence's own part of the rule, then the student's secteur; without an
                    # académie `chez` is false (the map never sends it: the page compares, as for `sect`)
                    "ouv": tres_ouvert(x["fili"], x["select_form"], lu),
                    # the safety net (voeux.filet): the rate of the whole bac général at 90 % or more too
                    "bac": serie == "bg" and tres_ouvert(x["fili"], x["select_form"], lu)
                           and (lu["source"] in ("fiche", "rapport_bac") or confirme.get(x["cod_aff_form"], 0) >= ZONE_RULES["ouvert_access"]),
                    # owner, 28 December 2026: the rate published for the student's bac was in another band the campaign before (saut)
                    "saut": x["cod_aff_form"] in sauts,
                    "chez": bool(academie) and bool(x["academie"]) and not QU.ailleurs(x["academie"], academie),
                    "fragile": rare_bg or (serie != "bg" and (x["serie_candidates"] or 0) < MIN_SERIES_CANDIDATES)},
        })
        x.pop("s_sum")
        if x["lec"]["saut"]:                                   # quoted by « Pourquoi cette zone ? »
            x["saut"] = sauts[x["cod_aff_form"]]
        if x["lec"]["ouv"] and serie == "bg" and not x["lec"]["bac"] and x["cod_aff_form"] in confirme:      # the reason is quoted, never vague
            x["taux_zone_source"] = {**lu, "tout_bac": confirme[x["cod_aff_form"]]}
        lo_u = lo_zone
        if moyenne is not None and w_u != w and x["zone"] not in ("non_ouvert", "indetermine") and not x["uncertain"]:
            rd_u = zone_reading(serie, mention, k_top - (1.0 - w_u) * k_band, n, margins, w_u, camps)
            alt = classify_zone(x["taux_zone"], rd_u["cdf_zone"], *rd_u["ci_zone"], own_spe)["zone"]
            x["uncertain"] = alt != x["zone"]                # R5: the within-band hypothesis decides the zone
            lo_u = rd_u["ci_zone"][0]
        # owner, 2026-12-16 (« fiabilité : forte / moyenne / faible »): the reading itself hesitates between two zones (its
        # interval, or the two within-band hypotheses), before the two-campaign and own-series rules make a sécurité uncertain
        hesite = bool(x["uncertain"])
        if (x["lec"]["une"] or x["lec"]["route"] or x["hors_secteur"]) and x["zone"] == "securite":
            x["uncertain"] = True
        if x["zone"] == "securite" and x["taux_zone"] < ZONE_RULES["solide_access"]:   # owner, 2026-12-24: too near the threshold
            x["uncertain"] = True
        # owner, 28 December 2026: at this level, fewer than 70 comparable rates in 100 held a year later (tenue.py)
        x["lec"]["bas"] = TE.basse(tenues, serie, x["fili"], (x["taux_zone_source"] or {}).get("source"), x["taux_zone"])
        if x["lec"]["bas"] and x["zone"] == "securite":
            x["uncertain"] = True
        # owner, 30 December 2026: from 80 to 90 % where the site has no measure of the comparable rates (tenue.muette)
        x["lec"]["muet"] = TE.muette(tenues, serie, x["fili"], (x["taux_zone_source"] or {}).get("source"), x["taux_zone"])
        if x["lec"]["muet"] and x["zone"] == "securite":
            x["uncertain"] = True
        if x["rate_fragile"] and x["zone"] != "non_ouvert":
            # 2 techno candidates, 2 proposals = "100 %": a handful of candidates cannot set a zone
            x["zone"], x["uncertain"] = "indetermine", True
        if x["lec"]["ouv"] and x["lec"]["chez"] and x["zone"] in OUVERT_REMPLACE:
            x["zone"], x["uncertain"] = "ouvert", False      # read on the rate alone: no share of admits, nothing to hesitate on
        x["hesite"] = hesite and x["zone"] in RELIABILITY_ZONES
        x["pres_seuil"] = pres_seuil(x["zone"], x["taux_zone"], cdf_zone, own_spe)      # served: the page's rows do not all carry the share
        x["fiabilite"] = fiabilite(x["zone"], x["hesite"], x["uncertain"], x["small_cohort"], x["hors_secteur"],
                                   x["pres_seuil"] or (x["lec"]["saut"] and x["zone"] in ("cible", "ambitieux")))
        # « sécurité large » (owner, 2026-11-19): read under BOTH within-band hypotheses, like « incertain »; bac général only
        # (its thresholds were chosen on the bac général back-test; bac techno / pro read an ESTIMATED access rate)
        x["large"] = (serie == "bg" and is_large(x["zone"], x["uncertain"], x["taux_zone"], lo_zone)
                      and is_large(x["zone"], x["uncertain"], x["taux_zone"], lo_u))
        for g in (1, 2, 3):
            x.pop(f"lib_grp{g}"), x.pop(f"ran_grp{g}")
        out.append(x)
    return {"doublette": dkey if serie == "bg" else None, "serie": serie, "mention": mention, "moyenne": moyenne,
            "within": {"normale": w, "uniforme": w_u}, "type_key": type_key_, "session": latest, "zone_rules": ZONE_RULES,
            "rate": "taux_acces_ens" if serie == "bg" else "estimated_series_access", "formations": out}


def stage1_series(con, serie: str) -> dict:
    """B4 stage 1 for a bac technologique / professionnel student: which formation types recruit
    the series. SIES has no specialty-style table for these series, and summing per-formation
    candidates across formations would count vœux, not people; so everything here counts admits
    (each néo-bachelier accepts one formation) and the series' official access rate per formation."""
    if serie not in ("bt", "bp"):
        raise ValueError("serie must be 'bt' or 'bp'")
    acc = f"acc_{serie}"
    rows = con.execute(f"""
    WITH linked AS (
      SELECT r.spe_type_key AS type_key, fy.session, fy.{acc} AS a_s, fy.acc_neobac AS a_all,
             CASE WHEN {series_candidates_sql(serie)} >= {MIN_SERIES_CANDIDATES} THEN {series_access_sql(serie)} END AS access,
             fy.cod_aff_form
      FROM core.taxonomy_link t JOIN core.taxonomy_rule r USING (rule_id)
      JOIN core.formation_year fy USING (session, cod_aff_form)),
    nat AS (SELECT sum({acc}) AS nat_s, sum(acc_neobac) AS nat_all, count(DISTINCT session) AS years
            FROM core.formation_year),
    t AS (
      SELECT type_key, count(DISTINCT session) AS years, sum(a_s) AS a_s, sum(a_all) AS a_all,
             median(access) FILTER (WHERE session = (SELECT max(session) FROM core.formation_year)) AS access_median,
             count(*) FILTER (WHERE session = (SELECT max(session) FROM core.formation_year)) AS n_formations,
             list({{'session': session, 'share': a_s, 'all': a_all}} ORDER BY session) AS per
      FROM linked GROUP BY 1)
    SELECT t.type_key, (SELECT any_value(type_label ORDER BY session DESC) FROM mart.spe_filiere m
                        WHERE m.type_key = t.type_key) AS label,
           t.years, t.a_s, t.a_all, t.a_s / nullif(t.a_all, 0) AS share,
           (t.a_s / nullif(t.a_all, 0)) / nullif(nat.nat_s / nullif(nat.nat_all, 0), 0) AS lift,
           t.a_s / nullif(nat.nat_s, 0) AS destination_share, t.access_median, t.n_formations,
           nat.nat_s, nat.nat_all, nat.years
    FROM t, nat ORDER BY destination_share DESC NULLS LAST""").fetchall()
    out, national = [], None
    for r in rows:
        (type_key, label, years, a_s, a_all, share, lift, dest, access_median, n_form, nat_s, nat_all, nat_years) = r
        national = {"accepted": nat_s, "accepted_all": nat_all, "years": nat_years,
                    "national_share": (nat_s / nat_all) if nat_all else None}
        if a_s is None or a_s < GATE_RULES["min_candidates"]:
            gate = "insuffisant"
        elif share < GATE_RULES["atypique_share"]:
            gate = "atypique"
        elif lift is not None and lift >= GATE_RULES["predilection_lift"]:
            gate = "predilection"
        else:
            gate = "accessible"
        out.append({"type_key": type_key, "label": label or type_key, "years": years, "accepted": a_s,
                    "accepted_all": a_all, "share": share, "lift": lift, "destination_share": dest,
                    "access_median": access_median, "n_formations": n_form, "gate": gate})
    return {"serie": serie, "national": national, "filieres": out,
            "coverage": sum(f["destination_share"] or 0 for f in out)}


# Sprint 10 (scale): what the "Mon parcours" page receives. A type can hold 3,000 formations (BTS services):
# fields the page never reads are dropped and floats are rounded to 6 decimals (far below what is shown,
# one decimal of a percent). The zones are computed BEFORE, on full precision; Plan B and "Mes vœux" use
# stage2 itself, never this view (red team S4-S5).
STAGE2_DROPPED = ("bg", "acc_bg_latest", "acc_neobac_latest", "acc_serie_latest", "serie_candidates", "bg_cand_latest",
                  "bg_prop_latest", "form_lib_voe_acc",
                  "detail_forma", "k_cum", "k_exact", "neobac", "brs", "open_to_general", "open_to_serie")
# audit 12, lot 2: read on other pages, never on « Où je me situe » (the only page that asks this answer): 3,096 BTS of the services weighed
# 6.6 MB. The page rendered with and without them is the same, letter for letter (red team situe_leger)
# `fili` is served again (27 December 2026): the measured stability of a solid sécurité is read by type of formation (tenueOf, red team tenue TN5)
# `filiere` left on 31 December 2026: the row prints the search card's own title (carte.nom_carte) in its place
STAGE2_AILLEURS = ("filiere", "complement", "contrat_etab", "fiche_url", "select_form", "subwish_flag", "s_camps", "s_zero_camps", "years",
                   "academie")
STAGE2_SOUS = {"trend": frozenset(("acc_tot",)), "group": frozenset(("group", "specialty_split"))}
PUBLIC_DECIMALS = 6


def _near_tie(v: float) -> bool:
    """True when rounding could change what the page prints: the value sits close to a half-step of one of the
    printed forms (v with 0 or 1 decimal, 100 v with 0 or 1 decimal). Moving by at most 5e-7 cannot cross a
    half-step farther than 1e-5 of a scaled unit away."""
    v = abs(v)                    # written out, four scales (load test, 26 December 2026): 40,000 values per answer of a large type
    return (abs(v % 1.0 - 0.5) < 1e-5 or abs(v * 10 % 1.0 - 0.5) < 1e-5 * 10
            or abs(v * 100 % 1.0 - 0.5) < 1e-5 * 100 or abs(v * 1000 % 1.0 - 0.5) < 1e-5 * 1000)


_SIMPLE = frozenset((str, int, bool, type(None)))          # returned as they are: most of an answer, tested without a call


def _round(o):
    if isinstance(o, float):
        r = round(o, PUBLIC_DECIMALS)
        return o if r == o or _near_tie(o) else r          # guarded: the printed text never changes (red team S4)
    if isinstance(o, dict):
        return {k: v if type(v) in _SIMPLE else _round(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [x if type(x) in _SIMPLE else _round(x) for x in o]
    return o


def _public(k: str, v):
    if type(v) in _SIMPLE:
        return v
    if sous := STAGE2_SOUS.get(k):
        v = [{a: b for a, b in x.items() if a not in sous} for x in v] if isinstance(v, list) else {a: b for a, b in v.items() if a not in sous}
    return _round(v)


def public_stage2(res: dict) -> dict:
    # the ranges of a campaign already over are not shown (prevision.passee): they are not sent either
    out = {*STAGE2_DROPPED, *STAGE2_AILLEURS, *(("repere",) if (res.get("calibration") or {}).get("passee") else ())}
    return {**res, "formations": [{k: _public(k, v) for k, v in f.items() if k not in out} for f in res["formations"]]}
