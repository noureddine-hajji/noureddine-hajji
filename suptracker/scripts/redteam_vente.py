"""Red team of PR T6 (owner, 2026-12-03): « vente » and « commerce » find the sales BTS.

    python scripts/redteam_vente.py [--db data/suptracker.duckdb] [--real]

Before: « BTS vente » read « vente » as a word no BTS label carries, dropped it (« Ignoré : vente ») and listed every BTS,
industrial ones first; « vente » alone gave 18 formations, none an MCO or NDRC; « BTS MUC » and « BTS NRC » (the former names
families still say) listed every BTS. Now a word of `search.CONCEPTS` keeps every formation its own text matches and ADDS the
formations of its concept (`t_vente`, TAG_RULES), weighed as a match in the formation's title, with a chip.

  VE1 the concept's formations, re-derived: an own explicit list of the sales labels (folded, whole) = the formations the engine
      tags `t_vente`, on crafted data and on the real warehouse (a NEW label with « commercialisation » fails here until it is
      reviewed); never an industrial, banking, insurance or real-estate label
  VE2 never a replacement: for each concept word, typed alone or after « BTS », the results = (what the word alone finds, the
      concept switched off) ∪ the concept's formations (∩ BTS); every concept formation ranks above every formation found only
      by another field (an establishment named « Lycée du Commerce »); on real data the first 20 of « BTS vente » and « BTS
      commerce » are all sales BTS
  VE3 the chip: « Mot compris » with the word as typed (folded) and « vente et commerce », never « Ignoré » or « Mot approché »
      for a concept word, never a partial answer
  VE4 the page's words (search.offer_terms, api.words_matched): a concept word's group is the word + every literal of its
      concept's rule, so an apprenticeship offer named « Management commercial opérationnel » matches « vente », and the sort
      counts « vente » as carried by an MCO formation
  VE5 the former names: « BTS MUC » = « BTS MCO », « BTS NRC » = « BTS NDRC », « management des unités commerciales » = MCO,
      « négociation et relation client » = NDRC (same codes, same order); the chip says what was typed
  VE6 no other query moves: every gold-set and holdout query without a concept word (and a list of common queries) gives the
      same codes in the same order with the concept switched off; on real data the gold set and both holdouts pass at 100 %
  VE7 mutation test: each seeded bug (replacement, a label dropped, a lower weight, no chip, offers deaf to the concept, MUC
      forgotten, a common word made a concept) is caught by the check it targets
"""
from __future__ import annotations

import argparse
import re
import sys
import tempfile
import time
import types
import unicodedata
from contextlib import contextmanager
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from suptracker import search as S  # noqa: E402

# the sales labels, written here from the real 2025 labels (folded, whole label); never a regex
SALES_LABELS = {
    "management commercial operationnel", "negociation et digitalisation de la relation client", "commerce international",
    "conseil et commercialisation de solutions techniques", "techniques de commercialisation",
    "vendeur conseil en produits techniques pour l habitat", "assistance conseil vente a distance",
    "animation commercialisation des services sportifs",
}
SALES_PREFIX = ("technico commercial ",)          # « Technico-commercial - Spécialité … »: every specialty
NEVER = ("electrotechnique", "maintenance", "banque", "assurance", "immobili", "gestion administrative", "comptabilite")
WORDS = ("vente", "vendre", "vendeur", "vendeuse", "commerce", "commercial", "commerciale", "commerciaux")
COMMON = ("droit", "psychologie", "bts sio", "licence économie gestion", "infirmier", "staps lyon", "but informatique",
          "prépa hec", "école de commerce", "bts commerce international", "management", "gestion", "bts banque",
          "relation client", "but tc", "bts mco lyon", "communication", "marketing")


def fold(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def is_sales(label) -> bool:
    f = fold(label)
    return f in SALES_LABELS or f.startswith(SALES_PREFIX)


# ------------------------------------------------------------------ crafted warehouse
ROWS = [  # cod, fili, fil, etab, ville, comp
    ("1", "BTS", "Management Commercial Opérationnel", "Lycée Ampère", "Lyon", None),
    ("2", "BTS", "Négociation et digitalisation de la Relation Client", "Lycée Jacquard", "Lyon", None),
    ("3", "BTS", "Commerce International", "Lycée Turgot", "Paris", None),
    ("4", "BTS", "Conseil et commercialisation de solutions techniques", "Lycée Eiffel", "Nantes", None),
    ("5", "BUT", "Techniques de commercialisation", "IUT de Nantes", "Nantes", None),
    ("6", "BTS", "Technico-commercial - Spécialité vins, bières et spiritueux", "Lycée viticole", "Beaune", None),
    ("7", "Autre formation", "Vendeur-conseil en produits techniques pour l'habitat", "Lycée Les Chartrons", "Bordeaux", None),
    ("8", "Autre formation", "Assistance, conseil, vente à distance", "Lycée Sonia Delaunay", "Lille", None),
    ("9", "BTS", "Electrotechnique", "Lycée du Commerce", "Lyon", None),
    ("10", "BTS", "Maintenance des systèmes - option A Systèmes de production", "Lycée Zobel", "Rennes", None),
    ("11", "Licence", "Gestion", "Université de Lille", "Lille", "Parcours marketing et vente"),
    ("12", "Ecole de Commerce", "Formation des écoles de commerce et de management Bac + 3", "Kedge", "Marseille", None),
    ("13", "BTS", "Banque", "Lycée Colbert", "Lyon", None),
    ("14", "BUT", "Gestion administrative et commerciale des organisations", "IUT de Lyon", "Lyon", None),
    ("15", "Licence", "Droit", "Université de Lyon", "Lyon", None),
    ("16", "BTS", "Management Commercial Opérationnel", "Lycée Colbert", "Lille", None),
    ("17", "BTS", "Négociation et digitalisation de la Relation Client", "Lycée Faidherbe", "Lille", None),
]


def crafted(path: Path) -> Path:
    con = duckdb.connect(str(path))
    con.execute("CREATE SCHEMA core")
    con.execute("""CREATE TABLE core.formation_year (session INTEGER, cod_aff_form VARCHAR, cod_uai VARCHAR, g_ea_lib_vx VARCHAR,
        ville_etab VARCHAR, acad_mies VARCHAR, dep_lib VARCHAR, region_etab_aff VARCHAR, fili VARCHAR, form_lib_voe_acc VARCHAR,
        fil_lib_voe_acc VARCHAR, lib_for_voe_ins VARCHAR, lib_comp_voe_ins VARCHAR, detail_forma VARCHAR, select_form VARCHAR,
        acc_tot INTEGER, capa_fin INTEGER, taux_acces_ens DOUBLE, dep VARCHAR)""")
    con.execute("""CREATE TABLE core.lineage (session INTEGER, cod_aff_form VARCHAR, lineage_id VARCHAR,
        lineage_confidence VARCHAR, lineage_years VARCHAR)""")
    for cod, fili, fil, etab, ville, comp in ROWS:
        con.execute("INSERT INTO core.formation_year VALUES (2025, ?, ?, ?, ?, 'Académie', 'Département', 'Région', ?, ?, ?, ?, ?,"
                    " NULL, 'formation sélective', 30, 30, 50.0, '00')", [cod, f"00000{cod}X", etab, ville, fili, fili, fil, fil, comp])
        con.execute("INSERT INTO core.lineage VALUES (2025, ?, ?, 'A', '2025')", [cod, "L" + cod])
    con.close()
    return path


class Ctx:
    def __init__(self, db: Path, real: bool):
        self.real = real
        self.tmp = tempfile.TemporaryDirectory()
        self.crafted = duckdb.connect(str(crafted(Path(self.tmp.name) / "c.duckdb")), read_only=True)
        self.con = duckdb.connect(str(db), read_only=True) if real else None
        self.S = S

    def cons(self):
        return [("crafted", self.crafted)] + ([("real", self.con)] if self.con is not None else [])


def codes(Sm, con, q, limit=10 ** 6):
    return [r["cod_aff_form"] for r in Sm.search(con.cursor(), q, limit=limit)["results"]]


@contextmanager
def concepts_off(Sm):
    saved = dict(Sm.CONCEPTS)
    Sm.CONCEPTS.clear()
    try:
        yield
    finally:
        Sm.CONCEPTS.update(saved)


def tagged(Sm, con) -> set[str]:
    ix = Sm.get_index(con.cursor())
    return {ix.docs[d]["cod_aff_form"] for d in ix.postings["tag"].get("t_vente", ())}


def own_sales(con) -> set[str]:
    rows = con.execute("""SELECT fy.cod_aff_form, fy.fil_lib_voe_acc FROM core.formation_year fy JOIN core.lineage l USING
        (session, cod_aff_form) QUALIFY row_number() OVER (PARTITION BY l.lineage_id ORDER BY fy.session DESC) = 1""").fetchall()
    return {c for c, f in rows if is_sales(f)}


CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


@check("VE1 the concept's formations = an own explicit list of the sales labels")
def ve1(c: Ctx, Sm=None) -> tuple[bool, str]:
    Sm, bad, seen = Sm or c.S, [], {}
    for name, con in c.cons():
        got, want = tagged(Sm, con), own_sales(con)
        if got != want:
            bad.append((name, "tag minus list", sorted(got - want)[:4], "list minus tag", sorted(want - got)[:4]))
        labels = {fold(r[0]) for r in con.execute(f"""SELECT DISTINCT fil_lib_voe_acc FROM core.formation_year
            WHERE cod_aff_form IN ({",".join("?" * len(got)) or "NULL"})""", sorted(got)).fetchall()}
        if any(n in lab for lab in labels for n in NEVER):
            bad.append((name, "a label that is not sales", [lab for lab in labels if any(n in lab for n in NEVER)]))
        if not got:
            bad.append((name, "no formation tagged"))
        seen[name] = len(got)
    return not bad, f"tagged {seen}; problems {bad[:3]}"


@check("VE2 never a replacement: the word's own matches stay, the concept's are added, ranked first")
def ve2(c: Ctx, Sm=None) -> tuple[bool, str]:
    Sm, bad, n = Sm or c.S, [], 0
    for name, con in c.cons():
        concept = tagged(Sm, con)
        bts = set(codes(Sm, con, "bts"))
        for w in WORDS:
            for q, keep in ((w, None), (f"bts {w}", bts)):
                with concepts_off(Sm):
                    alone = set(codes(Sm, con, w))
                want = (alone | concept) & keep if keep is not None else alone | concept
                got = codes(Sm, con, q)
                n += 1
                if set(got) != want:
                    bad.append((name, q, "missing", sorted(want - set(got))[:3], "extra", sorted(set(got) - want)[:3]))
                    continue
                # a concept formation (title weight) before a formation found only in another field
                # within one campaign (the engine puts the latest campaign first between equal scores)
                rows = Sm.search(con.cursor(), q, limit=10 ** 6)["results"]
                for ses in {r["session"] for r in rows}:
                    part = [r for r in rows if r["session"] == ses]
                    weaker = [i for i, r in enumerate(part) if r["cod_aff_form"] not in concept
                              and fold(w)[:6] not in fold(r["fil_lib_voe_acc"])]
                    last = max((i for i, r in enumerate(part) if r["cod_aff_form"] in concept), default=-1)
                    if weaker and weaker[0] < last:
                        bad.append((name, q, ses, "a concept formation after a weaker match", part[weaker[0]]["cod_aff_form"]))
        if name == "real":
            for q in ("BTS vente", "BTS commerce", "bts vendeur"):
                top = Sm.search(con.cursor(), q, limit=20)["results"]
                off = [r["fil_lib_voe_acc"] for r in top if not is_sales(r["fil_lib_voe_acc"])]
                if len(top) < 20 or off:
                    bad.append((q, "a first-20 result that is not a sales BTS", off[:3]))
    return not bad, f"{n} queries; problems {bad[:3]}"


@check("VE3 the chip: « Mot compris » with the typed word and « vente et commerce »")
def ve3(c: Ctx, Sm=None) -> tuple[bool, str]:
    Sm, bad = Sm or c.S, []
    for name, con in c.cons():
        for w in WORDS:
            for q in (w, f"BTS {w}"):
                r = Sm.search(con.cursor(), q, limit=1)
                chips = [i["value"] for i in r["interpretation"] if i["type"] == "sigle"]
                if f"{fold(w)} → vente et commerce" not in chips:
                    bad.append((name, q, "no concept chip", chips))
                if any(i["type"] in ("ignoré", "approché") for i in r["interpretation"]) or r["partial"]:
                    bad.append((name, q, "ignored, approximate or partial", r["interpretation"]))
        # Codex (PR T6): a concept word the relaxing rule drops (no formation is both a sales BTS and a maintenance one) keeps no
        # « Mot compris » chip: « Ignoré » names it, and nothing says the results match the sales concept
        for q in ("BTS vente maintenance", "BTS commerce maintenance"):
            r = Sm.search(con.cursor(), q, limit=5)
            ign = " ".join(i["value"] for i in r["interpretation"] if i["type"] == "ignoré")
            chips = [i["value"] for i in r["interpretation"] if i["type"] == "sigle" and "vente et commerce" in i["value"]]
            if ign and fold(q.split()[1]) in fold(ign) and chips:
                bad.append((name, q, "a concept chip beside « Ignoré »", chips, ign))
    return not bad, f"{len(WORDS) * 2 + 2} queries per warehouse; problems {bad[:3]}"


@check("VE4 the page's words: a concept word's group carries its concept's labels")
def ve4(c: Ctx, Sm=None) -> tuple[bool, str]:
    Sm, bad = Sm or c.S, []
    lit = [f" {a.strip('^$').strip()} " for t, _f, rx in Sm.TAG_RULES if t == "t_vente" for a in rx.split("|")]
    for w in WORDS:
        g = Sm.offer_terms(f"BTS {w}")
        if len(g) != 2 or g[1][0] != fold(w) or sorted(g[1][1:]) != sorted(lit):
            bad.append((w, "group", g))
    name = " management commercial operationnel "
    if not any(a in name for a in Sm.offer_terms("vente")[0]):
        bad.append(("an MCO offer does not match « vente »",))
    if Sm is c.S:
        from suptracker import api
        for nm, con in c.cons():
            r = api.keyword_codes(con.cursor(), "BTS vente")
            mots = dict(zip(r["codes"], r["mots"]))
            mco = [k for k in r["codes"] if fold(con.execute("SELECT any_value(fil_lib_voe_acc) FROM core.formation_year"
                                                                " WHERE cod_aff_form = ?", [k]).fetchone()[0]).startswith("management commercial")]
            if not mco or any(mots[k] != 2 for k in mco):
                bad.append((nm, "the sort does not count « vente » on MCO", [mots.get(k) for k in mco[:3]]))
    return not bad, f"{len(WORDS)} words; problems {bad[:3]}"


@check("VE5 the former names: MUC = MCO, NRC = NDRC")
def ve5(c: Ctx, Sm=None) -> tuple[bool, str]:
    Sm, bad = Sm or c.S, []
    pairs = (("BTS MUC", "BTS MCO"), ("BTS NRC", "BTS NDRC"), ("bts management des unités commerciales", "BTS MCO"),
             ("BTS négociation et relation client", "BTS NDRC"), ("negociation relation client lille", "ndrc lille"))
    for name, con in c.cons():
        for old, new in pairs:
            a, b = codes(Sm, con, old), codes(Sm, con, new)
            if a != b or not a:
                bad.append((name, old, len(a), len(b)))
            chips = [i["value"] for i in Sm.search(con.cursor(), old, limit=1)["interpretation"] if i["type"] == "sigle"]
            typed = fold(old)
            if not any(ch in typed for ch in chips if ch != "bts") or any(ch in ("mco", "ndrc") for ch in chips):
                bad.append((name, old, "the chip does not say what was typed", chips))
    return not bad, f"{len(pairs)} pairs; problems {bad[:3]}"


@check("VE6 no other query moves; gold set and holdouts at 100 % on real data")
def ve6(c: Ctx, Sm=None) -> tuple[bool, str]:
    Sm, bad, n = Sm or c.S, [], 0
    import eval_search as E
    import holdout2_search as H2
    import holdout_search as H1
    queries = [q for q, _ in (*E.GOLD, *H1.HOLDOUT, *H2.HOLDOUT2)] + list(COMMON)
    concept_words = {Sm.stem(w) for w in WORDS}
    for name, con in c.cons():
        for q in queries:
            if {Sm.stem(t) for t in Sm.fold(q).split()} & concept_words:
                continue
            n += 1
            on = codes(Sm, con, q, 200)
            with concepts_off(Sm):
                off = codes(Sm, con, q, 200)
            if on != off:
                bad.append((name, q, "moved"))
        if name == "real" and Sm is c.S:
            for label, gold in (("gold", E.GOLD), ("holdout", H1.HOLDOUT), ("holdout2", H2.HOLDOUT2)):
                failed = gold_failures(con, Sm, gold)
                if failed:
                    bad.append((label, "below 100 %", failed[:3]))
    return not bad, f"{n} queries compared; problems {bad[:4]}"


def gold_failures(con, Sm, gold) -> list[str]:
    """eval_search's pass rule, without its timing: >= 4 of the top 5 satisfy the predicate, or every relevant formation first
    when fewer than 5 exist."""
    cols = ["cod_aff_form", "session", "fili", "form_lib_voe_acc", "fil_lib_voe_acc", "g_ea_lib_vx", "ville_etab", "dep_lib",
            "acad_mies", "region_etab_aff"]
    latest = [dict(zip(cols, r)) for r in con.execute(f"""SELECT {', '.join('fy.' + k for k in cols)} FROM core.formation_year fy
        JOIN core.lineage l USING (session, cod_aff_form)
        QUALIFY row_number() OVER (PARTITION BY l.lineage_id ORDER BY fy.session DESC) = 1""").fetchall()]
    by = {}
    for r in latest:
        by.setdefault(r["cod_aff_form"], r)
    out = []
    for q, pred in gold:
        top = [by[k] if k in by else dict(zip(cols, con.execute(f"SELECT {', '.join(cols)} FROM core.formation_year WHERE "
                                                                 "cod_aff_form = ? ORDER BY session DESC LIMIT 1", [k]).fetchone()))
               for k in codes(Sm, con, q, 40)[:5]]
        n_rel = sum(bool(pred(r)) for r in latest)
        good = sum(bool(pred(r)) for r in top)
        if not (top and n_rel and good >= min(4 if n_rel >= 5 else n_rel, len(top))):
            out.append(q)
    return out


# ------------------------------------------------------------------ VE7 mutation test
MUTANTS = {
    # name: (old, new, checks expected to catch it)
    "concept replaces the word": ("                for d in _term_matches(idx, CONCEPTS[t], base)[0]:",
                                  "                hits = {}\n                for d in _term_matches(idx, CONCEPTS[t], base)[0]:", {"VE2"}),
    "NDRC dropped from the concept": ('r"management commercial operationnel|negociation et digitalisation|',
                                      'r"management commercial operationnel|', {"VE1"}),
    "concept weighed as a complement": ('hits[d] = max(hits.get(d, 0.0), FIELD_W["fil"] * KIND_W["exact"])',
                                        'hits[d] = max(hits.get(d, 0.0), FIELD_W["comp"] * KIND_W["exact"])', {"VE2"}),
    "no chip": ('interp.append({"type": "sigle", "value": f"{typed_word.get(t, t)} → {CONCEPT_SAID[CONCEPTS[t]]}"})',
                'pass', {"VE3"}),
    "offers deaf to the concept": ('           else [t, *(f" {a} " for a in _TAG_TEXT.get(CONCEPTS[stem(t)], []))] if stem(t) in CONCEPTS\n', "", {"VE4"}),
    "a dropped concept keeps its chip": ('                gone |= {f"{typed_word.get(d, d)} → {CONCEPT_SAID[CONCEPTS[d]]}" for d in dropped if d in CONCEPTS}\n',
                                         "", {"VE3"}),
    "MUC forgotten": ('PHRASES.update({"muc": "t_mco", ', 'PHRASES.update({', {"VE5"}),
    "a common word made a concept": ('"commercial": "t_vente",', '"commercial": "t_vente", "gestion": "t_vente",', {"VE6"}),
}


def mutant(old: str, new: str):
    src = Path(S.__file__).read_text()
    if src.count(old) != 1:
        return None
    name = f"_search_mutant_{abs(hash(old)) % 10 ** 8}"
    mod = types.ModuleType(name)
    mod.__file__, mod.__package__ = S.__file__, "suptracker"        # its relative imports (carte_suivie)
    sys.modules[name] = mod
    exec(compile(src.replace(old, new), S.__file__, "exec"), mod.__dict__)
    mod.INDEX_VERSION = "mutant"        # never the stored index: the mutant's own rules build it
    return mod


@check("VE7 mutation test: every seeded bug is caught by the check it targets")
def ve7(c: Ctx) -> tuple[bool, str]:
    by = {fn.check_name.split()[0]: fn for fn in CHECKS if fn.check_name.split()[0] != "VE7"}
    caught, missed, unapplied = [], [], []
    for label, (old, new, want) in MUTANTS.items():
        m = mutant(old, new)
        if m is None:
            unapplied.append(label)
            continue
        hit = set()
        for k in want:
            try:
                ok, _ = by[k](c, m)
            except Exception:  # noqa: BLE001 - a crash is a catch
                ok = False
            if not ok:
                hit.add(k)
        (caught if hit == want else missed).append(label)
        sys.modules.pop(m.__name__, None)
    return not missed and not unapplied, f"{len(caught)}/{len(MUTANTS)} caught; missed {missed}; not applied {unapplied}"


def run(db: Path | None = None, real: bool = False, checks: set | None = None) -> list[dict]:
    c = Ctx(db or ROOT / "data" / "suptracker.duckdb", real)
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
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(a.db, a.real, set(filter(None, a.checks.split(","))) or None)
    for r in res:
        print(("PASS" if r["ok"] else "FAIL"), r["check"], "—", r["detail"], f"({r['s']} s)")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
