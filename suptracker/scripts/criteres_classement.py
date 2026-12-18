"""Ranking-criteria descriptions of the live Parcoursup fiches (owner, 2026-12-18).

Since the 2027 campaign, each fiche links « le(s) descriptif(s) détaillé(s) des critères de classement utilisés en 2026 », one PDF
per class of candidates (bac général, each techno series, bac pro, …): `telechargerFicheCriteresClassement?g_ea_cod_ges=…&g_ti_cod=…
&c_ja_cod=…&g_fa_typ_fic=…&i_cl_cod=…&i_sp_cod=-1`.

Step 1 (this file, mode `--probe`): fetch a sample of these PDFs from the GitHub runner (the host is blocked in the sandbox) and
keep, for each one, its masked text, its tables and its layout facts, never the PDF itself (public-repository rule: no person's
contacts kept). The reader is written from what the probe shows.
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
    """Masked text per page, masked tables per page, and the layout facts a reader needs."""
    import pdfplumber
    pages, tables = [], []
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        meta = {k: str(v)[:200] for k, v in (pdf.metadata or {}).items() if k in ("Title", "Producer", "Creator", "CreationDate")}
        for i, p in enumerate(pdf.pages):
            pages.append(FP.mask(p.extract_text() or ""))
            for t in p.extract_tables() or []:
                tables.append({"page": i + 1, "rows": [[FP.mask(c) if c else c for c in row] for row in t]})
    return {"n_pages": len(pages), "meta": meta, "text": pages, "tables": tables}


def probe(http, out: Path, pause: float = 1.5, per_fiche: int = 4) -> dict:
    res, urls = [], list(OWNER)
    for cod in FICHES:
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


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--probe":
        with httpx.Client(follow_redirects=True, timeout=120, headers={"User-Agent": UA}) as http:
            s = probe(http, Path(sys.argv[2]))
            print(json.dumps(s, ensure_ascii=False)[:4000], flush=True)
    else:
        sys.exit("usage: criteres_classement.py --probe <out dir>")
