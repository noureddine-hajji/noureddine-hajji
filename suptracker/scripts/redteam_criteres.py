"""Red team: the reader of the ranking-criteria descriptions (`scripts/criteres_classement.py`, owner 2026-12-18).

CR1  the reader on the 24 probed documents (data/criteres/probe/docs, masked text as Parcoursup served it on 2026-12-18):
     the coefficients add up to the printed total, ranked + refused = files handled, computed + modified + typed = handled,
     every evaluation of the marks group has its subjects, the subjects counted independently, a « manual » class has no
     evaluation, a free-form document keeps its six blocks without the template's instructions.
CR2  the harvest on a fake site: a read fiche is never fetched again, a fiche without a link is looked at again after a week
     only, a fiche that does not answer keeps its stored rows, an unreadable description makes the fiche « partiel », the
     newest campaign's fiches come first, the budget is kept.
CR3  what is kept: the text with its contacts (owner, 2026-12-18: an e-mail and a phone number in a free-form answer are kept,
     a contact removed at its owner's request is masked), without the template's instructions; no PDF written; a fiche read
     while contacts were masked is read again.
CR4  mutation test: each seeded bug is caught by CR1-CR3.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import re
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
SRC = ROOT / "scripts" / "criteres_classement.py"
PROBE = ROOT / "data" / "criteres" / "probe" / "docs"


def load(src: str | None = None):
    spec = importlib.util.spec_from_loader("cc_rt", loader=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(SRC)
    exec(compile(src if src is not None else SRC.read_text(encoding="utf-8"), str(SRC), "exec"), mod.__dict__)
    return mod


def docs():
    return [(f.stem, json.loads(f.read_text(encoding="utf-8"))) for f in sorted(PROBE.glob("*.json"))]


def cr1(C) -> list[str]:
    bad = []
    D = docs()
    if len(D) < 20:
        return [f"only {len(D)} probed documents"]
    kinds = {"oad": 0, "libre": 0, "manuel": 0}
    for name, d in D:
        p = C.parse(d["text"])
        flat = " ".join(" ".join(d["text"]).split())
        if p["format"] == "oad":
            kinds["oad"] += 1
            if not p.get("serie"):
                bad.append(f"{name}: no class name")
            if p["manuel"]:
                kinds["manuel"] += 1
                if p["evaluations"] or p["matieres"]:
                    bad.append(f"{name}: a manual class with evaluations")
                continue
            s = sum(e["coef"] for e in p["evaluations"])
            if p["total"] is None or abs(s - p["total"]) > 1e-9:
                bad.append(f"{name}: coefficients {s} vs total {p['total']}")
            notes = {e["nom"] for e in p["evaluations"] if e["groupe"] == "notes"}
            if notes != {m["evaluation"] for m in p["matieres"]}:
                bad.append(f"{name}: marks evaluations {sorted(notes)} vs subjects' {sorted({m['evaluation'] for m in p['matieres']})}")
            # independent count: each subject prints its source once in parentheses
            n = len(re.findall(r"\((?:Bulletins|Épreuve)\b", flat))
            if n != len(p["matieres"]):
                bad.append(f"{name}: {len(p['matieres'])} subjects read, {n} printed")
            if any(m["coef"] <= 0 for m in p["matieres"]):
                bad.append(f"{name}: a subject without a positive coefficient")
            q = re.search(r"Pour cette série, (\d+) dossiers? (?:a|ont) été", flat)
            if (p["traites"] is None) != (q is None) or (q and int(q.group(1)) != p["traites"]):
                bad.append(f"{name}: files handled {p['traites']}")
            parts = [p[k] or 0 for k in ("calcules", "modifies", "manuels")]
            if p["traites"] is not None and sum(parts) != p["traites"]:
                bad.append(f"{name}: computed + modified + typed {parts} != handled {p['traites']}")
            if p["classes"] is not None and (p["refuses"] is None or p["classes"] + p["refuses"] != p["traites"]):
                bad.append(f"{name}: ranked {p['classes']} + refused {p['refuses']} != handled {p['traites']}")
            fa = [e for e in p["evaluations"] if e["groupe"] == "fiche_avenir"]
            if fa and not p["fiche_avenir"]:
                bad.append(f"{name}: a Fiche Avenir evaluation without its grid")
            for r in p["fiche_avenir"] or []:
                if r["pris"] and (r["coef"] is None or not r["valeurs"]):
                    bad.append(f"{name}: Fiche Avenir {r['element']} without values")
            for m in p["modulations"]:
                if not m["regles"] or m["evaluation"] not in {e["nom"] for e in p["evaluations"]}:
                    bad.append(f"{name}: modulation {m}")
            if flat.count("Modulations (points supplémentaires)") != len(p["modulations"]):
                bad.append(f"{name}: {len(p['modulations'])} modulations read")
        elif p["format"] == "libre":
            kinds["libre"] += 1
            S = p["sections"]
            if set(S) != {"01", "02", "03", "04", "06", "profils"}:
                bad.append(f"{name}: free-form blocks {sorted(S)}")
            for k, v in S.items():
                if any(x in v["texte"] for x in ("Décrire simplement", "Si aucune pondération chiffrée", "Modèle de travail",
                                                 "Indiquer le poids", "Expliquer comment le classement final")):
                    bad.append(f"{name}: template instructions kept in {k}")
            if not S.get("01", {}).get("texte"):
                bad.append(f"{name}: empty general method")
        else:
            bad.append(f"{name}: format {p['format']}")
    if kinds["oad"] < 15 or kinds["libre"] < 3 or kinds["manuel"] < 2:
        bad.append(f"formats seen {kinds}")
    # a subject whose coefficient is printed on the next page, after the page number (the number is not the coefficient)
    pages = ["Paramétrage de la note globale pour les candidats de la série \"Générale\"\nSynthèse du paramétrage de la note globale\n"
             "Coefficients\nNotes des bulletins et du bac\nÉvaluation appelée « Notes » calculée sur 20 1\nTOTAL DES COEFFICIENTS 1\n"
             "Dans le détail, les éléments de bulletins et de baccalauréat pris en compte sont les suivants :\n« Notes » calculée sur 20\n"
             "Philosophie (Bulletins de Terminale)\n3", "2\nHistoire (Bulletins de Terminale) 4\n4"]
    p = C.parse(pages)
    if [(m["matiere"], m["coef"]) for m in p["matieres"]] != [("Philosophie", 2), ("Histoire", 4)]:
        bad.append(f"coefficient across a page break read as {[(m['matiere'], m['coef']) for m in p['matieres']]}")
    # a known document read in full (Tours, licence Géographie, bac général)
    p = C.parse(json.loads((PROBE / "4880_1_Generale.json").read_text(encoding="utf-8"))["text"])
    hg = [m for m in p["matieres"] if m["matiere"] == "Histoire/Géographie"]
    if not hg or hg[0]["coef"] != 5 or hg[0]["source"] != "Bulletins de Terminale" or p["traites"] != 323:
        bad.append(f"Tours géographie read as {hg} / {p['traites']}")
    if [m["regles"] for m in p["modulations"]] != [['+ 10 à tous les dossiers de la série "Générale"']]:
        bad.append(f"Tours géographie modulations {p['modulations']}")
    return bad


# ------------------------------------------------------------------ CR2/CR3: a fake site
FICHE_TPL = '<a href="telechargerFicheCriteresClassement?g_ea_cod_ges=X&amp;g_ti_cod={c}&amp;c_ja_cod=9&amp;g_fa_typ_fic=1&amp;i_cl_cod={k}&amp;i_sp_cod=-1">x</a>'


class Resp:
    def __init__(self, status=200, text="", content=b""):
        self.status_code, self.text, self.content, self.headers = status, text, content, {}


def libre_pages(extra: str = "") -> list[str]:
    return ["Descriptif détaillé des critères de classement utilisés en 2026\nDescriptif de la méthode d’examen des candidatures pour "
            "les formations n’utilisant pas l’OAD\n01 | Méthode générale\nDécrire simplement le processus d’élaboration du classement "
            "avec ses différentes étapes.\nLe jury lit chaque dossier." + extra + "\n02 | Éléments quantitatifs et leur pondération\n"
            "Notes de terminale.\n03 | Éléments qualitatifs\nLettre.\n04 | Éléments complémentaires au classement\nAucun\n"
            "06 | Classement final et cas particuliers\nVote.\nPROFILS DES CANDIDATS HABITUELLEMENT ADMIS DANS LA FORMATION\nBons élèves."]


def site(fiches: dict, pdfs: dict, calls: list):
    """fiches: code -> list of classes (None = the fiche does not answer); pdfs: class -> pages (None = not a PDF)."""
    def fetch(http, c, pause):
        calls.append(("fiche", c))
        if fiches.get(c) is None:
            return None, Resp(503)
        return f"https://x/{c}", Resp(200, "".join(FICHE_TPL.format(c=c, k=k) for k in fiches[c]))

    def call(http, url, pause=1.0):
        k = re.search(r"i_cl_cod=([^&]*)", url).group(1)
        calls.append(("pdf", k))
        pg = pdfs.get(k)
        if pg is None:
            return Resp(200, "<html>", b"<html>")
        return Resp(200, "", b"%PDF" + json.dumps(pg).encode())
    return fetch, call


def run(C, codes, out, fiches, pdfs, budget=1e9, etat=None):
    calls: list = []
    fetch, call = site(fiches, pdfs, calls)
    C.call = call
    C.read_pdf = lambda content: {"text": json.loads(content[4:].decode())}
    res = C.harvest(None, codes, out, budget, pause=0, fiches_etat=etat, fetch=fetch)
    return res, calls


def rows(out, name):
    p = out / name
    return list(csv.DictReader(open(p, encoding="utf-8"))) if p.exists() else []


def cr2(C) -> list[str]:
    bad = []
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "c"
        pdfs = {"Generale": libre_pages(), "STMG": libre_pages(), "P": None}
        res, calls = run(C, ["1", "2", "3"], out, {"1": ["Generale", "STMG"], "2": [], "3": ["Generale", "P"]}, pdfs)
        st = {r["cod_aff_form"]: r for r in rows(out, "etat.csv")}
        if [st[c]["status"] for c in "123"] != ["ok", "sans_lien", "partiel"]:
            bad.append(f"statuses {[st[c]['status'] for c in '123']}")
        if {(r["cod_aff_form"], r["classe"]) for r in rows(out, "documents.csv")} != {("1", "Generale"), ("1", "STMG"), ("3", "Generale")}:
            bad.append(f"documents {rows(out, 'documents.csv')}")
        # second run the same day: nothing fetched again
        res, calls = run(C, ["1", "2", "3"], out, {"1": ["Generale", "STMG"], "2": [], "3": ["Generale", "P"]}, pdfs)
        if calls:
            bad.append(f"fetched again the same day: {calls}")
        # a week later: the fiche without a link and the partial one are looked at again, the read one is not
        E = rows(out, "etat.csv")
        old = (datetime.now(timezone.utc) - timedelta(days=8)).strftime("%Y%m%d%H%M%S")
        for r in E:
            r["lu_le"] = old
        C._write(out / "etat.csv", C.ETAT_COLS, E)
        res, calls = run(C, ["1", "2", "3"], out, {"1": ["Generale", "STMG"], "2": ["Generale"], "3": None}, pdfs)
        if sorted(c for k, c in calls if k == "fiche") != ["2", "3"]:
            bad.append(f"after a week fetched {calls}")
        st = {r["cod_aff_form"]: r for r in rows(out, "etat.csv")}
        if st["2"]["status"] != "ok" or st["3"]["status"] != "failed":
            bad.append(f"after a week {st['2']['status']} / {st['3']['status']}")
        if ("3", "Generale") not in {(r["cod_aff_form"], r["classe"]) for r in rows(out, "documents.csv")}:
            bad.append("a fiche that did not answer lost its stored rows")
    # Codex: a partial fiche read again keeps the class read before and unreadable now; a class the fiche no longer links goes
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "c"
        run(C, ["5"], out, {"5": ["Generale", "STMG", "STI2D"]}, {"Generale": libre_pages(), "STMG": None, "STI2D": libre_pages()})
        E = rows(out, "etat.csv")
        for r in E:
            r["lu_le"] = (datetime.now(timezone.utc) - timedelta(days=8)).strftime("%Y%m%d%H%M%S")
        C._write(out / "etat.csv", C.ETAT_COLS, E)
        run(C, ["5"], out, {"5": ["Generale", "STMG"]}, {"Generale": None, "STMG": libre_pages()})
        got = sorted((r["cod_aff_form"], r["classe"]) for r in rows(out, "documents.csv"))
        if got != [("5", "Generale"), ("5", "STMG")]:
            bad.append(f"partial retry documents {got}")
        if sorted(r["classe"] for r in rows(out, "libre.csv") if r["section"] == "01") != ["Generale", "STMG"]:
            bad.append("partial retry lost the criteria of a class read before")
    # newest campaign first, then budget
    with tempfile.TemporaryDirectory() as td:
        et = Path(td) / "etat.csv"
        with open(et, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["cod_aff_form", "session"])
            w.writerows([["1", "2026"], ["2", "2027"], ["3", "2026"], ["4", "2027"]])
        res, calls = run(C, ["1", "2", "3", "4"], Path(td) / "c", {c: [] for c in "1234"}, {}, etat=et)
        if [c for k, c in calls if k == "fiche"] != ["2", "4", "1", "3"]:
            bad.append(f"order {calls}")
        res, calls = run(C, ["1", "2"], Path(td) / "d", {c: [] for c in "12"}, {}, budget=-1)
        if calls:
            bad.append(f"budget not kept: {calls}")
    return bad


def cr3(C) -> list[str]:
    from suptracker import coordonnees as CO
    bad = []
    pages = {"Generale": libre_pages(" Écrire à jury.admission@lycee-exemple.fr ou au 01 23 45 67 89, ou à prof.nom@lycee-exemple.fr.")}
    saved = CO.RETIRES
    try:
        CO.RETIRES = frozenset({"prof.nom@lycee-exemple.fr"})
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "c"
            run(C, ["7"], out, {"7": ["Generale"]}, pages)
            txt = " ".join(r["texte"] for r in rows(out, "libre.csv"))
            if "jury.admission@lycee-exemple.fr" not in txt or "01 23 45 67 89" not in txt or "Le jury lit chaque dossier" not in txt:
                bad.append(f"public contacts not kept: {txt[:200]}")
            if "prof.nom@lycee-exemple.fr" in txt:
                bad.append("a contact removed on request was kept")
            # a fiche read while contacts were masked (older reader) is read again, the read one is not
            L = rows(out, "libre.csv")
            L[0]["texte"] = "Écrire à [adresse sur la fiche Parcoursup]."
            C._write(out / "libre.csv", C.LIBRE_COLS, L)
            res, calls = run(C, ["7"], out, {"7": ["Generale"]}, pages)
            if ("fiche", "7") not in calls or "jury.admission@" not in " ".join(r["texte"] for r in rows(out, "libre.csv")):
                bad.append(f"a fiche read with masked contacts is not read again: {calls}")
    finally:
        CO.RETIRES = saved
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "c"
        run(C, ["7"], out, {"7": ["Generale"]}, pages)
        txt = " ".join(r["texte"] for r in rows(out, "libre.csv"))
        if "Décrire simplement" in txt:
            bad.append("template instructions kept")
        if any(f.suffix.lower() == ".pdf" for f in out.rglob("*")):
            bad.append("a PDF was written")
    return bad


MUTANTS = [
    ("a partial retry replaces the fiche's rows (Codex)", 'tables[k][c] = [x for x in tables[k].get(c, []) if x["classe"] not in read_cl and x["classe"] in live_cl] + got[k]',
     'tables[k][c] = got[k]'),
    ("a class the fiche no longer links is kept", ' and x["classe"] in live_cl] + got[k]', '] + got[k]'),
    ("total not read", 'd["total"] = _num(t.group(1)) if t else None', 'd["total"] = None'),
    ("qualitative evaluations dropped", 'name = e.group(1) if e.group(1) else f"Évaluation qualitative n°{e.group(2)}"',
     'name = e.group(1)\n            if not name:\n                continue'),
    ("wrapped subject lost", "if re.fullmatch(NUM, x):\n            coef = _num(x)", "if re.fullmatch(NUM, x):\n            continue"),
    ("page number kept", "if L and L[-1].isdigit():\n            L.pop()", "if False:\n            L.pop()"),
    ("refused read across the series", r'(\d+) candidats? issus? de la série \"[^\"]+\" (?:a|ont) été refusés?',
     r'(\d+) candidats? issus? de la série .{1,120}? (?:a|ont) été refusés?'),
    ("modulations stop the subjects", '("Détail des éléments de la Fiche Avenir", "Bilan du traitement")):\n        if x.startswith("Notes des',
     '("Modulations", "Détail des éléments de la Fiche Avenir", "Bilan du traitement")):\n        if x.startswith("Notes des'),
    ("template instructions kept", "if key and not any(x.startswith(p) for p in PROMPTS):", "if key:"),
    ("free text ignores a removed contact", 'v["texte"] = FP.mask(" ".join(v["texte"]).strip())', 'v["texte"] = " ".join(v["texte"]).strip()'),
    ("masked fiche never read again", 'or c in hidden\n', '\n'),
    ("read fiche read again", 'due = [c for c in seq if etat[c]["status"] in ("todo", "retry")',
     'due = [c for c in seq if etat[c]["status"] in ("todo", "retry", "ok")'),
    ("no-link fiche never looked at again", '(etat[c]["status"] in ("sans_lien", "partiel", "failed") and etat[c]["lu_le"] < old)',
     '(etat[c]["status"] in ("partiel", "failed") and etat[c]["lu_le"] < old)'),
    ("no-link fiche looked at every day", 'etat[c]["lu_le"] < old)]', 'True)]'),
    ("failed fiche drops its rows", '''        if url is None:
            r["status"], r["raison"] = ("retry" if r["status"] == "todo" else "failed"), "fiche"''', '''        if url is None:
            for k in TABLES:
                tables[k].pop(c, None)
            r["status"], r["raison"] = ("retry" if r["status"] == "todo" else "failed"), "fiche"'''),
    ("unreadable description ignored", '("ok", "") if ok == len(found) else', '("ok", "") if ok else'),
    ("newest campaign not first", "return first + [c for c in all_codes if c not in set(first)]", "return list(all_codes)"),
    ("budget ignored", "if time.time() - t0 > budget_s:\n            break", "if False:\n            break"),
]


def main() -> int:
    checks = [("CR1", cr1), ("CR2", cr2), ("CR3", cr3)]
    fails = 0
    for name, fn in checks:
        b = fn(load())
        print(("PASS " if not b else "FAIL ") + name, *b[:6], sep="\n     " if b else "")
        fails += bool(b)
    src = SRC.read_text(encoding="utf-8")
    missed = []
    for label, a, b in MUTANTS:
        if src.count(a) != 1:
            missed.append(f"{label} (anchor not found once)")
            continue
        M = load(src.replace(a, b))
        if not any(fn(M) for _n, fn in checks):
            missed.append(label)
    print(("PASS " if not missed else "FAIL ") + f"CR4 mutants {len(MUTANTS) - len(missed)}/{len(MUTANTS)} caught", *missed, sep="\n     ")
    fails += bool(missed)
    print(f"{4 - fails}/4 checks passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
