"""Sprint 17: SupCompass can be found by a search engine.

The app is a single page whose views live after a `#`, which search engines do not index: every formation and job
was invisible. This module serves, for each one, a real page at a clean address:

  /formation/<code>   one Parcoursup formation (latest campaign record)
  /metier/<MET.id>    one Onisep job
  /observatoire       the national overviews of `observatoire.build` (owner, 2026-11-20): every table of the app page,
                      readable without the script, the same figures as /api/observatoire

Each page is the normal app shell with, already inside `<main id="view">`, a short server-rendered summary (the same
official figures the app shows, never recomputed) plus a <title>, a meta description, a canonical address, Open Graph
tags and schema.org JSON-LD. When the script loads, the app replaces that summary with the full page, so a visitor
sees the usual app and a crawler sees real content.

Rules (red team G1-G10):
  - official indicators as published (`taux_acces_ens`, admits, places), the same caveat as the app: past campaigns,
    never a chance of admission;
  - every stored string is escaped in HTML, in attributes and in JSON-LD (`</` cannot close the script);
  - only formations of the latest campaign and jobs are listed in the sitemap and indexable; an older formation page
    is served with `noindex` (it no longer recruits under that code);
  - a preview deployment is never indexed (`noindex` on every page, `Disallow: /` in robots.txt);
  - the site says it is independent: not affiliated with Parcoursup or the ministry.
"""
from __future__ import annotations

import html
import json
import os
import re
import unicodedata

import duckdb

from . import carte_suivie as CSV
from . import calendrier as CALR
from . import config
from . import taux_bas
from .search import LPS_REMPLACE

SITE = "SupCompass"
TAGLINE = "Les chiffres officiels de l'orientation post-bac, expliqués"     # sprint Q1 (owner, 2026-11-13); legal.TAGLINE
INDEPENDENT = "SupCompass est un site indépendant, non affilié à Parcoursup ni au ministère de l'Enseignement supérieur."
CAVEAT = "Des résultats des campagnes passées, pas des chances d'admission."
ROBOTS_OFF = ("/api/search", "/api/voeux", "/api/e", "/api/stats", "/api/contact")
COD = re.compile(r"^\d{1,9}$")
MAX_RELATED = 12
# Parcoursup's official page on the LPS (its canonical address; app.js LPS_URL)
LPS_URL = "https://www.parcoursup.gouv.fr/trouver-une-formation/zoom-sur-des-formations-en-sante-lps-et-ifsi/comment-acceder-aux-etudes-de-5689"



def _acad_de(a) -> str:
    """« de Lyon », « d'Amiens » (audit 8 ninth pass: « académie de Amiens »), escaped; twin of diplomes.acad_de."""
    a = str(a or "")
    return f"d’{esc(a)}" if re.match(r"[AEIOUYÀÂÉÈÊÎÔ]", a, re.I) else f"de {esc(a)}"



def _academie(a, url: str | None) -> str:
    """« académie de Lille », a link to its page when it has one (academies.url_de, set by the caller)."""
    nom = f"académie {_acad_de(a)}"
    return f'<a href="{esc(url)}">{nom}</a>' if url else nom


def _pl(n, one: str, many: str) -> str:
    """audit 8: « 1 094 formations », « 1 voie », never a plural in brackets."""
    return one if (n or 0) <= 1 else many


def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def num(x) -> str:
    """French thousands separator (narrow no-break space) as the app's toLocaleString."""
    if x is None:
        return "—"
    if isinstance(x, float) and x.is_integer():
        x = int(x)
    if isinstance(x, int):
        return f"{x:,}".replace(",", " ")
    return f"{x:.1f}".replace(".", ",")


def pct(x) -> str:
    return "—" if x is None else f"{num(round(x) if abs(x - round(x)) < 1e-9 else x)} %"


def json_ld(obj: dict) -> str:
    """JSON for a <script> block: '<', '>' and '&' escaped so a stored string can never close the script."""
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return s.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def is_preview() -> bool:
    return os.environ.get("VERCEL_ENV") == "preview"


def base_url(host: str | None, scheme: str = "https") -> str:
    """Canonical origin: the production domain Vercel declares, else the host that asked."""
    prod = os.environ.get("VERCEL_PROJECT_PRODUCTION_URL")
    if prod:
        return "https://" + prod.strip().rstrip("/").removeprefix("https://").removeprefix("http://")
    host = (host or "localhost").split(",")[0].strip()
    if not re.fullmatch(r"[A-Za-z0-9.\-]+(:\d{1,5})?", host):
        host = "localhost"
    return f"{scheme}://{host}"


# ------------------------------------------------------------------------- data
def latest_session(con) -> int:
    return con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]


def formation(con, cod: str) -> dict | None:
    """The latest record of one formation, with the jobs of its Onisep sheet and related formations."""
    if not COD.match(cod or ""):
        return None
    cur = con.execute("""SELECT session, cod_aff_form, g_ea_lib_vx, lib_for_voe_ins, fil_lib_voe_acc, lib_comp_voe_ins, detail_forma, fili,
                                ville_etab, acad_mies, contrat_etab, select_form, taux_acces_ens, acc_tot, capa_fin, nb_voe_pp, nb_cla_pc, prop_tot
                         FROM core.formation_year WHERE cod_aff_form = ? ORDER BY session DESC LIMIT 1""", [cod])
    r = cur.fetchone()
    if r is None:
        return None
    rec = dict(zip([d[0] for d in cur.description], r))
    for k in ("g_ea_lib_vx", "lib_for_voe_ins", "fil_lib_voe_acc", "lib_comp_voe_ins", "detail_forma", "ville_etab"):   # PR T9: display only,
        if isinstance(rec.get(k), str):                                                               # double spaces dropped
            rec[k] = tidy(rec[k])
    last = latest_session(con)
    rec["admis"] = dict(zip(ADMIS_COLS, con.execute(f"""SELECT {", ".join(ADMIS_COLS)} FROM core.formation_year
                                                         WHERE cod_aff_form = ? AND session = ?""", [cod, rec["session"]]).fetchone()))
    rec["rapport"] = rapport_of(con, cod, rec["session"])
    # audit 8 eighth pass (Mme Martin): the rate per bac the formation's Parcoursup fiche publishes (the app's « Taux d'accès de ce
    # bac »), read by the same function as /api/formation (profil_officiel.route), on the page of that campaign only
    rec["fiche_profil"] = fiche_profil_of(con, cod, rec["session"])
    # audit 11, PR 8: the next campaign's figures (the app's own functions), beside the ministry's: the search pages were a year behind
    from . import profil_officiel as PO
    from . import rapports as RP
    # sprint 12.4: also for a formation back on Parcoursup after a year the ministry did not publish (its last official rate is older)
    rec["suivant"] = RP.taux_suivants(con, [cod]).get(cod)
    rec["fiche_suivante"] = PO.suivante(con, cod, rec["session"])
    # owner, 2026-12-22: a formation off the newest Parcoursup map says so on the page a search engine opens too, in the owner's words
    suivi = CSV.etat(con)
    # sprint 12.4: also one back after a year without ministry figures, then off the newest map (retirees holds the latest campaign's only)
    parti = rec["suivant"] is not None and rec["session"] != last and CSV.dans(con, cod, suivi) is False and not CSV.pas_encore(con, cod, suivi)
    rec["retiree"] = suivi["session"] if suivi["actif"] and (parti or cod in CSV.retirees(con, suivi)) else None
    from . import academies as ACA
    from . import nouvelle as NV
    rec["academie_url"] = ACA.url_de(con, rec["acad_mies"])
    # audit 11, PR 8: a formation no one can ask for leaves the results; one back on the newest map after a year without figures stays
    rec["indexable"] = (rec["session"] == last or cod in NV.par_code(con)) and not rec["retiree"]
    rec["metiers"] = []
    has = {t for (t,) in con.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'core'").fetchall()}
    rec["nom_long"] = None
    if "cartographie" in has:
        row_c = con.execute(
            "SELECT nom_long FROM core.cartographie WHERE cod_aff_form = ? ORDER BY carto_session DESC LIMIT 1",
            [cod],
        ).fetchone()
        if row_c and isinstance(row_c[0], str):
            rec["nom_long"] = tidy(row_c[0])
    if {"onisep_link", "onisep_formation_metier", "onisep_metier"} <= has:
        rec["metiers"] = [dict(id=i, nom=n) for i, n in con.execute(
            """SELECT DISTINCT m.met_id, m.nom FROM core.onisep_link l JOIN core.onisep_formation_metier fm USING (for_id)
               JOIN core.onisep_metier m USING (met_id) WHERE l.cod_aff_form = ? AND l.session = ? ORDER BY m.nom, m.met_id LIMIT 30""",
            [cod, rec["session"]]).fetchall()]
    t = lambda x: tidy(x) if isinstance(x, str) else x  # noqa: E731
    rec["related"] = [dict(cod=c, etab=t(e), ville=t(v), label=t(lb)) for c, e, v, lb in con.execute(
        """SELECT cod_aff_form, g_ea_lib_vx, ville_etab, lib_for_voe_ins FROM core.formation_year
           WHERE session = ? AND fil_lib_voe_acc = ? AND acad_mies = ? AND cod_aff_form <> ?
           ORDER BY ville_etab, g_ea_lib_vx, cod_aff_form LIMIT ?""",
        [last, rec["fil_lib_voe_acc"], rec["acad_mies"], cod, MAX_RELATED]).fetchall()]
    rec["titre_niveau"] = titre_niveau(con, rec)
    from . import diplomes
    rec["diplomes"] = diplomes.for_formation(con, cod) if rec["session"] == last else []
    return rec


# PR T9 (owner, 2026-12-03): what Google reads also carries the formation's own report and who its admits are
ADMIS_COLS = ("acc_neobac", "pct_bg", "pct_bt", "pct_bp", "pct_sansmention", "pct_ab", "pct_b", "pct_tb", "pct_tbf")
BAC_NAMES = {"bg": "Bac général", "bt": "Bac technologique", "bp": "Bac professionnel"}
BAC_COLUMN = {"bg": "Paire de spécialités", "bt": "Série et spécialités", "bp": "Spécialité"}
RP_CAVEAT = ("Taux d'accès : part des candidats ayant confirmé ce vœu qui ont été classés assez haut pour recevoir une proposition en "
             "phase principale, calculée à partir des effectifs publiés dans le rapport. Seuls y figurent les candidats scolarisés en "
             "terminale en France. Ce sont des résultats passés, pas des chances d'admission.")


def tidy(s: str) -> str:
    return " ".join(s.split())


def rp_label(x) -> str:
    """Twin of app.js `rpLabel`: the report's own words, « Autres doublettes » and STMG's « Msgn/ X » said plainly (display only)."""
    s = str("" if x is None else x).replace("''", "'")
    # the report's own bucket label, written t{2} so that red team LA1 (no jargon in printed strings) does not read a pattern as text
    s = re.sub(r"(?i)^Autres doublet{2}es$", "Autres paires de spécialités", s)
    s = re.sub(r"Msgn/\s*([^&·]+?)(?=\s*(?:&|·|$))", r"Management (\1)", s)
    if "&" not in s:
        return s
    # audit 7: each side of a pair line by its short name (the same table as app.js rpLabel, red team RT4)
    def key(p: str) -> str:
        p = "".join(c for c in unicodedata.normalize("NFD", p) if not unicodedata.combining(c)).lower()
        return re.sub(r"[^a-z0-9]+", " ", re.sub(r"\bspecialite\b", "", p)).strip()
    out = []
    for p in s.split("&"):
        t = p.strip()
        out.append(RP_SHORT.get(key(t)) or re.sub(r"(\S)- ", r"\1-", re.sub(r"\s+Spécialité$", "", t)))
    return " + ".join(out)


# audit 7: the 12 specialties' report spellings (journey.SPECIALTIES, folded) -> the short names the profile prints (SPECIALTY_SHORT)
RP_SHORT = {
    "mathematiques": "Mathématiques", "physique chimie": "Physique-Chimie", "sciences de la vie et de la terre": "SVT",
    "sciences economiques et sociales": "SES", "histoire geographie geopolitique et sciences politiques": "HGGSP",
    "langues litteratures et cultures etrangeres et regionales": "LLCER", "humanites litterature et philosophie": "HLP",
    "numerique et sciences informatiques": "NSI", "sciences de l ingenieur et sciences physiques": "Sciences de l'ingénieur",
    "litterature et langues et cultures de l antiquite": "LLCA", "education physique pratiques et culture sportives": "EPPCS",
    "biologie ecologie": "Biologie-écologie",
}


def fiche_profil_of(con, cod: str, session: int) -> dict | None:
    """Per bac route, the published fiche rate (profil_officiel.route: usable rows only); None when the fiche gives none."""
    from . import profil_officiel as PO
    try:
        out = {b: PO.route(con, [cod], b, session).get(cod) for b in PO.BACS}
    except duckdb.OutOfMemoryException:
        raise
    except Exception:                                    # a warehouse without the fiche tables: the page reads as before
        return None
    return out if any(out.values()) else None


def fiche_html(r: dict) -> str:
    """The rate per bac as the formation's Parcoursup fiche publishes it, the same figure as the app's formation page."""
    fp = r.get("fiche_profil") or {}
    items = [(BAC_NAMES[b], fp[b]) for b in ("bg", "bt", "bp") if fp.get(b)]
    if not items:
        return ""
    annee = items[0][1].get("annee")
    li = "".join(f'<li>{esc(n)} : {esc(pct(x["taux"]))} ({esc(num(x["candidats"]))} candidats)</li>' for n, x in items)
    return (f'<section class="card"><h2>Taux d’accès par bac · fiche Parcoursup {esc(annee)}</h2>'
            f'<p class="small">Part des lycéens de terminale de chaque bac classés assez haut pour recevoir une proposition, phase '
            f'principale, telle que la fiche Parcoursup la publie :</p><ul class="small">{li}</ul><p class="muted small">{CAVEAT}</p></section>')


def suivant_peu(sv: dict) -> str:
    """The app's own words (app.js suivPeu) beside a rate read on fewer than 20 candidates."""
    n = sv.get("peu")
    return f" · {n} candidat{'s' if n > 1 else ''} seulement : chiffre fragile" if n else ""


def calcul_change(r: dict) -> int | None:
    """The first campaign of the new calculation when the page shows a rate of each side of it (config.RUPTURES: 2024 beside 2026), else None."""
    if r.get("taux_acces_ens") is None:
        return None
    return next((y for y in config.RUPTURES["taux_acces_ens"] if r["session"] < y <= annee_taux(r)), None)


def autre_calcul_html(r: dict) -> str:
    """Sprint 12.4: two rates side by side that are not calculated alike, said in the app's words (deuxCalculs)."""
    a, b, depuis = r["session"], annee_taux(r), calcul_change(r)
    if depuis is None:
        return ""
    return f"<p class=\"small\">À partir de {esc(depuis)}, le taux d'accès n'est plus calculé comme avant : ne comparez pas le taux de {esc(b)} à celui de {esc(a)}.</p>"


def fiche_suivante_html(r: dict) -> str:
    """Audit 11, PR 8: the next campaign's figures per bac, quoted as the fiche prints them (rule 6): under two proposals it gives counts
    and no rate, so does the page."""
    fs = r.get("fiche_suivante")
    if not fs:
        return ""
    def ligne(b, x):
        n = f"{esc(num(x['candidats']))} candidat{'s' if x['candidats'] > 1 else ''}"
        t = "aucune proposition" if x["propositions"] == 0 else "une seule proposition" if x["propositions"] == 1 else esc(pct(x["taux"])) if x["taux"] is not None else "taux non publié"
        petit = " · moins de 20 candidats : chiffre fragile" if x["candidats"] < 20 else ""      # the app's words (FS_SEUIL)
        return f"<li>{esc(BAC_NAMES[b])} : {t} ({n}){petit}</li>"
    li = "".join(ligne(b, fs["bacs"][b]) for b in ("bg", "bt", "bp") if b in fs["bacs"])
    return (f'<section class="card"><h2>Campagne {esc(fs["annee"])} · fiche Parcoursup</h2>'
            f'<p class="small">Taux d’accès des lycéens de terminale de chaque bac, tel que la fiche Parcoursup le publie :</p>'
            f'<ul class="small">{li}</ul><p class="muted small">{CAVEAT}</p></section>') if li else ""


def lps_lien(r: dict) -> str:
    return '<p class="small"><a href="/lps">Toutes les Licences Portail Santé (LPS), par académie</a></p>' if r.get("fili") in ("PASS", "Licence_Las") else ""


def diplome_liens(r: dict) -> str:
    """The formation's diploma page(s): every formation of the same diploma, compared."""
    return "".join(f' · <a href="{esc(x["url"])}">{esc(x["nom"])} partout en France</a>' for x in r.get("diplomes") or [])


def rapport_of(con, cod: str, session: int) -> dict | None:
    """The formation's own report of the PAGE's campaign, cross-checked only (`recoupe`): the same block as /api/formation."""
    from . import rapports
    rp = rapports.for_formation(con, cod, session, textes=False)
    return rp if rp and rp["session"] == session and rp["recoupe"] else None


def sitemap_entries(con) -> list[str]:
    """Paths to index: every formation of the latest campaign, every job."""
    last = latest_session(con)
    gone = set(CSV.retirees(con))                          # owner, 2026-12-22: off the newest map, out of the sitemap
    paths = [f"/formation/{c}" for (c,) in con.execute(
        "SELECT DISTINCT cod_aff_form FROM core.formation_year WHERE session = ? ORDER BY 1", [last]).fetchall() if c not in gone]
    has = con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'core' AND table_name = 'onisep_metier'").fetchone()[0]
    if has:
        paths += [f"/metier/{m}" for (m,) in con.execute("SELECT met_id FROM core.onisep_metier ORDER BY 1").fetchall()]
    from . import academies                               # sprint 10: one page per académie, and their list
    from . import legal                                   # sprint Q1: the trust and compliance pages are indexable too
    from . import diplomes                                # owner, 2026-12-05: one page per diploma (two formations or more)
    from . import lps
    from . import nouvelle
    neuves = sorted(nouvelle.par_code(con))                 # audit 11, PR 8: the new formations of the newest map, and the LPS page
    return ["/"] + paths + [f"/formation/{c}" for c in neuves] + (["/lps"] if lps.lignes(con) else []) + [f"/{s}" for s in legal.SLUGS] + ["/observatoire", "/kit"] + [f"/{s}" for s in SEASONAL_PAGES] + diplomes.sitemap_paths(con) + academies.sitemap_paths(con)   # /kit: PR T9; seasonal: P0-10


# ------------------------------------------------------------------------- observatoire (owner, 2026-11-20)
OBS_NOTE = ("Calcul SupCompass sur les effectifs publiés par le ministère (SIES), additionnés par type de formation. "
            "Des résultats des campagnes passées, pas des chances d'admission.")


def _obs_table(caption: str, heads: list[str], rows: list[list[str]]) -> str:
    """A stacked table (every figure cell labelled): the server twin of the app's tables."""
    head = "".join(f'<th{" class=\"num\"" if i else ""}>{esc(h)}</th>' for i, h in enumerate(heads))
    body = "".join("<tr>" + "".join(f'<td{" class=\"num\"" if i else ""} data-label="{esc(heads[i])}">{v}</td>'
                                    for i, v in enumerate(r)) + "</tr>" for r in rows)
    return f'<div class="scroll"><table class="stack"><caption class="sr-only">{esc(caption)}</caption><tr class="stack-head">{head}</tr>{body}</table></div>'


def _arrow(a, b, f) -> str:
    return f"{esc(f(a))} → {esc(f(b))}"


def _obs_cut(serie: list[dict]) -> int | None:
    """Sprint A3: the index of the first campaign whose official access rate is calculated otherwise than the one before."""
    return next((i for i in range(1, len(serie))
                 if not config.meme_calcul("taux_acces_ens", serie[i - 1]["session"], serie[i]["session"])), None)


def _obs_taux(serie: list[dict]) -> str:
    """The median access rate of a type over the campaigns: never an arrow across a change of calculation (twin of the page)."""
    cut = _obs_cut(serie)
    if cut is None:
        return _arrow(serie[0]["taux_median"], serie[-1]["taux_median"], pct)
    return (f"{esc(pct(serie[-1]['taux_median']))} en {esc(serie[-1]['session'])} (avant, autre calcul : "
            f"{_arrow(serie[0]['taux_median'], serie[cut - 1]['taux_median'], pct)})")


def observatoire_title(d: dict) -> str:
    return f"Observatoire des formations post-bac {d['sessions'][0]}–{d['session']} : vœux par place, admis, filles et garçons | {SITE}"


def observatoire_description(d: dict) -> str:
    s = (f"Vœux par place et taux d'accès par type de formation de {d['sessions'][0]} à {d['session']}, demande par académie, "
         "admis restés dans leur académie, filles et garçons, bacs techno et pro, mentions des admis : chiffres officiels du SIES. "
         "Ce ne sont pas des chances d'admission.")
    return s if len(s) <= 300 else s[:299].rstrip() + "…"


def observatoire_body(d: dict) -> str:
    first, last, tous = d["sessions"][0], d["session"], d["tous"]
    t = [[esc(x["diplome"]), _arrow(x["serie"][0]["formations"], x["serie"][-1]["formations"], num),
          _arrow(x["serie"][0]["voeux_par_place"], x["serie"][-1]["voeux_par_place"], num),
          _obs_taux(x["serie"])] for x in d["tendances"]]
    cut = next((c for c in (_obs_cut(x["serie"]) for x in d["tendances"]) if c is not None), None)
    rupt = (f" À partir de {esc(d['tendances'][0]['serie'][cut]['session'])}, le taux d'accès n'est plus calculé comme avant : "
            "ses chiffres ne se comparent pas à ceux des campagnes précédentes.") if cut is not None else ""
    lab = {a["cle"]: a["academie"] for a in d["academies"]}
    dem = sorted(((k, v) for k, v in d["demande"].get(tous, {}).items() if v["voeux_par_place"] is not None),
                 key=lambda kv: (-kv[1]["voeux_par_place"], lab.get(kv[0], kv[0])))
    a = [[esc(lab.get(k, k)), esc(num(v["voeux_par_place"])), esc(num(v["voeux"])), esc(num(v["places"]))] for k, v in dem]
    p = [[esc(x["diplome"]), esc(pct(x["part_meme_academie"])), esc(num(x["admis_neobac"]))]
         for x in d["proximite"] if x["part_meme_academie"] is not None and x["diplome"] != tous]
    f = [[esc(x["diplome"]), esc(pct(x["part_admis"])), esc(pct(x["part_voeux"]))]
         for x in d.get("filles", []) if x["part_admis"] is not None and x["diplome"] != tous]
    b = [[esc(x["diplome"]), esc(pct(x["part_general"])), esc(pct(x["part_techno"])), esc(pct(x["part_pro"]))]
         for x in d.get("bacs", []) if x["part_general"] is not None and x["diplome"] != tous]
    m = [[esc(x["diplome"]), _arrow(x["avant"]["tb_plus"], x["lecture"]["tb_plus"], pct) if x["avant"]["tb_plus"] is not None
          else esc(pct(x["lecture"]["tb_plus"]))] for x in d.get("mentions", []) if x["lecture"] and x["diplome"] != tous]
    sec = lambda h, intro, table, note="": (f'<section class="card"><h2>{h}</h2><p>{intro}</p>{table}'   # noqa: E731
                                           f'{f"<p class=\"muted small\">{note}</p>" if note else ""}</section>')
    return f"""<article class="seo" data-seo="observatoire">
<section class="hero obs-hero"><h1>Observatoire des formations</h1>
<p>Six regards sur toutes les formations de Parcoursup, à partir des chiffres publiés par le ministère (SIES) pour les campagnes {esc(first)} à {esc(last)}.</p>
<p class="small">{esc(CAVEAT)} <a href="/#/observatoire">Voir les graphiques et la carte</a></p></section>
{sec(f"Les vœux par place, de {esc(first)} à {esc(last)}", "Vœux de la phase principale divisés par les places, et taux d'accès officiel médian, par type de formation. Le concours commun à sept Sciences Po (huit sites), qui publie une seule liste de candidats, est compté une seule fois. Les autres concours communs (écoles d'ingénieurs, de commerce, vétérinaires) sont comptés dans chaque école.",
     _obs_table("Vœux par place et taux d'accès médian par type de formation", ["Type de formation", "Formations", "Vœux par place", "Taux d'accès médian"], t),
     "Ce sont des vœux, pas des personnes : chaque candidat fait plusieurs vœux. " + esc(d.get("prudence", "")) + rupt)}
{sec(f"Où la demande est la plus forte ({esc(last)})", "Vœux par place de toutes les formations de chaque académie.",
     _obs_table("Vœux par place par académie", ["Académie", "Vœux par place", "Vœux", "Places"], a),
     f"Pas de chiffre sous {esc(num(d['seuils']['academie_formations']))} formations ou {esc(num(d['seuils']['academie_places']))} places.")}
{sec(f"Rester près de chez soi ou partir loin ({esc(last)})", "Part des admis nouveaux bacheliers venus de l'académie de leur formation.",
     _obs_table("Admis venus de la même académie", ["Type de formation", "Même académie", "Admis nouveaux bacheliers"], p),
     "Cette part n'est publiée que pour les nouveaux bacheliers.")}
{sec(f"Filles et garçons ({esc(last)})", "Part de filles parmi les admis, et parmi les vœux.",
     _obs_table("Part de filles", ["Type de formation", "Parmi les admis", "Parmi les vœux"], f), "Des vœux, pas des personnes.")}
{sec(f"Bac général, techno ou pro ({esc(last)})", "Le bac des admis nouveaux bacheliers. Une part faible veut dire « rare », jamais « fermé ».",
     _obs_table("Bac des admis", ["Type de formation", "Bac général", "Bac techno", "Bac pro"], b))}
{sec(f"Les mentions au bac des admis ({esc(d.get('mentions_avant', first))} → {esc(last)})",
     "Part des admis nouveaux bacheliers avec « très bien » ou « très bien avec félicitations ».",
     _obs_table("Mentions très bien ou plus", ["Type de formation", "Très bien ou plus"], m),
     "Ce sont les admis passés : ni le niveau demandé ni vos chances.")}
<p class="muted small">{esc(OBS_NOTE)}</p>
</article>"""


def observatoire_ld(d: dict, url: str, source_url: str) -> dict:
    return {"@context": "https://schema.org", "@type": "Dataset", "name": f"Observatoire des formations post-bac {d['sessions'][0]}–{d['session']}",
            "description": observatoire_description(d), "url": url, "isAccessibleForFree": True, "inLanguage": "fr",
            "temporalCoverage": f"{d['sessions'][0]}/{d['session']}", "spatialCoverage": "France",
            "creator": {"@type": "Organization", "name": SITE}, "isBasedOn": source_url}


# ------------------------------------------------------------------------- rendering
# sprint A4 (owner, 2026-12-06): the link preview image of every page (WhatsApp, SMS, réseaux): one 1200 x 630 picture drawn by
# scripts/og_image.js, at an ABSOLUTE address on the page's own canonical origin, its file digest as a cache key
OG_IMAGE = "/static/og.png"
OG_ALT = "SupCompass : les chiffres officiels de Parcoursup, expliqués simplement"


def _og_version() -> str:
    import hashlib
    from pathlib import Path
    f = Path(__file__).resolve().parent / "static" / "og.png"
    return hashlib.sha256(f.read_bytes()).hexdigest()[:12] if f.exists() else ""


OG_V = _og_version()


def og_image_url(canonical: str) -> str:
    """The image's absolute address on the canonical page's own origin (scheme + host), never another host."""
    m = re.match(r"^(https?://[^/?#]+)", canonical or "")
    return f"{m.group(1) if m else ''}{OG_IMAGE}" + (f"?v={OG_V}" if OG_V else "")


def head_tags(title: str, description: str, canonical: str, indexable: bool, ld: dict | None) -> str:
    robots = "index, follow" if indexable and not is_preview() else "noindex, follow"
    out = [f"<title>{esc(title)}</title>",
           f'<meta name="description" content="{esc(description)}">',
           f'<link rel="canonical" href="{esc(canonical)}">',
           f'<meta name="robots" content="{robots}">',
           f'<meta property="og:site_name" content="{SITE}">',
           f'<meta property="og:title" content="{esc(title)}">',
           f'<meta property="og:description" content="{esc(description)}">',
           f'<meta property="og:url" content="{esc(canonical)}">',
           '<meta property="og:locale" content="fr_FR">', '<meta property="og:type" content="website">',
           f'<meta property="og:image" content="{esc(og_image_url(canonical))}">',
           '<meta property="og:image:width" content="1200">', '<meta property="og:image:height" content="630">',
           '<meta property="og:image:type" content="image/png">', f'<meta property="og:image:alt" content="{esc(OG_ALT)}">',
           '<meta name="twitter:card" content="summary_large_image">']
    if ld:
        out.append(f'<script type="application/ld+json">{json_ld(ld)}</script>')
    return "\n".join(out)


# sprint A1 (audit of 2026-12-05): the ministry names a licence and its « accès santé » twin (L.AS) alike; the page says which
LAS = "L.AS · option accès santé"


def las(r: dict) -> str:
    return LAS if r.get("fili") == "Licence_Las" else ""


def formation_detail(r: dict) -> str:
    """Disambiguating option/track suffix (e.g. PASS option Philosophie vs Sociologie) not already in the title."""
    base = tidy(r.get("lib_for_voe_ins") or r.get("fil_lib_voe_acc") or "")
    low = base.lower()
    nom_long = tidy(r.get("nom_long") or "")
    if nom_long and nom_long.lower() != low:
        if nom_long.lower().startswith(low):
            suffix = nom_long[len(base):].lstrip(" -–—·/:")
            if suffix:
                return suffix
        elif low and low not in nom_long.lower():
            return nom_long
    det = tidy(r.get("detail_forma") or "")
    if det and det.lower() not in low and det.lower() not in (r.get("g_ea_lib_vx") or "").lower():
        return det
    return ""


PASS_LIB = "Licence - Parcours d'Accès Spécifique Santé (PASS)"
# found by the school's name, never by the diploma's (« Formation d'ingénieur Bac + 5 - Bac général » is 500 formations)
PAR_ECOLE = ("Ecole d'Ingénieur", "Ecole de Commerce")


def ville_courte(v) -> str:
    return re.sub(r"\s+Arrondissement\b", "", tidy(v or ""))


def nom_court(r: dict) -> str:
    """The formation as a student types it: « BUT Informatique », « PASS », « L.AS Portail Droit »: the ministry's words, the type joined."""
    s = tidy(r.get("lib_for_voe_ins") or r.get("fil_lib_voe_acc") or "")
    if r.get("fili") == "PASS" and s.startswith(PASS_LIB):
        return ("PASS" + s[len(PASS_LIB):]).strip()
    if las(r):
        return "L.AS " + re.sub(r"^Licence - ", "", s)
    if r.get("fili") in PAR_ECOLE:
        return tidy(r.get("g_ea_lib_vx") or "") + " - " + re.sub(r"^Formation d(?:'|es )", "", s)
    return joli(s)


def joli(s: str) -> str:
    """« BTS - Services - X » -> « BTS X », « Licence - X - Parcours X (LEA) » -> « Licence X (LEA) »: nothing added, nothing renamed."""
    s = re.sub(r"^BTS - (?:Services|Production) - ", "BTS - ", tidy(s))
    s = re.sub(r"^Licence Portail Santé - ", "Licence Portail Santé (LPS) ", s)
    s = re.sub(r"\b([^-/]{4,}?) - [Pp]arcours \1(?!\w)", r"\1", s)
    return re.sub(r"^([^-]{2,12}?) - ", r"\1 ", s)


def titre_debut(r: dict, niveau: int) -> str:
    """What tells the formation: 0 the name and the town, 1 the establishment too, 2 its option, 3 its number."""
    s, ecole = nom_court(r), r.get("fili") in PAR_ECOLE
    extra = formation_detail(r) if niveau >= 2 else ""
    s += f" - {extra}" if extra else ""
    s += f" à {ville_courte(r['ville_etab'])}" if r.get("ville_etab") else ""
    s += f" ({tidy(r['g_ea_lib_vx'])})" if niveau >= 1 and not ecole and r.get("g_ea_lib_vx") else ""
    return s + (f", n° {r['cod_aff_form']}" if niveau >= 3 else "")


def titre_niveau(con, rec: dict) -> int:
    """The shortest beginning no other formation of the town shares (Google cuts a title at about 60 characters)."""
    cols = ("cod_aff_form", "g_ea_lib_vx", "lib_for_voe_ins", "fil_lib_voe_acc", "detail_forma", "fili", "ville_etab")
    rows = [dict(zip(cols, r)) for r in con.execute(f"""SELECT {", ".join(cols)} FROM core.formation_year WHERE session = ? AND ville_etab = (SELECT ville_etab
        FROM core.formation_year WHERE session = ? AND cod_aff_form = ?) AND cod_aff_form <> ?""",
        [rec["session"], rec["session"], rec["cod_aff_form"], rec["cod_aff_form"]]).fetchall()]
    autres = [x for x in rows if titre_debut(x, 0).lower() == titre_debut(rec, 0).lower()]
    if not autres:
        return 0
    if all(titre_debut(x, 1).lower() != titre_debut(rec, 1).lower() for x in autres):
        return 1
    longs = {}
    if con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'core' AND table_name = 'cartographie'").fetchone()[0]:
        longs = dict(con.execute("""SELECT cod_aff_form, arg_max(nom_long, carto_session) FROM core.cartographie WHERE list_contains(?, cod_aff_form)
            GROUP BY 1""", [[x["cod_aff_form"] for x in autres]]).fetchall())
    moi = titre_debut(rec, 2).lower()
    return 2 if all(titre_debut({**x, "nom_long": longs.get(x["cod_aff_form"])}, 2).lower() != moi for x in autres) else 3


def annee_taux(r: dict) -> int:
    """The newest campaign whose all-candidates rate the page shows."""
    return r["suivant"]["session"] if r.get("suivant") else r["session"]


def formation_title(r: dict) -> str:
    fin = f"absente de la carte Parcoursup {r['retiree']}" if r.get("retiree") else f"taux d'accès {annee_taux(r)}"
    return f"{titre_debut(r, r.get('titre_niveau', 2))} : {fin} | {SITE}"


def formation_description(r: dict) -> str:
    """The official figures and the caveat first (a search engine shows about 160 characters), the full label after."""
    places = f" pour {num(r['capa_fin'])} places" if r.get("capa_fin") is not None else ""
    rate = f"taux d'accès {r['session']} de {pct(r['taux_acces_ens'])} (indicateur officiel{', ancien calcul' if calcul_change(r) else ''})" if r.get("taux_acces_ens") is not None \
        else f"taux d'accès {r['session']} non publié"
    if r.get("suivant"):
        peu = suivant_peu(r["suivant"]).removeprefix(" · ")
        rate = f"taux d'accès {r['suivant']['session']} : {pct(r['suivant']['taux'])}{f' ({peu})' if peu else ''} ; {rate}"
    s = (f"{r['g_ea_lib_vx']} ({r['ville_etab']}) : {rate}, {num(r['acc_tot'])} admis{places}. Ce ne sont pas des chances d'admission. "
         f"{r['lib_for_voe_ins']}.")
    return s if len(s) <= 300 else s[:299].rstrip() + "…"


def retiree_html(r: dict) -> str:
    """The app's sentence (RETIREE_TXT) on the server page of a formation off the newest map; PASS and L.AS name what replaces them, and
    nothing beside it that doubts it (owner, 31 December 2026)."""
    if not r.get("retiree"):
        return ""
    if r.get("fili") in ("PASS", "Licence_Las"):
        return (f'<p class="warn">Absente de la carte des formations Parcoursup {esc(r["retiree"])}. {esc(LPS_REMPLACE)} '
                f'<a href="{LPS_URL}">Ce qu\'en dit Parcoursup</a>. Demandez à votre université comment entrer dans ces études.</p>')
    return (f'<p class="warn">Absente de la carte des formations Parcoursup {esc(r["retiree"])} : à vérifier. Elle a pu fermer, changer de nom ou être '
            f"réorganisée. Demandez à l'établissement si elle est toujours proposée.</p>")


def taux_bas_html(r: dict) -> str:
    """The app's sentence when the ministry's own counts contradict the published rate (taux_bas.py)."""
    texte = taux_bas.avis(r)
    return f'<p class="warn">{esc(texte)}</p>' if texte else ""


def formation_body(r: dict) -> str:
    tile = lambda label, value, note: (f'<div class="sum-tile"><span class="sum-label">{label}</span>'
                                       f'<span class="sum-value">{value}</span><span class="sum-note">{note}</span></div>')
    places = f"pour {esc(num(r['capa_fin']))} places" if r.get("capa_fin") is not None else "places non publiées"
    jobs = "".join(f'<li><a href="/metier/{esc(m["id"])}">{esc(m["nom"])}</a></li>' for m in r["metiers"])
    rel = "".join(f'<li><a href="/formation/{esc(x["cod"])}">{esc(x["etab"])} · {esc(x["label"])}</a> · {esc(x["ville"])}</li>' for x in r["related"])
    return f"""<article class="seo" data-seo="formation">
<div class="card"><h1>{esc(r['lib_for_voe_ins'])} · {esc(r['g_ea_lib_vx'])}</h1>{f'<div><span class="badge las-b">{esc(las(r))}</span></div>' if las(r) else ""}
<div class="muted small">{esc(r['ville_etab'])} · {_academie(r['acad_mies'], r.get('academie_url'))} · {esc(r['contrat_etab'])} · {esc(r['select_form'])} · n° Parcoursup {esc(r['cod_aff_form'])}</div>
{retiree_html(r)}{lps_lien(r)}<p><a href="/#/f/{esc(r['cod_aff_form'])}">Voir la fiche complète</a>{diplome_liens(r)}</p></div>
<section class="card summary" aria-label="L'essentiel"><h2>L'essentiel</h2><div class="sum-grid">
{tile(f"Taux d'accès {esc(r['suivant']['session'])}", esc(pct(r['suivant']['taux'])), "tous les candidats, phase principale" + suivant_peu(r["suivant"])) if r.get("suivant") else ""}
{tile(f"Taux d'accès {esc(r['session'])}", esc(pct(r['taux_acces_ens'])), "indicateur officiel, phase principale")}
{tile(f"Admis {esc(r['session'])}", esc(num(r['acc_tot'])), places)}
</div>{taux_bas_html(r)}{autre_calcul_html(r)}<p class="muted small">{CAVEAT}</p></section>
{fiche_suivante_html(r)}
{admis_html(r)}
{fiche_html(r)}
{rapport_html(r)}
{f'<section class="card"><h2>Métiers visés par ce diplôme</h2><p class="muted small">Liste nationale de la fiche Onisep du diplôme, pas une promesse d’emploi.</p><ul>{jobs}</ul></section>' if jobs else ""}
{f'<section class="card"><h2>{esc(r["fil_lib_voe_acc"])} : autres formations de l’académie {_acad_de(r["acad_mies"])}</h2><ul>{rel}</ul></section>' if rel else ""}
</article>"""


def admis_html(r: dict) -> str:
    """The published shares of the new bacheliers admitted (bac route and mention), as published; none without such admits."""
    a = r.get("admis") or {}
    if not a.get("acc_neobac"):
        return ""
    voies = [(n, a[f"pct_{b}"]) for b, n in (("bg", "bac général"), ("bt", "bac technologique"), ("bp", "bac professionnel"))]
    ments = [(n, a[f"pct_{m}"]) for m, n in (("sansmention", "sans mention"), ("ab", "assez bien"), ("b", "bien"), ("tb", "très bien"),
                                             ("tbf", "très bien avec félicitations"))]
    line = lambda xs: " · ".join(f"{esc(n)} {esc(pct(v))}" for n, v in xs if v is not None)  # noqa: E731
    lv, lm = line(voies), line(ments)
    if not (lv or lm):
        return ""
    return (f'<section class="card"><h2>Qui sont les admis · campagne {esc(r["session"])}</h2>'
            f'<p class="small">Parmi les {esc(num(a["acc_neobac"]))} nouveaux bacheliers admis (indicateurs officiels) :</p><ul class="small">'
            + (f"<li>Bac : {lv}</li>" if lv else "") + (f"<li>Mention au bac : {lm}</li>" if lm else "")
            + f'</ul><p class="muted small">{CAVEAT}</p></section>')


def rapport_html(r: dict) -> str:
    """The formation's own jury report (cross-checked, the page's campaign): published counts and the rate they give, per bac."""
    rp = r.get("rapport")
    if not rp:
        return ""
    blocks = []
    for b in ("bg", "bt", "bp"):
        rows = (rp.get("doublettes") or {}).get(b) or []
        if not rows:
            if b in (rp.get("masques") or []):
                blocks.append(f'<p class="small">{BAC_NAMES[b]} : pas de ligne dans le rapport du jury (effectifs trop faibles)'
                              + (" ; le taux publié sur la fiche Parcoursup est donné plus haut" if (r.get("fiche_profil") or {}).get(b) else "")
                              + '.</p>')
            continue
        body = "".join(f'<tr><td>{esc(rp_label(x["libelle"]))}</td><td class="num" data-label="Taux d’accès">{esc(pct(x["taux"]))}</td>'
                       f'<td class="num" data-label="Candidats">{esc(num(x["en_position"]))} sur {esc(num(x["confirmes"]))}</td></tr>'
                       for x in rows)
        blocks.append(f'<h3>{BAC_NAMES[b]}</h3><div class="scroll"><table class="stack"><caption class="sr-only">{BAC_NAMES[b]} : '
                      f'rapport du jury, campagne {esc(rp["session"])}</caption><tr class="stack-head"><th>{BAC_COLUMN[b]}</th>'
                      f'<th class="num">Taux d’accès</th><th class="num">Candidats classés assez haut</th></tr>{body}</table></div>')
    total = (f'<p>{esc(num(rp["en_position"]))} candidats sur {esc(num(rp["confirmes"]))} ayant confirmé ce vœu ont été classés assez haut '
             f'pour recevoir une proposition en phase principale.</p>') if rp.get("confirmes") else ""
    if rp.get("concours"):                                   # the app's own sentence (rapportCard)
        total += "<p class=\"small\">Ce rapport est commun à plusieurs formations d'un même concours.</p>"
    cap = str(rp.get("capture") or "")
    when = f"{cap[6:8]}/{cap[4:6]}/{cap[:4]}" if len(cap) >= 8 else ""
    where = (f"lu le {esc(when)} sur la fiche Parcoursup de la formation" if rp.get("source") == "live"
             else f"copie archivée le {esc(when)} par l’Internet Archive")
    return (f'<section class="card"><h2>Le rapport public du jury · campagne {esc(rp["session"])}</h2>{total}{"".join(blocks)}'
            f'<p class="muted small">{RP_CAVEAT}</p><p class="muted small">Source : rapport public Parcoursup de la session '
            f'{esc(rp["session"])}, {where} : <a href="{esc(rp["archive"])}" rel="noopener">voir le rapport</a>. Ses candidats '
            f'confirmés égalent ceux publiés par le ministère pour cette formation.</p></section>')


def formation_ld(r: dict, url: str) -> dict:
    return {"@context": "https://schema.org", "@type": "EducationalOccupationalProgram", "name": r["lib_for_voe_ins"], "url": url,
            "provider": {"@type": "CollegeOrUniversity", "name": r["g_ea_lib_vx"],
                         "address": {"@type": "PostalAddress", "addressLocality": r["ville_etab"], "addressCountry": "FR"}}}


def metier_title(d: dict) -> str:
    return f"{d['nom']} : diplômes et formations pour y accéder | {SITE}"


def metier_depart(d: dict) -> tuple[int, list]:
    """Sprint A1 (audit of 2026-12-05): the page a search engine reads counted only the formations preparing the job's own
    diploma (0 for two jobs in three: the engineer's diploma is « hors Parcoursup ») while the app counted where the studies
    START (parcours.for_metier: `n_depart`, the routes). Both now read the same answer: (n_depart, routes)."""
    p = d.get("parcours") or {}
    # whatever the job's status: a job « sans études après le bac » may have routes too, and the app prints them (red team of A1)
    return (p.get("n_depart") or 0, p.get("routes") or []) if p.get("routes") else (0, [])


def metier_description(d: dict) -> str:
    lvl = f"Niveau d'études minimum : {d['niveau_acces_min']}. " if d.get("niveau_acces_min") else ""
    n, routes = metier_depart(d)
    if n:
        return (f"{d['nom']} : {lvl}{num(n)} {_pl(n, 'formation', 'formations')} Parcoursup pour commencer, par {num(len(routes))} {_pl(len(routes), 'voie', 'voies')}, "
                f"d'après les fiches de l'Onisep. Liste nationale, pas une promesse d'emploi.")
    # a formation linked to several diploma sheets of the job counts once (Codex): the job page's own distinct count
    n_f = d.get("n_formations")
    if n_f is None:
        n_f = len({f["cod_aff_form"] for x in d.get("diplomes") or [] for f in (x.get("formations") or [])})
    return (f"{d['nom']} : {lvl}{num(len(d.get('diplomes') or []))} {_pl(len(d.get('diplomes') or []), 'diplôme', 'diplômes')} d'après l'Onisep, {num(n_f)} {_pl(n_f, 'formation', 'formations')} Parcoursup "
            f"pour s'y préparer. Liste nationale, pas une promesse d'emploi.")


def metier_routes_html(d: dict) -> str:
    """« Pour commencer sur Parcoursup »: the app's routes (entry, its formations and places as published, the diplomas that
    follow), each with its first formations as links. Counts as the app prints them; never a chance."""
    n, routes = metier_depart(d)
    p = d.get("parcours") or {}
    sans = ('<p>D’après l’Onisep, ce métier ne demande pas d’études après le bac.</p>' if p.get("statut") == "sans_postbac" else "")
    if not n:
        return f'<section class="card"><h2>Pour commencer</h2>{sans}</section>' if sans else ""
    def one(x: dict) -> str:
        e = x.get("entree_info") or {}
        steps = " puis ".join(esc(s.get("libelle")) for s in x.get("etapes") or [] if s.get("libelle"))
        places = f", {esc(num(e['places']))} places" if e.get("places") is not None else ""
        firsts: dict = {}                                    # an establishment once (its first formation), as a way in
        for f in x.get("formations") or []:
            firsts.setdefault((f[1], f[2]), f)
        shown = list(firsts.values())[:MAX_RELATED]
        # the app's paid rule and words on every row that names a formation (PR T5); the list is a sample, said
        paid = ' · <span class="badge warnb">privé payant</span>'
        links = "".join(f'<li><a href="/formation/{esc(f[0])}">{esc(f[1])}</a> · {esc(f[2])}{paid if len(f) > 9 and f[9] else ""}</li>'
                        for f in shown)
        if links:
            rest = len(firsts) - len(shown)
            autres = f" ({esc(num(rest))} autres établissements dans l’application)" if rest > 0 else ""
            links = f'<li class="muted small">Par exemple, dans l’ordre des académies{autres} :</li>' + links
        return (f'<li>{esc(e.get("libelle") or "")}<span class="muted small"> · {esc(num(e.get("n_formations") or 0))} {_pl(e.get("n_formations"), "formation", "formations")} '
                f'Parcoursup{places}{" · puis " + steps if steps else ""}</span>{"<ul>" + links + "</ul>" if links else ""}</li>')
    return (f'<section class="card"><h2>Pour commencer sur Parcoursup</h2>{sans}'
            f'<p>{esc(num(n))} {_pl(n, 'formation', 'formations')} Parcoursup où commencer les études qui mènent à ce métier, par {esc(num(len(routes)))} {_pl(len(routes), 'voie', 'voies')}. '
            f'Une formation n’est comptée qu’une fois.</p><ul>{"".join(one(x) for x in routes)}</ul>'
            f'<p class="muted small">Les places sont celles publiées pour la dernière campagne. Ce ne sont pas des chances d’admission, '
            f'ni une promesse d’emploi.</p></section>')


def metier_body(d: dict) -> str:
    items = "".join(
        f'<li>{esc(x.get("libelle"))}<span class="muted small"> · {esc(x.get("niveau") or "niveau non précisé")}'
        f'{" · " + esc(num(len(x.get("formations") or []))) + (" formations Parcoursup" if len(x.get("formations") or []) > 1 else " formation Parcoursup") if x.get("parcoursup") else " · hors Parcoursup"}</span>'
        + ("<ul>" + "".join(f'<li><a href="/formation/{esc(f["cod_aff_form"])}">{esc(f["etablissement"])}</a> · {esc(f.get("ville"))}</li>'
                            for f in (x.get("formations") or [])[:MAX_RELATED]) + "</ul>" if x.get("parcoursup") and x.get("formations") else "")
        + "</li>" for x in d.get("diplomes") or [])
    lvl = f'<p class="small">Niveau d’études minimum (Onisep) : {esc(d["niveau_acces_min"])}</p>' if d.get("niveau_acces_min") else ""
    return f"""<article class="seo" data-seo="metier">
<div class="card"><h1>{esc(d['nom'])}</h1>{lvl}
<p><a href="/#/metiers/{esc(d['id'])}">Voir la page complète</a></p></div>
{metier_routes_html(d)}
<section class="card"><h2>Diplômes qui mènent à ce métier</h2>
<p class="muted small">Liste nationale : un établissement figure parce qu’il prépare le diplôme, pas parce que ses étudiants exercent ce métier. Ce n’est pas une promesse d’emploi.</p>
<ul>{items}</ul><p class="muted small">Source : Onisep, Idéo (licence ODbL).</p></section>
</article>"""


def metier_ld(d: dict, url: str) -> dict:
    return {"@context": "https://schema.org", "@type": "Occupation", "name": d["nom"], "url": url,
            "occupationLocation": {"@type": "Country", "name": "France"}}


# sprint 10: the browser's rule (front/27-navigation.js, `insecTxt`), for a page read without JavaScript
_NB_MUET = {"script", "style", "textarea", "select", "option", "svg", "code", "pre"}
_NB_VIDE = {"area", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
_NB_UNITES = ("km|m²|min|h|kg|pts?|points?|ans?|mois|euros?|places?|candidats?|formations?|vœux?|admis|bacheliers?|lycéens?|jours?|"
              "semaines?|heures?")


def insec(s: str) -> str:
    """French spaces that never open or close a line: before : ; ? ! » % € ↗, after «, inside « 126 650 », between a number and what it counts."""
    s = re.sub(r"[ \n\t]+(?=[:;?!»%€↗])", "\u00a0", s)
    s = re.sub(r"«[ \n\t]+", "«\u00a0", s)
    s = re.sub(r"(^|[^0-9.,])([0-9]{1,3}(?: [0-9]{3})+)(?![0-9])", lambda m: m[1] + m[2].replace(" ", "\u00a0"), s)
    return re.sub(rf"([0-9])[ \n\t]+(?=(?:{_NB_UNITES})(?![^\W_]))", "\\1\u00a0", s)


def insecables(body: str) -> str:
    """`insec` on the texts of a page; its tags, its fields and what only a screen reader reads stay as they are."""
    out, muet, n = [], "", 0                        # the element left as it is, and how many of its name are open
    for i, x in enumerate(re.split(r"(<[^>]*>)", body)):
        if i % 2:
            m = re.match(r"<(/?)([a-zA-Z][a-zA-Z0-9-]*)", x)
            nom = m[2].lower() if m and not x.endswith("/>") and m[2].lower() not in _NB_VIDE else ""
            if muet and nom == muet:
                n += -1 if m[1] else 1
                muet = muet if n else ""
            elif not muet and nom and not m[1] and (
                    nom in _NB_MUET or re.search(r"""\sclass=(["'])(?:[^"']*\s)?sr-only[\s"']|\s(?:contenteditable|data-ct-non)\b""", x)):
                muet, n = nom, 1
        elif not muet:
            x = insec(x)
        out.append(x)
    return "".join(out)


def page(shell: str, head: str, body: str) -> str:
    """The app shell with the page's head tags (replacing the default title) and its content inside <main id="view">."""
    shell = re.sub(r"<title>.*?</title>", lambda _m: head, shell, count=1, flags=re.S)
    # R8: the shell's own <main> tag (whatever its attributes); a shell without it is an error, never a page without content
    out, n = re.subn(r'(<main id="view"[^>]*>)(</main>)', lambda m: m.group(1) + insecables(body) + m.group(2), shell, count=1)
    if n != 1:
        raise RuntimeError("the app shell has no empty <main id=\"view\">")
    return out


def annees_txt(recente: int | None = None) -> str:
    """« 2022–2025, et ceux de 2026 quand les fiches les publient »: audit 10, PR 10: the home said 2022-2025 alone, as if the site were a year late."""
    return config.years_span() + (f", et ceux de {recente} quand les fiches les publient" if recente else "")


def home_head(canonical: str, recente: int | None = None) -> str:
    return head_tags(f"{SITE} — {TAGLINE}",
                     "Taux d'accès, admis, profils des admis, réussite, poursuite d'études et métiers de chaque formation Parcoursup, "
                     f"à partir des chiffres officiels {annees_txt(recente)}. Expliqués simplement : des résultats des campagnes passées, "
                     "pas des chances d'admission.",
                     canonical, True, {"@context": "https://schema.org", "@type": "WebSite", "name": SITE, "url": canonical})


SEASONAL_PAGES: dict[str, dict] = {
    "calendrier": {
        "title": f"Calendrier Parcoursup : dates clés et étapes | {SITE}",
        "description": "Les dates officielles de la campagne Parcoursup (ouverture de la carte, vœux, confirmation, réponses et phase complémentaire) et export iCal.",
        "h1": "Calendrier Parcoursup",
        "intro": "Toutes les étapes officielles de la campagne Parcoursup, avec export calendrier (.ics) pour ne rater aucune échéance.",
        "points": [
            "Découverte des formations sur la carte Parcoursup et préparation du profil.",
            "Formulation des vœux (jusqu'à 10 vœux, hors sous-vœux), puis confirmation des dossiers et projets de formation motivés.",
            "Phase d'admission principale dès début juin, puis ouverture de la phase complémentaire.",
        ],
    },
    "portes-ouvertes": {
        "title": f"Journées portes ouvertes (JPO) post-bac | {SITE}",
        "description": "Retrouver les dates de journées portes ouvertes et de webinaires publiées pour les formations Parcoursup, par ville, département ou liste de vœux.",
        "h1": "Journées portes ouvertes (JPO)",
        "intro": "Consultez les dates de journées portes ouvertes publiées par les établissements et exportez celles de votre liste de vœux.",
        "points": [
            "Dates publiées par les établissements, à filtrer par ville, distance, département ou formation.",
            "Export iCal (.ics) des JPO correspondant aux formations enregistrées dans votre liste.",
            "Les webinaires et les visites en ligne, à suivre de chez vous.",
        ],
    },
    "accompagner": {
        "title": f"Accompagner un lycéen sur Parcoursup (parents et professeurs) | {SITE}",
        "description": "Repères simples et données officielles Parcoursup pour aider un lycéen à construire une liste de vœux équilibrée, sans stress ni promesse.",
        "h1": "Accompagner un lycéen sur Parcoursup",
        "intro": "Des repères chiffrés et transparents issus des données officielles SIES et Parcoursup pour accompagner un élève pas à pas.",
        "points": [
            "Comprendre les taux d'accès, les mentions des admis et l'équilibre d'une liste de vœux.",
            "Accéder au kit professeur clé en main pour animer une séance d'orientation en classe.",
            f"Vie privée : aucune inscription. Le profil et la liste sont lus pour répondre, et {SITE} ne les conserve pas.",
        ],
    },
    "premiere": {
        "title": f"Seconde et Première : choisir ses spécialités pour Parcoursup | {SITE}",
        "description": "Explorer les formations accessibles selon les paires de spécialités de Terminale à partir des données officielles SIES Parcoursup.",
        "h1": "Seconde et Première : choisir ses spécialités",
        "intro": "Observez quelles formations recrutent chaque combinaison de spécialités de Terminale à partir des chiffres officiels Parcoursup.",
        "points": [
            "Choisir trois spécialités de première et lire les trois paires possibles en terminale.",
            "Pour chaque paire, voir sa part parmi les admis des licences, BUT, BTS, classes prépas et écoles.",
            "Garder un repère honnête : des parts d'admis des années passées, pas un conseil de spécialités.",
        ],
    },
    "apres-juin": {
        "title": f"Après le 1er juin : phase principale, listes d'attente et phase complémentaire | {SITE}",
        "description": "Comprendre les réponses Parcoursup dès juin, le fonctionnement des listes d'attente, la phase complémentaire et la CAES.",
        "h1": "Après le 1er juin sur Parcoursup",
        "intro": "Repères pratiques pour lire vos réponses d'admission, suivre l'avancement des propositions et utiliser la phase complémentaire.",
        "points": [
            "Lire le délai des propositions d'admission et la vitesse d'appel observée lors des sessions précédentes.",
            "Préparer des pistes de phase complémentaire dès son ouverture, en juin, si besoin.",
            "Connaître les dispositifs officiels d'accompagnement (CAES, réorientation, apprentissage).",
        ],
    },
}


MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")


def _jour(iso: str) -> str:
    a, m, j = (int(x) for x in iso.split("-"))
    return f"{'1er' if j == 1 else j} {MOIS[m - 1]} {a}"


def calendrier_dates() -> str:
    """The official dates as a list, with the ministry's document linked; "" when none could be read."""
    cal = CALR.calendar()
    evs = [e for e in cal["evenements"] if e["verifie"]]
    if not evs:
        return ""
    li = "".join(f"<li><strong>{esc('Du ' + _jour(e['debut']) + ' au ' + _jour(e['fin']) if e['fin'] else _jour(e['debut']))}</strong> : {esc(e['libelle'])}</li>" for e in evs)
    src = cal["sources"][-1]["url"] if cal["sources"] else "https://www.parcoursup.gouv.fr/"
    return (f'<h2>Les dates officielles de la campagne {cal["campagne"]}</h2><ul>{li}</ul>'
            f'<p class="small muted">Source : <a href="{esc(src)}" rel="noopener">calendrier officiel de Parcoursup</a>. Vérifiez chaque date sur parcoursup.gouv.fr.</p>')


def seasonal_page(slug: str, canonical: str) -> tuple[str, str]:
    """P0-10: server-rendered head tags and crawlable HTML body for a seasonal Parcoursup guide page."""
    spec = SEASONAL_PAGES[slug]
    ld = {"@context": "https://schema.org", "@type": "WebPage", "name": spec["h1"],
          "description": spec["description"], "url": canonical}
    head = head_tags(spec["title"], spec["description"], canonical, True, ld)
    items = "".join(f"<li>{esc(pt)}</li>" for pt in spec["points"])
    # audit 10, PR 10: the page families look for held no date; the official calendar's own, only where every version agrees
    if dates := calendrier_dates() if slug == "calendrier" else "":
        spec = {**spec, "title": spec["title"].replace("Calendrier Parcoursup", f"Calendrier Parcoursup {CALR.CAMPAGNE}", 1)}
        head = head_tags(spec["title"], spec["description"], canonical, True, ld)
    body = (f'<article class="seo" data-seo="seasonal" data-page="{esc(slug)}">'
            f'<section class="card"><h1>{esc(spec["h1"])}</h1>'
            f'<p>{esc(spec["intro"])}</p>'
            f'{dates}<ul>{items}</ul>'
            f'<p class="small muted">{esc(CAVEAT)}</p>'
            f'<p><a class="btnlink primary" href="/#/{esc(slug)}">Ouvrir l\'outil interactif</a> · '
            f'<a href="/">Accueil</a> · <a href="/diplomes">Diplômes</a> · <a href="/observatoire">Observatoire</a> · <a href="/kit">Kit professeur</a></p>'
            f'</section></article>')
    return head, body


def home_body(recente: int | None = None) -> str:
    """Server-rendered landing summary for `/` so crawlers and slow connections see content and crawlable links immediately."""
    return f"""<article class="seo" data-seo="home">
<section class="hero"><div class="hero-title" role="heading" aria-level="1">Trouvez votre voie après le bac</div>
<p>Les chiffres officiels de Parcoursup {esc(annees_txt(recente))}. {esc(CAVEAT)}</p>
<p><strong>En plus de Parcoursup :</strong> {len(config.YEARS)} ans d'historique, votre liste entière lue pour votre profil, un plan B et ce que deviennent les diplômés.</p>
<p><a class="btnlink primary" href="/#/profil">Créer mon profil</a> · <a href="/#/carte">Chercher une formation</a> · <a href="/#/metiers">Partir d'un métier</a></p></section>
<section class="card"><h2>Pages de référence (données officielles)</h2>
<ul>
<li><a href="/diplomes">Tous les diplômes Parcoursup</a> : comparer les formations d'un même diplôme partout en France.</li>
<li><a href="/academies">Les formations par académie</a> : licences, BTS, BUT, prépas et écoles près de chez vous.</li>
<li><a href="/lps">Les Licences Portail Santé (LPS)</a> : la liste par académie et les règles à connaître.</li>
<li><a href="/observatoire">Observatoire des formations post-bac</a> : vœux par place, académies, bacs et mentions des admis.</li>
<li><a href="/kit">Kit professeur et accompagnement</a> : une séance de 45 minutes clé en main pour la classe.</li>
<li><a href="/nos-chiffres">Nos chiffres et sources</a> : d'où viennent les données officielles (SIES, Parcoursup, Onisep).</li>
<li><a href="/aide">Aide et services d'orientation</a> · <a href="/a-propos">À propos de SupCompass</a></li>
</ul>
<p class="small muted">Guides saisonniers : <a href="/calendrier">calendrier Parcoursup</a> · <a href="/portes-ouvertes">portes ouvertes (JPO)</a> · <a href="/accompagner">accompagner un lycéen</a> · <a href="/premiere">seconde et première</a> · <a href="/apres-juin">après le 1er juin</a>.</p></section>
</article>"""


def nouvelle_title(n: dict, niveau: int = 1) -> str:
    """`niveau`: 0 the name and the town, 1 the establishment too, 2 its number (nouvelle_niveau). « nouveauté » only for a formation the
    newest map lists first, as in nouvelle_text (`arrivee`, owner 2026-12-25)."""
    s = f"{joli(n['formation'])} à {ville_courte(n['ville'])}"
    s += f" ({n['etablissement']})" if niveau >= 1 else ""
    s += f", n° {n['cod_aff_form']}" if niveau >= 2 else ""
    quoi = {"ouverte": f"ouverte en {n.get('depuis')}", "deja": f"formation Parcoursup {n['session_carte']}",
            "code": f"formation Parcoursup {n['session_carte']}"}.get(n.get("arrivee"), f"nouveauté {n['session_carte']}")
    return f"{s} : {quoi} | {SITE}"


_NIVEAUX: dict = {}


def _niveaux(con) -> dict:
    """{code: the shortest title no other new formation has} (audit 11, PR 8)."""
    from collections import Counter

    from . import nouvelle as NV
    p = NV.par_code(con)
    vs = [NV.vue(con, c) for c in p]
    lus = [Counter(nouvelle_title(v, k).lower() for v in vs) for k in (0, 1)]
    return {v["cod_aff_form"]: next((k for k in (0, 1) if lus[k][nouvelle_title(v, k).lower()] == 1), 2) for v in vs}


def nouvelle_niveau(con, cod: str) -> int:
    from . import carte as CA
    return CA.once(_NIVEAUX, CA._fingerprint(con), lambda: _niveaux(con)).get(cod, 2)


def nouvelle_text(n: dict) -> str:
    lieu = f"{n['etablissement']} ({n['ville']}) : "
    quoi = {"ouverte": f"formation ouverte en {n.get('depuis')} sur Parcoursup", "deja": "formation déjà sur Parcoursup",
            "code": "formation sous un nouveau code"}.get(n.get("arrivee"), f"formation nouvelle sur la carte Parcoursup {n['session_carte']}")
    return f"{lieu}{quoi}. Elle n'est pas dans les derniers chiffres d'admission du ministère."


def nouvelle_body(n: dict, autres: list[dict] | None = None, lps: bool = False, frais: dict | None = None) -> str:
    """Audit 10, PR 2: the server page of a formation new on the newest Parcoursup map (nouvelle.py): names, no figure of the ministry, the
    fiche. Audit 14: the rate of its first campaign and its fees, as the app's page prints them."""
    sv = n.get("taux_suivant")
    taux = (f'<p>Taux d\'accès {esc(sv["session"])} : <strong>{esc(pct(sv["taux"]))}</strong>, tous les candidats, phase principale{suivant_peu(sv)}.</p>'
            f'<p class="muted small">{CAVEAT}</p>' if sv else "")          # sprint 12.3: the site's caveat beside every rate it prints
    lignes = "".join(f'<li>{esc(x["rubrique"])} : {esc(x["texte"])}</li>' for x in (frais or {}).get("lignes") or [])
    cout = f'<section class="card"><h2>{esc(frais["titre"])}</h2><ul>{lignes}</ul><p class="muted small">Source : la fiche Parcoursup.</p></section>' if lignes else ""
    fiche = f' · <a href="{esc(n["fiche_url"])}" rel="noopener">Fiche Parcoursup</a>' if n.get("fiche_url") else ""
    li = "".join(f'<li><a href="/formation/{esc(x["cod_aff_form"])}">{esc(x["etablissement"])} · {esc(x["formation"])}</a> · {esc(x["ville"])}</li>' for x in autres or [])
    suite = (f'<section class="card"><h2>Autres formations du même diplôme sans chiffres du ministère, académie {_acad_de(n["academie"])}</h2><ul>{li}</ul></section>' if li else "")
    if lps:
        from . import lps as L
        suite = L.regles_html() + '<p class="small"><a href="/lps">Toutes les Licences Portail Santé, par académie</a></p>' + suite
    return (f'<article class="seo" data-seo="formation"><div class="card"><h1>{esc(n["formation"])} · {esc(n["etablissement"])}</h1>'
            f'<div class="muted small">{esc(n["ville"])} · {_academie(n["academie"], n.get("academie_url"))} · n° Parcoursup {esc(n["cod_aff_form"])}</div>'
            f'<p>{esc(nouvelle_text(n))}</p>{taux}<p><a href="/#/f/{esc(n["cod_aff_form"])}">Voir la page complète</a>{fiche}</p></div>{cout}{suite}</article>')


def occupe_body(what: str) -> str:
    """Review of PR 13: a page opened while the site is full says so in words, never the API's raw answer."""
    return f'<div class="card nf-card"><h1>Le site est très demandé</h1><p>{esc(what)}</p><p><a href="/">Retour à l’accueil</a></p></div>'


def not_found_body(what: str) -> str:
    """Sprint A4 (owner, 2026-12-06): an unknown address says so and offers the search; the app keeps this view (data-introuvable)
    and draws the same one (app.js viewIntrouvable) for an unknown route or a formation, job or page that does not exist."""
    return (f'<div class="card nf-card" data-introuvable><h1>Page introuvable</h1><p>{esc(what)}</p>'
            '<p>Le lien est peut-être incomplet, ou la page n’existe plus.</p>'
            '<p><a href="/#/carte">Rechercher une formation</a> · <a href="/#/metiers">Chercher un métier</a> · '
            '<a href="/">Retour à l’accueil</a></p></div>')


def robots(base: str) -> str:
    if is_preview():
        return "User-agent: *\nDisallow: /\n"
    # the data the pages render from (/api/meta, /api/formation, /api/metier…) stays allowed: a crawler that renders the app
    # must be able to load it (Codex); only routes that record an event, hold a personal list or are private are kept off
    return ("User-agent: *\n" + "".join(f"Disallow: {p}\n" for p in ROBOTS_OFF) + f"Allow: /\nSitemap: {base}/sitemap.xml\n")


def sitemap(base: str, paths: list[str]) -> str:
    urls = "".join(f"<url><loc>{esc(base + p)}</loc></url>" for p in paths)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n'
