"""Pre-registration v11, section 5: draw the 200 (formation, insertion row) pairs ONCE and write them for the owner.

Reads the warehouse (raw staging included) with `robustesse_socle.inputs`, keeps the covered formations, draws 200 with seed 2027
among the SORTED codes, and writes docs/robustesse/socle-paires.json (the frozen draw) and docs/robustesse/socle-paires.xlsx (the
owner's workbook: « Correct ? » Oui / Non). Refuses to overwrite an existing draw: the draw is made once, never again; its SHA-256
then goes into `robustesse_socle.PAIRES_EMPREINTE` in its own commit.

Run once: python scripts/socle_paires.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

FILIERE = {"Licence": "Licence", "Licence_Las": "L.AS", "BUT": "BUT", "BTS": "BTS", "Ecole d'Ingénieur": "École d'ingénieurs",
           "Ecole de Commerce": "École de commerce"}


def main() -> int:
    import duckdb
    from suptracker import config
    from suptracker import robustesse_socle as S
    out_json, out_xlsx = ROOT / S.PAIRES_JSON, ROOT / S.PAIRES_XLSX
    if out_json.exists():
        print(f"{out_json} exists: the draw is made once (pre-registration v11, section 5)")
        return 1
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    inp = S.inputs(con, {}, ROOT / "data" / "sources")
    if inp is None or S.schema_failures(inp["schemas"]):
        print("inputs missing or schema changed: no draw")
        return 1
    res, det = S.compute(inp)
    cells = det["cellules"]
    covered = [c for c, v in cells.items() if v.get("e1") is not None and inp["forms"][c]["fili"] not in S.HORS_PERIMETRE]
    codes = S.tirage(covered)
    links = dict(con.execute("""SELECT cod_aff_form, any_value(lien_form_psup) FROM core.formation_year WHERE session = ?
                                GROUP BY 1""", [inp["campagne"]]).fetchall())
    pointer = json.loads((ROOT / "data" / "entrepot.json").read_text()) if (ROOT / "data" / "entrepot.json").exists() else {}
    paires = []
    for i, cod in enumerate(codes, 1):
        f, c = inp["forms"][cod], cells[cod]
        lg = c.get("ligne") or {}
        if c["source"] == "inserjeunes":
            row_etab, row_dip, row_id = lg.get("etab"), f"BTS {lg.get('libelle')} ({'voie scolaire' if lg.get('source') == 'lycee' else 'apprentissage'})", lg.get("uai")
        else:
            row_etab, row_dip, row_id = lg.get("uo_lib"), f"{lg.get('type')} — {lg.get('libelle')}", f"Paysage {lg.get('pid')} · UAI {lg.get('uai')}"
        paires.append({"n": i, "cod": cod, "fili": f["fili"], "titre": f.get("titre"), "etab": f.get("etab"), "ville": f.get("ville"),
                       "fiche": links.get(cod), "source": c["source"], "ligne_etab": row_etab, "ligne_diplome": row_dip,
                       "ligne_id": row_id, "promo": c.get("promo"), "h": c.get("h"), "e1": c.get("e1")})
    doc = {"version": S.VERSION, "campagne": inp["campagne"], "graine": S.SEED, "couvertes": len(covered),
           "entrepot": pointer.get("tag"), "paires": paires}
    text = json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    out_json.write_text(text)

    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Paires"
    head = ["N°", "Code Parcoursup", "Filière", "Formation (Parcoursup)", "Établissement (Parcoursup)", "Ville", "Fiche Parcoursup",
            "Source", "Ligne rattachée : établissement", "Ligne rattachée : diplôme", "Ligne rattachée : identifiant", "Promotion",
            "Horizon (mois)", "Emploi stable (%)", "Correct ? (Oui / Non)", "Commentaire"]
    ws.append(head)
    for p in paires:
        ws.append([p["n"], p["cod"], FILIERE.get(p["fili"], p["fili"]), p["titre"], p["etab"], p["ville"], p["fiche"],
                   "InserJeunes" if p["source"] == "inserjeunes" else "InserSup", p["ligne_etab"], p["ligne_diplome"],
                   p["ligne_id"], p["promo"], p["h"], p["e1"], None, None])
    for c in ws[1]:
        c.font = Font(bold=True)
        c.alignment = Alignment(wrap_text=True, vertical="top")
    yellow = PatternFill("solid", fgColor="FFF2CC")
    for r in range(2, len(paires) + 2):
        ws.cell(r, 15).fill = yellow
    dv = DataValidation(type="list", formula1='"Oui,Non"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"O2:O{len(paires) + 1}")
    widths = [5, 12, 14, 40, 34, 16, 30, 12, 34, 44, 30, 11, 9, 10, 14, 30]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    ws.freeze_panes = "C2"
    info = wb.create_sheet("Comment remplir")
    for line in (
        "Vérification des 200 paires (pré-enregistrement 11, section 5).",
        "",
        "Chaque ligne relie une formation Parcoursup à la ligne d'insertion qu'utilise SupCompass (InserSup ou InserJeunes).",
        "Dans la colonne « Correct ? », écrivez Oui si la ligne rattachée est bien le diplôme de cette formation dans son établissement, sinon Non.",
        "Pour une licence : la bonne ligne est celle de son université (« Toute licence générale »).",
        "Un diplôme renommé compte comme exact.",
        "Un autre site du même établissement compte comme exact seulement si InserSup ne publie qu'une ligne pour l'établissement.",
        "Un commentaire est utile pour chaque Non.",
        "",
        "Une fois rempli, déposez le fichier sous data/sources/socle-paires-verifiees.xlsx.",
        f"Critère fixé à l'avance : au moins {S.PAIRES_OK} Oui sur {S.N_PAIRES}.",
    ):
        info.append([line])
    info.column_dimensions["A"].width = 120
    wb.save(out_xlsx)
    import hashlib
    print(f"{len(paires)} pairs among {len(covered)} covered formations; SHA-256 of the draw: {hashlib.sha256(text.encode()).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
