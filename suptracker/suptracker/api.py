"""The server's front door: `uvicorn suptracker.api:app --port 8000`. The code lives in one file per domain, each a real module:

  api_socle       The server's base
  api_methode     The method in plain French
  api_recherche   The search
  api_formations  One formation
  api_zones       The zones and the student's list
  api_reperes     The answers without a profile that the pages load whole
  api_audience    The audience count, and the owner's token that opens it
  api_contact     The contact form and the owner's reading of the messages
  api_pages       The pages a search engine reads, the shell of the app and its files
  api_serveur     What every request goes through

Every name of the parts is readable here (`api._con`, `api.METHODOLOGY`), and a name SET here is set in every part that uses it: the
tests and the red teams replace a function or a module of the server in one place, as when it was one file.
"""
from __future__ import annotations

import sys
from types import ModuleType

from . import (
    api_socle,
    api_methode,
    api_recherche,
    api_formations,
    api_zones,
    api_reperes,
    api_audience,
    api_contact,
    api_pages,
    api_serveur,
)
from .api_socle import app

# the parts are loaded in this order, above and here: each one after those it uses, their routes declared in it (of two that answer one
# address, the first wins), and api_serveur last, its middlewares around everything declared before them
PARTIES = (api_socle, api_methode, api_recherche, api_formations, api_zones, api_reperes, api_audience, api_contact,
           api_pages, api_serveur,)

globals().update({k: v for p in PARTIES for k, v in vars(p).items() if not k.startswith("__")})


class _Porte(ModuleType):
    """Reading costs nothing more than a module's; only a test writes."""

    def __setattr__(self, nom, valeur):
        if not nom.startswith("__"):
            for p in [p for p in PARTIES if nom in vars(p)] or PARTIES:      # known of no part: a builtin replaced, everywhere
                setattr(p, nom, valeur)
        super().__setattr__(nom, valeur)

    def __delattr__(self, nom):
        for p in PARTIES:
            vars(p).pop(nom, None)
        super().__delattr__(nom)


sys.modules[__name__].__class__ = _Porte
