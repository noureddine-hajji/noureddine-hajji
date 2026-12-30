"""Red team of the accessibility step (audit 9, findings 1-4, 6, 8-11; owner's plan, step 10).

  AC1 focus and announcement (Node, a fake page): after a redraw the same button, else the heading, gets the focus back; a student who
      moved on is never pulled back; the change is said with the right count, and nothing is said when the list did not change
  AC2 the values under each chart (Node): every drawn value, « — » for a gap, estimates and small counts said, hostile names escaped
  AC3 wiring: every add / remove / compare button goes through the helpers; tabs have one Tab stop, Home and End; row headers; map name
  AC4 paper, zoom and forced colours: the tiles print, the comparator is not cut, the tab bar lets go of a very short screen
  AC5 mutation test: every seeded bug is caught

    python scripts/redteam_acces.py
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import redteam_robustesse as RB  # noqa: E402

STATIC = ROOT / "suptracker" / "static"
HOSTILE = "<img src=x onerror=alert(1)>"
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self):
        self.js, self.css = (STATIC / "app.js").read_text(), (STATIC / "style.css").read_text()


def tops(js: str, *names) -> str:
    out = [RB.top(js, n) for n in names]
    missing = [n for n, t in zip(names, out) if not t]
    if missing:
        raise RuntimeError(f"not found in the page: {missing}")
    return "\n".join(out)


FOCUS = """
const D = JSON.parse(require("fs").readFileSync(0, "utf8"));
const body = { tagName: "BODY", isConnected: true };
const mk = (tagName, disabled) => ({ tagName, disabled: !!disabled, isConnected: true, at: {}, hasAttribute(k) { return k in this.at; },
  setAttribute(k, v) { this.at[k] = v; }, focus() { document.activeElement = this; }, getBoundingClientRect() { return { top: this.y || 0, bottom: (this.y || 0) + 40 }; }, scrollIntoView() { this.y = 300; } });
const window = { innerHeight: 800 };
const st = { textContent: "avant" };
const document = { body, activeElement: body, getElementById: () => st };
let page = {};
const $view = { querySelector: (q) => page[q] || null };
(async () => {
  const out = {};
  const go = async (name, els, on, sels, msg) => { page = els; document.activeElement = on || body; st.textContent = "avant";
    await gardeFocus(Promise.resolve(), sels, msg); const a = document.activeElement;
    out[name] = [Object.keys(els).find((k) => els[k] === a) || (a === body ? "body" : "ailleurs"), a.at ? a.at.tabindex || "" : "", st.textContent]; };
  await go("same", { b: mk("BUTTON"), h1: mk("H1") }, null, ["b", "h1"], "dit");
  await go("gone", { h1: mk("H1") }, null, ["b", "h1"], "dit");
  await go("disabled", { b: mk("BUTTON", true), h1: mk("H1") }, null, ["b", "h1"], "dit");
  await go("moved", { b: mk("BUTTON"), h1: mk("H1") }, mk("INPUT"), ["b", "h1"], "dit");
  const mort = mk("BUTTON"); mort.isConnected = false;
  await go("detached", { b: mk("BUTTON") }, mort, ["b"], "dit");
  await go("silent", { b: mk("BUTTON") }, null, ["b"], "");
  out.dit = [listeDit(false, true, 4, "votre liste"), listeDit(true, false, 1, "votre liste"), listeDit(false, false, 9, "votre liste")];
  out.nom = [nomDe({ formation: D.h, etablissement: 'A "B"', cod_aff_form: "1" }, "Retirer"), nomDe({ cod_aff_form: "77" }, "Retirer")];
  process.stdout.write(JSON.stringify(out));
})();"""


@check("AC1 focus and announcement: same button, else the heading; never pulled back; said only when the list changed")
def ac1(c: Ctx):
    o = RB.node(RB.STUB + "\nconst fmt = (x) => String(x);\n" + tops(c.js, "gardeFocus", "nomDe", "listeDit") + FOCUS, {"h": HOSTILE})
    if o is None:
        return None, "skipped (node not installed)"
    want = {"same": ["b", "", "dit"], "gone": ["h1", "-1", "dit"], "disabled": ["h1", "-1", "dit"], "moved": ["ailleurs", "", "dit"],
            "detached": ["b", "", "dit"], "silent": ["b", "", "avant"]}
    bad = [(k, o[k]) for k, v in want.items() if o[k] != v]
    if o["dit"] != ["Formation ajoutée à votre liste : 4 formations", "Formation retirée de votre liste : 1 formation", ""]:
        bad.append(o["dit"])
    if "<img" in o["nom"][0] or o["nom"][0].count('"') != 2 or 'aria-label="Retirer : ' not in o["nom"][0] or "formation 77" not in o["nom"][1]:
        bad.append(o["nom"])
    return not bad, f"{len(want)} cases; problems {bad[:3]}"


CHART = """
const D = JSON.parse(require("fs").readFileSync(0, "utf8"));
const Y = [2022, 2023, 2024, 2025];
const line = lineChart(Y, [{ name: D.h, values: [12.34, null, 56, 7] }, { name: "B", values: [1, 2, 3, 4], marks: ["est", "est", "est", "pub"], hollow: [0, 1, 0, 0] }],
  { band: { name: "Bande", values: [{ lo: 10, hi: 20 }, null, { lo: 11, hi: 21 }, null] }, ranges: [{ i: 3, lo: 30, hi: 40, name: "Repère" }] });
const nb = lineChart(Y, [{ name: "N", values: [1, 2, 3, 4] }], { unit: "", yMax: 4 });
const bars = stackedBars([2024, 2025], [{ key: "a", name: D.h }, { key: "b", name: "Reste" }], [{ a: 1, b: 3 }, null]);
const cells = (h) => [...h.slice(h.indexOf("<table")).matchAll(/<tr>(.*?)<\\/tr>/gs)].map((r) => [...r[1].matchAll(/<t[hd][^>]*>(.*?)<\\/t[hd]>/gs)].map((x) => x[1].replace(/<[^>]+>/g, "").trim()));
process.stdout.write(JSON.stringify({ line: cells(line), nb: cells(nb), bars: cells(bars), raw: line + bars, vide: chartTable([], Y, () => "") }));"""


@check("AC2 values under each chart: every drawn value, gaps as « — », estimates and small counts said, names escaped")
def ac2(c: Ctx):
    prog = (RB.STUB + '\nconst fmt = (x, d = 1) => String(Number(Number(x).toFixed(d))).replace(".", ","); const narrow = () => false; const LOW_N_TXT = () => ""; const PHONE_CHART = () => false;\n'
            + tops(c.js, "COLORS", "DASHES", "seriesDash", "chartTable", "lineChart", "stackedBars") + CHART)
    o = RB.node(prog, {"h": HOSTILE})
    if o is None:
        return None, "skipped (node not installed)"
    esc = "&lt;img src=x onerror=alert(1)&gt;"
    bad = []
    if o["line"] != [["Année", esc, "B", "Bande", "Repère"], ["2022", "12,3 %", "1 % (estimation)", "10–20 %", "—"],
                     ["2023", "—", "2 % (effectif sous le seuil) (estimation)", "—", "—"], ["2024", "56 %", "3 % (estimation)", "11–21 %", "—"],
                     ["2025", "7 %", "4 %", "—", "30–40 %"]]:
        bad.append(("line", o["line"]))
    if o["nb"][1] != ["2022", "1"] or o["bars"] != [["Année", esc, "Reste"], ["2024", "25 %", "75 %"], ["2025", "—", "—"]]:
        bad.append(("counts or bars", o["nb"][1], o["bars"]))
    if "<img" in o["raw"] or o["vide"] or o["raw"].count('<th scope="row">') != 6 or o["raw"].count("<summary>Voir les chiffres") != 2:
        bad.append("raw name, empty table, or missing headers")
    return not bad, f"3 charts read; problems {bad[:2]}"


@check("AC3 wiring: add, remove and compare through the helpers; one Tab stop per tab bar, Home and End; row headers; map named")
def ac3(c: Ctx):
    js, bad = c.js, []
    for what, n in (("voeuAction(el.dataset.vxdel, viewVoeux", 2), ("voeuAction(el.dataset.voeu, after", 1), ("basketAction(b.dataset.rm, viewCompare", 1),
                    ("basketAction(b.dataset.cmp, drawCards", 1), ("gardeFocus(loadAppVoeux(marker)", 1), ('gardeFocus(viewParcours(), [`[data-pin=', 1),
                    ('${nomDe(v, "Retirer")}>Retirer', 4), ('${nomDe(v, "Voir un plan B")}>Voir un plan B', 1), ('<h2 id="vx-h">', 2)):
        if js.count(what) != n:
            bad.append((what, js.count(what)))
    if re.search(r"onclick = \(\) => \{ (?:voeux|voeuxApp)\.remove\(|onclick = \(\) => \{ basket\.toggle\(b\.", js):
        bad.append("a button still redraws without the focus")
    tabs, cards = RB.top(js, "bindTabs"), js[js.index("function drawCards()"):][:2200]
    if 'b.tabIndex = on ? 0 : -1' not in tabs or '"Home", "End"' not in tabs or "e.preventDefault()" not in tabs or 'tabindex="${n ? -1 : 0}" data-tab-key' not in js:
        bad.append("tabs")
    if "vise.focus({ preventScroll: true })" not in tabs or tabs.index("vise.focus") < tabs.index("scrollIntoView"):
        bad.append("a tile moves the page, not the focus")
    if "document.activeElement" not in cards or cards.index("document.activeElement") > cards.index("items.innerHTML") or not re.search(r"if \(carte \|\| cle\) \{[^\n]*b\.focus\(", cards):
        bad.append("a late answer drops the focus on the search page")
    if '.map(([l, fn]) => `<tr><th scope="row">${l}</th>' not in js:
        bad.append("comparator without row headers")
    if 'box.setAttribute("aria-label", "Carte des formations' not in js or 'zoomInTitle: "Zoomer", zoomOutTitle: "Dézoomer"' not in js or "zoomControl: true" in js:
        bad.append("map name or English zoom")
    return not bad, f"problems {bad[:4]}"


def media(css: str, query: str) -> str:
    """Every block of a media query, concatenated (balanced braces)."""
    out, i = "", 0
    while (i := css.find(query, i)) >= 0:
        j = css.index("{", i)
        depth, k = 1, j + 1
        while depth:
            depth += {"{": 1, "}": -1}.get(css[k], 0)
            k += 1
        out, i = out + css[j + 1:k - 1], k
    return out


@check("AC4 paper, zoom, forced colours: tiles and zone print, comparator whole, short screens freed, states visible")
def ac4(c: Ctx):
    p, bad = media(c.css, "@media print"), []
    if "button:not(.sum-tile):not(.sum-part) { display: none !important; }" not in p or re.search(r"[,\s]button \{ display: none", p):
        bad.append("the tiles do not print")
    if ".card.summary { break-inside: auto; }" not in p or not re.search(r"\.zone-pill \{ background: #fff !important; color: #000 !important", p):
        bad.append("first page or zone")
    if "table.cmp { table-layout: fixed" not in p or ".scroll:has(> table.cmp) { overflow: visible; }" not in p:
        bad.append("comparator cut")
    if "table.cmp td * { white-space: normal !important; max-width: 100%; }" not in p:
        bad.append("a label printed over the next column")
    if ".tabbar { position: static; }" not in media(c.css, "@media (max-height: 420px)"):
        bad.append("short screen")
    f = media(c.css, "@media (forced-colors: active)")
    if "forced-color-adjust: none" not in f or "Highlight" not in f:
        bad.append("forced colours")
    if not re.search(r"\.chart-vals > summary \{ min-height: 44px", c.css) or "display: flex" in re.search(r"\.chart-vals > summary \{[^}]*\}", c.css).group(0):
        bad.append("the fold under a chart: 44 px and its arrow")
    return not bad, f"problems {bad[:4]}"


MUTANTS = [
    ("js", "a student who moved on is pulled back", "if (on && on !== document.body && on.isConnected) return;", "", "AC1"),
    ("js", "a disabled button takes the focus", "find((x) => x && !x.disabled);\n    if (!to)", "find((x) => x);\n    if (!to)", "AC1"),
    ("js", "said although nothing changed", 'return avant === apres ? "" : `Formation', "return `Formation", "AC1"),
    ("js", "added said for removed", '${apres ? "ajoutée à" : "retirée de"}', '${avant ? "ajoutée à" : "retirée de"}', "AC1"),
    ("js", "raw name in the button", 'aria-label="${esc(`${mots} : ', 'aria-label="${String(`${mots} : ', "AC1"),
    ("js", "a gap read as zero", 'if (s.values[i] == null) return "—";', "", "AC2"),
    ("js", "an estimate not said", '${s.marks?.[i] === "est" ? \' <span class="small">(estimation)</span>\' : ""}', "", "AC2"),
    ("js", "raw series name", '<th scope="col">${esc(n)}</th>', '<th scope="col">${n}</th>', "AC2"),
    ("js", "counts said as shares", "normalize ? `${fmt(100 * v / totals[i], 1)} %` : fmt(v)", "fmt(v)", "AC2"),
    ("js", "every tab a Tab stop", "      b.tabIndex = on ? 0 : -1;", "", "AC3"),
    ("js", "tile focus lost", "vise.focus({ preventScroll: true });", "", "AC3"),
    ("js", "late redraw drops the focus", "if (b) b.focus({ preventScroll: true }); }\n    bindCarte", "}\n    bindCarte", "AC3"),
    ("js", "comparator label an ordinary cell", '.map(([l, fn]) => `<tr><th scope="row">${l}</th>', ".map(([l, fn]) => `<tr><td>${l}</td>", "AC3"),
    ("css", "tiles hidden on paper", "button:not(.sum-tile):not(.sum-part) {", "button {", "AC4"),
    ("css", "comparator cut on paper", "table.cmp { table-layout: fixed;", "table.cmp {", "AC4"),
    ("css", "a label printed over the next column", "table.cmp td * { white-space: normal !important;", "table.cmp td * {", "AC4"),
    ("css", "tab bar fixed on a short screen", "{ .tabbar { position: static; } }", "{ }", "AC4"),
]


@check("AC5 mutation test: every seeded bug is caught")
def ac5(c: Ctx):
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    missed = []
    for f, name, a, b, target in MUTANTS:
        src = getattr(c, f)
        if src.count(a) != 1:
            missed.append(f"{name} (anchor {src.count(a)})")
            continue
        setattr(c, f, src.replace(a, b))
        try:
            caught = by[target](c)[0] is False                # a crash proves nothing: it is reported as missed
        except Exception:  # noqa: BLE001
            caught = False
        finally:
            setattr(c, f, src)
        if not caught:
            missed.append(name)
    return not missed, f"{len(MUTANTS) - len(missed)}/{len(MUTANTS)} caught; missed {missed}"


def run(checks=None) -> list[dict]:
    c, out = Ctx(), []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t, 1)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--checks")
    a = ap.parse_args(argv)
    res = run(set(a.checks.split(",")) if a.checks else None)
    for r in res:
        print("SKIP" if r["ok"] is None else "PASS" if r["ok"] else "FAIL", r["check"], "—", r["detail"], f"({r['s']} s)")
    return 1 if any(r["ok"] is False for r in res) else 0


if __name__ == "__main__":
    sys.exit(main())
