"""Write the era sources of backtest T1-p (pre-registration v3, section 2) from the deposited PDFs.

    python scripts/t1_sources.py

Reads « Les métiers en 2022 » (Tableau B), « Les métiers en 2020 » (Dares Analyses n° 022, tableau de synthèse; origin 2012,
pre-registration v8 section 4) and Frey and Osborne (2013, appendix) with pdftotext -layout (poppler), and the BMO 2015
workbook (Pôle emploi, fetched by the data workflow's probe), and writes `data/sources/epoque/metiers2022_tableau_b.csv`,
`data/sources/epoque/frey_osborne_2013.csv` and `data/sources/epoque/bmo2015_metiers.csv` through
`suptracker.robustesse_t1`'s parsers. The CSVs are committed; red team TP3 re-reads the tables independently (pdfplumber,
by column position) and compares.
"""
from __future__ import annotations

import fnmatch
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from suptracker import robustesse_t1 as T

M2022_PDF = "*Les m*tiers en 2022*.pdf"
FO_PDF = "Frey et Osborne 2013*.pdf"


def pdf(pattern: str) -> Path:
    hits = sorted(p for p in T.SOURCES.iterdir() if fnmatch.fnmatch(p.name, pattern))
    if len(hits) != 1:
        raise SystemExit(f"{pattern}: {len(hits)} fichiers")
    return hits[0]


def text(path: Path) -> str:
    return subprocess.run(["pdftotext", "-layout", str(path), "-"], check=True, capture_output=True, text=True).stdout


def main() -> int:
    table = T.table_slice(text(pdf(M2022_PDF)))
    T.M2022_TXT.parent.mkdir(parents=True, exist_ok=True)
    T.M2022_TXT.write_text(table, encoding="utf-8")
    m = T.parse_metiers2022(table)
    T.write_csv(m, T.M2022_FIELDS, T.M2022_CSV)
    fo = T.parse_frey_osborne(text(pdf(FO_PDF)))
    T.write_csv(fo, T.FO_FIELDS, T.FO_CSV)
    bmo = T.parse_bmo2015()
    T.write_csv(bmo, T.BMO_FIELDS, T.BMO_CSV)
    m20txt = T.table_slice_m2020(text(T.M2020_PDF))
    T.M2020_TXT.write_text(m20txt, encoding="utf-8")
    m20 = T.parse_metiers2020(m20txt)
    T.write_csv(m20, T.M2020_FIELDS, T.M2020_CSV)
    print(f"{T.M2022_CSV.name}: {len(m)} lignes ; {T.FO_CSV.name}: {len(fo)} professions ; {T.BMO_CSV.name}: {len(bmo)} métiers ; "
          f"{T.M2020_CSV.name}: {len(m20)} lignes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
