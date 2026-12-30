"""PR T9 (owner, 2026-12-03): the teachers' kit at a public address, `/kit`, readable without JavaScript and in the sitemap.

The kit has ONE source: the page code (`static/app.js`: KIT_INTRO, KIT_SESSIONS, KIT_VIGILANCE, KIT_ORDER, PR 17 and PR T8). This module reads
those three literals from that file (a small reader for the subset they use: objects, arrays, double-quoted strings, bare keys,
trailing commas; anything else raises) and renders the server summary of `/kit`: the introduction, then each session with its
period, its timed steps, the students' three actions and their check list. When the script loads, the app draws the full kit over it
(the session of the period, the QR code, printing), as on the other indexable pages. Our own words, no figure, never a chance.
Red team `scripts/redteam_pages_publiques.py` (PP1-PP4) compares this reading with Node's evaluation of the same literals.
"""
from __future__ import annotations

import html
import json
import re
from functools import lru_cache
from pathlib import Path

APP_JS = Path(__file__).parent / "static" / "app.js"
NAMES = ("KIT_INTRO", "KIT_SESSIONS", "KIT_VIGILANCE", "KIT_AVANT", "KIT_LIRE", "KIT_APRES", "KIT_ETAB", "KIT_SIMULATEUR", "KIT_ORDER")
TITLE = "Kit pour une séance en classe"


def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def _literal(src: str, name: str) -> str:
    """The text of `const NAME = <literal>;` (balanced brackets, strings skipped)."""
    m = re.search(rf"^const {name} = ", src, flags=re.M)
    if not m:
        raise ValueError(f"{name} not found in app.js")
    i = m.end()
    if src[i] == '"':
        j = i + 1
        while src[j] != '"':
            j += 2 if src[j] == "\\" else 1
        return src[i:j + 1]
    depth, j, in_str = 0, i, False
    while True:
        c = src[j]
        if in_str:
            if c == "\\":
                j += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c in "[{":
            depth += 1
        elif c in "]}":
            depth -= 1
            if depth == 0:
                return src[i:j + 1]
        j += 1


def _to_json(lit: str) -> str:
    """Bare keys quoted and trailing commas dropped, OUTSIDE strings only; any other character than the subset raises."""
    out, j, in_str = [], 0, False
    while j < len(lit):
        c = lit[j]
        if in_str:
            out.append(c)
            if c == "\\":
                out.append(lit[j + 1])
                j += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
            out.append(c)
        elif c.isalpha() or c == "_":
            k = re.match(r"[A-Za-z_]\w*", lit[j:]).group(0)
            if not re.match(r"\s*:", lit[j + len(k):]):
                raise ValueError(f"unexpected identifier {k!r} in a kit literal")
            out.append(json.dumps(k))
            j += len(k) - 1
        elif c == ",":
            if not re.match(r"\s*[\]}]", lit[j + 1:]):
                out.append(c)
        elif c in "[]{}:" or c.isspace():
            out.append(c)
        else:
            raise ValueError(f"unexpected character {c!r} in a kit literal")
        j += 1
    return "".join(out)


@lru_cache(maxsize=4)
def _read(path: str, _mtime: float) -> dict:
    src = Path(path).read_text(encoding="utf-8")
    return {n: json.loads(_to_json(_literal(src, n))) for n in NAMES}


def kit(path: Path = APP_JS) -> dict:
    """{"KIT_INTRO": str, "KIT_SESSIONS": {key: {titre, quand, steps, actions, check, lignes}}, "KIT_ORDER": [key, …]}."""
    return _read(str(path), path.stat().st_mtime)


def description() -> str:
    return ("Une séance de 45 minutes pour préparer les vœux Parcoursup en classe avec SupCompass, pour chaque période du calendrier : "
            "déroulé minute par minute et fiche élève. Des repères, jamais des chances d'admission.")


def body(path: Path = APP_JS) -> str:
    k = kit(path)
    secs = []
    for key in k["KIT_ORDER"]:
        s = k["KIT_SESSIONS"][key]
        steps = "".join(f"<li><strong>{esc(d)} · {esc(t)}</strong><br>{esc(x)}</li>" for d, t, x in s["steps"])
        acts = "".join(f"<li>{esc(x)}</li>" for x in s["actions"])
        check = "".join(f"<li>{esc(x)}</li>" for x in s["check"])
        ecrire = "".join(f"<li>{esc(x)}</li>" for x in s["lignes"])
        secs.append(f"""<section class="card"><h2>{esc(s['titre'])}</h2><p class="small muted">Pour la période {esc(s['quand'])}.</p>
<h3>Le déroulé, minute par minute</h3><ol class="kit-steps">{steps}</ol>
<h3>Fiche élève : trois choses à faire</h3><ol class="kit-actions">{acts}</ol>
<h3>Avant de partir</h3><ul class="kit-check">{check}</ul>
<h3>À écrire en bas de la fiche</h3><ul>{ecrire}</ul></section>""")
    liste = lambda nom: "".join(f"<li>{esc(x)}</li>" for x in k[nom])   # noqa: E731
    lire = "".join(f"<li><strong>{esc(t)}.</strong> {esc(x)}</li>" for t, x in k["KIT_LIRE"])
    return f"""<article class="seo" data-seo="kit">
<div class="card"><h1>{TITLE}</h1><p>{esc(k['KIT_INTRO'])}</p>
<p>Quatre séances, une par période du calendrier officiel de Parcoursup.</p>
<p><a href="/#/kit">Ouvrir le kit complet</a> : la séance de la période, la fiche élève à imprimer et son QR code.</p></div>
<section class="card"><h2>Avant la séance</h2><ul>{liste("KIT_AVANT")}</ul></section>
{''.join(secs)}
<section class="card"><h2>Lire une ligne de la liste en trois phrases</h2><ol class="kit-lire">{lire}</ol><p class="small">{esc(k["KIT_SIMULATEUR"])}</p></section>
<section class="card"><h2>Points de vigilance</h2><ul>{liste("KIT_VIGILANCE")}</ul></section>
<section class="card"><h2>Après la séance</h2><ul>{liste("KIT_APRES")}</ul></section>
<section class="card"><h2>Pour votre établissement</h2><ul>{liste("KIT_ETAB")}</ul>
<p class="small"><a href="/confidentialite">Confidentialité</a> · <a href="/mentions-legales">Mentions légales</a> · <a href="/contact">Contact</a></p></section>
<p class="muted small">Des parts d'admis des campagnes passées, pas des chances d'admission. La fiche de chaque formation sur Parcoursup
fait foi, comme le calendrier officiel publié sur parcoursup.gouv.fr.</p>
</article>"""


def ld(url: str) -> dict:
    return {"@context": "https://schema.org", "@type": "LearningResource", "name": TITLE, "url": url, "inLanguage": "fr",
            "learningResourceType": "Séance en classe", "timeRequired": "PT45M",
            "audience": {"@type": "EducationalAudience", "educationalRole": "teacher"}}
