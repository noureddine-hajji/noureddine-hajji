"""Ranking-criteria descriptions of the live Parcoursup fiches (owner, 2026-12-18).

Since the 2027 campaign, each fiche links « le(s) descriptif(s) détaillé(s) des critères de classement utilisés en 2026 », one PDF
per class of candidates (bac général, each techno series, bac pro, …): `telechargerFicheCriteresClassement?g_ea_cod_ges=…&g_ti_cod=…
&c_ja_cod=…&g_fa_typ_fic=…&i_cl_cod=…&i_sp_cod=-1`.

Step 1 (this file, mode `--probe`): fetch a sample of these PDFs from the GitHub runner (the host is blocked in the sandbox) and
keep, for each one, its text, its tables and its layout facts, never the PDF itself. Contacts are kept as printed (owner,
2026-12-18), but for those removed at their owner's request (suptracker.coordonnees.RETIRES).
"""
from __future__ import annotations

import html
import io
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlparse

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rapports_harvest import UA, call  # noqa: E402
import fiche_parse as FP  # noqa: E402

BASE = "https://dossier.parcoursup.fr/Candidats/public/fiches/"
FICHE = BASE + "afficherFicheFormation?g_ta_cod={cod}&typeBac=0&originePc=0"
LINK_RE = re.compile(r"""href=["']([^"']*telechargerFicheCriteresClassement\?[^"']+)["']""")
# owner's examples (2026-12-18): CPES Paris-Saclay (one description for every class) and Tours, licence Géographie (one per series)
OWNER = [BASE + "telechargerFicheCriteresClassement?g_ea_cod_ges=0912408Y&g_ti_cod=39487&c_ja_cod=31817&g_fa_typ_fic=0&i_cl_cod=&i_sp_cod=-1",
         BASE + "telechargerFicheCriteresClassement?g_ea_cod_ges=0370800U&g_ti_cod=4880&c_ja_cod=3617&g_fa_typ_fic=1&i_cl_cod=Generale&i_sp_cod=-1"]
# one fiche of each kind (CPGE, BTS, BUT, licence, IFSI, PASS, EFTS) already used by the reports probe, then the owner's two
FICHES = ["31389", "20772", "4100", "22938", "23193", "28451", "24991", "2986", "8710", "39487", "4880"]


def links(page: str) -> list[str]:
    """Every criteria description a fiche page links, absolute, in page order, once."""
    out = []
    for h in LINK_RE.findall(page):
        u = urljoin(BASE, html.unescape(h))
        if u not in out:
            out.append(u)
    return out


def params(url: str) -> dict:
    q = parse_qs(urlparse(url).query, keep_blank_values=True)
    return {k: v[0] for k, v in q.items()}


def read_pdf(content: bytes) -> dict:
    """Text per page, tables per page (contacts as printed, but for those removed on request), and the layout facts a reader needs."""
    import pdfplumber
    pages, tables = [], []
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        meta = {k: str(v)[:200] for k, v in (pdf.metadata or {}).items() if k in ("Title", "Producer", "Creator", "CreationDate")}
        for i, p in enumerate(pdf.pages):
            t = p.extract_text() or ""
            if t and t.count(" ") * 40 < len(t):            # a PDF whose words come out glued together: read it more finely
                t2 = p.extract_text(x_tolerance=1) or ""
                t = t2 if t2.count(" ") > t.count(" ") else t
            pages.append(FP.mask(t))
            for t in p.extract_tables() or []:
                tables.append({"page": i + 1, "rows": [[FP.mask(c) if c else c for c in row] for row in t]})
    return {"n_pages": len(pages), "meta": meta, "text": pages, "tables": tables}


# ------------------------------------------------------------------ the reader (from the 24 probed documents, 2026-12-18)
# Two formats. « oad »: the page Parcoursup generates from its decision tool (openhtmltopdf), one per class of candidates:
# the weighted evaluations, the subjects and their coefficients, the extra points, the Fiche Avenir grid, how many files were
# handled and ranked. « libre »: the national template filled by hand by a formation that does not use the tool (sections 01 to 06
# and the usual profile of admits), kept as the formation's own text without the template's instructions.
OAD_MARK = "Paramétrage de la note globale pour les candidats"
LIBRE_MARK = "n’utilisant pas l’OAD"
FOOTER = "Commission d’examen des vœux"
NUM = r"\d+(?:[.,]\d+)?"
# 2026-12-19 (probe of the fiches the reader missed): a single qualitative evaluation has no number (« Evaluation qualitative
# calculée sur 20 4 »); the « autres séries » (a foreign or other diploma) are said « font l’objet d’aucun calcul »
EVAL_RE = re.compile(rf"^(?:[ÉE]valuation appelée « (.+?) »|[ÉE]valuation qualitative(?: n°\s*(\d+))?) calculée sur (\d+) ({NUM})$")
MANUEL_RE = re.compile(r"(?:fait|font) l[’']objet d[’']aucun calcul")
# the fixed reader reads again a fiche whose stored rows do not hold (READER_FIX): evaluations that miss their printed total,
# an oad description with neither evaluation nor « aucun calcul »
READER_FIX = "20261219120000"
GROUPS = {"Notes des bulletins et du bac": "notes", "Éléments qualitatifs": "qualitatif", "Fiche Avenir": "fiche_avenir"}
SOURCE_RE = re.compile(r"^(.*\S) \((Bulletins de (?:Première|Terminale)|Épreuve de bac\w*)\)$")
FA_ELEMENTS = [("methode", r"Méthode de travail"), ("autonomie", r"Autonomie"), ("engagement", r"Engagements?\s+(?:et|citoyen)"),
               ("investissement", r"Capacité à s.investir"), ("avis", r"Avis du chef")]
LIBRE_SECTIONS = re.compile(r"^(0\d) \| (.+)$")
PROFILS = "PROFILS DES CANDIDATS HABITUELLEMENT ADMIS DANS LA FORMATION"
# the template's own instructions (printed above each answer when the formation kept them): never the formation's words
PROMPTS = ("Décrire simplement le processus", "Décrire les éléments quantitatifs", "- Préciser les matières du tronc commun",
           "coefficients, points, barèmes", "- Préciser les éléments complémentaires", "Si aucune pondération chiffrée",
           "Décrire les éléments qualitatifs", "centres d’intérêt, comportement", "Indiquer le poids des éléments qualitatifs",
           "capacité à confirmer ou modifier", "poids n’est pas chiffré", "Mentionner les éléments complémentaires",
           "vérification particulière, bonus", "classement.", "Si aucun élément complémentaire", "Expliquer comment le classement final",
           "dossiers atypiques et les situations", "Décrire le profil des candidats", "Modèle de travail – Transparence",
           "Descriptif détaillé des critères", "Descriptif de la méthode d’examen", "ÉTABLISSEMENT FORMATION")


def _num(s: str) -> float:
    return float(s.replace(",", "."))


def _lines(pages: list[str]) -> list[str]:
    """The document's lines without page numbers and the generated page's closing footer."""
    out = []
    for p in pages:
        L = [x.strip() for x in (p or "").split("\n")]
        while L and not L[-1]:
            L.pop()
        if L and L[-1].isdigit():
            L.pop()
        if len(L) >= 3 and L[-3] == FOOTER:
            del L[-3:]
        out += [x for x in L if x]
    return out


def _between(L: list[str], start, stops) -> list[str]:
    i = next((k for k, x in enumerate(L) if x.startswith(start)), None)
    if i is None:
        return []
    j = next((k for k in range(i + 1, len(L)) if any(L[k].startswith(s) for s in stops)), len(L))
    return L[i + 1:j]


def _int_after(text: str, pat: str):
    m = re.search(pat, text)
    return int(m.group(1)) if m else None


def parse_oad(L: list[str]) -> dict:
    flat = " ".join(L)
    m = re.search(r"Paramétrage de la note globale pour les candidats (?:de la série|des) \"(.+?)\"", flat)
    d = {"format": "oad", "serie": m.group(1) if m else None,
         "manuel": bool(MANUEL_RE.search(flat)),
         "evaluations": [], "matieres": [], "modulations": [], "fiche_avenir": None}
    # synthesis: the weighted evaluations, grouped
    grp = None
    for x in _between(L, "Synthèse du paramétrage", ("TOTAL DES COEFFICIENTS",)):
        if x in GROUPS:
            grp = GROUPS[x]
            continue
        e = EVAL_RE.match(x)
        if e:
            name = e.group(1) if e.group(1) else f"Évaluation qualitative n°{e.group(2)}" if e.group(2) else "Évaluation qualitative"
            d["evaluations"].append({"groupe": grp, "nom": name, "sur": int(e.group(3)), "coef": _num(e.group(4))})
    t = re.search(rf"TOTAL DES COEFFICIENTS ({NUM})", flat)
    d["total"] = _num(t.group(1)) if t else None
    # subjects: « Name » calculée sur 20, then « subject (source) coef », a wrapped name may carry its coefficient on its own line
    cur, buf, coef, mod = None, "", None, None
    for x in _between(L, "Dans le détail, les éléments de bulletins", ("Détail des éléments de la Fiche Avenir", "Bilan du traitement")):
        if x.startswith("Notes des bulletins et du bac"):
            continue
        # extra points (« Modulations … appliquées à l'évaluation « X » : », then the rules, then « Du fait de l’ajout … dépasser 20. »)
        mm = re.match(r"^Modulations .*?« (.+?) »\s*:?$", x)
        if mm:
            mod = {"evaluation": mm.group(1), "regles": []}
            d["modulations"].append(mod)
            continue
        if mod is not None:
            if x.startswith("Du fait de l’ajout") or x.startswith("Du fait de l'ajout"):
                mod["fin"] = False
            elif "fin" in mod:
                if "dépasser" in x:
                    mod = None
            else:
                mod["regles"].append(x)
            continue
        h = re.match(r"^« (.+?) » calculée sur \d+$", x)
        if h:
            cur, buf, coef = h.group(1), "", None
            continue
        if re.fullmatch(NUM, x):
            coef = _num(x)
        else:
            m2 = re.match(rf"^(.*\S) ({NUM})$", x)
            if m2 and "(" in (buf + " " + m2.group(1)):
                buf, coef = (buf + " " + m2.group(1)).strip(), _num(m2.group(2))
            else:
                buf = (buf + " " + x).strip()
        buf = re.sub(r"\s+\)", ")", buf)          # « (Bulletins de Première » / « 1 » / « ) »: the parenthesis wrapped alone
        s = SOURCE_RE.match(buf)
        if s and coef is not None:
            d["matieres"].append({"evaluation": cur, "matiere": s.group(1), "source": s.group(2).replace("baccaulauréat", "baccalauréat"),
                                  "coef": coef})
            buf, coef = "", None
    for m_ in d["modulations"]:
        m_.pop("fin", None)
    fa = " ".join(_between(L, "Détail des éléments de la Fiche Avenir", ("Bilan du traitement",)))
    if "n'a pas été prise en compte" in fa or "n’a pas été prise en compte" in fa:
        d["fiche_avenir"] = []
    elif fa:
        rows = []
        for key, pat in FA_ELEMENTS:
            m3 = re.search(pat + r"\D*?((?:\d+ ){4}" + NUM + r"|Non pris en compte|Oui = \d+ Non = \d+ " + NUM + r")", fa)
            if m3:
                v = m3.group(1)
                if v == "Non pris en compte":
                    rows.append({"element": key, "pris": False, "coef": None, "valeurs": None})
                else:
                    z = re.findall(NUM, v)
                    rows.append({"element": key, "pris": True, "coef": _num(z[-1]), "valeurs": [_num(y) for y in z[:-1]]})
        d["fiche_avenir"] = rows
    d["traites"] = _int_after(flat, r"Pour cette série, (\d+) dossiers? (?:a|ont) été traités?")
    d["calcules"] = _int_after(flat, r"(\d+) notes? globales? (?:a|ont) été calculées? et non modifiées?")
    d["modifies"] = _int_after(flat, r"(\d+) notes? globales? (?:a|ont) été calculées? et modifiées?")
    d["manuels"] = _int_after(flat, r"(\d+) notes? globales? n’(?:a|ont) pas été calculées?")
    d["classes"] = _int_after(flat, r"(\d+) candidats? issus? de la série \"[^\"]+\" (?:a|ont) été classés?")
    d["refuses"] = _int_after(flat, r"(\d+) candidats? issus? de la série \"[^\"]+\" (?:a|ont) été refusés?")
    s2 = re.search(rf"dont la note globale était (supérieure|inférieure)(?: ou égale)? à ({NUM})", flat)
    d["seuil"] = _num(s2.group(2)) if s2 else None
    return d


def parse_libre(L: list[str]) -> dict:
    d = {"format": "libre", "sections": {}}
    key = None
    for x in L:
        m = LIBRE_SECTIONS.match(x)
        if m:
            key = m.group(1)
            d["sections"][key] = {"titre": m.group(2), "texte": []}
            continue
        if x == PROFILS:
            key = "profils"
            d["sections"][key] = {"titre": "Profils des candidats habituellement admis", "texte": []}
            continue
        if key and not any(x.startswith(p) for p in PROMPTS):
            d["sections"][key]["texte"].append(x)
    for v in d["sections"].values():
        v["texte"] = FP.mask(" ".join(v["texte"]).strip())
    return d


def parse(pages: list[str]) -> dict:
    L = _lines(pages)
    flat = " ".join(L)
    if OAD_MARK in flat:
        d = parse_oad(L)
    elif LIBRE_MARK in flat or any(LIBRE_SECTIONS.match(x) for x in L):
        d = parse_libre(L)
    else:
        d = {"format": "inconnu"}
    y = re.search(r"\bSESSION (20\d\d)\b", flat, re.I)
    d["session"] = int(y.group(1)) if y else None
    return d


def probe(http, out: Path, pause: float = 1.5, per_fiche: int = 4, fiches: list[str] | None = None) -> dict:
    """The sample (FICHES and the owner's two links), or the fiches a request names (every description they link, to see what
    the reader missed)."""
    res, urls = [], ([] if fiches else list(OWNER))
    for cod in fiches or FICHES:
        r = call(http, FICHE.format(cod=cod), pause=pause)
        found = links(r.text) if r is not None and r.status_code == 200 else []
        res.append({"fiche": cod, "status": None if r is None else r.status_code, "n_links": len(found),
                    "classes": [params(u).get("i_cl_cod") for u in found], "typ": sorted({params(u).get("g_fa_typ_fic") for u in found})})
        urls += [u for u in found[:per_fiche] if u not in urls]
    docs = out / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    for u in urls:
        p = params(u)
        r = call(http, u, pause=pause)
        row = {"url": u, "params": p, "status": None if r is None else r.status_code,
               "type": None if r is None else r.headers.get("content-type"), "bytes": None if r is None else len(r.content),
               "pdf": bool(r is not None and r.content.startswith(b"%PDF"))}
        if row["pdf"]:
            try:
                d = read_pdf(r.content)
                name = f"{p.get('g_ti_cod')}_{p.get('g_fa_typ_fic')}_{p.get('i_cl_cod') or 'tous'}.json"
                (docs / name).write_text(json.dumps({**row, **d}, indent=1, ensure_ascii=False), encoding="utf-8")
                row.update(n_pages=d["n_pages"], n_tables=len(d["tables"]), saved=name)
            except Exception as e:  # noqa: BLE001
                row["parse_error"] = f"{type(e).__name__}: {e}"[:160]
        elif r is not None:
            row["head"] = FP.mask(r.text[:400]) if r.text else None
        res.append(row)
    summary = {"checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "results": res}
    (out / "probe.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    return summary


# ------------------------------------------------------------------ the harvest (mode « criteres »)
# Every fiche once: its page, then each description it links. The 2026 descriptions do not change during the campaign, so a
# fiche read is never read again; a fiche with no link yet (still in campaign 2026, or a formation that publishes none) is looked
# at again after a week. Fiches already in the newest campaign come first (only they link the descriptions).
ETAT_COLS = ["cod_aff_form", "status", "lu_le", "n_liens", "n_lus", "raison"]
DOC_COLS = ["cod_aff_form", "g_ti_cod", "jury", "typ", "classe", "format", "serie", "manuel", "total", "traites", "calcules",
            "modifies", "manuels", "classes", "refuses", "seuil", "digest", "session"]
EVAL_COLS = ["cod_aff_form", "classe", "rang", "groupe", "nom", "sur", "coef"]
MAT_COLS = ["cod_aff_form", "classe", "evaluation", "matiere", "source", "coef"]
MOD_COLS = ["cod_aff_form", "classe", "evaluation", "regle"]
FA_COLS = ["cod_aff_form", "classe", "element", "pris", "coef", "valeurs"]
LIBRE_COLS = ["cod_aff_form", "classe", "section", "titre", "texte"]
TABLES = {"documents.csv": DOC_COLS, "evaluations.csv": EVAL_COLS, "matieres.csv": MAT_COLS, "modulations.csv": MOD_COLS,
          "fiche_avenir.csv": FA_COLS, "libre.csv": LIBRE_COLS}
RECHECK_DAYS = 7
# the night of 19-20 December 2026 (owner, 2026-12-20): from about 21:30 UTC the site answered pages without any criteria link,
# then nothing, and 13,474 fiches that publish their criteria (licences, BTS...) were stored without link, 529 failed. The fiches
# stored so in that window are read again, once.
NIGHT = ("20261219210000", "20261220060000")
# the two runs of 20 December 2026 (09:36 and 15:09 UTC) the site stopped after 47 fiches each: their fiches were stored failed
# or without link (before outages kept their reread, 2026-12-21); they are read again, once, like the night's
OUTAGES = (NIGHT, ("20261220093000", "20261220094500"), ("20261220150500", "20261220151500"))
YIELD_EVERY = 300   # seconds between two looks at the report harvest (suptracker-rapports): the two never read the fiches together
FICHE_TITLE = re.compile(r"<title>\s*Fiche formation")   # a real fiche (fiches_grilles.is_fiche): not an error or a busy page
BREAK_N, BREAK_BAD = 40, 20   # 20 of the last 40 fiches without a page or without a link: the site is in trouble, the run stops
KNOWN_BAD = ("failed", "sans_lien")   # stored states whose fiche the breaker does not count (it may still not answer)


def heard(r: dict) -> bool:
    """The breaker counts a fiche only when it is expected to answer with links: not one stored failed or without link, nor one
    waiting for a second reading after a bad one (retry with a reason). 21 December: 5,650 fiches without link on their
    first new reading began the due list of the next run and stopped it at once, while the site was answering."""
    return r["status"] not in KNOWN_BAD and not (r["status"] == "retry" and r.get("raison"))


def rapports_busy() -> bool:
    """A suptracker-rapports run is reading the live fiches (owner, 2026-12-20: the criteria reading gives way to the report
    harvest, the two never load Parcoursup together). Read from the GitHub API with the run's token; without a token (a local
    run) or when the API does not answer, False: the reading goes on (fail-open)."""
    import os
    tok, repo = os.environ.get("GH_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not tok or not repo:
        return False
    try:
        r = httpx.get(f"https://api.github.com/repos/{repo}/actions/workflows/suptracker-rapports.yml/runs",
                      params={"status": "in_progress", "per_page": 1}, timeout=30,
                      headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"})
        return r.status_code == 200 and int(r.json().get("total_count") or 0) > 0
    except Exception:  # noqa: BLE001
        return False


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")


def _fmt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "oui" if v else "non"
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


def rows_of(cod: str, url: str, d: dict, digest: str) -> dict:
    """The rows one description gives, per table (the CSV values as written)."""
    p = params(url)
    cl = p.get("i_cl_cod") or ""
    doc = {"cod_aff_form": cod, "g_ti_cod": p.get("g_ti_cod", ""), "jury": p.get("c_ja_cod", ""), "typ": p.get("g_fa_typ_fic", ""),
           "classe": cl, "format": d["format"], "digest": digest, "session": _fmt(d.get("session"))}
    out = {k: [] for k in TABLES}
    if d["format"] == "oad":
        doc.update({k: _fmt(d.get(k)) for k in ("serie", "manuel", "total", "traites", "calcules", "modifies", "manuels",
                                                 "classes", "refuses", "seuil")})
        out["evaluations.csv"] = [{"cod_aff_form": cod, "classe": cl, "rang": i + 1, "groupe": e["groupe"] or "", "nom": e["nom"],
                                   "sur": e["sur"], "coef": _fmt(e["coef"])} for i, e in enumerate(d["evaluations"])]
        out["matieres.csv"] = [{"cod_aff_form": cod, "classe": cl, "evaluation": m["evaluation"] or "", "matiere": m["matiere"],
                                "source": m["source"], "coef": _fmt(m["coef"])} for m in d["matieres"]]
        out["modulations.csv"] = [{"cod_aff_form": cod, "classe": cl, "evaluation": m["evaluation"], "regle": FP.mask(r)}
                                  for m in d["modulations"] for r in m["regles"]]
        out["fiche_avenir.csv"] = [{"cod_aff_form": cod, "classe": cl, "element": r["element"], "pris": _fmt(r["pris"]),
                                    "coef": _fmt(r["coef"]), "valeurs": "|".join(_fmt(v) for v in r["valeurs"] or [])}
                                   for r in d["fiche_avenir"] or []]
    elif d["format"] == "libre":
        out["libre.csv"] = [{"cod_aff_form": cod, "classe": cl, "section": k, "titre": v["titre"], "texte": v["texte"]}
                            for k, v in d["sections"].items()]
    out["documents.csv"] = [doc]
    return out


# a table too big for one file is kept in parts, by formation code: GitHub refuses a file over 100 MB, and matieres.csv reached
# 90 MB on 21 December 2026 (1.08 million rows). Its parts sit in a folder of the same name (matieres/part-0.csv …), each
# formation's rows in one part, in their order; readers see one table.
PARTS = {"matieres.csv": 8}


def parts_dir(path: Path) -> Path:
    return path.with_suffix("")


def _read(path: Path) -> list[dict]:
    import csv
    d = parts_dir(path)
    if path.name in PARTS or (d.is_dir() and not path.exists()):
        files = sorted(d.glob("part-*.csv"), key=lambda p: int(p.stem.split("-")[1])) if d.is_dir() else []
        if files:
            return [r for p in files for r in csv.DictReader(open(p, encoding="utf-8"))]
    return list(csv.DictReader(open(path, encoding="utf-8"))) if path.exists() else []


def _write(path: Path, cols: list, rows: list) -> None:
    import csv
    n = PARTS.get(path.name)
    if not n:
        targets = [(path, rows)]
    else:
        d = parts_dir(path)
        d.mkdir(exist_ok=True)
        split = [[] for _ in range(n)]
        for r in rows:
            split[int(r["cod_aff_form"]) % n].append(r)
        targets = [(d / f"part-{i}.csv", split[i]) for i in range(n)]
        path.unlink(missing_ok=True)   # the single file of before: its rows are now in the parts
    for p, rs in targets:
        with open(p, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            w.writerows(rs)


def order(all_codes: list[str], fiches_etat: Path) -> list[str]:
    """The newest campaign's fiches first (they link the descriptions), the others after, each group in the given order."""
    import csv
    rows = list(csv.DictReader(open(fiches_etat, encoding="utf-8"))) if fiches_etat.exists() else []
    ses = {r["cod_aff_form"]: r.get("session") or "" for r in rows}
    top = max((s for s in ses.values() if s.isdigit()), default=None)
    first = [c for c in all_codes if top is not None and ses.get(c) == top]
    return first + [c for c in all_codes if c not in set(first)]


def misread(tables: dict) -> set[str]:
    """The fiches whose stored rows do not hold: an oad description whose evaluations miss its printed total, or with neither an
    evaluation nor « aucun calcul » (what the reader of 2026-12-18 missed: a single unnumbered qualitative evaluation, the
    « autres séries »)."""
    ev = {}
    for c, rows in tables["evaluations.csv"].items():
        for r in rows:
            ev[(c, r["classe"])] = ev.get((c, r["classe"]), 0.0) + (float(r["coef"]) if r["coef"] else 0.0)
    out = set()
    for c, rows in tables["documents.csv"].items():
        for d in rows:
            if d["format"] != "oad":
                continue
            k = (c, d["classe"])
            if k not in ev and d.get("manuel") != "oui":
                out.add(c)
            elif k in ev and d.get("total") and abs(ev[k] - float(d["total"])) > 0.01:
                out.add(c)
    return out


def harvest(http, all_codes: list[str], out: Path, budget_s: float, pause: float = 1.0, fiches_etat: Path | None = None,
            fetch=None, workers: int = 1, busy=None, sleep=None) -> dict:
    """Read the due fiches. `workers` fiches are read at once (owner, 2026-12-19: « au plus vite »): each worker keeps its
    own pause between two requests and `call`'s back-off on 429/5xx, so the load is at most `workers` requests a second;
    the results are merged here, one fiche at a time, in the order the fiches were due. `busy()` true (a report harvest is
    reading the fiches): the run waits for it to end before its first fiche, and stops starting fiches when one begins.
    A run the site stopped (`arret`) changes nothing for the fiches it could not read: they keep their state and their date,
    so an outage never costs a fiche its reading (2026-12-21: 94 fiches of the 20 December stops had waited a week)."""
    import hashlib
    import time
    from collections import deque
    from concurrent.futures import ThreadPoolExecutor
    from datetime import timedelta
    from rapports_live import fetch_fiche
    fetch = fetch or fetch_fiche
    sleep = sleep or time.sleep
    t0 = time.time()
    out.mkdir(parents=True, exist_ok=True)
    etat = {r["cod_aff_form"]: r for r in _read(out / "etat.csv")}
    for c in all_codes:
        etat.setdefault(c, {"cod_aff_form": c, "status": "todo", "lu_le": "", "n_liens": "", "n_lus": "", "raison": ""})
    tables = {k: {} for k in TABLES}
    for k in TABLES:
        for r in _read(out / k):
            tables[k].setdefault(r["cod_aff_form"], []).append(r)
    old = (datetime.now(timezone.utc) - timedelta(days=RECHECK_DAYS)).strftime("%Y%m%d%H%M%S")
    seq = order(all_codes, fiches_etat) if fiches_etat else list(all_codes)
    # contacts (owner, 2026-12-18): a fiche read while contacts were masked is read again, its contacts kept
    hidden = {c for k in ("libre.csv", "modulations.csv") for c, rows in tables[k].items()
              if any(m in " ".join(str(v) for v in r.values()) for r in rows for m in (FP.MASK_EMAIL, FP.MASK_PHONE))}
    # the reader of 2026-12-19 (READER_FIX): a fiche read before it whose rows do not hold is read again, once
    missed = {c for c in misread(tables) if (etat.get(c) or {}).get("lu_le", "") < READER_FIX}
    night = {c for c, r in etat.items() if r["status"] in ("sans_lien", "failed")
             and any(a <= r["lu_le"] < b for a, b in OUTAGES)}
    due = [c for c in seq if etat[c]["status"] in ("todo", "retry") or c in hidden or c in missed or c in night
           or (etat[c]["status"] in ("sans_lien", "partiel", "failed") and etat[c]["lu_le"] < old)]
    due = [c for c in due if c in missed] + [c for c in due if c not in missed]
    # the fiches already stored failed come last: most are gone from the map, the others wait behind the fiches that answer
    due = [c for c in due if etat[c]["status"] != "failed"] + [c for c in due if etat[c]["status"] == "failed"]
    n = 0

    def save():
        key = lambda c: (len(c), c)  # noqa: E731
        _write(out / "etat.csv", ETAT_COLS, [etat[c] for c in sorted(etat, key=key)])
        for k, cols in TABLES.items():
            _write(out / k, cols, [x for c in sorted(tables[k], key=key) for x in tables[k][c]])

    def read(c):
        """The network and PDF work of one fiche, done in a worker: nothing shared is written here."""
        url, resp = fetch(http, c, pause)
        if url is None or not FICHE_TITLE.search((getattr(resp, "text", "") or "")[:5000]):
            return {"fiche": False}
        found = links(resp.text)
        got = {k: [] for k in TABLES}
        ok, read_cl = 0, set()
        for u in found:
            d = call(http, u, pause=pause)
            if d is None or d.status_code != 200 or not d.content.startswith(b"%PDF"):
                continue
            try:
                parsed = parse(read_pdf(d.content)["text"])
            except Exception:  # noqa: BLE001
                continue
            for k, v in rows_of(c, u, parsed, hashlib.sha256(d.content).hexdigest()[:16]).items():
                got[k] += v
            ok += 1
            read_cl.add(params(u).get("i_cl_cod") or "")
        return {"fiche": True, "found": found, "got": got, "ok": ok, "read_cl": read_cl}

    recent: deque = deque(maxlen=BREAK_N)
    halt = {"site": False, "cede": False}
    before: dict = {}   # the state of each fiche read badly in this run, put back if the site stops the run

    def merge(c, res):
        nonlocal n
        r = etat[c]
        if not res["fiche"] or not res["found"] or not res["ok"]:
            before.setdefault(c, dict(r))
        r["lu_le"] = _now()
        # the breaker hears only the fiches expected to answer with links: one already stored failed or without link that is
        # so again says nothing of the site (21 December: the due list began with 40 fiches gone from the map, and every run
        # stopped on them at once, while the site was answering)
        if heard(r):
            recent.append(not res["fiche"] or not res["found"])
        if len(recent) == BREAK_N and sum(recent) >= BREAK_BAD:
            halt["site"] = True
        if not res["fiche"]:
            r["status"], r["raison"] = ("retry" if r["status"] == "todo" else "failed"), "fiche"
            return
        found, got, ok, read_cl = res["found"], res["got"], res["ok"], res["read_cl"]
        r["n_liens"] = str(len(found))
        if not found:
            # without link only when a later run sees it again (a busy site answers fiche pages without their links)
            again = r["status"] == "retry" and r["raison"] == "sans_lien"
            r["status"], r["raison"], r["n_lus"] = ("sans_lien", "", "0") if again else ("retry", "sans_lien", "0")
            return
        if ok == 0:
            # nothing read: the stored rows (if any) stay
            r["status"], r["raison"], r["n_lus"] = ("retry" if r["status"] == "todo" else "failed"), "documents", "0"
            return
        # a partial reading keeps the classes read before and unreadable now, while the fiche still links them (Codex)
        live_cl = {params(u).get("i_cl_cod") or "" for u in found}
        for k in TABLES:
            tables[k][c] = [x for x in tables[k].get(c, []) if x["classe"] not in read_cl and x["classe"] in live_cl] + got[k]
        r["n_lus"] = str(ok)
        r["status"], r["raison"] = ("ok", "") if ok == len(found) else ("partiel", f"{len(found) - ok} illisible(s)")
        n += 1
        if n % 200 == 0:
            print(f"{n} fiches, {time.time() - t0:.0f} s", flush=True)
            save()

    # a report harvest reading the fiches: wait for its end (within the budget) before the first fiche
    while busy and due and busy() and time.time() - t0 + 60 <= budget_s:
        sleep(60)
    if busy and due and busy():
        halt["cede"] = True
    looked = time.time()
    # a fiche is started only while the budget lasts; the fiches already started are finished and merged in order
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        queue, it = [], iter(due)
        while True:
            if busy and not halt["cede"] and time.time() - looked >= YIELD_EVERY:
                looked = time.time()
                halt["cede"] = bool(busy())
            while len(queue) < max(1, workers) * 2 and not halt["site"] and not halt["cede"] and time.time() - t0 <= budget_s:
                c = next(it, None)
                if c is None:
                    break
                queue.append((c, pool.submit(read, c)))
            if not queue:
                break
            c, fut = queue.pop(0)
            merge(c, fut.result())
    if halt["site"]:
        etat.update(before)
    save()
    by: dict = {}
    for r in etat.values():
        by[r["status"]] = by.get(r["status"], 0) + 1
    res = ({"checked_at": _now(), "lues": n, "total": len(etat), "by_status": by} | ({"arret": "site"} if halt["site"] else {})
           | ({"cede": "rapports"} if halt["cede"] and not halt["site"] else {}))
    (out / "last_run.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


WORKERS = 4   # fiches read at once by the harvest (owner, 2026-12-19: « au plus vite »); each keeps a 1 s pause


def reste(out: Path) -> int:
    """Fiches never read yet or to try again (todo, retry); 0 when the last run read none or stopped for the site (closed,
    refused or answering pages without links): the chain of runs stops instead of looping."""
    last = out / "last_run.json"
    if last.exists():
        lr = json.loads(last.read_text(encoding="utf-8"))
        if lr.get("arret") or (lr.get("lues", 0) == 0 and not lr.get("cede")):   # the site in trouble: the daily start
            return 0                                                              # tries again; a run that gave way goes on
    return sum(1 for r in _read(out / "etat.csv") if r["status"] in ("todo", "retry"))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--reste":
        print(reste(Path(sys.argv[2])))
    elif len(sys.argv) > 2 and sys.argv[1] == "--probe":
        req = Path("data/rapports/request.json")
        named = [str(x) for x in (json.loads(req.read_text()).get("fiches") or [])][:20] if req.exists() else []
        with httpx.Client(follow_redirects=True, timeout=120, headers={"User-Agent": UA}) as http:
            s = probe(http, Path(sys.argv[2]), **({"fiches": named, "per_fiche": 20} if named else {}))
            print(json.dumps(s, ensure_ascii=False)[:4000], flush=True)
    elif len(sys.argv) > 3:
        from rapports_live import codes
        with httpx.Client(follow_redirects=True, timeout=120, headers={"User-Agent": UA}) as http:
            res = harvest(http, codes(sys.argv[1]), Path(sys.argv[2]), float(sys.argv[3]) * 60,
                          fiches_etat=Path(sys.argv[4]) if len(sys.argv) > 4 else None, workers=WORKERS, busy=rapports_busy)
        print(json.dumps(res), flush=True)
    else:
        sys.exit("usage: criteres_classement.py --probe <out dir> | --reste <out dir> | <db> <out dir> <budget min> [fiches etat.csv]")
