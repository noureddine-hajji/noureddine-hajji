"""Wave 0 PR 4 (SC-11 + SC-21): shared-computer classroom entry, true erase-all, and hors-terminale kit branch."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from suptracker import kit as KIT  # noqa: E402

APP_JS = ROOT / "suptracker" / "static" / "app.js"


def test_erase_all_wipes_every_student_key_in_both_storages():
    """SC-11 acceptance test: Student A saves profile, wishes, draft, city, basket; eraseAllData() leaves zero trace for Student B."""
    node = shutil.which("node")
    assert node, "node required"
    js = APP_JS.read_text(encoding="utf-8")
    i, j = js.index("const PARTAGE_KEY"), js.index("partagePurge();\n") + len("partagePurge();\n")
    block = js[i:j].replace("partagePurge();\n", "")
    prog = f"""
function mk() {{
  const m = new Map();
  return {{
    getItem: (k) => (m.has(k) ? m.get(k) : null),
    setItem: (k, v) => m.set(k, String(v)),
    removeItem: (k) => m.delete(k),
    keys: () => [...m.keys()].sort(),
  }};
}}
let localStorage = mk(), sessionStorage = mk();
{block}
// Student A works in normal mode, then switches to shared mode and adds more data
localStorage.setItem("profile", JSON.stringify({{ serie: "bg", mention: "ab" }}));
localStorage.setItem("voeux", JSON.stringify(["10450"]));
localStorage.setItem("voeuxApp", JSON.stringify(["9999"]));
localStorage.setItem("projet", JSON.stringify({{ "10450": {{ txt: "Ma lettre" }} }}));
localStorage.setItem("villeDepart", JSON.stringify({{ nom: "Toulouse" }}));
localStorage.setItem("basket", JSON.stringify(["10450"]));
localStorage.setItem("allFilieres", "1");
const beforeHas = hasSiteData();
partageSet(true);
sessionStorage.setItem("projet", JSON.stringify({{ "10450": {{ txt: "Suite" }} }}));
sessionStorage.setItem("interetsSel", JSON.stringify(["sante"]));
sessionStorage.setItem("metierQ", "infirmier");
sessionStorage.setItem("metierInt", "soigner");
sessionStorage.setItem("metierNiv", "bac+3");
eraseAllData();
const afterHas = hasSiteData();
const lsLeft = localStorage.keys();
const ssLeft = sessionStorage.keys();
// Session-only keys alone still make hasSiteData() true and are wiped without leaking to localStorage
sessionStorage.setItem("interetsSel", JSON.stringify(["info"]));
const sessionOnlyDetected = hasSiteData();
partageSet(false);
const leakedToLs = localStorage.getItem("interetsSel");
partageSet(true);
eraseAllData();
const afterSessionOnlyErase = hasSiteData();
// Student B opens a fresh tab on the same machine
sessionStorage = mk();
const bHas = hasSiteData();
const bShared = partageOn();
console.log(JSON.stringify({{ beforeHas, afterHas, lsLeft, ssLeft, sessionOnlyDetected, leakedToLs, afterSessionOnlyErase, bHas, bShared }}));
"""
    out = json.loads(subprocess.run([node, "-e", prog], capture_output=True, text=True, check=True).stdout)
    assert out["beforeHas"] is True
    assert out["afterHas"] is False
    assert out["lsLeft"] == ["ordiPartage"]   # only the non-identifying shared-computer flag remains
    assert out["ssLeft"] == []
    assert out["sessionOnlyDetected"] is True
    assert out["leakedToLs"] is None
    assert out["afterSessionOnlyErase"] is False
    assert out["bHas"] is False
    assert out["bShared"] is True


def test_kit_sessions_cover_shared_mode_erase_all_and_returning_learners():
    """SC-11 + SC-21: kit.py parses app.js cleanly; active sessions cover shared-computer exit and hors-terminale branch."""
    k = KIT.kit(APP_JS)
    for key in ("decouvrir", "voeux", "confirmer"):
        s = k["KIT_SESSIONS"][key]
        joined = " ".join([x for st in s["steps"] for x in st[1:]] + s["actions"] + s["check"])
        assert "lien de classe" in joined, f"{key} missing the class link"   # owner, 28 December 2026
        assert "« Fin de séance : tout effacer maintenant »" in joined, f"{key} missing erase-all"
        assert "hors terminale" in joined.lower(), f"{key} missing hors-terminale branch"

    js = APP_JS.read_text(encoding="utf-8")
    assert 'if (a === "classe") return telephone() ? viewClasse() : classeOuvre();' in js and "if (partageClasse()) {" in js
    assert 'id="pf-erase"' in js and 'id="pf-erase-all"' in js
    assert 'id="pf-partage-erase"' in js
    assert "const oubli = () => { draft = null;" in js and "bindPartage(() => draw(), oubli);" in js
    assert "#/classe" in js
    assert "En réorientation ou reprise d'études (hors terminale)" in js
    assert "#/info/aide" in js[js.index("async function viewKit"):js.index("async function viewKit") + 4500]
