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

import hashlib
import hmac
import os
import re
import sys

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<!\d)(?:\+33\s?|0)[1-9](?:[\s.-]?\d{2}){4}(?!\d)")

# audit 11, PR 7: honouring a removal wrote the contact in clear, in a public repository, in a list that means « asked to be removed ».
# RETIRES now holds KEYED digests only (« h:… », `empreinte`): a plain hash of a phone number is found by trying them all. The key is
# the repository secret SUPTRACKER_RETIRES_CLE, given to the harvests and to the build; without it a listed contact stops them, it
# is never published in silence. The procedure: README, « Retrait de coordonnées »
CLE = "SUPTRACKER_RETIRES_CLE"
RETIRES: frozenset = frozenset()
RETIRE_MASK = "[coordonnée retirée à la demande de son titulaire]"


def norm_phone(s: str) -> str:
    d = re.sub(r"\D", "", s)
    return "0" + d[2:] if d.startswith("33") and len(d) == 11 else d


def norme(contact: str) -> str:
    """One written form per contact: an address in lower case, a number as 10 digits."""
    c = contact.strip()
    return c.lower() if "@" in c else norm_phone(c)


def empreinte(contact: str, cle: str | None = None) -> str:
    """The digest RETIRES holds for a contact: HMAC-SHA256 under the repository's secret."""
    k = cle if cle is not None else os.environ.get(CLE, "")
    if len(k) < 32:
        raise RuntimeError(f"{CLE} : clé absente ou trop courte (32 caractères au moins) ; aucune coordonnée retirée n'est publiée sans elle")
    return "h:" + hmac.new(k.encode(), norme(contact).encode(), hashlib.sha256).hexdigest()


def _dedans(contact: str, r: frozenset) -> bool:
    if norme(contact) in r:                                 # the red teams' own lists, never the file's (CO1)
        return True
    return any(x.startswith("h:") for x in r) and empreinte(contact) in r


def retire(contact: str) -> bool:
    """A contact its owner asked to remove."""
    return _dedans(contact, RETIRES)


def garde(v, retires: frozenset | None = None):
    """Every string inside v (str, list, dict) as printed, but for the contacts in RETIRES (RETIRE_MASK in their place)."""
    r = RETIRES if retires is None else retires
    if isinstance(v, str):
        if not r:
            return v
        v = EMAIL.sub(lambda m: RETIRE_MASK if _dedans(m.group(0), r) else m.group(0), v)
        return PHONE.sub(lambda m: RETIRE_MASK if _dedans(m.group(0), r) else m.group(0), v)
    if isinstance(v, list):
        return [garde(x, r) for x in v]
    if isinstance(v, dict):
        return {k: garde(x, r) for k, x in v.items()}
    return v


if __name__ == "__main__":      # the contact is read from the keyboard, never from the command line (its history keeps it)
    print(empreinte(sys.stdin.readline()))
