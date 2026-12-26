"""An official access rate the ministry's own counts contradict (owner, 2026-12-26).

The ministry's rate is the share of the main phase's candidates ranked high enough to receive a proposal: it cannot be under the share who
did receive one. For a dozen formations a year it is, by far (20283 in 2025: 12 %, and its 8 candidates all received a proposal). The likely
cause: the rate is worked out from the rank of the last candidate called in ONE group, when the formation has several.

The figure stays the ministry's, quoted as published, and the zone is not touched: the page only says that it reads too low."""
from __future__ import annotations

ECART = 10        # points: under it, a rounding or a late proposal can explain the gap
COLS = ("session", "taux_acces_ens", "nb_voe_pp", "nb_cla_pc", "prop_tot")


def plancher(rec: dict) -> float | None:
    """The smallest share of the main phase's candidates who received a proposal: `prop_tot` counts both phases, so every candidate ranked
    in the complementary phase is taken off it, as if each had received one there."""
    voeux, props = rec.get("nb_voe_pp"), rec.get("prop_tot")
    if not voeux or props is None:
        return None
    return min(100.0, 100.0 * max(0, props - (rec.get("nb_cla_pc") or 0)) / voeux)


def avis(rec: dict) -> str | None:
    """The sentence of the page, or None when the published rate holds."""
    taux, bas = rec.get("taux_acces_ens"), plancher(rec)
    if taux is None or bas is None or bas - taux <= ECART:
        return None
    return (f"Le taux d'accès officiel {rec['session']} ({f'{taux:g}'.replace('.', ',')} %) semble trop bas : cette formation a fait des "
            "propositions à une part plus grande de ses candidats.")
