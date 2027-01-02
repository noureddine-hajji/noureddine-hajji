#!/usr/bin/env python3
"""Red team: a vœu off the newest Parcoursup map has no zone in the student's list (owner, 2026-12-22).

HC1 server: while the newest map leads the lists, every such vœu has zone / uncertain / large / hesite / fiabilite = None and names the map's
    session; its past figures stay; the others keep the zone they have alone; it is counted in no zone and one warning says so
HC2 the browser's twins (readList, voeuxLocal) say what the server says, with and without an average
HC3 the pages: the badge helper every list page shares says why, with no « Pourquoi cette zone », no axis note, hostile text escaped
HC4 no other rule moves: with no leading map (retirees absent) the list is read as before
HC5 mutants, in memory
Usage: python scripts/redteam_hors_carte.py [--real] [--db path]"""
from __future__ import annotations

import argparse
import json
import re
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import duckdb  # noqa: E402

import carte_ref as REF  # noqa: E402
import nodefile  # noqa: E402
from suptracker import liste as LI  # noqa: E402

VX_PY = ROOT / "suptracker" / "voeux.py"
APP = ROOT / "suptracker" / "static" / "app.js"
PROFILES = [("bg", "MATHS|SES", "ab"), ("bt", None, "b")]


def module(src: str):
    m = types.ModuleType("suptracker.voeux_hc")
    m.__package__, m.__file__ = "suptracker", str(VX_PY)
    sys.modules[m.__name__] = m
    try:
        exec(compile(src, str(VX_PY), "exec"), m.__dict__)  # noqa: S102
    finally:
        del sys.modules[m.__name__]
    return m


def sample(con):
    """(gone, kept): codes of the latest campaign off / on the newest map, read by the plain-SQL reference (never liste.py)."""
    gone = sorted(REF.partis(con))
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    camp = [c for (c,) in con.execute("SELECT DISTINCT cod_aff_form FROM core.formation_year WHERE session = ? ORDER BY 1", [latest]).fetchall()]
    g = [c for c in camp if c in set(gone)]
    k = [c for c in camp if c not in set(gone)]
    return g[:: max(1, len(g) // 6)][:6], k[:: max(1, len(k) // 6)][:6]


class forced:
    """On a warehouse whose map leads nothing (synthetic), the first formation is declared off the map: the rule is the same."""
    def __init__(self, codes, lead=True):
        self.codes, self.lead = codes, lead

    def __enter__(self):
        self.orig = LI.absentes
        LI.absentes = lambda con: {"carte_session": 2027, "session": 2025, "codes": self.codes, **({"retirees": True} if self.lead else {})}

    def __exit__(self, *_):
        LI.absentes = self.orig


def hc1(con, V, gone, kept) -> list:
    bad = []
    for serie, dkey, mention in PROFILES:
        kw = dict(serie=serie, dkey=dkey, mention=mention)
        d = V.evaluate(con, gone + kept, **kw)
        alone = {v["cod_aff_form"]: v["zone"] for v in V.evaluate(con, kept, **kw)["voeux"]}
        for v in d["voeux"]:
            c = v["cod_aff_form"]
            if c in gone and v["status"] == "ok":
                if any(v.get(k) is not None for k in ("zone", "uncertain", "large", "hesite", "fiabilite")) or v.get("hors_carte") != 2027:
                    bad.append((serie, c, "still read", v.get("zone"), v.get("hors_carte")))
                if "taux_acces_ens" not in v or not v.get("etablissement"):
                    bad.append((serie, c, "figures lost"))
                if not v.get("lec"):
                    bad.append((serie, c, "the share cannot follow the average"))
            elif c in kept and (v["zone"] != alone[c] or v.get("hors_carte")):
                bad.append((serie, c, "zone moved", v["zone"], alone[c]))
        L, n = d["lecture"], sum(1 for v in d["voeux"] if v["cod_aff_form"] in gone and v["status"] == "ok")
        zones = [z for z in alone.values() if z]
        if L["zones"]["hors_carte"] != n or any(L["zones"][z] != zones.count(z) for z in ("securite", "cible", "ambitieux", "hors_profil")):
            bad.append((serie, "counts", L["zones"], n))
        if ("hors_carte" in [m["code"] for m in L["messages"]]) != (n > 0):
            bad.append((serie, "warning", n))
    return bad


def hc4(con, V, gone, kept) -> list:
    with forced(gone, lead=False):
        d = V.evaluate(con, gone + kept, serie="bg", dkey="MATHS|SES", mention="ab")
    ok = [v for v in d["voeux"] if v["status"] == "ok"]
    return [(v["cod_aff_form"], "no map leads, yet no zone") for v in ok if v.get("hors_carte") or v["zone"] is None]


def cut(js: str, a: str, b: str) -> str:
    i = js.index(a)
    return js[i:js.index(b, i)]


def hc23(con, V, js, gone, kept) -> list:
    bad = []
    d = V.evaluate(con, gone + kept, serie="bg", dkey="MATHS|SES", mention="ab")
    prog = f"""const VX_SITUATED = ["securite", "ouvert", "cible", "ambitieux", "hors_profil"];
const lectureOf = (p) => ({{ band: "ab", g: p.g, given: p.g }}), relireVue = (v) => ({{ ...v, zone: "securite", uncertain: false, large: true, hesite: false, fiabilite: "forte", _pm: {{ n: 7 }} }});
const READ_ZONES = VX_SITUATED, esc = (s) => String(s).replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";");
const zoneBadge = () => "ZONE", fiabiliteOf = () => null, smallCohortBadge = () => "SMALL", ZONES = {{ securite: 1 }};
{cut(js, "function readList(vx)", "// planb.usable")}
{cut(js, "const horsCarteHtml = ", "function absBadge(")}
{cut(js, "function zoneBadgeOf(", "// owner, 2026-12-16: the zone's reliability")}
{cut(js, "function zoneAxisNote(", "  // « Compléter ma liste »")} return "AXIS"; }}
{cut(js, "function zoneWhyData(", "  const L = f.lec")} return "WHY"; }}
const D = JSON.parse(require("fs").readFileSync(0, "utf8")), x = {{ hors_carte: '<b onclick="x">', zone: null, lec: null, taux_zone_source: {{ source: "fiche", taux: 90 }} }};
console.log(JSON.stringify({{ plain: readList(D.voeux), avg: voeuxLocal(D, {{ g: 12 }}), none: voeuxLocal(D, {{ g: null }}).lecture,
  badge: zoneBadgeOf(x), axis: zoneAxisNote(x), why: zoneWhyData(x, null), other: zoneBadgeOf({{ zone: "securite" }}) }}));"""
    r = nodefile.run(["node", "-e", prog], input=json.dumps(d, default=str), capture_output=True, text=True)
    if r.returncode:
        return [("node", r.stderr[-300:])]
    o = json.loads(r.stdout)
    want = json.loads(json.dumps(d["lecture"]))
    for k, got in (("readList", o["plain"]), ("no average", o["none"])):
        if got["zones"].get("hors_carte") != want["zones"]["hors_carte"] or [m["code"] for m in got["messages"]] != [m["code"] for m in want["messages"]] \
                or any(got["zones"][z] != want["zones"][z] for z in want["zones"]):
            bad.append(("HC2", k, got, want))
    if any(v.get("hors_carte") and (v.get("zone") or v.get("fiabilite") or v.get("large") or (v.get("position_moyenne") or {}).get("n") != 7) for v in o["avg"]["voeux"]):
        bad.append(("HC2", "the average gives the zone back"))
    b = o["badge"]
    if "ZONE" in b or "<b" in b or ": à vérifier</span>" not in b or "absente de la carte " not in b or "Demandez à l'établissement" not in b or "Pas de zone." not in b:
        bad.append(("HC3", "badge", b))
    if o["axis"] != "" or o["why"] is not None or o["other"] != "ZONE":
        bad.append(("HC3", "axis / why / other", o["axis"], o["why"], o["other"]))
    pages = {"Mes vœux": '<td data-label="Zone">${vxConnue(v) ? zoneBadgeOf(v) + filetTag(v, L) :', "one page": 'zoneBadgeOf(v, true) + filetTag(v, L, !prof.academie) + zoneShareLine(v, prof)',
             "shared list": 'v.status === "ok" && !v.hors_carte && v.zone && ZONES[v.zone] ? `${zoneBadgeOf(v, false, prof.serie)}'}
    bad += [("HC3", p, "does not draw the shared badge") for p, a in pages.items() if a not in js]
    for anchor in ('${name}${listeAbsenceHtml(v)}</td>${third}', '${name}${reo ? listeAbsenceHtml(v) : ""}</td>',
                   '${esc(arriveeTxt(v, lastYear()))}</div>` : ""}${listeAbsenceHtml(v)}`;'):
        if anchor not in js:
            bad.append(("HC3", "no map warning with the formation name", anchor))

    if js.count("+ (z.hors_carte || 0)") != 3 or not re.search(r'^  hors_carte: "[^"]+"', js, re.M):
        bad.append(("HC3", "« Autres » or the message misses these vœux"))
    return bad


PY = [("the zone stays", '"zone": None, "uncertain": None, "large": None,', '"uncertain": None, "large": None,'),
      ("the reliability stays", '"hesite": None, "fiabilite": None}', '"hesite": None}'),
      ("never counted", 'n["hors_carte"] = sum(1 for v in voeux if v.get("hors_carte"))', 'n["hors_carte"] = 0'),
      ("every vœu loses its zone", "if parti and c in absent:", "if parti:"),
      ("applied while no map leads", 'parti = abs_["carte_session"] if abs_.get("retirees") else None', 'parti = abs_["carte_session"]'),
      ("no warning", 'msgs.append(("warn", "hors_carte"))', "pass")]
JS = [("the average gives the zone back", "...(v.hors_carte ? { zone: null, uncertain: null, large: null, hesite: null, fiabilite: null } : {}), ", ""),
      ("browser never counts them", "n.hors_carte = vx.filter((v) => v.hors_carte).length;", "n.hors_carte = 0;"),
      ("browser gives no warning", 'if (n.hors_carte) msgs.push(["warn", "hors_carte"]);', ""),
      ("badge back to the zone's", "if (f && f.hors_carte) return horsCarteHtml(f);", ""),
      ("axis note kept", "const s = f && !f.hors_carte && f.taux_zone_source;", "const s = f && f.taux_zone_source;"),
      ("session unescaped", "absente de la carte ${esc(v.hors_carte)}", "absente de la carte ${v.hors_carte}"),
      ("shared list loses the map warning", "${name}${listeAbsenceHtml(v)}</td>${third}", "${name}</td>${third}")]


def run(db: Path, real: bool) -> list[dict]:
    con = duckdb.connect(str(db), read_only=True)
    try:
        gone, kept = sample(con) if real else ([], [])
        if not real:
            latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
            camp = [c for (c,) in con.execute("SELECT DISTINCT cod_aff_form FROM core.formation_year WHERE session = ? ORDER BY 1", [latest]).fetchall()]
            gone, kept = camp[:3], camp[3:9]
        py, js = VX_PY.read_text(encoding="utf-8"), APP.read_text(encoding="utf-8")

        def all_checks(V, js_):
            with forced(gone):                             # same rule on both warehouses; the real map's own answer is HC0
                a = hc1(con, V, gone, kept)
                b = hc23(con, V, js_, gone, kept)
            return {"HC1": a, "HC2-3": b, "HC4": hc4(con, V, gone, kept) if real else []}
        out = [{"check": k, "ok": not v, "detail": str(v[:3])} for k, v in all_checks(module(py), js).items()]
        if real:
            a = LI.absentes(con)
            ok = bool(gone) and bool(a.get("retirees")) and set(gone) <= set(a["codes"]) and not set(kept) & set(a["codes"])
            out.append({"check": "HC0 the sample is off / on the newest map for the site too", "ok": ok, "detail": f"{len(gone)} off, {len(kept)} on"})
        missed = []
        for name, a, b in PY + JS:
            src = py if (name, a, b) in PY else js
            if src.count(a) != 1:
                missed.append((name, f"anchor ×{src.count(a)}"))
                continue
            if not real and name == "applied while no map leads":
                continue                                   # HC4 reads real zones
            m = src.replace(a, b)
            try:
                res = all_checks(module(m), js) if src is py else all_checks(module(py), m)
            except Exception:  # noqa: BLE001 - a crash is a catch
                continue
            if not any(res.values()):
                missed.append((name, "missed"))
        out.append({"check": "HC5 mutants", "ok": not missed, "detail": f"{len(PY + JS) - len(missed)}/{len(PY + JS)} caught {missed}"})
        return out
    finally:
        con.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    a = ap.parse_args()
    res = run(a.db, a.real)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"][:600])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
