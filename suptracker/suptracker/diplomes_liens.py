"""The groups of the diploma pages (type, mention group), their addresses, and the pages each formation is listed on.

Apart from `diplomes.py` (the pages' wording) because the data build stores the links (`fiche_json`): a word changed on a page must
never ask for a new data build (red team tenir TP5)."""
from __future__ import annotations

import gzip
import json
import re
import unicodedata
from collections import Counter

from . import carte as CA
from . import carte_suivie as CS

SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SLUG_MAX = 120
_CAT: dict = {}


def slug(label: str) -> str:
    """Accents, case and punctuation off: « Économie et gestion » -> « economie-et-gestion »."""
    s = unicodedata.normalize("NFKD", label or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:SLUG_MAX].strip("-") or "sans-titre"


def _rows(con) -> tuple[dict, int]:
    """{(type, group): [layer rows]} of the latest SIES campaign (apprenticeship-only offers left out: no SIES figure)."""
    by_dip, session, _ = CA.once(CA._LAYER, CA._fingerprint(con), lambda: CA._layer(con))
    out: dict = {}
    for d, rows in by_dip.items():
        for x in rows:
            if not x.get("stats"):
                continue
            for g in [x["groupe"]] + ([x["groupe2"]] if x.get("groupe2") else []):
                out.setdefault((d, g), []).append(x)
    return out, session


def _unique(labels: list[str]) -> dict:
    """{label: slug}, two labels with one slug told apart by « -2 », « -3 » in French order (none in 2025)."""
    seen: dict = {}
    out = {}
    for lab in sorted(labels, key=lambda x: (CA.sort_key(x), x)):
        s = slug(lab)
        n = seen.get(s, 0) + 1
        seen[s] = n
        out[lab] = s if n == 1 else f"{s}-{n}"[:SLUG_MAX]
    return out


# owner, 2026-12-05: SIES writes capitals without their accent (« Economie et gestion », « Etudes culturelles »). The names a page
# PRINTS put it back by ONE fixed rule, display only (keys, slugs and the map link keep the published label): a word's unaccented
# capital takes the accent its lowercase form carries in the campaign's own labels, when that accented form is written MORE often
# there than the unaccented one (« économie » vs « economie »). Format only: never another word, never a letter but the first.
WORD = re.compile(r"[^\W\d_]+")
CAPS = "ÉÈÊËÀÂÎÏÔÛÙÇ"


def _fold(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _words(groups: dict) -> Counter:
    """Every word of the latest campaign's labels (formation title, mention, group, type), each formation counted once."""
    seen, out = set(), Counter()
    for (d, g), rows in groups.items():
        for x in rows:
            if x["cod_aff_form"] in seen:
                continue
            seen.add(x["cod_aff_form"])
            for t in (x.get("formation"), x.get("mention"), x.get("groupe"), x.get("groupe2"), d):
                out.update(WORD.findall(t or ""))
    return out


def accents(label: str, words: Counter) -> str:
    def one(m):
        w = m.group(0)
        if not w[0].isupper() or _fold(w[0]) != w[0]:
            return w
        bare, best = words[w.lower()], None
        for c in CAPS:
            if _fold(c) == w[0] and words[c.lower() + w[1:].lower()] > max(bare, words[best.lower() + w[1:].lower()] if best else 0):
                best = c
        return best + w[1:] if best else w
    return WORD.sub(one, label)


def _nouvelles(con) -> dict:
    """{(type, group): the new formations of the newest Parcoursup map} (PR 288): no figure of the ministry yet, so listed apart from
    the table, each with its page (audit 14: 634 in the title, 391 on the page, the others without a link)."""
    out: dict = {}
    for d, rows in CA.once(CA._LAYER, CA._fingerprint(con), lambda: CA._layer(con))[0].items():
        for x in rows:
            if x.get("nouvelle"):
                for g in {x["groupe"], x.get("groupe2")} - {None, ""}:
                    out.setdefault((d, g), []).append(x)
    return out


def _apprentis(con) -> Counter:
    """{(type, group): the newest map's offers in apprenticeship only}: no figure of the ministry, so not on the page, whose title says it.
    An offer still shown from the map before (`pas_encore`, the CFA enter theirs later) is not counted as the new one's."""
    out: Counter = Counter()
    for d, rows in CA.once(CA._LAYER, CA._fingerprint(con), lambda: CA._layer(con))[0].items():
        for x in rows:
            if not x.get("stats") and not x.get("nouvelle") and not x.get("pas_encore"):
                out.update({(d, g) for g in (x["groupe"], x.get("groupe2")) if g})
    return out


def _build(con) -> dict:
    groups, session = _rows(con)
    e = CS.etat(con)
    words = _words(groups)
    tslug = _unique(sorted({d for d, _ in groups}))
    pages = {}
    for d in tslug:
        gslug = _unique(sorted({g for t, g in groups if t == d}))
        for g, gs in gslug.items():
            pages[(tslug[d], gs)] = {"diplome": d, "groupe": g, "dnom": accents(d, words), "nom": accents(g, words),
                                     "slug": (tslug[d], gs), "n": len(groups[(d, g)])}
    figures = {c: dict(zip(("acc_tot", "nb_voe_pp"), r)) for c, *r in con.execute(
        "SELECT cod_aff_form, acc_tot, nb_voe_pp FROM core.formation_year WHERE session = ?", [session]).fetchall()}
    by_label = {(p["diplome"], p["groupe"]): k for k, p in pages.items()}
    by_cod: dict = {}
    for (d, g), rows in sorted(groups.items(), key=lambda kv: (CA.sort_key(kv[0][1]), kv[0][1])):
        for x in rows:
            p = pages[by_label[(d, g)]]
            by_cod.setdefault(x["cod_aff_form"], []).append({"diplome": d, "groupe": g, "nom": p["nom"], "url": url(*p["slug"])})
    return {"session": session, "carte_annee": e["session"] if e["actif"] else None, "nouvelles": _nouvelles(con), "apprentis": _apprentis(con), "pages": pages, "groups": groups, "figures": figures, "by_label": by_label, "by_cod": by_cod}


def _cat(con) -> dict:
    return CA.once(_CAT, CA._fingerprint(con), lambda: _build(con))


def url(t: str, g: str) -> str:
    return f"/diplome/{t}/{g}"


# The first fiche of a server just started rebuilt the whole map layer (~4 s) only to print these links: the build stores them with
# the layer's answers, under the same stamp (precomp.CORPS). Another warehouse, or no stored links: built as before.
FICHE = "diplomes_fiche"
_FICHE: dict = {}


def fiche_json(con) -> bytes:
    from . import precomp as PC
    return PC.json_bytes(_cat(con)["by_cod"], sort_keys=True)


def _by_cod(con) -> dict:
    from . import precomp as PC
    st = PC.stored(con, FICHE)
    if st is None:
        return _cat(con)["by_cod"]
    return CA.once(_FICHE, (CA._fingerprint(con), st["etag"]), lambda: json.loads(gzip.decompress(st["gzip"])))


def for_formation(con, cod: str) -> list[dict]:
    """The page(s) a formation of the latest campaign is listed on (two for a double licence)."""
    return [dict(x) for x in _by_cod(con).get(cod, [])]
