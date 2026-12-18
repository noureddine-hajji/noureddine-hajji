"""Contact details printed by the official sources (owner, 2026-12-18: « récolter les emails et numéros de téléphone quand ceux-ci
sont accessibles publiquement, partout sur le site », after being told that the repository is public and that some addresses
name a person).

Every reader (fiches, jury reports, ranking criteria, open days) keeps the e-mail addresses and phone numbers a source prints
publicly, verbatim; the page makes them clickable (`tel:`, `mailto:` with a pre-filled subject and text). One exception: an
address or a number its owner asked to be removed (RGPD, right to object) goes in RETIRES and is masked everywhere, by every
reader and again at build, with its own words (RETIRE_MASK, never the masks older readers wrote: a text still carrying
those is read again).
"""
from __future__ import annotations

import re

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<!\d)(?:\+33\s?|0)[1-9](?:[\s.-]?\d{2}){4}(?!\d)")

# addresses (lower case) and numbers (10 digits, « 0… ») removed at their owner's request: masked everywhere
RETIRES: frozenset = frozenset()
RETIRE_MASK = "[coordonnée retirée à la demande de son titulaire]"


def norm_phone(s: str) -> str:
    d = re.sub(r"\D", "", s)
    return "0" + d[2:] if d.startswith("33") and len(d) == 11 else d


def retire(contact: str) -> bool:
    """A contact its owner asked to remove."""
    c = contact.strip()
    return c.lower() in RETIRES if "@" in c else norm_phone(c) in RETIRES


def garde(v, retires: frozenset | None = None):
    """Every string inside v (str, list, dict) as printed, but for the contacts in RETIRES (RETIRE_MASK in their place)."""
    r = RETIRES if retires is None else retires
    if isinstance(v, str):
        if not r:
            return v
        v = EMAIL.sub(lambda m: RETIRE_MASK if m.group(0).lower() in r else m.group(0), v)
        return PHONE.sub(lambda m: RETIRE_MASK if norm_phone(m.group(0)) in r else m.group(0), v)
    if isinstance(v, list):
        return [garde(x, r) for x in v]
    if isinstance(v, dict):
        return {k: garde(x, r) for k, x in v.items()}
    return v
