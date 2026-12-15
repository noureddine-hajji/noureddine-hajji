"""Frozen facts of test C (robustesse_t1r) that the method page prints, kept apart so the page never imports NumPy.

The site serves only the libraries of requirements.txt; robustesse_t1r computes with NumPy and is a pipeline module. The method
page reads the forecasts' frozen digest and summary from here (Codex on PR #238: the page failed with « No module named numpy »).
"""
from __future__ import annotations

# SHA-256 of docs/robustesse/t1r-c-previsions-2024.json, published in its own commit; the judgement of C reads only this file
EMPREINTE_PREVISIONS_C: str | None = "536b0c4530eb087243824d58b01c88bad3dce4e4961c233d2c20ff6bcb4cb8f1"
# The forecasts file (4.4 MB) is left out of the Vercel function (.vercelignore, v50: the bundle limit); the method page prints
# its frozen digest and this summary, which the red team TR checks against the file wherever the file is present
PREVISIONS_C_RESUME = {"concurrents": ["tendance", "metiers2030", "reference", "poids_egaux"], "familles": 86}
