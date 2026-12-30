"""Red team: the reader of the ranking-criteria descriptions (`scripts/criteres_classement.py`, owner 2026-12-18).

CR1  the reader on the probed documents (data/criteres/probe/docs, the text as Parcoursup served it on 2026-12-18 and 19):
     the coefficients add up to the printed total, ranked + refused never above the files handled (3162 STD2A: 2 + 3 of 6, as
     printed), computed + modified + typed = handled, every evaluation of the marks group has its subjects (or is printed
     without any), the listed subjects counted independently (not the extra-point rules), a « manual » class has no evaluation,
     a free-form document keeps its six blocks without the template's instructions; the session each names; an unnumbered
     qualitative evaluation and a source parenthesis wrapped alone (what the reader of 2026-12-18 missed).
CR2  the harvest on a fake site: a read fiche is never fetched again, a fiche without a link is looked at again after a week
     only, a fiche that does not answer keeps its stored rows, an unreadable description makes the fiche « partiel », the
     newest campaign's fiches come first, the budget is kept.
CR3  what is kept: the text with its contacts (owner, 2026-12-18: an e-mail and a phone number in a free-form answer are kept,
     a contact removed at its owner's request is masked), without the template's instructions; no PDF written; a fiche read
     while contacts were masked is read again.
     A fiche read before the reader of 2026-12-19 whose rows do not hold (misread) is read again, first, once.
CR4  mutation test: each seeded bug is caught by CR1-CR3.
CR5  suptracker/criteres.py (owner, 2026-12-19: the criteria on the formation page): a class whose coefficients miss their total,
     without any evaluation, or with an unknown group is left out whole (core.criteres_audit); a class read by hand is kept;
     subjects round-trip with their source and coefficient (0,5 included); wrapped extra-point rules joined; Fiche Avenir rows
     known only; free text: sections 02, 03 and profile only, cut on a sentence; a contact removed on request masked; classes
     in the page's order and named (« Autres bacs et diplômes »); the blocks beside the warehouse give the same answer, a side
     file from another build gives none. --real: every harvested formation read back, its classes holding, time per formation.
CR6  the card (app.js's own functions in Node): every stored string escaped, the student's bac picked (général, its techno
     series else another techno one, pro, else all candidates), published values only (coefficients « X sur Y », never a
     percentage), « classé ≠ proposition », the student's specialty marked by its full name only, an https fiche link only,
     a cut text said; vouvoiement, no chance; the jury tab, the API and the build wired.
CR7  browser (--browser / --real): desktop, phone (360 px) and dark: no error, no horizontal scroll, the class picker swaps
     the body and is >= 44 px on a phone; --real renders the richest harvested formation.
CR8  wiring: README, memory (criteres.py, criteres_bloc), nightly browser suite, test duration, fingerprint, deploy.
CR9  mutation test of criteres.py (by CR5) and of the card (by CR6).
CR10 the fast harvest (owner, 2026-12-19: « au plus vite »): four fiches read at once give the same rows and states as one at a
     time, at most four at once and more than one; the budget stops new fiches and every started one is merged; the fiches
     left (todo, retry) counted, none when the last run read none; its own workflow (dispatch only, own concurrency group, the
     databases fetched, git_push_retry, the next run started only from main while fiches are left, budget capped at 300) and
     the daily « criteres » line of suptracker-rapports.yml starting it instead of reading; its mutation test.
CR11 a site in trouble (night of 19-20 December 2026: 13,474 fiches stored without link, 529 failed): a page that is not a
     fiche (no « Fiche formation » title) is not read as one; a fiche without link counts so only when a later run sees it
     again; 20 of the last 40 fiches without a page or a link stop the run (« arret »), and the chain with it; the fiches
     stored without link or failed during that night are read again, once; its mutation test.
CR12 a big table kept in parts (21 December 2026: matieres.csv at 90 MB, GitHub refuses 100 MB): eight parts by formation code,
     the single file of before removed, both readers read them back whole and still read a single file where no part
     exists, the fingerprint covers the folder; --real: no file of data/criteres over 50 MB; its mutation test.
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
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import memoire  # noqa: E402
import nodefile  # noqa: E402
SRC = ROOT / "scripts" / "criteres_classement.py"
WF_DIR = ROOT.parent / ".github" / "workflows"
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
            got = {m["evaluation"] for m in p["matieres"]}
            # an evaluation printed without a subject (3259 STMG « Moyenne éco-droit »: its heading is followed by the next one)
            empty = {e for e in notes - got if re.search(re.escape(f"« {e} » calculée sur ") + r"\d+ « ", flat)}
            if got - notes or notes - got - empty:
                bad.append(f"{name}: marks evaluations {sorted(notes)} vs subjects' {sorted(got)}")
            # independent count: each subject prints its source once in parentheses
            # (the extra-point rules name subjects too: they are not subjects of the list)
            listed = re.sub(r"Modulations \(points supplémentaires\).*?(?=« [^»]+ » calculée sur|Détail des éléments de la Fiche Avenir|Bilan du traitement|$)", "", flat)
            n = len(re.findall(r"\((?:Bulletins|Épreuve)\b", listed))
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
            # ranked + refused may stay under the files handled (3162 STD2A: 2 + 3 of 6, as printed), never above
            if p["classes"] is not None and (p["refuses"] is None or p["classes"] + p["refuses"] > p["traites"]):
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
        elif sum(t.count(" ") for t in d["text"]) * 40 >= sum(len(t) for t in d["text"]):
            bad.append(f"{name}: format {p['format']}")
        # else: a page whose words came out glued (3327, read before the finer reading of 2026-12-19): « not read here », said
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
    # the campaign each description names (« SESSION 2026 »), read from its own text
    for name, d in D:
        y = re.search(r"\bSESSION (20\d\d)\b", " ".join(d["text"]))
        if y and C.parse(d["text"]).get("session") != int(y.group(1)):
            bad.append(f"{name}: session {C.parse(d['text']).get('session')} for {y.group(1)}")
            break
    # an unnumbered qualitative evaluation (« Evaluation qualitative calculée sur 20 2 », what the reader of 2026-12-18 missed)
    q = json.loads((PROBE / "22997_1_E.json").read_text(encoding="utf-8"))["text"]
    p = C.parse([t.replace("Evaluation qualitative n°1 calculée", "Evaluation qualitative calculée") for t in q])
    if [e["nom"] for e in p["evaluations"] if e["groupe"] == "qualitatif"] != ["Évaluation qualitative", "Évaluation qualitative n°2", "Évaluation qualitative n°3"] \
            or abs(sum(e["coef"] for e in p["evaluations"]) - (p["total"] or 0)) > 1e-9:
        bad.append(f"unnumbered qualitative evaluation read as {[(e['nom'], e['coef']) for e in p['evaluations']]}")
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
        return f"https://x/{c}", Resp(200, "<title>Fiche formation</title>" + "".join(FICHE_TPL.format(c=c, k=k) for k in fiches[c]))

    def call(http, url, pause=1.0):
        k = re.search(r"i_cl_cod=([^&]*)", url).group(1)
        calls.append(("pdf", k))
        pg = pdfs.get(k)
        if pg is None:
            return Resp(200, "<html>", b"<html>")
        return Resp(200, "", b"%PDF" + json.dumps(pg).encode())
    return fetch, call


def harvest_run(C, codes, out, fiches, pdfs, budget=1e9, etat=None):
    calls: list = []
    fetch, call = site(fiches, pdfs, calls)
    C.call = call
    C.read_pdf = lambda content: {"text": json.loads(content[4:].decode())}
    res = C.harvest(None, codes, out, budget, pause=0, fiches_etat=etat, fetch=fetch)
    return res, calls


def rows(out, name):
    p = out / name
    return list(csv.DictReader(open(p, encoding="utf-8"))) if p.exists() else []


def il_y_a_8_jours(C, now=None) -> str:
    """Older than the weekly reading, and never inside an outage of the site (criteres_classement.OUTAGES), whose fiches are read again
    whatever their age: from 27 December 2026, 21:00 UTC, eight days before now WAS the night of the 19th, and a seeded bug slipped through."""
    t = (now or datetime.now(timezone.utc)) - timedelta(days=8)
    while any(a <= t.strftime("%Y%m%d%H%M%S") < b for a, b in C.OUTAGES):
        t -= timedelta(days=1)
    return t.strftime("%Y%m%d%H%M%S")


def cr2(C) -> list[str]:
    bad = []
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "c"
        pdfs = {"Generale": libre_pages(), "STMG": libre_pages(), "P": None}
        res, calls = harvest_run(C, ["1", "2", "3"], out, {"1": ["Generale", "STMG"], "2": [], "3": ["Generale", "P"]}, pdfs)
        st = {r["cod_aff_form"]: r for r in rows(out, "etat.csv")}
        if [st[c]["status"] for c in "123"] != ["ok", "retry", "partiel"]:
            bad.append(f"statuses {[st[c]['status'] for c in '123']} (a fiche without link is tried again before it counts)")
        if {(r["cod_aff_form"], r["classe"]) for r in rows(out, "documents.csv")} != {("1", "Generale"), ("1", "STMG"), ("3", "Generale")}:
            bad.append(f"documents {rows(out, 'documents.csv')}")
        # the next run: only the fiche without link is looked at again, and now counts without link; a third run reads nothing
        res, calls = harvest_run(C, ["1", "2", "3"], out, {"1": ["Generale", "STMG"], "2": [], "3": ["Generale", "P"]}, pdfs)
        if [c for k, c in calls if k == "fiche"] != ["2"] or {r["cod_aff_form"]: r for r in rows(out, "etat.csv")}["2"]["status"] != "sans_lien":
            bad.append(f"the fiche without link not settled by the next run: {calls}")
        res, calls = harvest_run(C, ["1", "2", "3"], out, {"1": ["Generale", "STMG"], "2": [], "3": ["Generale", "P"]}, pdfs)
        if calls:
            bad.append(f"fetched again the same day: {calls}")
        # a week later: the fiche without a link and the partial one are looked at again, the read one is not
        E = rows(out, "etat.csv")
        old = il_y_a_8_jours(C)
        for r in E:
            r["lu_le"] = old
        C._write(out / "etat.csv", C.ETAT_COLS, E)
        res, calls = harvest_run(C, ["1", "2", "3"], out, {"1": ["Generale", "STMG"], "2": ["Generale"], "3": None}, pdfs)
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
        harvest_run(C, ["5"], out, {"5": ["Generale", "STMG", "STI2D"]}, {"Generale": libre_pages(), "STMG": None, "STI2D": libre_pages()})
        E = rows(out, "etat.csv")
        for r in E:
            r["lu_le"] = il_y_a_8_jours(C)
        C._write(out / "etat.csv", C.ETAT_COLS, E)
        harvest_run(C, ["5"], out, {"5": ["Generale", "STMG"]}, {"Generale": None, "STMG": libre_pages()})
        got = sorted((r["cod_aff_form"], r["classe"]) for r in rows(out, "documents.csv"))
        if got != [("5", "Generale"), ("5", "STMG")]:
            bad.append(f"partial retry documents {got}")
        if sorted(r["classe"] for r in rows(out, "libre.csv") if r["section"] == "01") != ["Generale", "STMG"]:
            bad.append("partial retry lost the criteria of a class read before")
    # the reader of 2026-12-19 (READER_FIX): a fiche read before it whose rows do not hold is read again, first, once
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "c"
        out.mkdir()
        before, after = "20261218100000", "20261219130000"
        doc = lambda c, cl, tot, man="non": {k: "" for k in C.DOC_COLS} | {"cod_aff_form": c, "classe": cl, "format": "oad", "total": tot, "manuel": man}  # noqa: E731
        ev = lambda c, cl, coef: {"cod_aff_form": c, "classe": cl, "rang": "1", "groupe": "notes", "nom": "Notes", "sur": "20", "coef": coef}  # noqa: E731
        C._write(out / "documents.csv", C.DOC_COLS, [doc("7", "Generale", "20"), doc("8", "Generale", "20"), doc("9", "Generale", "20"),
                                                      doc("10", "", ""), doc("11", "", "", "oui")])
        C._write(out / "evaluations.csv", C.EVAL_COLS, [ev("7", "Generale", "15"), ev("8", "Generale", "20"), ev("9", "Generale", "15")])
        for k, cols in C.TABLES.items():
            if not (out / k).exists():
                C._write(out / k, cols, [])
        C._write(out / "etat.csv", C.ETAT_COLS, [{"cod_aff_form": c, "status": "ok", "lu_le": after if c == "9" else before, "n_liens": "1",
                                                  "n_lus": "1", "raison": ""} for c in ("7", "8", "9", "10", "11")])
        if C.misread({k: {c: [r for r in rows(out, k) if r["cod_aff_form"] == c] for c in ("7", "8", "9", "10", "11")} for k in C.TABLES}) != {"7", "9", "10"}:
            bad.append("misread() does not name the fiches whose coefficients miss their total or that have nothing")
        res, calls = harvest_run(C, ["6", "7", "8", "9", "10", "11"], out, {c: [] for c in ("6", "7", "8", "9", "10", "11")}, {})
        if [c for k, c in calls if k == "fiche"] != ["7", "10", "6"]:
            bad.append(f"misread fiches read again (first, before the new ones; not after the fix): {calls}")
    # newest campaign first, then budget
    with tempfile.TemporaryDirectory() as td:
        et = Path(td) / "etat.csv"
        with open(et, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["cod_aff_form", "session"])
            w.writerows([["1", "2026"], ["2", "2027"], ["3", "2026"], ["4", "2027"]])
        res, calls = harvest_run(C, ["1", "2", "3", "4"], Path(td) / "c", {c: [] for c in "1234"}, {}, etat=et)
        if [c for k, c in calls if k == "fiche"] != ["2", "4", "1", "3"]:
            bad.append(f"order {calls}")
        res, calls = harvest_run(C, ["1", "2"], Path(td) / "d", {c: [] for c in "12"}, {}, budget=-1)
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
            harvest_run(C, ["7"], out, {"7": ["Generale"]}, pages)
            txt = " ".join(r["texte"] for r in rows(out, "libre.csv"))
            if "jury.admission@lycee-exemple.fr" not in txt or "01 23 45 67 89" not in txt or "Le jury lit chaque dossier" not in txt:
                bad.append(f"public contacts not kept: {txt[:200]}")
            if "prof.nom@lycee-exemple.fr" in txt:
                bad.append("a contact removed on request was kept")
            # a fiche read while contacts were masked (older reader) is read again, the read one is not
            L = rows(out, "libre.csv")
            L[0]["texte"] = "Écrire à [adresse sur la fiche Parcoursup]."
            C._write(out / "libre.csv", C.LIBRE_COLS, L)
            res, calls = harvest_run(C, ["7"], out, {"7": ["Generale"]}, pages)
            if ("fiche", "7") not in calls or "jury.admission@" not in " ".join(r["texte"] for r in rows(out, "libre.csv")):
                bad.append(f"a fiche read with masked contacts is not read again: {calls}")
    finally:
        CO.RETIRES = saved
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "c"
        harvest_run(C, ["7"], out, {"7": ["Generale"]}, pages)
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
    ("qualitative evaluations dropped", 'name = e.group(1) if e.group(1) else f"Évaluation qualitative n°{e.group(2)}" if e.group(2) else "Évaluation qualitative"',
     'name = e.group(1)\n            if not name:\n                continue'),
    ("unnumbered qualitative evaluation dropped", 'if e.group(2) else "Évaluation qualitative"', 'if e.group(2) else None'),
    ("« aucun calcul » not read as manual", '"manuel": bool(MANUEL_RE.search(flat))', '"manuel": "ne fait l\'objet d\'aucun calcul" in flat'),
    ("session not read", 'd["session"] = ', 'd["session_"] = '),
    ("misread fiche not read again", "or c in hidden or c in missed or c in night\n", "or c in hidden or c in night\n"),
    ("misread fiche read again every day", 'if (etat.get(c) or {}).get("lu_le", "") < READER_FIX}', '}'),
    ("misread: a total missed is not a misread", 'elif k in ev and d.get("total") and abs(ev[k] - float(d["total"])) > 0.01:', 'elif False:'),
    ("misread fiches not first", "due = [c for c in due if c in missed] + [c for c in due if c not in missed]", "pass"),
    ("wrapped subject lost", "if re.fullmatch(NUM, x):\n            coef = _num(x)", "if re.fullmatch(NUM, x):\n            continue"),
    ("a parenthesis wrapped alone loses the subject", 'buf = re.sub(r"\\s+\\)", ")", buf)', 'pass'),
    ("page number kept", "if L and L[-1].isdigit():\n            L.pop()", "if False:\n            L.pop()"),
    ("refused read across the series", r'(\d+) candidats? issus? de la série \"[^\"]+\" (?:a|ont) été refusés?',
     r'(\d+) candidats? issus? de la série .{1,120}? (?:a|ont) été refusés?'),
    ("modulations stop the subjects", '("Détail des éléments de la Fiche Avenir", "Bilan du traitement")):\n        if x.startswith("Notes des',
     '("Modulations", "Détail des éléments de la Fiche Avenir", "Bilan du traitement")):\n        if x.startswith("Notes des'),
    ("template instructions kept", "if key and not any(x.startswith(p) for p in PROMPTS):", "if key:"),
    ("free text ignores a removed contact", 'v["texte"] = FP.mask(" ".join(v["texte"]).strip())', 'v["texte"] = " ".join(v["texte"]).strip()'),
    ("masked fiche never read again", 'or c in hidden or c in missed or c in night\n', 'or c in missed or c in night\n'),
    ("read fiche read again", 'due = [c for c in seq if etat[c]["status"] in ("todo", "retry")',
     'due = [c for c in seq if etat[c]["status"] in ("todo", "retry", "ok")'),
    ("no-link fiche never looked at again", '(etat[c]["status"] in ("sans_lien", "partiel", "failed") and etat[c]["lu_le"] < old)',
     '(etat[c]["status"] in ("partiel", "failed") and etat[c]["lu_le"] < old)'),
    ("no-link fiche looked at every day", 'etat[c]["lu_le"] < old)]', 'True)]'),
    ("failed fiche drops its rows", '''        if not res["fiche"]:
            r["status"], r["raison"] = ("retry" if r["status"] == "todo" else "failed"), "fiche"''', '''        if not res["fiche"]:
            for k in TABLES:
                tables[k].pop(c, None)
            r["status"], r["raison"] = ("retry" if r["status"] == "todo" else "failed"), "fiche"'''),
    ("unreadable description ignored", '("ok", "") if ok == len(found) else', '("ok", "") if ok else'),
    ("newest campaign not first", "return first + [c for c in all_codes if c not in set(first)]", "return list(all_codes)"),
    ("budget ignored", " and time.time() - t0 <= budget_s:", ":"),
]


# ------------------------------------------------------------------ CR5-CR8: the formation page (owner, 2026-12-19: « Affiche les
# critères de classement sur la fiche formation (dans l'onglet ce que le jury attend) »)
MOD = ROOT / "suptracker" / "criteres.py"
APP = ROOT / "suptracker" / "static" / "app.js"
HOSTILE = "<img src=x onerror=alert(1)>"
LONG = ("Le jury lit d'abord les notes de terminale dans les matières scientifiques. " * 6
        + "Il regarde ensuite la régularité du travail et les appréciations des professeurs sur la méthode, sans barème écrit. " * 4)


def load_mod(src: str | None = None):
    import importlib
    import types
    sys.path.insert(0, str(ROOT))
    importlib.import_module("suptracker.coordonnees")
    importlib.import_module("suptracker.rapports")
    mod = types.ModuleType("suptracker.criteres_rt")
    mod.__file__, mod.__package__ = str(MOD), "suptracker"
    exec(compile(src if src is not None else MOD.read_text(encoding="utf-8"), str(MOD), "exec"), mod.__dict__)
    return mod


def write_fixture(d: Path) -> None:
    d.mkdir(parents=True, exist_ok=True)

    def w(name, cols, rows_):
        with open(d / name, "w", newline="", encoding="utf-8") as f:
            wr = csv.DictWriter(f, fieldnames=cols)
            wr.writeheader()
            for r in rows_:
                wr.writerow({k: r.get(k, "") for k in cols})
    w("documents.csv", ["cod_aff_form", "classe", "format", "serie", "manuel", "total", "traites", "classes", "refuses", "seuil", "session"], [
        {"cod_aff_form": "100", "classe": "Generale", "format": "oad", "serie": "Générale", "manuel": "non", "total": "10", "traites": "50",
         "classes": "40", "refuses": "10", "seuil": "12.5", "session": "2026"},
        {"cod_aff_form": "100", "classe": "STMG", "format": "oad", "serie": "STMG", "manuel": "non", "total": "10", "session": "2026"},
        {"cod_aff_form": "100", "classe": "", "format": "oad", "serie": "Autres séries et diplômes", "manuel": "oui", "session": "2026"},
        {"cod_aff_form": "100", "classe": "P", "format": "libre", "serie": ""},
        {"cod_aff_form": "101", "classe": "Generale", "format": "oad", "serie": "Générale", "manuel": "non", "total": "4"},
        {"cod_aff_form": "102", "classe": "STI2D", "format": "oad", "serie": "STI2D", "manuel": "non", "total": "3"},
        {"cod_aff_form": "103", "classe": "STMG", "format": "oad", "serie": "STMG", "manuel": "non", "total": "2", "session": "2026"}])
    w("evaluations.csv", ["cod_aff_form", "classe", "rang", "groupe", "nom", "sur", "coef"], [
        {"cod_aff_form": "100", "classe": "Generale", "rang": "1", "groupe": "notes", "nom": "Notes " + HOSTILE, "sur": "20", "coef": "6"},
        {"cod_aff_form": "100", "classe": "Generale", "rang": "2", "groupe": "qualitatif", "nom": "Évaluation qualitative", "sur": "20", "coef": "2"},
        {"cod_aff_form": "100", "classe": "Generale", "rang": "3", "groupe": "fiche_avenir", "nom": "Fiche Avenir", "sur": "20", "coef": "2"},
        {"cod_aff_form": "100", "classe": "STMG", "rang": "1", "groupe": "notes", "nom": "Notes", "sur": "20", "coef": "9"},
        {"cod_aff_form": "102", "classe": "STI2D", "rang": "1", "groupe": "autre", "nom": "X", "sur": "20", "coef": "3"},
        {"cod_aff_form": "103", "classe": "STMG", "rang": "1", "groupe": "notes", "nom": "Notes", "sur": "20", "coef": "2"}])
    w("matieres.csv", ["cod_aff_form", "classe", "evaluation", "matiere", "source", "coef"], [
        {"cod_aff_form": "100", "classe": "Generale", "evaluation": "Notes " + HOSTILE, "matiere": "Mathématiques Spécialité", "source": "Bulletins de Terminale", "coef": "3"},
        {"cod_aff_form": "100", "classe": "Generale", "evaluation": "Notes " + HOSTILE, "matiere": "Mathématiques", "source": "Bulletins de Terminale", "coef": "3"},
        {"cod_aff_form": "100", "classe": "Generale", "evaluation": "Notes " + HOSTILE, "matiere": "Français", "source": "Épreuve de baccalauréat", "coef": "1"},
        {"cod_aff_form": "100", "classe": "Generale", "evaluation": "Notes " + HOSTILE, "matiere": "Philosophie", "source": "Bulletins de Terminale", "coef": "0.5"},
        {"cod_aff_form": "100", "classe": "Generale", "evaluation": "Notes " + HOSTILE, "matiere": "Option " + HOSTILE, "source": "Bulletins de Première", "coef": "1"},
        {"cod_aff_form": "100", "classe": "Generale", "evaluation": "Notes " + HOSTILE, "matiere": "Mathématiques Spécialité", "source": "Bulletins de Première", "coef": "2"},
        {"cod_aff_form": "103", "classe": "STMG", "evaluation": "Notes", "matiere": "Français", "source": "Bulletins de Première", "coef": "1"}])
    w("modulations.csv", ["cod_aff_form", "classe", "evaluation", "regle"], [
        {"cod_aff_form": "100", "classe": "Generale", "evaluation": "Notes " + HOSTILE, "regle": "+ 1 si la note de Mathématiques Spécialité (Bulletins de Terminale) est comprise"},
        {"cod_aff_form": "100", "classe": "Generale", "evaluation": "Notes " + HOSTILE, "regle": "entre 15 et 20"},
        {"cod_aff_form": "100", "classe": "Generale", "evaluation": "Notes " + HOSTILE, "regle": "+ 2 à tous les dossiers ; écrire à retire.moi@lycee-exemple.fr ou jury@lycee-exemple.fr"}])
    w("fiche_avenir.csv", ["cod_aff_form", "classe", "element", "pris", "coef", "valeurs"], [
        {"cod_aff_form": "100", "classe": "Generale", "element": "methode", "pris": "oui", "coef": "1", "valeurs": "20|14|11|1"},
        {"cod_aff_form": "100", "classe": "Generale", "element": "autonomie", "pris": "non", "coef": "", "valeurs": ""},
        {"cod_aff_form": "100", "classe": "Generale", "element": "zzz", "pris": "oui", "coef": "9", "valeurs": "1"}])
    w("libre.csv", ["cod_aff_form", "classe", "section", "titre", "texte"], [
        {"cod_aff_form": "100", "classe": "P", "section": "01", "titre": "Méthode générale", "texte": "Barème commun."},
        {"cod_aff_form": "100", "classe": "P", "section": "profils", "titre": "Profil", "texte": "Des élèves curieux."},
        {"cod_aff_form": "100", "classe": "P", "section": "03", "titre": "Éléments qualitatifs", "texte": "La motivation " + HOSTILE},
        {"cod_aff_form": "100", "classe": "P", "section": "02", "titre": "Éléments quantitatifs", "texte": LONG},
        {"cod_aff_form": "100", "classe": "P", "section": "04", "titre": "Autres", "texte": "Rien."}])


def cr5(M) -> list[str]:
    """criteres.py: what is kept, left out, cut, masked; the store read back (in the warehouse and beside it)."""
    import duckdb
    from suptracker import coordonnees as CO
    bad = []
    saved = CO.RETIRES
    try:
        CO.RETIRES = frozenset({"retire.moi@lycee-exemple.fr"})
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "criteres"
            write_fixture(src)
            forms, ids, audit = M.assemble(src)
            if sorted(forms) != ["100", "103"]:
                bad.append(f"formations kept {sorted(forms)}")
            why = {(c, k): d for c, k, d in audit}
            if not (why.get(("100", "STMG"), "").startswith("écartée : coefficients 9 ≠ total 10") and "aucune évaluation" in why.get(("101", "Generale"), "")
                    and "sans groupe" in why.get(("102", "STI2D"), "") and len(audit) == 3):
                bad.append(f"audit {audit}")
            con = duckdb.connect()
            res = M.build(con, src=src)
            if res["formations"] != 2 or res["ecartees"] != 3:
                bad.append(f"build {res}")
            got = M.for_formation(con, "100")
            if not got or M.for_formation(con, "999") is not None:
                return bad + ["formation 100 not read back, or an unknown one read"]
            cl = got["classes"]
            if [x["classe"] for x in cl] != ["Generale", "P", ""] or [x["label"] for x in cl] != ["Bac général", "Bac professionnel", "Autres bacs et diplômes (étrangers, …)"]:
                bad.append(f"classes {[(x['classe'], x['label']) for x in cl]}")
            if got["session"] != 2026 or cl[1]["session"] != M.SESSION_DEFAUT:
                bad.append(f"sessions {got['session']} / {cl[1]['session']}")
            g = cl[0]
            if g["total"] != 10 or [(e["groupe"], e["coef"]) for e in g["evaluations"]] != [("notes", 6), ("qualitatif", 2), ("fiche_avenir", 2)]:
                bad.append(f"evaluations {[(e['groupe'], e['coef']) for e in g['evaluations']]}")
            subj = [(m["matiere"], m["source"], m["coef"]) for m in g["evaluations"][0]["matieres"]]
            if subj != [("Mathématiques Spécialité", "Bulletins de terminale", 3), ("Mathématiques", "Bulletins de terminale", 3),
                        ("Philosophie", "Bulletins de terminale", 0.5), ("Français", "Épreuves du bac", 1), ("Option " + HOSTILE, "Bulletins de première", 1),
                        ("Mathématiques Spécialité", "Bulletins de première", 2)]:
                bad.append(f"subjects {subj}")
            pts = g["evaluations"][0]["points"]
            if pts != ["+ 1 si la note de Mathématiques Spécialité (Bulletins de Terminale) est comprise entre 15 et 20",
                       f"+ 2 à tous les dossiers ; écrire à {CO.RETIRE_MASK} ou jury@lycee-exemple.fr"]:
                bad.append(f"extra points {pts}")
            if [(x["element"], x["pris"], x["coef"], x["valeurs"]) for x in g["fiche_avenir"]] != [("methode", True, 1, [20, 14, 11, 1]), ("autonomie", False, None, [])]:
                bad.append(f"Fiche Avenir {g['fiche_avenir']}")
            if g["bilan"] != {"traites": 50, "classes": 40, "refuses": 10, "seuil": 12.5}:
                bad.append(f"bilan {g['bilan']}")
            if not cl[2]["manuel"] or cl[2]["evaluations"]:
                bad.append("the class the commission read by hand is not kept as such")
            t = cl[1].get("textes") or []
            if [x["section"] for x in t] != ["02", "03", "profils"] or not t[0]["coupe"] or len(t[0]["texte"]) > M.LIBRE_MAX \
                    or not t[0]["texte"].endswith(".") or t[1]["coupe"] or HOSTILE not in t[1]["texte"]:
                bad.append(f"free text {[(x['section'], len(x['texte']), x['coupe']) for x in t]}")
            # the store beside the warehouse (rapports.textes_path), as served
            wh = Path(td) / "w.duckdb"
            side = M.RP.textes_path(wh)
            duckdb.connect(str(side)).close()
            c2 = duckdb.connect(str(wh))
            M.build(c2, textes=side, src=src)
            c2.close()
            r = duckdb.connect(str(wh), read_only=True)
            if r.execute("SELECT count(*) FROM information_schema.tables WHERE table_name = 'criteres_index'").fetchone()[0]:
                bad.append("the blocks were written in the warehouse, not beside it")
            if M.for_formation(r, "100") != got:
                bad.append("the side file does not give the same answer")
            r.close()
            (Path(td) / "b").mkdir()
            wh = Path(td) / "b" / "w.duckdb"
            side = M.RP.textes_path(wh)
            duckdb.connect(str(side)).close()
            c2 = duckdb.connect(str(wh))
            M.build(c2, textes=side, src=src)
            c2.close()
            s = duckdb.connect(str(side))
            s.execute("DELETE FROM criteres_matiere WHERE id = (SELECT max(id) FROM criteres_matiere)")
            s.close()
            r = duckdb.connect(str(wh), read_only=True)
            if M.for_formation(r, "100") is not None:
                bad.append("a side file from another build gives a guess, not nothing")
            r.close()
            if M.cut("Une phrase. " * 60, 100)[0][-1] != "." or M.join_rules(["+ 1 si", "suite", "- 2 x"]) != ["+ 1 si suite", "- 2 x"]:
                bad.append("cut / join_rules")
    except Exception as e:  # noqa: BLE001  a seeded bug may raise: it is caught
        bad.append(f"error {type(e).__name__}: {e}")
    finally:
        CO.RETIRES = saved
    return bad


def cr5_real(M) -> list[str]:
    """On the harvested rows: every kept class holds, every subject has its name, free texts within their cap; reading time."""
    import time
    import duckdb
    if not (CRIT_DIR / "documents.csv").exists():
        return []
    bad = []
    con = duckdb.connect()
    res = M.build(con, src=CRIT_DIR)
    codes = [c for c, in con.execute("SELECT cod_aff_form FROM core.criteres_index").fetchall()]
    t0, n = time.time(), 0
    for c in codes:
        x = M.for_formation(con, c)
        if x is None:
            bad.append(f"{c}: not read back")
            continue
        for k in x["classes"]:
            n += 1
            if k["format"] == "oad" and k["evaluations"]:
                if k["total"] is not None and abs(sum(e["coef"] for e in k["evaluations"]) - k["total"]) > 0.01:
                    bad.append(f"{c} {k['classe']}: coefficients ≠ total")
                if any(m["matiere"] is None for e in k["evaluations"] for m in e["matieres"]):
                    bad.append(f"{c} {k['classe']}: a subject without its name")
            if any(len(t["texte"]) > M.LIBRE_MAX for t in k.get("textes") or []):
                bad.append(f"{c} {k['classe']}: a free text over its cap")
    ms = 1000 * (time.time() - t0) / max(1, len(codes))
    if ms > 60:
        bad.append(f"{ms:.0f} ms per formation")
    print(f"     real: {res['formations']} formations, {n} classes, {res['ecartees']} left out, {res['octets'] / 1e3:.0f} kB, {ms:.1f} ms each")
    return bad[:8]


CRIT_DIR = ROOT / "data" / "criteres"
JS_NAMES = ("esc", "fmt", "isNum", "rateBar", "BT_SERIES", "RP_SPE", "CR_GROUPE_AIDE", "CR_SRC", "crNorm", "crPick", "crMySpe", "crSubjects",
            "crFicheAvenir", "crBilan", "crClassHtml", "criteresCard")


def top(js: str, name: str) -> str:
    m = re.search(rf"^(?:async )?function {re.escape(name)}\(|^const {re.escape(name)} = ", js, re.M)
    if not m:
        return ""
    if js[m.start():].startswith("const "):
        out, depth = [], 0
        for line in js[m.start():].split("\n"):
            out.append(line)
            depth += sum(line.count(c) for c in "{([") - sum(line.count(c) for c in "})]")
            if depth <= 0 and line.rstrip().endswith(";"):
                break
        return "\n".join(out)
    return js[m.start(): js.find("\n}", m.start()) + 2]


def card_data() -> dict:
    """The fixture of CR5 as the API serves it."""
    import duckdb
    M = load_mod()
    with tempfile.TemporaryDirectory() as td:
        write_fixture(Path(td) / "c")
        con = duckdb.connect()
        M.build(con, src=Path(td) / "c")
        return M.for_formation(con, "100")


CARD_PROG = """
const data = JSON.parse(require("fs").readFileSync(0, "utf8"));
let PROFILE = null;
const bacProfile = () => PROFILE;
const out = data.profiles.map((p) => { PROFILE = p; return criteresCard(data.cr, data.url); });
PROFILE = { serie: "bg", spe1: "MATHS", spe2: "PC" };
out.push(criteresCard(null, data.url), criteresCard({ session: 2026, classes: [] }, data.url), criteresCard(data.cr, "javascript:alert(1)"));
out.push(crClassHtml(data.cr.classes[1]), crClassHtml(data.cr.classes[2]), crClassHtml({ format: "inconnu" }));
PROFILE = { serie: "bt", voie: "sti2d_x" };
const g = data.cr.classes[0];
out.push(criteresCard({ session: 2026, classes: [g, Object.assign({}, g, { classe: "STL", label: "Bac STL" }), data.cr.classes[2]] }, data.url));
process.stdout.write(JSON.stringify(out));"""


def cr6(js: str) -> list[str]:
    """The card on the formation page, rendered by app.js's own functions (Node)."""
    import shutil
    bad = []
    defs = "\n".join(top(js, n) for n in JS_NAMES)
    if any(not top(js, n) for n in JS_NAMES):
        return [f"missing in app.js: {[n for n in JS_NAMES if not top(js, n)]}"]
    exe = shutil.which("node")
    if not exe:
        return []
    data = {"cr": card_data(), "url": "https://dossier.parcoursup.fr/Candidats/public/fiches/afficherFicheFormation?g_ta_cod=100",
            "profiles": [{"serie": "bg", "spe1": "MATHS", "spe2": "PC"}, {"serie": "bt", "voie": "sti2d_x"}, {"serie": "bp"}, None]}
    r = nodefile.run([exe, "-e", defs + CARD_PROG], input=json.dumps(data), capture_output=True, text=True, timeout=120)
    if r.returncode:
        return [f"node: {r.stderr[-600:]}"]
    bg, bt, bp, none, empty, noclass, badurl, libre, manual, unknown, techno = json.loads(r.stdout)
    if "<img" in bg + libre or "&lt;img src=x onerror=alert(1)&gt;" not in bg:
        bad.append("a stored string is not escaped")
    sel = lambda h: re.search(r'<option value="(\d)" selected>', h).group(1) if re.search(r'<option value="(\d)" selected>', h) else None  # noqa: E731
    if [sel(h) for h in (bg, bt, bp, none)] != ["0", "2", "1", "2"]:
        bad.append(f"class picked for bg / bt / bp / no profile: {[sel(h) for h in (bg, bt, bp, none)]}")
    if sel(techno) != "1":
        bad.append("a bac techno whose series has no description does not get another techno series'")
    for w in ("Comment les dossiers ont été classés en 2026", "fait foi", "pas des chances d'admission", "coefficients 6 sur 10",
              "Être classé ne veut pas dire recevoir une proposition", "50 dossiers examinés, 40 classés, 10 refusés", "dépassait 12,5",
              "Terminale : <strong>3</strong> · Première : <strong>2</strong>", "Bac : <strong>1</strong>", "Terminale : <strong>0,5</strong>", "Points ajoutés à", "Méthode de travail", "non pris en compte",
              'href="https://dossier.parcoursup.fr/', "Bac général", "Autres bacs et diplômes"):
        if w not in bg:
            bad.append(f"missing {w!r}")
    names = re.findall(r'<span class="cr-mat-nom">(?:<mark>)?(.*?)(?:</mark>)?</span>', bg)
    if names != ["Mathématiques Spécialité", "Mathématiques", "Français", "Option &lt;img src=x onerror=alert(1)&gt;", "Philosophie"]:
        bad.append(f"subjects' order {names}")
    if "<mark>Mathématiques Spécialité</mark>" not in bg or "<mark>Mathématiques</mark>" in bg:
        bad.append("the student's specialty is not marked, or a common subject is")
    if empty or noclass or 'href="javascript' in badurl or "la fiche Parcoursup" not in badurl:
        bad.append("an empty answer shows a card, or a non-https link is followed")
    if "[…] La suite est sur la fiche Parcoursup." not in libre or libre.count("<details") != 3:
        bad.append("the free text is not shown as its cut sections")
    if "n'a pas calculé de note" not in manual or "pas pu être lu ici" not in unknown:
        bad.append("a class read by hand / unread is not said")
    for h in (bg, libre, manual):
        txt = re.sub(r"<[^>]+>", " ", h)
        if "%" in txt:
            bad.append("a coefficient turned into a percentage")
        if re.search(r"\b(tu|ton|ta|tes|toi)\b", txt, re.I) or re.search(r"\bchances?\b", txt.replace("pas des chances", "")):
            bad.append("tutoiement or a chance")
    vf = top(js, "viewFormation")
    if ("criteresCard(d.criteres, r.fiche_url)" not in vf or "grHtml + crHtml + repHtml" not in vf or "bindCriteres(d.criteres)" not in vf
            or 'kind: "criteres"' not in vf):
        bad.append("the jury tab does not show the card")
    if "CRT.for_formation(" not in apitext.API.read_text(encoding="utf-8") \
            or "criteres.build(con, textes=rapports.textes_path(" not in (ROOT / "suptracker" / "build.py").read_text(encoding="utf-8"):
        bad.append("the API or the build does not serve the criteria")
    return bad


BROWSER = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const [defs, css, data] = [fs.readFileSync(process.argv[2], 'utf8'), fs.readFileSync(process.argv[3], 'utf8'), fs.readFileSync(process.argv[4], 'utf8')];
(async () => {
  const b = await chromium.launch();
  const out = {};
  for (const [name, vp, scheme] of [['desktop', { width: 1200, height: 800 }, 'light'], ['phone', { width: 360, height: 740 }, 'light'], ['dark', { width: 390, height: 800 }, 'dark']]) {
    const p = await b.newPage({ viewport: vp, colorScheme: scheme });
    const errors = [];
    p.on('pageerror', (e) => errors.push(e.message));
    await p.setContent(`<!doctype html><html lang="fr"><head><meta name="viewport" content="width=device-width,initial-scale=1"><style>${css}</style></head><body><main id="view"></main></body></html>`);
    await p.addScriptTag({ content: `${defs}\nconst $view = document.getElementById('view');\nconst bacProfile = () => ({ serie: 'bg', spe1: 'MATHS', spe2: 'PC' });\nconst CR = ${data};\n$view.innerHTML = criteresCard(CR.cr, CR.url);\nbindCriteres(CR.cr);` });
    const first = await p.evaluate(() => document.querySelector('[data-cr-body]').innerText);
    const n = await p.evaluate(() => document.querySelectorAll('[data-cr-classe] option').length);
    await p.selectOption('[data-cr-classe]', String(n - 1));
    const last = await p.evaluate(() => document.querySelector('[data-cr-body]').innerText);
    await p.evaluate(() => document.querySelectorAll('#cr-card details').forEach((d) => { d.open = true; }));
    out[name] = await p.evaluate(() => {
      const sel = document.querySelector('[data-cr-classe]');
      const r = sel.getBoundingClientRect();
      const card = document.getElementById('cr-card');
      return { scroll: document.documentElement.scrollWidth > window.innerWidth, selH: r.height,
               wide: [...card.querySelectorAll('*')].filter((e) => !e.closest('.scroll') && e.getBoundingClientRect().right > window.innerWidth + 1).length,
               bg: getComputedStyle(card).backgroundColor, ink: getComputedStyle(card).color };
    });
    Object.assign(out[name], { errors, changed: first !== last, first: first.slice(0, 80), last: last.slice(0, 80) });
    await p.close();
  }
  await b.close();
  console.log(JSON.stringify(out));
})().catch((e) => { console.error(e.message); process.exit(1); });
"""


def cr7(js: str, real: bool) -> tuple[bool, str]:
    """The card in Chromium: desktop, phone (360 px), dark; the class picker swaps the body; no error, no horizontal scroll."""
    import shutil
    import subprocess
    exe = shutil.which("node")
    probe = nodefile.run([exe, "-e", "require('playwright')"], capture_output=True, text=True) if exe else None
    if not exe or probe.returncode:
        return True, "skipped (node or playwright not installed)"
    cr = card_data()
    if real and (CRIT_DIR / "documents.csv").exists():
        import duckdb
        M = load_mod()
        con = duckdb.connect()
        M.build(con, src=CRIT_DIR)
        best = None
        for c, in con.execute("SELECT cod_aff_form FROM core.criteres_index").fetchall():
            x = M.for_formation(con, c)
            score = (len(x["classes"]), sum(len(e["matieres"]) for k in x["classes"] for e in k.get("evaluations") or [])) if x else (0, 0)
            if x and (best is None or score > best[0]):
                best = (score, x)
        if best and best[0][0] > 1:
            cr = best[1]
    defs = "\n".join(top(js, n) for n in JS_NAMES + ("bindCriteres",))
    with tempfile.TemporaryDirectory() as d:
        files = [Path(d) / "defs.js", ROOT / "suptracker" / "static" / "style.css", Path(d) / "data.json"]
        files[0].write_text(defs, encoding="utf-8")
        files[2].write_text(json.dumps({"cr": cr, "url": "https://dossier.parcoursup.fr/x?g_ta_cod=1"}), encoding="utf-8")
        prog = ROOT / ".criteres_probe.js"
        prog.write_text(BROWSER, encoding="utf-8")
        try:
            r = subprocess.run([exe, str(prog), *map(str, files)], capture_output=True, text=True, timeout=300, cwd=str(ROOT))
        finally:
            prog.unlink(missing_ok=True)
    if r.returncode:
        return False, r.stderr[-600:]
    out = json.loads(r.stdout)
    bad = []
    for k, v in out.items():
        if v["errors"] or v["scroll"] or v["wide"] or not v["changed"]:
            bad.append(f"{k}: errors {v['errors'][:2]}, scroll {v['scroll']}, {v['wide']} wide, changed {v['changed']}")
        if k != "desktop" and v["selH"] < 44:
            bad.append(f"{k}: the class picker is {v['selH']:.0f} px high")
    if out["dark"]["bg"] == out["phone"]["bg"]:
        bad.append("the card keeps its light colours in dark mode")
    return not bad, f"{len(cr['classes'])} classes, 3 screens; {bad[:4]}"


def cr8() -> list[str]:
    """Wiring: README section, the memory's rules, nightly browser suite, test file and its duration, fingerprint, deploy."""
    bad = []
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    if "suptracker/criteres.py" not in readme or "redteam_criteres.py" not in readme:
        bad.append("README section")
    mem = memoire.texte()
    if "criteres.py" not in mem or "criteres_bloc" not in mem:
        bad.append("the memory's rule")
    import browser_nightly as BN
    if "CR7" not in BN.SUITE.get("criteres", ()) or "criteres" not in BN.SECONDS:
        bad.append("nightly browser suite")
    if "tests/test_criteres.py" not in json.loads((ROOT / "tests" / "durations.json").read_text()):
        bad.append("test duration")
    fp = (ROOT / "scripts" / "harvest_fingerprint.sh").read_text(encoding="utf-8")
    if "data/criteres/documents.csv" not in fp:
        bad.append("harvest fingerprint")
    if "**/data/criteres/" not in (ROOT / ".vercelignore").read_text(encoding="utf-8"):
        bad.append("the CSVs are deployed")
    return bad


MOD_MUTANTS = [
    ("coefficients missing their total kept", 'elif tot is not None and abs(sum(_num(r["coef"]) or 0 for r in evs) - tot) > 0.01:', "elif False:"),
    ("a class read by hand dropped", 'if d.get("manuel") != "oui":', "if True:"),
    ("other diplomas named as a series", '"autres" in (x["s"] or "").lower()', "False"),
    ("classes out of the page's order", 'order.index(x["c"]) if x["c"] in order else len(order)', "0"),
    ("every free section kept", 'if r["section"] in LIBRE_SECTIONS and r["texte"].strip():', 'if r["texte"].strip():'),
    ("free text not cut", 't, c = cut(CO.garde(r["texte"]))', 't, c = CO.garde(r["texte"]), False'),
    ("a removed contact shown in a rule", "rules = [CO.garde(z) for z in join_rules(", "rules = [z for z in join_rules("),
    ("wrapped rules not joined", "if out and not RULE_START.match(r):", "if False:"),
    ("a half coefficient read as 1", '("" if coef == 1 else', '("" if coef <= 1 else'),
    ("unknown Fiche Avenir element kept", 'for r in rows if r["element"] in FA]', "for r in rows]"),
    ("a stale side file guessed", "if len(names) != len(used):\n        return None", "if False:\n        return None"),
    ("bilan order", '("traites", "classes", "refuses", "seuil")', '("traites", "refuses", "classes", "seuil")'),
    ("session default", 'or SESSION_DEFAUT', 'or 2025'),
    ("side file ignored", 'return (c, "") if n == 3 else (None, "")', 'return (None, "")'),
    ("written in the warehouse", "if textes is None or not textes.exists():", "if True:"),
    ("subject source mislabeled", '"T": "Bulletins de terminale", ', '"T": "Bulletins de première", '),
]
JS_MUTANTS = [
    ("subject not escaped", ': esc(x.matiere)}</span><span class="cr-mat-src">', ': x.matiere}</span><span class="cr-mat-src">'),
    ("a source dropped from its subject's line", '${x.src.map((m) => `${esc(CR_SRC[m.source] || m.source)}', '${x.src.slice(0, 1).map((m) => `${esc(CR_SRC[m.source] || m.source)}'),
    ("the heaviest subject not first", "sort((a, b) => b.max - a.max || a.k - b.k)", "sort((a, b) => a.k - b.k)"),
    ("bac général not picked", 'if (prof && prof.serie === "bg" && has("Generale") >= 0) return has("Generale");', ""),
    ("bac techno does not fall back on a techno series", "const any = classes.findIndex((x) => BT_SERIES.includes(x.classe));", "const any = -1;"),
    ("« classé ≠ proposition » removed", "Être classé ne veut pas dire recevoir une proposition : cela dépend du rang du dossier et du nombre de places.", "."),
    ("any link followed", '/^https:\\/\\//.test(ficheUrl || "")', "true"),
    ("common maths marked as the specialty", 'toLowerCase().replace(/[^a-z]+/g, " ").trim();\nfunction crPick', 'toLowerCase().replace(/\\bspecialite\\b/g, "").replace(/[^a-z]+/g, " ").trim();\nfunction crPick'),
    ("cut text not said", 't.coupe ? " […] La suite est sur la fiche Parcoursup." : ""', '""'),
    ("coefficient as a percentage", '<strong class="num">${fmt(e.coef, 2)}</strong>', '<strong class="num">${fmt(100 * (e.coef || 0) / tot, 0)} %</strong>'),
    ("bilan without its refusals", '${isNum(b.refuses) ? `, ${fmt(b.refuses)} refusé${b.refuses > 1 ? "s" : ""}` : ""}', ""),
]


CHECKS: dict = {}


def check(title: str):
    def deco(fn):
        CHECKS[title.split()[0]] = (title, fn)
        return fn
    return deco


@check("CR7 browser: the card on a desktop, a phone (360 px) and in dark mode; the class picker swaps the body")
def cr7_check(js: str, real: bool, browser: bool):
    if not browser:
        return True, "skipped (run with --browser or --real)"
    return cr7(js, real)


def cr10(C, wf: str, rapports: str) -> list[str]:
    import threading
    import time
    bad = []
    codes = [str(i) for i in range(1, 41)]
    fiches = {c: (["Generale", "STMG"] if int(c) % 3 else [] if int(c) % 5 else None) for c in codes}
    pdfs = {"Generale": libre_pages(), "STMG": libre_pages(" x")}

    def snapshot(out):
        return {k: sorted(tuple(sorted((kk, v) for kk, v in r.items() if kk != "lu_le")) for r in rows(out, k))
                for k in ["etat.csv", *C.TABLES]}

    with tempfile.TemporaryDirectory() as td:
        lock, live, peak = threading.Lock(), [0], [0]
        fetch1, call1 = site(fiches, pdfs, [])

        def slow(fn):
            def g(*a, **k):
                with lock:
                    live[0] += 1
                    peak[0] = max(peak[0], live[0])
                time.sleep(0.01)
                try:
                    return fn(*a, **k)
                finally:
                    with lock:
                        live[0] -= 1
            return g
        C.call, C.read_pdf = slow(call1), (lambda content: {"text": json.loads(content[4:].decode())})
        C.harvest(None, codes, Path(td) / "one", 1e9, pause=0, fetch=slow(fetch1), workers=1)
        one_peak, peak[0] = peak[0], 0
        C.harvest(None, codes, Path(td) / "four", 1e9, pause=0, fetch=slow(fetch1), workers=C.WORKERS)
        if snapshot(Path(td) / "one") != snapshot(Path(td) / "four"):
            bad.append("four fiches at once do not give the rows and states of one at a time")
        if one_peak != 1 or not 1 < peak[0] <= 4 or C.WORKERS != 4:
            bad.append(f"concurrency: one at a time {one_peak}, at once {peak[0]} (at most 4), WORKERS {C.WORKERS}")
        # the budget: no fiche started after it, every started fiche merged
        started: list = []
        fetch_b, _call_b = site(fiches, pdfs, started)
        C.harvest(None, codes, Path(td) / "b", 0.05, pause=0, fetch=slow(fetch_b), workers=4)
        st = {r["cod_aff_form"]: r for r in rows(Path(td) / "b", "etat.csv")}
        done = [c for c in codes if st[c]["lu_le"]]
        if not 0 < len(done) < len(codes):
            bad.append(f"the budget did not stop the reading ({len(done)} of {len(codes)} read)")
        if sorted(c for k, c in started if k == "fiche") != sorted(done):
            bad.append("a fiche started was not merged (or one merged was never fetched)")
        # the fiches left
        left = sum(1 for c in codes if st[c]["status"] in ("todo", "retry"))
        if C.reste(Path(td) / "b") != left or left == 0:
            bad.append(f"fiches left {C.reste(Path(td) / 'b')} instead of {left}")
        (Path(td) / "b" / "last_run.json").write_text(json.dumps({"lues": 0}), encoding="utf-8")
        if C.reste(Path(td) / "b") != 0:
            bad.append("a run that read nothing still starts the next one")
    # the workflows
    trig = wf.split("\npermissions:")[0]
    if re.search(r"(?m)^\s*(schedule|push|pull_request|pull_request_target)\s*:", trig) or "workflow_dispatch:" not in trig:
        bad.append("suptracker-criteres.yml is started by something else than a dispatch")
    need = ["group: suptracker-criteres", "uses: ./.github/actions/entrepot", 'bash scripts/git_push_retry.sh "$GITHUB_REF_NAME"',
            "actions: write", "if: needs.criteres.result == 'success' && github.ref == 'refs/heads/main'",
            'left=$(python scripts/criteres_classement.py --reste data/criteres)', 'if [ "$LEFT" -gt 0 ]; then', '''case "$LEFT" in ''|*[!0-9]*)''',
            'if [ "$BUDGET" -gt 300 ]; then BUDGET=300; fi', "git add data/criteres\n",
            "GH_TOKEN: ${{ github.token }}   # read-only look at suptracker-rapports runs", "actions: read "]
    bad += [f"suptracker-criteres.yml lacks {n!r}" for n in need if n not in wf]
    if "${{ inputs.budget }}" in wf.split("env:")[-1] or "run: python scripts/criteres_classement.py data/suptracker.duckdb data/criteres \"${{" in wf:
        bad.append("the budget input reaches a shell line through an expression")
    step = rapports.split("if: needs.demande.outputs.mode == 'criteres'")
    if len(step) != 2 or "suptracker-criteres.yml/dispatches" not in step[1] or "criteres_classement.py data/" in rapports:
        bad.append("suptracker-rapports.yml's « criteres » line reads itself instead of starting suptracker-criteres.yml")
    if "actions: write" not in rapports.split("\n  lancer:\n")[-1]:
        bad.append("suptracker-rapports.yml cannot start suptracker-criteres.yml")
    return bad


def cr11(C) -> list[str]:
    bad = []
    pdfs = {"Generale": libre_pages()}
    # a busy page (answer 200, no « Fiche formation » title) is not a fiche without link
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "c"
        busy = lambda http, c, pause: (f"https://x/{c}", Resp(200, "<title>Parcoursup</title><p>Veuillez patienter</p>"))  # noqa: E731
        C.read_pdf = lambda content: {"text": json.loads(content[4:].decode())}
        C.harvest(None, ["1"], out, 1e9, pause=0, fetch=busy)
        st = rows(out, "etat.csv")[0]
        if (st["status"], st["raison"]) != ("retry", "fiche"):
            bad.append(f"a busy page read as a fiche: {st['status']} / {st['raison']}")
    # the breaker: a site answering fiches without links stops the run, the chain stops, nothing counts without link
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "c"
        codes = [str(i) for i in range(1, 121)]
        res, calls = harvest_run(C, codes, out, {c: (["Generale"] if int(c) <= 10 else []) for c in codes}, pdfs)
        fetched = [c for k, c in calls if k == "fiche"]
        st = {r["cod_aff_form"]: r for r in rows(out, "etat.csv")}
        if res.get("arret") != "site" or not C.BREAK_N <= len(fetched) < 60:
            bad.append(f"the run did not stop on a site in trouble ({len(fetched)} fiches fetched, {res.get('arret')})")
        if any(r["status"] == "sans_lien" for r in st.values()):
            bad.append("a fiche counted without link on a single reading")
        if C.reste(out) != 0:
            bad.append("the chain goes on after a stop for the site")
        if any(r["status"] != "todo" or r["lu_le"] for c, r in st.items() if int(c) > 10):
            bad.append("a run the site stopped changed the state or the date of a fiche it could not read")
        if any(st[str(i)]["status"] != "ok" for i in range(1, 11)):
            bad.append("a run the site stopped dropped the fiches it did read")
        if (C.BREAK_N, C.BREAK_BAD) != (40, 20):
            bad.append(f"breaker {C.BREAK_N}/{C.BREAK_BAD} instead of 40/20")
    # fiches already stored failed or without link that are so again never stop the run (21 December: 40 fiches gone from the
    # map began the due list and every run stopped at once); they come after the others; a fresh failure still stops it
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "c"
        out.mkdir()
        for k, cols in C.TABLES.items():
            C._write(out / k, cols, [])
        old = [str(i) for i in range(1, 61)]
        fresh = [str(i) for i in range(61, 81)]
        C._write(out / "etat.csv", C.ETAT_COLS,
                 [{"cod_aff_form": c, "status": "failed" if int(c) <= 30 else "sans_lien" if int(c) <= 35 else "retry",
                   "lu_le": "20261201000000", "n_liens": "0", "n_lus": "0",
                   "raison": "fiche" if int(c) <= 30 else "" if int(c) <= 35 else "sans_lien"} for c in old])
        res, calls = harvest_run(C, old + fresh, out, {**{c: (None if int(c) <= 30 else []) for c in old},
                                                       **{c: ["Generale"] for c in fresh}}, pdfs)
        st = {r["cod_aff_form"]: r for r in rows(out, "etat.csv")}
        fetched = [c for k, c in calls if k == "fiche"]
        if res.get("arret") or any(st[c]["status"] != "ok" for c in fresh):
            bad.append(f"fiches known gone or without link stopped the run ({res.get('arret')}, {sum(st[c]['status'] == 'ok' for c in fresh)} of 20 read)")
        if fetched and int(fetched[0]) <= 30:
            bad.append("a fiche already stored failed read before the others")
        if any(st[str(i)]["status"] != "sans_lien" for i in range(36, 61)):
            bad.append("a fiche without link on its second reading not stored without link")
        if C.heard({"status": "todo", "raison": ""}) is not True or C.heard({"status": "retry", "raison": ""}) is not True:
            bad.append("the breaker no longer hears the fiches expected to answer")
        if C.KNOWN_BAD != ("failed", "sans_lien"):
            bad.append(f"the breaker ignores {C.KNOWN_BAD}")
    # a few fiches without link among read ones do not stop the run
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "c"
        codes = [str(i) for i in range(1, 101)]
        res, calls = harvest_run(C, codes, out, {c: ([] if int(c) % 10 == 0 else ["Generale"]) for c in codes}, pdfs)
        if res.get("arret") or len([1 for k, _c in calls if k == "fiche"]) != 100:
            bad.append("a run with 10 % of fiches without link stopped")
        st = {r["cod_aff_form"]: r for r in rows(out, "etat.csv")}
        if any((st[c]["status"], st[c]["raison"]) != ("retry", "sans_lien") for c in codes if int(c) % 10 == 0):
            bad.append("a fiche counted without link on a single reading (it waits for a second one)")
    # the night of 19-20 December: its fiches without link or failed are read again, once; the others wait their week. The
    # harvest's clock is frozen on 20 December 08:00 UTC: from 26 December the fiche read at 20:00 on the 19th is due for its
    # weekly look anyway (Codex)
    real_dt = C.datetime

    class Frozen(real_dt):
        @classmethod
        def now(cls, tz=None):
            return real_dt(2026, 12, 20, 8, 0, tzinfo=timezone.utc)
    C.datetime = Frozen
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "c"
        out.mkdir()
        for k, cols in C.TABLES.items():
            C._write(out / k, cols, [])
        lu = {"1": ("sans_lien", "20261219213500"), "2": ("failed", "20261220010200"), "3": ("sans_lien", "20261219200000"),
              "4": ("ok", "20261219230000"), "5": ("sans_lien", C._now())}
        C._write(out / "etat.csv", C.ETAT_COLS, [{"cod_aff_form": c, "status": s_, "lu_le": t, "n_liens": "0", "n_lus": "0",
                                                  "raison": ""} for c, (s_, t) in lu.items()])
        res, calls = harvest_run(C, list(lu), out, {c: ["Generale"] for c in lu}, pdfs)
        if sorted(c for k, c in calls if k == "fiche") != ["1", "2"]:
            bad.append(f"the night's fiches not read again (or others read): {calls}")
        res, calls = harvest_run(C, list(lu), out, {c: ["Generale"] for c in lu}, pdfs)
        if calls:
            bad.append(f"the night's fiches read again on every run: {calls}")
    # the two runs of 20 December the site stopped (09:36, 15:09 UTC): their fiches are read again once, the others wait
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "c"
        out.mkdir()
        for k, cols in C.TABLES.items():
            C._write(out / k, cols, [])
        lu = {"1": ("failed", "20261220093645"), "2": ("sans_lien", "20261220150930"), "3": ("failed", "20261220120000"),
              "4": ("sans_lien", "20261220151600"), "5": ("failed", "20261220092900")}
        C._write(out / "etat.csv", C.ETAT_COLS, [{"cod_aff_form": c, "status": s_, "lu_le": t, "n_liens": "0", "n_lus": "0",
                                                  "raison": "fiche"} for c, (s_, t) in lu.items()])
        res, calls = harvest_run(C, list(lu), out, {c: ["Generale"] for c in lu}, pdfs)
        if sorted(c for k, c in calls if k == "fiche") != ["1", "2"]:
            bad.append(f"the fiches of the 20 December stops not read again (or others read): {calls}")
    C.datetime = real_dt
    # giving way to the report harvest: wait before the first fiche, stop starting fiches when one begins, the chain goes on
    pdfs1 = {"Generale": libre_pages()}
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "w"
        state = {"busy": [True, True, False], "slept": 0}
        calls: list = []
        fetch, call = site({c: ["Generale"] for c in "123"}, pdfs1, calls)
        C.call, C.read_pdf = call, (lambda content: {"text": json.loads(content[4:].decode())})

        def busy():
            calls.append(("busy", ""))
            return state["busy"].pop(0) if state["busy"] else False

        def nap(sec):
            state["slept"] += sec
            calls.append(("sleep", ""))
        res = C.harvest(None, list("123"), out, 1e9, pause=0, fetch=fetch, busy=busy, sleep=nap)
        kinds = [k for k, _c in calls]
        if state["slept"] != 120 or kinds.index("fiche") < kinds.index("sleep") or res.get("cede") or res["lues"] != 3:
            bad.append(f"the reading did not wait for the report harvest before its first fiche: {kinds}, {res}")
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "w"
        calls = []
        codes = [str(i) for i in range(1, 31)]
        fetch, call = site({c: ["Generale"] for c in codes}, pdfs1, calls)
        C.call = call
        clock = {"t": False}

        def busy2():
            return clock["t"] > 0
        orig_every = C.YIELD_EVERY
        C.YIELD_EVERY = 0
        n_fetch = [0]

        def fetch2(http, c, pause):
            n_fetch[0] += 1
            clock["t"] = n_fetch[0] >= 5
            return fetch(http, c, pause)
        res = C.harvest(None, codes, out, 1e9, pause=0, fetch=fetch2, busy=busy2, sleep=lambda s_: None, workers=1)
        C.YIELD_EVERY = orig_every
        st = {r["cod_aff_form"]: r for r in rows(out, "etat.csv")}
        read = [c for c in codes if st[c]["lu_le"]]
        if res.get("cede") != "rapports" or not 4 <= len(read) <= 8 or any(st[c]["status"] != "ok" for c in read):
            bad.append(f"the reading did not stop starting fiches when a report harvest began ({len(read)} read, {res})")
        if C.reste(out) != len(codes) - len(read):
            bad.append(f"a run that gave way stops the chain ({C.reste(out)} left)")
        (out / "last_run.json").write_text(json.dumps({"lues": 0, "cede": "rapports"}), encoding="utf-8")
        if C.reste(out) == 0:
            bad.append("a run that waited its whole budget for the report harvest stops the chain")
    if C.YIELD_EVERY != 300:
        bad.append(f"look at the report harvest every {C.YIELD_EVERY} s instead of 300")
    return bad


SITE_MUTANTS = [
    ("a busy page read as a fiche", 'if url is None or not FICHE_TITLE.search((getattr(resp, "text", "") or "")[:5000]):', "if url is None:"),
    ("without link on one reading", '("sans_lien", "", "0") if again else ("retry", "sans_lien", "0")', '("sans_lien", "", "0")'),
    ("no breaker", 'if len(recent) == BREAK_N and sum(recent) >= BREAK_BAD:', "if False:"),
    ("the breaker does not stop new fiches", ' and not halt["site"] and not halt["cede"]', ' and not halt["cede"]'),
    ("the chain goes on after a stop", 'if lr.get("arret") or (lr.get("lues", 0) == 0 and not lr.get("cede")):', 'if (lr.get("lues", 0) == 0 and not lr.get("cede")):'),
    ("the night's fiches not read again", "or c in hidden or c in missed or c in night\n", "or c in hidden or c in missed\n"),
    ("the night's fiches read on every run", 'and any(a <= r["lu_le"] < b for a, b in OUTAGES)}', 'and any(a <= r["lu_le"] for a, b in OUTAGES)}'),
    ("the 20 December stops not read again", 'OUTAGES = (NIGHT, ("20261220093000", "20261220094500"), ("20261220150500", "20261220151500"))',
     'OUTAGES = (NIGHT,)'),
    ("a stopped run keeps its bad readings", '    if halt["site"]:\n        etat.update(before)\n', ''),
    ("a stopped run puts back the good readings too", '        if not res["fiche"] or not res["found"] or not res["ok"]:\n            before.setdefault(c, dict(r))',
     '        before.setdefault(c, dict(r))'),
    ("no wait for the report harvest", "while busy and due and busy() and time.time() - t0 + 60 <= budget_s:", "while False:"),
    ("no stop when a report harvest begins", '                halt["cede"] = bool(busy())', '                pass'),
    ("a run that gave way stops the chain", 'if lr.get("arret") or (lr.get("lues", 0) == 0 and not lr.get("cede")):', 'if lr.get("arret") or lr.get("lues", 0) == 0:'),
    ("looks at the reports once a minute", "YIELD_EVERY = 300 ", "YIELD_EVERY = 60 "),
    ("a breaker on any fiche without link", 'recent.append(not res["fiche"] or not res["found"])', "recent.append(True)"),
    ("the breaker hears the fiches known gone", 'if heard(r):\n            recent', 'if True:\n            recent'),
    ("the breaker hears the fiches on their second reading", 'and not (r["status"] == "retry" and r.get("raison"))', ''),
    ("the breaker deaf to fresh retries", 'and not (r["status"] == "retry" and r.get("raison"))', 'and r["status"] != "retry"'),
    ("known gone fiches first", 'due = [c for c in due if etat[c]["status"] != "failed"] + [c for c in due if etat[c]["status"] == "failed"]', 'pass'),
    ("the breaker ignores every stored state", 'KNOWN_BAD = ("failed", "sans_lien")', 'KNOWN_BAD = ("failed", "sans_lien", "todo", "retry", "ok")'),
]


def cr12(C, M, real: bool = False) -> list[str]:
    """A table too big for one file is kept in parts by formation code, and both readers see it whole (21 December 2026:
    matieres.csv reached 90 MB, and GitHub refuses a file over 100 MB)."""
    import tempfile
    bad = []
    with tempfile.TemporaryDirectory() as td:
        out = Path(td)
        rows = [{"cod_aff_form": str(c), "classe": cl, "evaluation": "moyenne", "matiere": f"m{c}-{k}", "source": "Bulletins",
                 "coef": str(k)} for c in range(1, 301) for cl in ("Generale", "STMG") for k in range(3)]
        (out / "matieres.csv").write_text("old\n")          # the single file of before is dropped once the parts are written
        C._write(out / "matieres.csv", C.MAT_COLS, rows)
        parts = sorted((out / "matieres").glob("part-*.csv")) if (out / "matieres").is_dir() else []
        if (out / "matieres.csv").exists() or len(parts) != C.PARTS.get("matieres.csv", 0) or len(parts) < 2:
            bad.append(f"matieres.csv not kept in parts ({len(parts)} parts, single file {(out / 'matieres.csv').exists()})")
        seen = {}
        for p in parts:
            for r in csv.DictReader(open(p, encoding="utf-8")):
                seen.setdefault(r["cod_aff_form"], set()).add(p.name)
        if any(len(v) != 1 or v != {f"part-{int(c) % len(parts)}.csv"} for c, v in seen.items()):
            bad.append("a formation's rows spread over several parts, or not in the part of its code")
        want = {}
        for r in rows:
            want.setdefault(r["cod_aff_form"], []).append(tuple(r[k] for k in C.MAT_COLS))
        for name, rd in (("the reader", C._read), ("criteres.py", M._read)):
            got = {}
            for r in rd(out / "matieres.csv"):
                got.setdefault(r["cod_aff_form"], []).append(tuple(r[k] for k in C.MAT_COLS))
            if got != want:
                bad.append(f"{name} does not read the parts back whole and in order")
        # a folder holding only a single file of before (no parts yet) is still read
        legacy = out / "old"
        legacy.mkdir()
        C._write(legacy / "evaluations.csv", ["cod_aff_form"], [{"cod_aff_form": "7"}])
        if [r["cod_aff_form"] for r in M._read(legacy / "evaluations.csv")] != ["7"] or (legacy / "evaluations").exists():
            bad.append("a small table no longer kept as one file")
        with open(legacy / "matieres.csv", "w", encoding="utf-8") as f:
            f.write("cod_aff_form,classe\n9,Generale\n")
        if [r["cod_aff_form"] for r in C._read(legacy / "matieres.csv")] != ["9"] or [r["cod_aff_form"] for r in M._read(legacy / "matieres.csv")] != ["9"]:
            bad.append("the single matieres.csv of before is not read while no part exists")
    if "data/criteres/matieres " not in (ROOT / "scripts" / "harvest_fingerprint.sh").read_text():
        bad.append("the harvest fingerprint does not cover the parts")
    if real:
        big = [f"{p.relative_to(ROOT)} {p.stat().st_size // 2**20} MB" for p in (ROOT / "data" / "criteres").rglob("*.csv")
               if p.stat().st_size > 50 * 2**20]
        if big:
            bad.append("files over 50 MB (GitHub refuses 100 MB): " + ", ".join(big))
    return bad


PART_MUTANTS = [
    ("matieres.csv kept as one file", 'PARTS = {"matieres.csv": 8}', 'PARTS = {}'),
    ("parts not by formation code", 'split[int(r["cod_aff_form"]) % n].append(r)', 'split[len(r["matiere"]) % n].append(r)'),
    ("the single file of before kept beside the parts", "path.unlink(missing_ok=True)", "pass"),
    ("the reader skips a part", "return [r for p in files for r in csv.DictReader", "return [r for p in files[1:] for r in csv.DictReader"),
]
PART_MOD_MUTANTS = [
    ("criteres.py ignores the parts", "    if files:\n        return [r for p in files", "    if False:\n        return [r for p in files"),
    ("criteres.py reads only the first part", "return [r for p in files for r in csv.DictReader", "return [r for p in files[:1] for r in csv.DictReader"),
]


FAST_MUTANTS = [
    ("one fiche at a time", "with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:", "with ThreadPoolExecutor(max_workers=1) as pool:"),
    ("a started fiche dropped at the budget", "            c, fut = queue.pop(0)\n            merge(c, fut.result())",
     "            c, fut = queue.pop(0)\n            if time.time() - t0 <= budget_s:\n                merge(c, fut.result())"),
    ("eight workers", "WORKERS = 4 ", "WORKERS = 8 "),
    ("a run that read nothing chains", 'if lr.get("arret") or (lr.get("lues", 0) == 0 and not lr.get("cede")):', 'if lr.get("arret"):'),
    ("the read fiches counted as left", 'if r["status"] in ("todo", "retry"))', 'if r["status"] != "sans_lien")'),
]
WF_MUTANTS = [
    ("chained from any branch", "if: needs.criteres.result == 'success' && github.ref == 'refs/heads/main'", "if: needs.criteres.result == 'success'"),
    ("chained with nothing left", 'if [ "$LEFT" -gt 0 ]; then', 'if true; then'),
    ("a schedule of its own", "  workflow_dispatch:\n", "  workflow_dispatch:\n  schedule:\n    - cron: \"7 * * * *\"\n"),
    ("shares the reports' group", "group: suptracker-criteres", "group: suptracker-rapports"),
    ("budget not capped", 'if [ "$BUDGET" -gt 300 ]; then BUDGET=300; fi', ''),
    ("pushed without the retry", 'bash scripts/git_push_retry.sh "$GITHUB_REF_NAME"', 'git push'),
    ("the reading cannot see the report harvest", "          GH_TOKEN: ${{ github.token }}   # read-only look", "          X: y   # read-only look"),
]


def _mutants(src_path: Path, mutants: list, test) -> list[str]:
    src = src_path.read_text(encoding="utf-8")
    missed = []
    for label, a, b in mutants:
        if src.count(a) != 1:
            missed.append(f"{label} (anchor not found once)")
        elif not test(src.replace(a, b)):
            missed.append(label)
    return missed


def run(real: bool = False, browser: bool = False, checks: set | None = None) -> list[dict]:
    """Every check as {check, ok, detail} (scripts/browser_nightly.py calls this with the browser on)."""
    out = []

    def add(cid, title, fn):
        if checks and cid not in checks:
            return
        try:
            r = fn()
        except Exception as e:  # noqa: BLE001
            r = [f"error {type(e).__name__}: {e}"]
        ok, detail = (r if isinstance(r, tuple) else (not r, "; ".join(r[:6])))
        out.append({"check": f"{cid} {title}", "ok": ok, "detail": detail})
    js = APP.read_text(encoding="utf-8")
    parser = [("CR1", cr1), ("CR2", cr2), ("CR3", cr3)]
    titles = {"CR1": "the reader on the probed descriptions", "CR2": "the harvest on a fake site", "CR3": "contacts kept, removed ones masked, no PDF"}
    for cid, fn in parser:
        add(cid, titles[cid], lambda fn=fn: fn(load()))
    add("CR4", "mutation test of the reader", lambda: [f"missed: {m}" for m in _mutants(SRC, MUTANTS, lambda s: any(fn(load(s)) for _c, fn in parser))])
    add("CR5", "criteres.py: kept, left out, cut, masked, stored beside the warehouse",
        lambda: cr5(load_mod()) + (cr5_real(load_mod()) if real else []))
    add("CR6", "the card rendered by app.js (escaping, the student's bac first, published values, no percentage or chance)", lambda: cr6(js))
    add("CR7", CHECKS["CR7"][0].split(" ", 1)[1], lambda: CHECKS["CR7"][1](js, real, browser))
    add("CR8", "wiring: README, memory, nightly suite, test duration, fingerprint, deploy", cr8)
    wf = (WF_DIR / "suptracker-criteres.yml").read_text(encoding="utf-8")
    rap = (WF_DIR / "suptracker-rapports.yml").read_text(encoding="utf-8")
    add("CR10", "the fast harvest: four fiches at once, budget, fiches left, its own chained workflow; mutation test",
        lambda: cr10(load(), wf, rap)
        + [f"missed: {m}" for m in _mutants(SRC, FAST_MUTANTS, lambda s: bool(cr10(load(s), wf, rap)))]
        + [f"missed: {lab}" + ("" if wf.count(a) == 1 else " (anchor not found once)")
           for lab, a, b in WF_MUTANTS if wf.count(a) != 1 or not cr10(load(), wf.replace(a, b), rap)])
    add("CR11", "a site in trouble: busy pages, fiches without link read twice, the run stops and changes nothing it could not read, "
        "the outages of 19-20 December read again, the reading gives way to the report harvest",
        lambda: cr11(load()) + [f"missed: {m}" for m in _mutants(SRC, SITE_MUTANTS, lambda s: bool(cr11(load(s))))])
    add("CR12", "a big table kept in parts under GitHub's file limit, read back whole by both readers; mutation test",
        lambda: cr12(load(), load_mod(), real)
        + [f"missed: {m}" for m in _mutants(SRC, PART_MUTANTS, lambda s: bool(cr12(load(s), load_mod())))]
        + [f"missed: {m}" for m in _mutants(MOD, PART_MOD_MUTANTS, lambda s: bool(cr12(load(), load_mod(s))))])
    add("CR9", "mutation test of criteres.py and of the card",
        lambda: [f"missed: {m}" for m in _mutants(MOD, MOD_MUTANTS, lambda s: bool(cr5(load_mod(s))))]
        + [f"missed: {m}" for m in _mutants(APP, JS_MUTANTS, lambda s: bool(cr6(s)))])
    return out


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args(argv)
    res = run(a.real, a.browser or a.real)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + (f"\n     {r['detail']}" if r["detail"] else ""))
    bad = sum(not r["ok"] for r in res)
    print(f"{len(res) - bad}/{len(res)} checks passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
