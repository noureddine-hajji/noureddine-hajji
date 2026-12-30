"""Red team of audit 14, « protections » (28 December 2026): the data build never holds the key that puts the site online.

CO1 scripts/construit.py: what the build made arrives whole; a file too many or missing, a link, a folder, an oversized or false database, a
    report that is not text, a list that is not digests are refused, nothing written
CO2 suptracker-data.yml: read-only by default; the two jobs that write install nothing, run python3 from the repository only, and check the
    hand-over before anything else; no job that installs or reads outside files holds a key; publishing waits for a build that succeeded
CO3 the step that publishes, replayed: an input changed on the branch during the build stops it before anything is published
CO4 an académie the ministry never named is refused on the two costly routes; every real name, and none, answers as before
CO6 an impossible profile (specialties beside a bac technologique or professionnel, a series beside a bac général) is refused on every
    shared route; an unknown series answers as « not given » and is never shared; the profiles the page sends are kept as before
CO5 mutants: each seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
WF = ROOT.parent / ".github" / "workflows" / "suptracker-data.yml"
CHECKS = []


def lire_workflow(txt: str) -> dict:
    """The workflow as GitHub reads it: a key written twice at one level is refused (PyYAML keeps the last one, in silence)."""
    import yaml

    class Strict(yaml.SafeLoader):
        pass

    def sans_doublon(loader, node, deep=False):
        cles = [loader.construct_object(k, deep=True) for k, _ in node.value]
        if len(cles) != len(set(map(str, cles))):
            raise ValueError(f"key written twice, line {node.start_mark.line + 1}: {sorted({str(k) for k in cles if cles.count(k) > 1})}")
        return yaml.SafeLoader.construct_mapping(loader, node, deep)
    Strict.add_constructor("tag:yaml.org,2002:map", sans_doublon)
    return yaml.load(txt, Strict)  # noqa: S506 (a SafeLoader)


def check(name):
    return lambda fn: CHECKS.append((name, fn)) or fn


class Ctx:
    def __init__(self, src: dict | None = None, db: str | None = None):
        self.over, self.db = src or {}, db

    def src(self, k):
        return self.over.get(k) or {"wf": WF, "py": ROOT / "scripts" / "construit.py", "api": apitext.API,
                                    "hfp": ROOT / "scripts" / "harvest_fingerprint.sh"}[k].read_text(encoding="utf-8")

    def module(self):
        m = types.ModuleType("construit_essai")
        exec(compile(self.src("py"), "construit.py", "exec"), m.__dict__)  # noqa: S102 (our own file, or a seeded bug of it)
        return m


def _faux(data: Path, C):
    for n in C.TOUS:
        p = data / n
        p.parent.mkdir(parents=True, exist_ok=True)
        if n in C.BASES:
            p.write_bytes(b"12345678DUCK" + n.encode())
        else:
            p.write_text(json.dumps({"parcoursup_2025": {"sha256": "a" * 64}, "autre": {"error": "absent"}}) if n == C.MANIFESTE else "{}")


@check("CO1 the hand-over: whole when honest, refused with nothing written on the first thing out of place")
def co1(c):
    C, bad = c.module(), []
    petit = 200
    def cas(nom, abime, passe=False):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            _faux(t / "a", C)
            C.emballer(t / "d", t / "a")
            C.MAX_BASE = C.MAX_TEXTE = petit
            abime(t / "d", t)
            (t / "b").mkdir()
            try:
                C.deballer(t / "d", t / "b")
                ok = all((t / "b" / n).read_bytes() == (t / "a" / n).read_bytes() for n in C.TOUS)
            except (ValueError, OSError):
                ok = False
            if ok is not passe or not passe and any(p.is_file() for p in (t / "b").rglob("*")):
                bad.append(nom)
    B, M = "suptracker.duckdb", "raw__manifest.json"
    cas("honest", lambda d, t: None, True)
    cas("one file too many", lambda d, t: (d / "git_push_retry.sh").write_text("x"))
    cas("a folder", lambda d, t: (d / "scripts").mkdir())
    cas("a database missing", lambda d, t: (d / B).unlink())
    cas("an empty database", lambda d, t: (d / B).write_bytes(b""))
    cas("not a database", lambda d, t: (d / B).write_bytes(b"#!/bin/sh\nexit 0\n"))
    cas("too large", lambda d, t: (d / B).write_bytes(b"12345678DUCK" + b"x" * petit))
    cas("a link", lambda d, t: ((d / B).unlink(), (d / B).symlink_to(t / "a" / B)))
    cas("a report not text", lambda d, t: (d / "verification__persona.md").write_bytes(b"\xff\xfe\x00"))
    cas("a report not JSON", lambda d, t: (d / "verification__persona.json").write_text("{"))
    for faux in ("[]", "{}", '{"x": 1}', '{"x": {"sha256": "zz"}}', '{"x": {"sha256": "$(id)"}}', '{"x": {}}'):
        cas(f"list {faux}", lambda d, t, f=faux: (d / M).write_text(f))
    return not bad, f"17 hand-overs; problems {bad[:5]}"


@check("CO2 the workflow: the jobs that write install nothing and check first; the others hold no key")
def co2(c):
    try:
        w, bad = lire_workflow(c.src("wf")), []
    except ValueError as e:
        return False, f"suptracker-data.yml: {e}"
    if set(w.get("env") or {}) != {"SUPTRACKER_RETIRES_CLE", "AUTRES_ENTREES"}:
        bad.append(("the variables of the whole run", sorted(w.get("env") or {})))
    for f in sorted(WF.parent.glob("*.yml")):
        if f != WF:
            try:
                lire_workflow(f.read_text(encoding="utf-8"))
            except ValueError as e:
                bad.append((f.name, str(e)))
    if w.get("permissions") != {"contents": "read"}:
        bad.append(("default", w.get("permissions")))
    ecrit = {k for k, j in w["jobs"].items() if (j.get("permissions") or {}).get("contents") == "write"}
    if ecrit != {"publier", "probe-ecrire"} or any(set(j["permissions"]) != {"contents"} for j in w["jobs"].values() if "permissions" in j):
        bad.append(("write", sorted(ecrit)))
    for k, j in w["jobs"].items():
        for e in j["steps"]:
            run, txt = e.get("run", ""), json.dumps(e)
            if k in ecrit:
                fait = "\n".join(re.sub(r"(^|\s)#.*", "", x) for x in run.splitlines())           # the commands, not the comments
                if re.search(r"\b(pip|npm|npx|curl|wget|apt|apt-get|uv)\b|\bpython (?!3)|\bpython3 (?!scripts/(construit|moisson|build_inputs|entrepot)\.py\b)", fait) \
                        or str(e.get("uses", "")).split("@")[0] not in ("", "actions/checkout", "actions/download-artifact"):
                    bad.append((k, "more than writing", (run or txt)[:80]))
            elif k != "harvest-changed" and ("github.token" in txt or "GIT_PUSH_TOKEN" in txt
                                             or str(e.get("uses", "")).startswith("actions/checkout") and (e.get("with") or {}).get("persist-credentials") is not False):
                bad.append((k, "a key at hand", txt[:80]))
    pub, lire = w["jobs"]["publier"], w["jobs"]["build-data"]
    der = pub["steps"][-1]["run"]
    if not der.lstrip().startswith('python3 scripts/construit.py deballer "$RUNNER_TEMP/construit"\n'):
        bad.append("written before being checked")
    if not w["jobs"]["probe-ecrire"]["steps"][-1]["run"].lstrip().startswith("python3 scripts/moisson.py deballer "):
        bad.append("probe written before being checked")
    if pub["needs"] != "build-data" or "needs.build-data.result == 'success'" not in str(pub.get("if")) or w["jobs"]["probe-ecrire"]["needs"] != "probe":
        bad.append(("waits", pub["needs"], pub.get("if")))
    if set(lire.get("outputs") or {}) != {"code", "moisson", "autres"} or "${{ needs" in der or "${{ inputs" in json.dumps(w["jobs"]["probe-ecrire"]):
        bad.append("an output of the build written into a command")
    return not bad, f"{len(w['jobs'])} jobs; problems {bad[:4]}"


@check("CO3 the step that publishes, replayed: an input changed meanwhile stops it before the publication")
def co3(c):
    import yaml
    der = yaml.safe_load(c.src("wf"))["jobs"]["publier"]["steps"][-1]["run"]
    bad = []
    src = c.src("wf")
    ligne = next(x for x in src.splitlines() if "git ls-files -s -- $inputs scripts/verify_ground_truth.py" in x)
    vus = c.src("hfp") + yaml.safe_load(src)["env"]["AUTRES_ENTREES"]
    bad += [("an input published without being compared", x) for x in re.findall(r"(?:data|docs|scripts)/[\w./*\-]+|pyproject\.toml|requirements\*", ligne.split("; cut ")[0]) if x not in vus]
    for nom, code, moisson, avant, attendu in (("same inputs", None, None, "", (0, True)), ("code changed", "autre", None, "", (1, False)), ("a source changed", None, None, "autre", (1, False)),
                                               ("harvest changed", None, "autre", "", (1, False)), ("no output", "", "", "", (1, False))):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            env = {**os.environ, "RUNNER_TEMP": str(t), "GITHUB_REF_NAME": "main", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null"}
            for d in ("scripts", "data/raw", "data/verification"):
                (t / d).mkdir(parents=True)
            (t / "scripts" / "harvest_fingerprint.sh").write_text("echo moisson1\n")
            (t / "scripts" / "build_inputs.py").write_text("print('code.py')\n")
            (t / "scripts" / "construit.py").write_text("open('ordre','a').write('controle ')\n")
            (t / "scripts" / "entrepot.py").write_text("import sys\nopen('ordre','a').write(sys.argv[1]+' ')\nopen('data/entrepot.json','w').write('{}')\n")
            (t / "scripts" / "git_push_retry.sh").write_text("printf 'pousse' >> ordre\n")
            (t / "code.py").write_text("1\n")
            (t / "data" / "raw" / "manifest.json").write_text('{"a": {"sha256": "b"}}')
            (t / "data" / "verification" / "v.md").write_text("v")
            for x in ("git init -q", "git add code.py scripts data/verification"):
                subprocess.run(x.split(), cwd=t, env=env, check=True)
            vrai = subprocess.run("git ls-files -s -- code.py | sha256sum | cut -d' ' -f1", shell=True, cwd=t, env=env, capture_output=True, text=True).stdout.strip()
            vide = subprocess.run("git ls-files -s -- data/sources | sha256sum | cut -d' ' -f1", shell=True, cwd=t, env=env, capture_output=True, text=True).stdout.strip()
            env |= {"AUTRES_ENTREES": "data/sources", "LU_AUTRES": avant or vide, "LU_CODE": vrai if code is None else code, "LU_MOISSON": "moisson1" if moisson is None else moisson}
            r = subprocess.run(["bash", "-ec", der], cwd=t, env=env, capture_output=True, text=True, timeout=60)
            ordre = (t / "ordre").read_text() if (t / "ordre").exists() else ""
            if (r.returncode, "publier" in ordre) != attendu or attendu[1] and ordre != "controle publier verifier pousse":
                bad.append((nom, r.returncode, ordre, r.stderr[-160:]))
    return not bad, f"5 runs; problems {bad[:2]}"


@check("CO4 (--real) an académie nobody named is refused on the two costly routes; the real ones and none answer")
def co4(c):
    js = c.src("api")
    manque = [x for x in ("moyenne, _academie(academie)\n", "    academie = _academie(academie)\n    cod = CSV.principal(", "_stage2(dkey, mention, type, acad, sex,") if js.count(x) != 1]
    if manque or not c.db:
        return not manque, f"missing {manque}" if manque else "wiring only (no --real)"
    from fastapi.testclient import TestClient

    from suptracker import api
    os.environ["SUPTRACKER_DB"] = c.db
    api._con.cache_clear()
    api._academies.cache_clear()
    bad, n = [], 0
    with TestClient(api.app) as cl:
        noms = [r["acad_mies"] for r in api.rows("SELECT DISTINCT acad_mies FROM core.formation_year WHERE acad_mies IS NOT NULL")]
        P = {"serie": "bg", "spe1": "MATHS", "spe2": "PC", "mention": "b"}
        for a, code in [*((x, 200) for x in (None, "", "Lyon", "Besançon", "Besancon")), *((x, 422) for x in ("zz1", "lyon", "Lyon ", "<b>"))]:
            q = P if a is None else {**P, "academie": a}
            got = [cl.get("/api/planb/4157", params=q).status_code, cl.post("/api/planb", json={"params": "&".join(f"{k}={v}" for k, v in {**q, "cod": "4157"}.items())}).status_code,
                   cl.get("/api/journey/stage2", params={**q, "type": "zz"}).status_code]
            n += 3
            if code == 422 and set(got) != {422} or code == 200 and got[:2] != [200, 200]:
                bad.append((a, got))
        bad += [x for x in noms if api._academie(x) != x]
        voc = cl.get("/api/journey/vocab").json()["academies"]
        bad += [("offered by the page, refused", x) for x in voc if x not in noms]
    return not bad, f"{n} requests, {len(noms)} names; problems {bad[:3]}"


VOIE_ROUTES = ("/api/carte/zones", "/api/journey/stage1", "/api/journey/stage2", "/api/planb/{cod}")


@check("CO6 (--real) an impossible profile is refused on the shared routes; an unknown series is answered and never shared")
def co6(c):
    js = c.src("api")
    need = ['if d.get("serie") in ("bt", "bp") and (d.get("spe1") or d.get("spe2")) or d.get("serie", "bg") == "bg" and d.get("voie"):',
            'if serie in ("bt", "bp") and voie and VO.valid(_con().cursor(), serie, voie) is None:\n        request.state.hors_partage = True',
            'if any(x and x not in J.SPECIALTIES for x in (spe1, spe2)):\n        request.state.hors_partage = True',
            'fine="moyenne" in request.query_params or getattr(request.state, "hors_partage", False),',
            *(f'@app.get("{r}", dependencies=[Depends(_voie_connue)])' for r in VOIE_ROUTES)]
    manque = [x[:70] for x in need if js.count(x) != 1]
    if manque or not c.db:
        return not manque, f"missing {manque}" if manque else "wiring only (no --real)"
    from fastapi.testclient import TestClient

    from suptracker import api
    os.environ["SUPTRACKER_DB"] = c.db
    api._con.cache_clear()
    bad, n = [], 0
    with TestClient(api.app) as cl:
        # every route whose shared answer reads a voie or a specialty carries the guard: a new one without it is seen here
        for r in api.app.routes:
            noms = {p.alias for p in getattr(r, "dependant", None).query_params} if getattr(r, "dependant", None) else set()
            pol = api.CACHE.policy(r.path.replace("{cod}", "1")) if noms else None
            if noms & {"voie", "spe1", "spe2"} and (pol or (None,))[0] == api.CACHE.PUBLIC and r.path not in VOIE_ROUTES:
                bad.append(("shared, reads a profile, no guard", r.path))
        voc = cl.get("/api/journey/vocab").json()["voies"]
        bt, bp = voc["bt"][0]["code"], voc["bp"][0]["code"]
        # samples whose answer does read the series (checked below): a type without formations would answer the same to everyone
        diplome = cl.get("/api/carte").json()["types"]["bts production"]
        BASE = {"/api/carte/zones": {"diplome": diplome, "mention_bac": "ab"}, "/api/journey/stage2": {"type": "bts production", "mention": "ab"},
                "/api/planb/4600": {"mention": "ab"}}
        G = {"spe1": "MATHS", "spe2": "PC"}
        for url, base in BASE.items():
            def ask(**q):
                r = cl.get(url, params={**base, **q})
                return r.status_code, "no-store" not in r.headers.get("cache-control", "") and "s-maxage" in r.headers.get("cache-control", ""), r.json()
            rien = {s: ask(serie=s)[2] for s in ("bt", "bp")}
            if all(ask(serie=s, voie=v["code"])[2] == rien[s] for s in ("bt", "bp") for v in voc[s]):
                bad.append((url, "no series changes this answer: the sample proves nothing"))
            if ask(serie="bg", spe1="mATHS", spe2="PC") != (200, False, ask(serie="bg", **G)[2]):
                bad.append((url, "a specialty written another way: shared, or read differently"))
            cas = [("bg", G, 200, True), ("bg", {**G, "voie": bt}, 422, False), ("bg", {**G, "voie": "zz1"}, 422, False), ("bg", {**G, "voie": ""}, 200, True)]
            for s, vraie, autre in (("bt", bt, bp), ("bp", bp, bt)):
                cas += [(s, {}, 200, True), (s, {"voie": vraie}, 200, True), (s, {"voie": "autre"}, 200, True), (s, {"voie": "zz1"}, 200, False),
                        (s, {"voie": autre}, 200, False), (s, {"spe1": "MATHS"}, 422, False), (s, {"spe2": "zz1"}, 422, False), (s, G, 422, False)]
            for s, q, code, garde in cas:
                got = ask(serie=s, **q)
                n += 1
                if got[:2] != (code, garde) or code == 200 and not garde and got[2] != rien[s]:
                    bad.append((url, s, q, got[:2]))
        # Mes vœux is never shared: its rules do not change
        r = cl.post("/api/voeux", json={"params": "ids=4157&serie=bt&mention=ab&voie=zz1"})
        if r.status_code != 200 or "no-store" not in r.headers.get("cache-control", ""):
            bad.append(("voeux", r.status_code))
    return not bad, f"{n} requests; problems {bad[:3]}"


MUTANTS = [
    ("CO1", "any file accepted", "py", "if set(vus) != {plat(n) for n in TOUS}:", "if not set(vus) >= {plat(n) for n in TOUS}:"),
    ("CO1", "a link followed", "py", "if p.is_symlink() or not p.is_file():\n", "if not p.is_file():\n"),
    ("CO1", "any size", "py", "if not 0 < p.stat().st_size < (MAX_BASE if base else MAX_TEXTE):", "if not 0 < p.stat().st_size:"),
    ("CO1", "any database", "py", 'if f.read(12)[8:] != b"DUCK":', "if not f.read(12):"),
    ("CO1", "any list", "py", 'if not isinstance(m, dict) or not m or any(', "if not isinstance(m, dict) or not m or not any("),
    ("CO2", "a key written twice", "wf", "  AUTRES_ENTREES: ", "env:\n  AUTRES_ENTREES: "),
    ("CO2", "the removed contacts' key lost", "wf", "  SUPTRACKER_RETIRES_CLE: ${{ secrets.SUPTRACKER_RETIRES_CLE }}\n", ""),
    ("CO2", "write for every job", "wf", "permissions:\n  contents: read ", "permissions:\n  contents: write "),
    ("CO2", "the key back in the build", "wf", "      - name: Build warehouse\n", "      - name: Build warehouse\n        env:\n          X: ${{ github.token }}\n"),
    ("CO2", "packages in the job that writes", "wf", '          python3 scripts/construit.py deballer', '          pip install duckdb\n          python3 scripts/construit.py deballer'),
    ("CO2", "published after a red build", "wf", " && needs.build-data.result == 'success' }}", " }}"),
    ("CO3", "a changed input published", "wf", 'nothing is published, start the build again"; exit 1', 'nothing is published, start the build again"'),
    ("CO3", "the harvest not compared", "wf", '|| [ "$(bash scripts/harvest_fingerprint.sh)" != "$LU_MOISSON" ]', ""),
    ("CO3", "a source not compared", "wf", " || \\\n             [ \"$(git ls-files -s -- $AUTRES_ENTREES | sha256sum | cut -d' ' -f1)\" != \"$LU_AUTRES\" ]; then", "; then"),
    ("CO3", "the salaries forgotten", "wf", "data/sources data/salaires/*.csv.gz docs/robustesse/facteur-resultat.json\"", "data/sources docs/robustesse/facteur-resultat.json\""),
    ("CO4", "Plan B takes any name", "api", "    academie = _academie(academie)\n    cod = CSV.principal(", "    cod = CSV.principal("),
    ("CO6", "specialties accepted beside a bac techno", "api", 'if d.get("serie") in ("bt", "bp") and (d.get("spe1") or d.get("spe2")) or ', "if "),
    ("CO6", "a series accepted beside a bac général", "api", ' or d.get("serie", "bg") == "bg" and d.get("voie"):', ":"),
    ("CO6", "an unknown series shared", "api", " is None:\n        request.state.hors_partage = True\n", " is None:\n        return\n"),
    ("CO6", "another spelling shared", "api", "    if any(x and x not in J.SPECIALTIES for x in (spe1, spe2)):\n        request.state.hors_partage = True\n", ""),
    ("CO6", "the mark not read", "api", ' or getattr(request.state, "hors_partage", False)', ""),
    *(("CO6", f"{r} without the guard", "api", f'@app.get("{r}", dependencies=[Depends(_voie_connue)])', f'@app.get("{r}")') for r in VOIE_ROUTES),
]


@check("CO5 mutants: each seeded bug is caught by the check it targets")
def co5(c):
    par, manque = {n.split()[0]: f for n, f in CHECKS}, []
    for cible, nom, k, a, z in MUTANTS:
        t = Ctx().src(k)
        if t.count(a) != 1 or par[cible](Ctx({k: t.replace(a, z)}))[0]:
            manque.append(f"{nom} ({t.count(a)})")
    return not manque, f"{len(MUTANTS) - len(manque)}/{len(MUTANTS)} caught; missed {manque}"


def run(db: str | None = None, checks: set | None = None) -> list[dict]:
    out = []
    for name, fn in CHECKS:
        if checks and name.split()[0] not in checks:
            continue
        try:
            ok, d = fn(Ctx(db=db))
        except Exception as e:  # noqa: BLE001
            ok, d = False, f"{type(e).__name__}: {e}"
        out.append({"check": name, "ok": bool(ok), "detail": str(d)})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    a = ap.parse_args()
    res = run(a.db if a.real else None)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "\n      ", r["detail"][:900])
    sys.exit(0 if all(r["ok"] for r in res) else 1)
