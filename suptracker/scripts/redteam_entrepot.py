"""Red team of sprint A5.2 (owner, 2026-12-06): the databases as release assets, fetched digest-checked, and the Vercel deploy
from a GitHub Action (scripts/entrepot.py, .github/workflows/suptracker-deploiement.yml).

    python scripts/redteam_entrepot.py [--real]

  ET1 fetching from a local server: the three files arrive byte for byte; a second run downloads nothing; a wrong file (same
      size, other bytes) is refused and the file in place is left as it was, no partial file kept; a longer file is refused; a
      connection cut half way is tried again and lands; a missing asset fails after the tries; a host other than github.com or
      127.0.0.1 is refused before any request
  ET2 the pointer: every hostile pointer is refused (tag, depot, files, digests, sizes, version); what « publier » writes reads
      back; the tag is the day + 12 hex of the digests, recomputed here independently
  ET3 publishing against a local GitHub API: one release per content (make_latest false, the commit targeted), three octet-stream
      uploads, the pointer written only after every upload matched; a second run uploads nothing; a stale asset is replaced; an
      upload GitHub stored wrong fails with no pointer; pruning keeps the newest releases, never the one just published and never
      a release of another kind (miroir-*), deleting each pruned release AND its tag; a missing database publishes nothing
  ET4 workflows: the data workflow publishes and checks BEFORE its commit and commits the pointer; the deploy workflow is never
      triggered by a pull request, deploys production only from main, pins the Vercel CLI, fetches and checks the databases
      before building, deploys prebuilt, validates the address, ends green deploying nothing without its secret, checks a
      preview with suptracker-apercu; (--real) a committed pointer matches the committed databases
  ET5 docs: README section, CLAUDE.md rule, the owner's click-by-click page, test file and its CI duration
  ET6 mutation test: each seeded bug in the script, the workflows and the prune is caught
  ET7 the prune before `vercel build` (scripts/bundle.py --elaguer): on a crafted project folder with the real .vercelignore,
      every file it drops is deleted (the release's sources_brutes.duckdb, never committed, included), every file the site
      needs stays; the files left equal what an independent reading of .vercelignore keeps (redteam_metiers.vercel_ignored)
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import http.server
import importlib.util
import json
import os
import re
import socket
import sys
import tempfile
import threading
import time
import urllib.parse
from contextlib import contextmanager
from pathlib import Path
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
SCRIPT = ROOT / "scripts" / "entrepot.py"
BUNDLE = ROOT / "scripts" / "bundle.py"
WORKFLOWS = REPO / ".github" / "workflows"
NOMS = ("suptracker.duckdb", "rapport_textes.duckdb", "sources_brutes.duckdb")
DEPOT = "proprio/depot"
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def charger(source: str | None = None, nom: str = "entrepot_rt"):
    """The script as a module (from its text, so a mutant can be loaded); its waits are made instant."""
    src = source if source is not None else SCRIPT.read_text()
    spec = importlib.util.spec_from_loader(nom, loader=None)
    m = importlib.util.module_from_spec(spec)
    m.__dict__["__file__"] = str(SCRIPT)
    exec(compile(src, str(SCRIPT), "exec"), m.__dict__)          # noqa: S102 (our own file)
    m.time = type("T", (), {"sleep": staticmethod(lambda s: None), "time": time.time, "monotonic": time.monotonic})
    return m


class Ctx:
    def __init__(self, real: bool = False):
        self.real = real
        self.src = SCRIPT.read_text()
        self.bundle = BUNDLE.read_text()
        self.ignore = (ROOT / ".vercelignore").read_text()
        self.workflows = {p.name: p.read_text() for p in sorted(WORKFLOWS.glob("*.yml"))}
        self.readme = (ROOT / "README.md").read_text()
        self.claude = memoire.texte()
        self.durations = (ROOT / "tests" / "durations.json").read_text()
        self.doc = (ROOT / "docs" / "deploiement.md").read_text() if (ROOT / "docs" / "deploiement.md").exists() else ""
        self.deploiement = (ROOT / "scripts" / "deploiement.py").read_text()
        self.action = (REPO / ".github" / "actions" / "entrepot" / "action.yml").read_text()
        self.vercel_json = (ROOT / "vercel.json").read_text()
        import subprocess
        self.suivis = subprocess.run(["git", "ls-files", "--", *[f"data/{n}" for n in NOMS]], cwd=ROOT,
                                     capture_output=True, text=True).stdout.split()


# ------------------------------------------------------------------------------------------------------------ local servers
@contextmanager
def serveur(handler_cls):
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        yield srv, f"http://127.0.0.1:{srv.server_address[1]}"
    finally:
        srv.shutdown()
        srv.server_close()


def fichiers_test(seed: int = 1) -> dict[str, bytes]:
    return {n: hashlib.sha256(f"{seed}:{n}".encode()).digest() * (300 + 97 * i) for i, n in enumerate(NOMS)}


def pointeur_de(files: dict[str, bytes], tag: str = "entrepot-2026-12-08-0123456789ab") -> dict:
    return {"version": 1, "depot": DEPOT, "tag": tag,
            "fichiers": {n: {"sha256": hashlib.sha256(b).hexdigest(), "taille": len(b)} for n, b in files.items()}}


def telechargement(assets: dict[str, bytes], mode: dict):
    """A release download server: /<depot>/releases/download/<tag>/<name>. mode: coupe (name -> times to cut half way)."""
    class H(http.server.BaseHTTPRequestHandler):
        hits: list = []

        def log_message(self, *a):
            pass

        def do_GET(self):
            H.hits.append(self.path)
            m = re.fullmatch(rf"/{re.escape(DEPOT)}/releases/download/([^/]+)/([^/]+)", self.path)
            n = urllib.parse.unquote(m.group(2)) if m else None
            if n not in assets:
                self.send_response(404)
                self.end_headers()
                return
            b = assets[n]
            self.send_response(200)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            if mode.get("coupe", {}).get(n, 0) > 0:
                mode["coupe"][n] -= 1
                self.wfile.write(b[: len(b) // 2])
                self.wfile.flush()
                self.connection.shutdown(2)
                return
            self.wfile.write(b)
    return H


# ------------------------------------------------------------------------------------------------------------ ET1 fetching
def fetch_ok(mod) -> tuple[bool, str]:
    bad = []
    files = fichiers_test()
    with tempfile.TemporaryDirectory() as d:
        data = Path(d)
        (data / "entrepot.json").write_text(json.dumps(pointeur_de(files)))
        mode: dict = {}
        H = telechargement(dict(files), mode)
        with serveur(H) as (_, base):
            os.environ["SUPTRACKER_ENTREPOT_BASE"] = base
            try:
                got = mod.recuperer(data)
                if sorted(got) != sorted(NOMS) or any((data / n).read_bytes() != b for n, b in files.items()):
                    bad.append("the three files do not arrive byte for byte")
                if not all(p.startswith(f"/{DEPOT}/releases/download/entrepot-2026-12-08-0123456789ab/") for p in H.hits):
                    bad.append(f"a request outside the release {H.hits[:2]}")
                H.hits.clear()
                if mod.recuperer(data) != [] or H.hits:
                    bad.append("a file already matching is downloaded again")
                if mod.verifier(data) != []:
                    bad.append("verifier reports a difference on matching files")
                # a wrong file of the same size: refused, the file in place untouched, no partial file
                good = files["suptracker.duckdb"]
                (data / "suptracker.duckdb").write_bytes(b"x" * len(good))
                H2 = telechargement({**files, "suptracker.duckdb": b"y" * len(good)}, {})
            finally:
                pass
        with serveur(H2) as (_, base2):
            os.environ["SUPTRACKER_ENTREPOT_BASE"] = base2
            try:
                mod.recuperer(data)
                bad.append("a file whose digest differs from the pointer is accepted")
            except mod.Erreur:
                if (data / "suptracker.duckdb").read_bytes() != b"x" * len(good):
                    bad.append("a refused download replaced the file in place")
            if sum(1 for h in H2.hits if h.endswith("/suptracker.duckdb")) != 1:
                bad.append("a file whose digest differs is downloaded again (only a cut connection is retried)")
            if list(data.glob("*.part")):
                bad.append("a partial file is left behind")
            if mod.verifier(data) != ["suptracker.duckdb différent du pointeur"]:
                bad.append(f"verifier misses a changed file {mod.verifier(data)}")
        # longer than the pointer: refused
        (data / "suptracker.duckdb").unlink()
        H3 = telechargement({**files, "suptracker.duckdb": good + b"z"}, {})
        with serveur(H3) as (_, base3):
            os.environ["SUPTRACKER_ENTREPOT_BASE"] = base3
            try:
                mod.recuperer(data)
                bad.append("a file longer than the pointer is accepted")
            except mod.Erreur as e:
                if "plus long" not in str(e):
                    bad.append("a file longer than the pointer is read to its end before being refused")
            if (data / "suptracker.duckdb").exists():
                bad.append("a refused file was kept")
        # cut half way twice: tried again, lands
        mode4 = {"coupe": {"suptracker.duckdb": 2}}
        H4 = telechargement(dict(files), mode4)
        with serveur(H4) as (_, base4):
            os.environ["SUPTRACKER_ENTREPOT_BASE"] = base4
            try:
                mod.recuperer(data)
                if (data / "suptracker.duckdb").read_bytes() != good:
                    bad.append("a cut download did not land on retry")
            except mod.Erreur as e:
                bad.append(f"a cut connection is not tried again ({e})")
        # missing asset: fails after the tries
        (data / "suptracker.duckdb").unlink()
        H5 = telechargement({k: v for k, v in files.items() if k != "suptracker.duckdb"}, {})
        with serveur(H5) as (_, base5):
            os.environ["SUPTRACKER_ENTREPOT_BASE"] = base5
            try:
                mod.recuperer(data)
                bad.append("a missing asset does not fail")
            except mod.Erreur:
                if sum(1 for h in H5.hits if h.endswith("/suptracker.duckdb")) != mod.ESSAIS:
                    bad.append(f"a missing asset is not tried {mod.ESSAIS} times")
        # another host: refused before any request, even a server that would answer (localhost is not 127.0.0.1)
        (data / "suptracker.duckdb").unlink(missing_ok=True)
        H6 = telechargement(dict(files), {})
        with serveur(H6) as (srv6, _):
            os.environ["SUPTRACKER_ENTREPOT_BASE"] = f"http://localhost:{srv6.server_address[1]}"
            try:
                mod.recuperer(data)
                bad.append("host localhost accepted")
            except mod.Erreur:
                pass
            if H6.hits:
                bad.append("a refused host was still asked")
        for evil in ("http://example.org:80", "https://github.com.evil.org", "http://127.0.0.1.evil.org:80", "file:///etc"):
            os.environ["SUPTRACKER_ENTREPOT_BASE"] = evil
            try:
                mod.recuperer(data)
                bad.append(f"host {evil} accepted")
            except mod.Erreur:
                pass
        os.environ.pop("SUPTRACKER_ENTREPOT_BASE", None)
    return not bad, f"problems {bad}"


@check("ET1 fetching: byte for byte, nothing twice, a wrong or longer file refused and the old one kept, cuts retried, other hosts refused")
def et1(c: Ctx):
    try:
        return fetch_ok(charger(c.src))
    finally:
        os.environ.pop("SUPTRACKER_ENTREPOT_BASE", None)


# ------------------------------------------------------------------------------------------------------------ ET2 pointer
def pointer_ok(mod) -> tuple[bool, str]:
    bad = []
    files = fichiers_test()
    good = pointeur_de(files)
    hostile = []
    for k, v in (("version", 2), ("tag", "../../etc"), ("tag", "entrepot-2026-12-08-0123456789AB"), ("tag", "miroir-2026-12-01"),
                 ("tag", "entrepot-2026-12-08-0123456789ab/x"), ("depot", "a/b/c"), ("depot", "../x"), ("depot", "")):
        hostile.append({**good, k: v})
    fx = good["fichiers"]
    hostile += [{**good, "fichiers": {k: v for k, v in fx.items() if k != "sources_brutes.duckdb"}},
                {**good, "fichiers": {**fx, "../app.py": fx["suptracker.duckdb"]}},
                {**good, "fichiers": {**fx, "suptracker.duckdb": {**fx["suptracker.duckdb"], "sha256": "A" * 64}}},
                {**good, "fichiers": {**fx, "suptracker.duckdb": {**fx["suptracker.duckdb"], "taille": 0}}},
                {**good, "fichiers": {**fx, "suptracker.duckdb": {**fx["suptracker.duckdb"], "taille": True}}},
                {**good, "fichiers": {**fx, "suptracker.duckdb": {**fx["suptracker.duckdb"], "taille": "12"}}},
                [good], "rien"]
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "entrepot.json"
        for h in hostile:
            p.write_text(json.dumps(h))
            try:
                mod.lire_pointeur(p)
                bad.append(f"hostile pointer accepted {json.dumps(h)[:90]}")
            except mod.Erreur:
                pass
        p.write_text("{")
        try:
            mod.lire_pointeur(p)
            bad.append("an unreadable pointer accepted")
        except mod.Erreur:
            pass
        infos = {n: {"sha256": hashlib.sha256(b).hexdigest(), "taille": len(b)} for n, b in files.items()}
        mod.ecrire_pointeur(DEPOT, good["tag"], infos, p)
        if mod.lire_pointeur(p) != good:
            bad.append("a written pointer does not read back as written")
    for seed in range(1, 9):                                 # several contents: the files' order matters in each
        digests = {n: hashlib.sha256(b).hexdigest() for n, b in fichiers_test(seed).items()}
        own = "entrepot-2026-12-08-" + hashlib.sha256("".join(digests[n] for n in NOMS).encode()).hexdigest()[:12]
        if mod.tag_of(digests, dt.date(2026, 12, 8)) != own:
            bad.append("the tag is not the day + 12 hex of the digests in the files' order")
            break
    return not bad, f"{len(hostile) + 1} hostile pointers; problems {bad}"


@check("ET2 pointer: every hostile pointer refused, a written one reads back, the tag recomputed independently")
def et2(c: Ctx):
    return pointer_ok(charger(c.src))


# ------------------------------------------------------------------------------------------------------------ ET3 publishing
def fake_github(state: dict):
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, obj=None):
            body = b"" if obj is None else json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _rel(self, r):
            base = f"http://127.0.0.1:{self.server.server_address[1]}"
            return {**r, "upload_url": f"{base}/upload/{r['id']}{{?name,label}}"}

        def do_GET(self):
            state["log"].append(("GET", self.path))
            m = re.fullmatch(rf"/{re.escape(DEPOT)}/releases/download/([^/]+)/([^/]+)", self.path)
            if m:                                            # the public download (no token), the bytes GitHub stored
                b = state["octets"].get((urllib.parse.unquote(m.group(1)), urllib.parse.unquote(m.group(2))))
                if b is None:
                    return self._send(404, {})
                state["telecharges"].append(urllib.parse.unquote(m.group(2)))
                self.send_response(200)
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
                return
            if self.headers.get("Authorization") != "Bearer jeton":
                return self._send(401, {})
            m = re.fullmatch(rf"/repos/{re.escape(DEPOT)}/releases/tags/(.+)", self.path)
            if m:
                r = next((r for r in state["rels"] if r["tag_name"] == urllib.parse.unquote(m.group(1))), None)
                return self._send(200, self._rel(r)) if r else self._send(404, {"message": "Not Found"})
            m = re.fullmatch(rf"/repos/{re.escape(DEPOT)}/releases\?per_page=100&page=(\d+)", self.path)
            if m:
                p = int(m.group(1))
                rels = sorted(state["rels"], key=lambda r: r["id"], reverse=True)
                return self._send(200, [self._rel(r) for r in rels[(p - 1) * 100: p * 100]])
            self._send(404, {})

        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(n)
            state["log"].append(("POST", self.path))
            if self.headers.get("Authorization") != "Bearer jeton":
                return self._send(401, {})
            if self.path == f"/repos/{DEPOT}/releases":
                if state.get("pannes_502", 0) > 0:           # GitHub's own trouble
                    state["pannes_502"] -= 1
                    return self._send(502, {})
                j = json.loads(body)
                state["create"].append(j)
                rid = state["next"] = state["next"] + 1
                r = {"id": rid, "tag_name": j["tag_name"], "assets": [], "created_at": f"2026-12-30T00:00:{rid % 60:02d}Z"}
                state["rels"].append(r)
                return self._send(201, self._rel(r))
            m = re.fullmatch(r"/upload/(\d+)\?name=([^&]+)", self.path)
            if m:
                r = next(r for r in state["rels"] if r["id"] == int(m.group(1)))
                name = urllib.parse.unquote(m.group(2))
                if state.get("coupures", {}).get(name, 0) > 0:   # the connection dies on the way, half a file stays on GitHub
                    state["coupures"][name] -= 1
                    aid = state["next"] = state["next"] + 1
                    r["assets"] = [x for x in r["assets"] if x["name"] != name] + [
                        {"id": aid, "name": name, "size": len(body) // 2, "state": "starter", "digest": None}]
                    self.close_connection = True
                    self.connection.close()
                    return
                state["uploads"].append((name, self.headers.get("Content-Type"), body))
                size = len(body) - (1 if state.get("tronque") == name else 0)
                stocke = body[:size]
                if state.get("corrompu") == name:            # same size, other bytes
                    stocke = bytes(x ^ 0x5A for x in stocke)
                state["octets"][(r["tag_name"], name)] = stocke
                aid = state["next"] = state["next"] + 1
                a = {"id": aid, "name": name, "size": size, "state": "uploaded", "digest": "sha256:" + hashlib.sha256(stocke).hexdigest()}
                if state.get("sans_digest"):
                    a["digest"] = None
                r["assets"] = [x for x in r["assets"] if x["name"] != name] + [a]
                return self._send(201, a)
            self._send(404, {})

        def do_DELETE(self):
            state["log"].append(("DELETE", self.path))
            if self.headers.get("Authorization") != "Bearer jeton":
                return self._send(401, {})
            m = re.fullmatch(rf"/repos/{re.escape(DEPOT)}/releases/assets/(\d+)", self.path)
            if m:
                for r in state["rels"]:
                    r["assets"] = [a for a in r["assets"] if a["id"] != int(m.group(1))]
                return self._send(204)
            if state.get("pannes_supp", 0) > 0 and state.get("supp_sur", "") in self.path and "/releases/assets/" not in self.path:
                state["pannes_supp"] -= 1
                return self._send(502, {})
            m = re.fullmatch(rf"/repos/{re.escape(DEPOT)}/releases/(\d+)", self.path)
            if m:
                state["rels"] = [r for r in state["rels"] if r["id"] != int(m.group(1))]
                state["del_rel"].append(int(m.group(1)))
                return self._send(204)
            m = re.fullmatch(rf"/repos/{re.escape(DEPOT)}/git/refs/tags/(.+)", self.path)
            if m:
                state["del_tag"].append(urllib.parse.unquote(m.group(1)))
                return self._send(204)
            self._send(404, {})
    return H


def nouvel_etat(rels=()):
    return {"rels": [dict(r) for r in rels], "next": 1000, "log": [], "create": [], "uploads": [], "del_rel": [], "del_tag": [],
            "octets": {}, "telecharges": []}


def publish_ok(mod) -> tuple[bool, str]:
    bad = []
    files = fichiers_test(7)
    commit = "a" * 40
    with tempfile.TemporaryDirectory() as d:
        data = Path(d)
        for n, b in files.items():
            (data / n).write_bytes(b)
        digests = {n: hashlib.sha256(b).hexdigest() for n, b in files.items()}
        tag = "entrepot-2026-12-30-" + hashlib.sha256("".join(digests[n] for n in NOMS).encode()).hexdigest()[:12]
        # older releases: 64 entrepot-* and 3 miroir-*, created before
        old = [{"id": i, "tag_name": f"entrepot-2026-10-{(i % 28) + 1:02d}-{i:012x}", "assets": [], "created_at": f"2026-11-01T00:{i // 60:02d}:{i % 60:02d}Z"}
               for i in range(1, 65)] + [{"id": 100 + i, "tag_name": f"miroir-2026-0{i}-01", "assets": [], "created_at": "2026-01-01T00:00:00Z"} for i in range(1, 4)]
        st = nouvel_etat(old)
        with serveur(fake_github(st)) as (_, base):
            os.environ["SUPTRACKER_GITHUB_API"] = base
            try:
                got = mod.publier(DEPOT, "jeton", commit, data, dt.date(2026, 12, 30), garder=60)
            except Exception as e:  # noqa: BLE001
                return False, f"publier crashed: {e}"
            if got != tag or [c["tag_name"] for c in st["create"]] != [tag]:
                bad.append(f"tag {got} / created {[c['tag_name'] for c in st['create']]}, expected {tag}")
            cr = st["create"][0] if st["create"] else {}
            if cr.get("make_latest") != "false" or cr.get("target_commitish") != commit or cr.get("draft") or cr.get("prerelease"):
                bad.append(f"release fields {cr}")
            if sorted((n, t) for n, t, _ in st["uploads"]) != sorted((n, "application/octet-stream") for n in NOMS) \
                    or any(b != files[n] for n, _, b in st["uploads"]):
                bad.append("the three files are not uploaded as octet-stream, byte for byte")
            ptr = json.loads((data / "entrepot.json").read_text())
            if ptr != {"version": 1, "depot": DEPOT, "tag": tag,
                       "fichiers": {n: {"sha256": digests[n], "taille": len(files[n])} for n in NOMS}}:
                bad.append("the pointer does not name the release and the files' digests")
            # pruning: 64 + 1 entrepot releases, keep 60: the 5 oldest entrepot go (release and tag), never miroir, never the new one
            want = sorted(r["tag_name"] for r in old if r["tag_name"].startswith("entrepot-"))
            want = [r["tag_name"] for r in sorted((r for r in old if r["tag_name"].startswith("entrepot-")), key=lambda r: r["created_at"])][:5]
            if sorted(st["del_tag"]) != sorted(want) or len(st["del_rel"]) != 5:
                bad.append(f"pruned {sorted(st['del_tag'])[:6]}, expected {sorted(want)}")
            if any(t.startswith("miroir-") or t == tag for t in st["del_tag"]):
                bad.append("pruning touched another kind of release or the one just published")
            # a second run: nothing uploaded again, nothing created
            n_up, n_cr = len(st["uploads"]), len(st["create"])
            mod.publier(DEPOT, "jeton", commit, data, dt.date(2026, 12, 30), garder=60)
            if len(st["uploads"]) != n_up or len(st["create"]) != n_cr:
                bad.append("a second run uploads or creates again")
            # a stale asset (other size) is replaced
            rel = next(r for r in st["rels"] if r["tag_name"] == tag)
            rel["assets"] = [{**a, "size": a["size"] + 3} if a["name"] == "rapport_textes.duckdb" else a for a in rel["assets"]]
            mod.publier(DEPOT, "jeton", commit, data, dt.date(2026, 12, 30), garder=60)
            if [n for n, _, _ in st["uploads"][n_up:]] != ["rapport_textes.duckdb"] or not any(
                    m == "DELETE" and "/releases/assets/" in p for m, p in st["log"]):
                bad.append("a stale asset is not deleted and sent again")
        # GitHub stores a wrong size: failure, no pointer
        (data / "entrepot.json").unlink()
        st2 = nouvel_etat()
        st2["tronque"] = "sources_brutes.duckdb"
        with serveur(fake_github(st2)) as (_, base):
            os.environ["SUPTRACKER_GITHUB_API"] = base
            try:
                mod.publier(DEPOT, "jeton", commit, data, dt.date(2026, 12, 30), garder=60)
                bad.append("an upload GitHub stored wrong is accepted")
            except mod.Erreur:
                pass
            if (data / "entrepot.json").exists():
                bad.append("a pointer was written though an upload failed")
        # the network cuts twice and GitHub answers 502 once (28 December 2026): the same release is completed, nothing sent twice
        attente, mod.PAUSE = mod.PAUSE, 0
        for coupures, pannes, attendu_ok in (({"rapport_textes.duckdb": 2}, 1, True), ({"rapport_textes.duckdb": 99}, 0, False)):
            if (data / "entrepot.json").exists():
                (data / "entrepot.json").unlink()
            st5 = nouvel_etat()
            st5["coupures"], st5["pannes_502"] = dict(coupures), pannes
            with serveur(fake_github(st5)) as (_, base):
                os.environ["SUPTRACKER_GITHUB_API"] = base
                try:
                    ok = mod.publier(DEPOT, "jeton", commit, data, dt.date(2026, 12, 30), garder=60) == tag
                except mod.Erreur:
                    ok = False
                except OSError as e:
                    ok = f"crash {type(e).__name__}"
            if ok is not attendu_ok or (data / "entrepot.json").exists() is not attendu_ok:
                bad.append(f"cuts {coupures}: published {ok}, expected {attendu_ok}")
            if attendu_ok and (sorted(n for n, _, _ in st5["uploads"]) != sorted(NOMS) or len(st5["create"]) != 1):
                bad.append(f"after a cut: {[n for n, _, _ in st5['uploads']]} sent, {len(st5['create'])} releases")
            if not attendu_ok and st5["coupures"]["rapport_textes.duckdb"] != 99 - mod.ESSAIS:
                bad.append("an endless cut is not given up after the tries")
        # GitHub answers 502 while an old release is pruned, on its tag or on itself: the next try finishes, no tag is left behind
        for sur in ("/git/refs/tags/", "/releases/"):
            anciennes = [r for r in old if r["tag_name"].startswith("entrepot-")][:8]
            st7 = nouvel_etat([dict(r) for r in anciennes])
            st7["pannes_supp"], st7["supp_sur"] = 1, sur
            with serveur(fake_github(st7)) as (_, base):
                os.environ["SUPTRACKER_GITHUB_API"] = base
                mod.publier(DEPOT, "jeton", commit, data, dt.date(2026, 12, 30), garder=5)
            restent = {r["tag_name"] for r in st7["rels"]}
            if len(restent) != 5 or {r["tag_name"] for r in anciennes} - restent != set(st7["del_tag"]):
                bad.append(f"502 on {sur}: {len(restent)} releases left, tags deleted {sorted(set(st7['del_tag']))}")
        # the time: a silent GitHub, every try. A clock of our own; the job must hold a 75-minute build and all of it
        t, vrai, pause = [0.0], mod._publier, mod.PAUSE
        mod.PAUSE = attente
        horloge = type("H", (), {"monotonic": staticmethod(lambda: t[0]), "sleep": staticmethod(lambda s: t.__setitem__(0, t[0] + s))})
        def muet(*a):
            t[0] += mod.SILENCE
            raise TimeoutError("silence")
        temps, mod.time, mod._publier = mod.time, horloge, muet
        try:
            mod.publier(DEPOT, "jeton", commit, data, dt.date(2026, 12, 30))
            bad.append("a silent GitHub publishes")
        except mod.Erreur:
            pass
        finally:
            mod.time, mod._publier, mod.PAUSE = temps, vrai, pause
        job = re.search(r"\n  publier:\n.*?\n    timeout-minutes: (\d+)", (WORKFLOWS / "suptracker-data.yml").read_text(encoding="utf-8"), re.S)
        vus, ouvrir = [], mod._ouvrir
        def espion(req, timeout=None):
            vus.append(timeout)
            raise TimeoutError("silence")
        mod._ouvrir = espion
        try:
            mod._api("GET", "http://127.0.0.1:1/x", "jeton")
        except OSError:
            pass
        mod._ouvrir = ouvrir
        if vus != [mod.SILENCE]:
            bad.append(f"the calls wait {vus} seconds")
        # an upload slower than SILENCE that never stops goes through; past DUREE it stops, said, never tried again
        gros = data / "gros.bin"
        gros.write_bytes(b"x" * (24 << 20))
        for duree, passe in ((60, True), (0.6, False)):
            recu, garde = [0], (mod.SILENCE, mod.DUREE)
            with socket.create_server(("127.0.0.1", 0)) as ecoute:
                ecoute.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 16)

                def lent():
                    s, _ = ecoute.accept()
                    with s:
                        tete = b""
                        while b"\r\n\r\n" not in tete:
                            tete += s.recv(4096)
                        recu[0] = len(tete.split(b"\r\n\r\n", 1)[1])
                        try:
                            while recu[0] < 24 << 20:
                                b = s.recv(1 << 18)
                                if not b:
                                    return
                                recu[0] += len(b)
                                time.sleep(0.02)
                            s.sendall(b"HTTP/1.1 201 Created\r\nContent-Length: 2\r\nConnection: close\r\n\r\n{}")
                        except OSError:
                            pass
                fil = threading.Thread(target=lent, daemon=True)
                fil.start()
                mod.SILENCE = 0.8                            # the whole upload takes about 2 seconds
                try:
                    mod._upload({"upload_url": f"http://127.0.0.1:{ecoute.getsockname()[1]}/x{{?name,label}}"}, "gros.bin", gros, "jeton", time.monotonic() + duree)
                    ok = True
                except mod.Erreur:
                    ok = False
                except OSError as e:
                    ok = f"cut ({e})"
                mod.SILENCE = garde[0]
                fil.join(5)
            if ok is not passe or (passe and recu[0] != 24 << 20):
                bad.append(f"a slow upload, {duree} s allowed: {ok}, {recu[0]} bytes received")
        gros.unlink()
        if t[0] > mod.DUREE + mod.SILENCE or (mod.DUREE + mod.SILENCE) / 60 + 10 > int(job.group(1)):      # audit 14: this job only publishes, the build has its own time
            bad.append(f"the tries take {t[0] / 60:.0f} minutes, the job {job.group(1)}")
        # a refusal is not a cut: said at once
        st6 = nouvel_etat()
        with serveur(fake_github(st6)) as (_, base):
            os.environ["SUPTRACKER_GITHUB_API"] = base
            try:
                mod.publier(DEPOT, "mauvais", commit, data, dt.date(2026, 12, 30), garder=60)
                bad.append("a wrong token publishes")
            except mod.Erreur:
                pass
            if len(st6["log"]) != 1:
                bad.append(f"a refusal is tried again ({len(st6['log'])} calls)")
        # GitHub gives no digest (Codex, PR #186): the content is downloaded and hashed; a same-size wrong asset fails, no pointer
        for corrompu in (None, "rapport_textes.duckdb"):
            if (data / "entrepot.json").exists():
                (data / "entrepot.json").unlink()
            st4 = nouvel_etat()
            st4["sans_digest"], st4["corrompu"] = True, corrompu
            with serveur(fake_github(st4)) as (_, base):
                os.environ["SUPTRACKER_GITHUB_API"] = base
                os.environ["SUPTRACKER_ENTREPOT_BASE"] = base
                try:
                    mod.publier(DEPOT, "jeton", commit, data, dt.date(2026, 12, 30), garder=60)
                    ok = True
                except mod.Erreur:
                    ok = False
                finally:
                    os.environ.pop("SUPTRACKER_ENTREPOT_BASE", None)
                if corrompu is None and (not ok or sorted(st4["telecharges"]) != sorted(NOMS)
                                         or not (data / "entrepot.json").exists()):
                    bad.append(f"without a digest, the right assets are not downloaded and accepted ({st4['telecharges']}, ok={ok})")
                if corrompu is not None and (ok or (data / "entrepot.json").exists()):
                    bad.append("without a digest, a same-size wrong asset is accepted and the pointer written")
        # a missing or empty database: nothing created
        for cas in ("missing", "empty"):
            (data / "sources_brutes.duckdb").unlink()
            if cas == "empty":
                (data / "sources_brutes.duckdb").write_bytes(b"")
            st3 = nouvel_etat()
            with serveur(fake_github(st3)) as (_, base):
                os.environ["SUPTRACKER_GITHUB_API"] = base
                try:
                    mod.publier(DEPOT, "jeton", commit, data, dt.date(2026, 12, 30), garder=60)
                    bad.append(f"a {cas} database is published")
                except mod.Erreur:
                    pass
                if st3["create"] or st3["uploads"]:
                    bad.append(f"a release was created for a {cas} database")
            (data / "sources_brutes.duckdb").write_bytes(files["sources_brutes.duckdb"])
        # another API host: refused
        os.environ["SUPTRACKER_GITHUB_API"] = "http://example.org:80"
        try:
            mod.publier(DEPOT, "jeton", commit, data, dt.date(2026, 12, 30), garder=60)
            bad.append("another API host accepted")
        except mod.Erreur:
            pass
    os.environ.pop("SUPTRACKER_GITHUB_API", None)
    return not bad, f"problems {bad}"


@check("ET3 publishing: one release, three uploads, pointer after them, idempotent, stale asset replaced, wrong upload fails, pruning")
def et3(c: Ctx):
    try:
        return publish_ok(charger(c.src))
    finally:
        os.environ.pop("SUPTRACKER_GITHUB_API", None)


# ------------------------------------------------------------------------------------------------------------ ET4 workflows
def triggers(text: str) -> str:
    m = re.search(r"(?ms)^on:\n(.*?)^\S", text)
    return m.group(1) if m else ""


def workflows_ok(wf: dict[str, str]) -> tuple[bool, str]:
    bad = []
    data = wf.get("suptracker-data.yml", "")
    i_pub, i_ver = data.find("python3 scripts/entrepot.py publier"), data.find("python3 scripts/entrepot.py verifier")
    i_commit = data.find('git commit -m "Refresh SIES warehouse')
    if not (0 < i_pub < i_ver < i_commit):
        bad.append("data workflow: publier then verifier must come before the commit")
    if not re.search(r"git add [^\n]*data/entrepot\.json", data):
        bad.append("data workflow: the pointer is not committed")
    # step 2: the databases are not in git; an unchanged fingerprint skips only once a pointer exists (else: publish)
    if not re.search(r'if \[ -f data/fingerprint\.txt \] && \[ "\$\(cat data/fingerprint\.txt\)" = "\$fp" \] '
                     r'&& \[ -f data/entrepot\.json \]; then\n\s+echo "[^"\n]*unchanged[^"\n]*"; exit 0', data):
        bad.append("data workflow: unchanged inputs skip the publication even with no pointer")
    for k, t in wf.items():
        if re.search(r"git (?:add|checkout)[^\n]*\.duckdb", t):
            bad.append(f"{k}: a database is added or checked out from git (step 2: they live in the release)")
    step = data[data.rfind("- name:", 0, i_pub): i_pub] if i_pub > 0 else ""
    if "GITHUB_TOKEN: ${{ github.token }}" not in step:
        bad.append("data workflow: the publishing step has no token")
    if not re.search(r"\n  publier:\n(?:    [^\n]*\n)*?    permissions:\n      contents: write\n", data):      # audit 14: this job only
        bad.append("data workflow: releases need contents: write")
    dep = wf.get("suptracker-deploiement.yml")
    if dep is None:
        return False, "no deploy workflow"
    trg = triggers(dep)
    body = dep.split("\njobs:\n", 1)[-1]
    if "pull_request" in trg or re.search(r"(?m)^\s*(?:pull_request|pull_request_target)\s*:", dep):
        bad.append("deploy: a pull request triggers it (it reads secrets)")
    # what to deploy comes from scripts/deploiement.py (replayed by ET8): production only for main; the flag follows it
    if 'python3 scripts/deploiement.py cible --event "$EVENT" --ref "$REF" --branche-run "$RUN_BRANCH" --production "$PRODUCTION"' not in dep \
            or "PRODUCTION: ${{ steps.cible.outputs.production }}" not in dep \
            or 'if [ "$PRODUCTION" = "true" ]; then env=production; flag=--prod; else env=preview; flag=; fi' not in dep \
            or len(re.findall(r"--prod\b", dep)) != 1:
        bad.append("deploy: production is not limited to main")
    # owner, 2026-12-27: a work branch deploys only by hand (each deployment is billed); a push to main under suptracker/; after a data workflow that succeeded, of this repository; by hand
    push = re.search(r"(?m)^  push:\n    branches: \[([^\]]*)\]\n    paths: \[([^\]]*)\]$", trg)
    if not push or [x.strip().strip('"') for x in push.group(1).split(",")] != ["main"] or push.group(2) != '"suptracker/**"':
        bad.append("deploy: a push to another branch than main, or outside suptracker/")
    runs_ = re.search(r"(?ms)^  workflow_run:\n    workflows: \[(.*?)\]\n    types: \[completed\]\n    branches: \[main\](?: +#[^\n]*)?$", trg)
    listed = [x.strip() for x in runs_.group(1).replace("\n", " ").split(",")] if runs_ else []
    if not runs_:
        bad.append("deploy: a data run of a work branch deploys")
    if not re.search(r"(?m)^  workflow_dispatch:$", trg):
        bad.append("deploy: no preview by hand")
    if not listed or any(f"{n}.yml" not in wf for n in listed):
        bad.append(f"deploy: a data workflow it follows does not exist {listed}")
    for n in listed:
        if re.search(r"(?m)^\s*(pull_request|pull_request_target)\s*:", triggers(wf.get(f"{n}.yml", ""))):
            bad.append(f"deploy: it follows {n}, which a pull request starts")
    if "github.event.workflow_run.conclusion == 'success'" not in dep or \
            "github.event.workflow_run.head_repository.full_name == github.repository" not in dep:
        bad.append("deploy: a failed data run or another repository's run deploys")
    # the event's text reaches a shell only through env, never pasted into a run line
    run_lines = "\n".join(re.findall(r"(?ms)^        run: \|\n(.*?)(?=^      - |\Z)", body)) + "\n" + \
        "\n".join(re.findall(r"(?m)^        run: (?!\|)(.*)$", body))
    if "${{" in run_lines:
        bad.append("deploy: an expression pasted into a shell line")
    # deploy only when a deployed file changed since the branch's previous deployment (the git deployments' rule)
    if 'prev=$(python3 scripts/deploiement.py precedent --branche "$BRANCHE" --cible "$env")' not in dep \
            or 'VERCEL_GIT_PREVIOUS_SHA="$prev" VERCEL_ENV="$env" bash vercel_ignore.sh' not in dep \
            or '--meta commit="$SHA" --meta branche="$BRANCHE"' not in dep or "fetch-depth: 0" not in dep:
        bad.append("deploy: not the git deployments' rule (previous deployment, vercel_ignore.sh, metadata, history)")
    # audit 12, lot 6: the CLI and what it installs come from the lock file (digests checked by EP7 of redteam_epingles)
    if "npm ci --prefix .github/outils " not in dep or '.github/outils/node_modules/.bin" >> "$GITHUB_PATH"' not in dep or re.search(r"npm (install|i) ", dep):
        bad.append("deploy: the Vercel CLI is not pinned to an exact version")
    # the Python builder needs uv on the PATH (first run, 2026-12-08: « uv is required but was not found in PATH »)
    i_uv = body.find("pip install --require-hashes -r ../.github/outils/requirements.txt")
    if not re.search(r"(?m)^uv==\d+\.\d+\.\d+ ", (REPO / ".github" / "outils" / "requirements.txt").read_text()) or not (0 < i_uv < body.find("vercel build $flag")):
        bad.append("deploy: uv is not installed, pinned, before the build")
    # `vercel build` packs every file of the folder: what .vercelignore drops is deleted first (first run: 521.88 MB)
    i_prune = body.find("python scripts/bundle.py --elaguer")
    if not (0 < body.find("entrepot.py verifier") < i_prune < body.find("vercel build $flag")):
        bad.append("deploy: the files .vercelignore drops are not deleted between the check and the build")
    i_rec, i_ver2, i_build = body.find("entrepot.py recuperer"), body.find("entrepot.py verifier"), body.find("vercel build $flag")
    if not (0 < i_rec < i_ver2 < i_build):
        bad.append("deploy: the databases are not fetched and checked before the build")
    if "vercel deploy --prebuilt" not in body:
        bad.append("deploy: not a prebuilt deployment (Vercel would build)")
    if r"grep -Eq '^https://[a-z0-9.-]+\.vercel\.app$'" not in dep:
        bad.append("deploy: the deployed address is not checked")
    # no secret: a notice, ok=false, every later step skipped
    steps_ = re.split(r"\n      - ", dep.split("    steps:\n", 1)[1]) if "    steps:\n" in dep else []
    later = steps_[1:]
    if not steps_ or "ok=false" not in steps_[0] or "::notice::" not in steps_[0] or "exit 1" in steps_[0]:
        bad.append("deploy: no secret does not end green with a notice")
    # every later step runs only with the secret: directly, or after « Anything to deploy? », itself gated on it
    utile = next((s for s in later if "id: utile" in s), "")
    if not utile or "if: steps.secrets.outputs.ok == 'true'" not in utile or any(
            "steps.secrets.outputs.ok == 'true'" not in s and "steps.utile.outputs.deploy == 'true'" not in s for s in later):
        bad.append("deploy: a step runs without the secrets")
    apercu = next((s for s in later if "suptracker-apercu.yml/dispatches" in s), "")
    if not apercu or "if: steps.utile.outputs.deploy == 'true' && steps.cible.outputs.production != 'true'" not in apercu:
        bad.append("deploy: a preview is not checked by suptracker-apercu")
    # Vercel's success event came from its git deployments only: a production deployment starts the warm-up itself
    enl = next((s for s in later if "suptracker-enligne.yml/dispatches" in s), "")
    if not enl or "if: steps.utile.outputs.deploy == 'true' && steps.cible.outputs.production == 'true'" not in enl \
            or 'inputs: {chauffe: "true"}' not in enl:
        bad.append("deploy: a production deployment does not warm the live site (suptracker-enligne)")
    # plan step 7: the production address is asked for this very commit, before the warm-up; a mismatch turns the run red
    sert = next((s for s in later if "--deploiement --expected-commit" in s), "")
    # Codex, PR 300: the pruning deletes scripts/: nothing after it may run a script of the repository, only the copy kept before
    i_copy = body.find('cp scripts/monitor.py "$RUNNER_TEMP/monitor.py"')
    if re.search(r"(?:python3?|bash|sh) (?:suptracker/)?scripts/", body[i_prune + len("python scripts/bundle.py --elaguer"):]) \
            or not 0 < i_copy < i_prune or 'python3 "$RUNNER_TEMP/monitor.py" "$SUPTRACKER_URL"' not in sert:
        bad.append("deploy: a script the pruning has deleted is run after it")
    if not sert or "if: steps.utile.outputs.deploy == 'true' && steps.cible.outputs.production == 'true'" not in sert \
            or '--expected-commit "$SHA"' not in sert or "SHA: ${{ steps.utile.outputs.sha }}" not in sert \
            or not sert.rstrip().endswith("exit 1") or "continue-on-error" in sert or (enl and later.index(sert) > later.index(enl)):
        bad.append("deploy: the live site is not checked for the deployed commit")
    if "inputs:" not in wf.get("suptracker-apercu.yml", "") or "url:" not in wf.get("suptracker-apercu.yml", ""):
        bad.append("suptracker-apercu no longer takes an address by hand")
    return not bad, f"problems {bad}"


@check("ET4 workflows: publish before the commit, deploy never from a pull request, production from main, pinned CLI, data checked, prebuilt")
def et4(c: Ctx):
    ok, detail = workflows_ok(c.workflows)
    bad = [] if ok else [detail]
    if c.real and (ROOT / "data" / "entrepot.json").exists():
        ecarts = charger(c.src).verifier(ROOT / "data")
        if ecarts:
            bad.append(f"the committed pointer does not match the committed databases: {ecarts}")
    return not bad, f"{detail}; real pointer {'checked' if c.real else 'not read'} {bad[1:]}"


# ------------------------------------------------------------------------------------------------------------ ET5 docs
def docs_ok(c: Ctx, readme=None, claude=None, doc=None) -> tuple[bool, str]:
    readme = c.readme if readme is None else readme
    claude = c.claude if claude is None else claude
    doc = c.doc if doc is None else doc
    bad = []
    if "## Les bases de données hors de git (sprint A5.2" not in readme:
        bad.append("README section")
    if "entrepot.py" not in claude or "redteam_entrepot.py" not in claude or "suptracker-deploiement.yml" not in claude:
        bad.append("CLAUDE.md rule")
    for w in ("VERCEL_TOKEN", "Secrets and variables", "suptracker-deploiement", "Run workflow", "production"):
        if w not in doc:
            bad.append(f"docs/deploiement.md lacks {w}")
    if not (ROOT / "tests" / "test_entrepot.py").exists() or '"tests/test_entrepot.py"' not in c.durations:
        bad.append("test file or its CI duration")
    return not bad, f"problems {bad}"


@check("ET5 docs: README section, CLAUDE.md rule, the owner's click-by-click page, test file and its CI duration")
def et5(c: Ctx):
    return docs_ok(c)


# ------------------------------------------------------------------------------------------------------------ ET6 mutation test
SCRIPT_MUTANTS = [
    ("the digest is not checked", 'if h.hexdigest() != attendu["sha256"]:', "if False:", fetch_ok),
    ("the file is replaced before its check", '            if n < attendu["taille"]:', '            os.replace(tmp, dest)\n            if n < attendu["taille"]:', fetch_ok),
    ("a wrong file is tried again", "        except Erreur:\n            raise                                            # a wrong file is not a network hiccup: never retried\n        except (urllib.error.URLError, OSError, TimeoutError) as e:",
     "        except Exception as e:", fetch_ok),
    ("a cut connection is not tried again", 'raise ConnectionError(f"{n} octets reçus', 'raise Erreur(f"{n} octets reçus', fetch_ok),
    ("no size bound", 'if n > attendu["taille"]:', "if False:", fetch_ok),
    ("any download host", 'if b != TELECHARGEMENT and not re.fullmatch(r"http://127\\.0\\.0\\.1:\\d{2,5}", b):', "if False:", fetch_ok),
    ("a matching file downloaded again", 'and sha256(dest) == att["sha256"]:\n            continue', 'and False:\n            continue', fetch_ok),
    ("any tag", 'TAG_RE = re.compile(r"^entrepot-\\d{4}-\\d{2}-\\d{2}-[0-9a-f]{12}$")', 'TAG_RE = re.compile(r"^entrepot-.*$")', pointer_ok),
    ("extra files accepted", "sorted(f) != sorted(FICHIERS)", "not set(FICHIERS) <= set(f)", pointer_ok),
    ("a boolean size accepted", " or isinstance(v.get(\"taille\"), bool)", "", pointer_ok),
    ("the tag ignores the files' order", 'cle = hashlib.sha256("".join(digests[n] for n in FICHIERS).encode())',
     'cle = hashlib.sha256("".join(sorted(digests.values())).encode())', pointer_ok),
    ("the release becomes latest", '"make_latest": "false"', '"make_latest": "true"', publish_ok),
    ("the pointer written before the uploads", '    presents = {a["name"]: a for a in rel.get("assets", [])}',
     '    ecrire_pointeur(depot, tag, infos, data / "entrepot.json")\n    presents = {a["name"]: a for a in rel.get("assets", [])}', publish_ok),
    ("GitHub's stored file not checked", "        if not _asset_ok(a, infos[n], depot, tag, n):\n            raise", "        if False:\n            raise", publish_ok),
    ("an asset without digest accepted on its size", "    return _distant_ok(depot, tag, nom, info)", "    return True", publish_ok),
    ("the downloaded asset not hashed", "            telecharger(url, Path(t) / nom, info)\n        except Erreur:\n            return False",
     "            pass\n        except Erreur:\n            return False", publish_ok),
    ("a cut upload loses the build", "except (OSError, http.client.HTTPException) as e:     #", "except ZeroDivisionError as e:     #", publish_ok),
    ("GitHub's 502 is a refusal", "    if code >= 500: ", "    if False: ", publish_ok),
    ("ten minutes of silence a try", "SILENCE = 180 ", "SILENCE = 1800 ", publish_ok),
    ("the file sent in one write", "        return self.f.read(n)", "        return self.f.read()", publish_ok),
    ("an endless slow upload", "        if time.monotonic() > self.fin:", "        if False:", publish_ok),
    ("the calls keep their old wait", "timeout=SILENCE", "timeout=600", publish_ok),
    ("the tag deleted after its release", '        _api("DELETE", f"{api}/repos/{depot}/git/refs/tags/{urllib.parse.quote(r[\'tag_name\'])}", jeton, attendu=(204, 404, 422))\n        _api("DELETE", f"{api}/repos/{depot}/releases/{r[\'id\']}", jeton, attendu=(204, 404))\n',
     '        _api("DELETE", f"{api}/repos/{depot}/releases/{r[\'id\']}", jeton, attendu=(204, 404))\n        _api("DELETE", f"{api}/repos/{depot}/git/refs/tags/{urllib.parse.quote(r[\'tag_name\'])}", jeton, attendu=(204, 404, 422))\n', publish_ok),
    ("a refusal tried again", "except (OSError, http.client.HTTPException) as e:     #", "except Exception as e:     #", publish_ok),
    ("a stale asset reused", 'if a.get("size") != info["taille"] or', "if False or", publish_ok),
    ("pruning touches other releases", 'if TAG_RE.fullmatch(r.get("tag_name", ""))', "if True", publish_ok),
    ("pruning keeps the release, deletes only the tag",
     '        _api("DELETE", f"{api}/repos/{depot}/releases/{r[\'id\']}", jeton, attendu=(204, 404))\n', "", publish_ok),
    ("pruning keeps the oldest", "key=lambda r: (r[\"created_at\"], r[\"id\"]), reverse=True)", "key=lambda r: (r[\"created_at\"], r[\"id\"]))", publish_ok),
    ("a missing database published", 'if not f.exists() or f.stat().st_size == 0:\n            raise', "if False:\n            raise", publish_ok),
]
WORKFLOW_MUTANTS = [
    ("publish after the commit", "suptracker-data.yml", "          python3 scripts/entrepot.py publier\n          python3 scripts/entrepot.py verifier\n", ""),
    ("the pointer not committed", "suptracker-data.yml", "data/harvest_fingerprint.txt data/entrepot.json", "data/harvest_fingerprint.txt"),
    ("unchanged inputs never publish a missing pointer", "suptracker-data.yml", " && [ -f data/entrepot.json ]; then", "; then"),
    ("a database committed again", "suptracker-data.yml", "data/harvest_fingerprint.txt data/entrepot.json",
     "data/harvest_fingerprint.txt data/entrepot.json data/suptracker.duckdb"),
    ("deploy on pull requests", "suptracker-deploiement.yml", "on:\n  push:", "on:\n  pull_request:\n  push:"),
    ("production from any branch", "suptracker-deploiement.yml", 'if [ "$PRODUCTION" = "true" ]; then env=production; flag=--prod;',
     'if true; then env=production; flag=--prod;'),
    ("pushes of any branch", "suptracker-deploiement.yml", '    branches: [main]\n    paths:', '    branches: ["**"]\n    paths:'),
    ("a preview at every push again", "suptracker-deploiement.yml", '    branches: [main]\n    paths:', '    branches: [main, "claude/**"]\n    paths:'),
    ("a data run of a work branch deploys", "suptracker-deploiement.yml", "    branches: [main]          # the branch the data run ran on\n", ""),
    ("no preview by hand", "suptracker-deploiement.yml", "  workflow_dispatch:\n    inputs:\n      production:", "  repository_dispatch:\n    inputs:\n      production:"),
    ("a failed data run deploys", "suptracker-deploiement.yml", "github.event.workflow_run.conclusion == 'success'", "true"),
    ("a fork's run deploys", "suptracker-deploiement.yml",
     "\n      && github.event.workflow_run.head_repository.full_name == github.repository", ""),
    ("follows a workflow a pull request starts", "suptracker-aides.yml", "on:\n", "on:\n  pull_request:\n"),
    ("an expression in a shell line", "suptracker-deploiement.yml", 'echo "déploiement précédent de $BRANCHE',
     'echo "déploiement précédent de ${{ steps.cible.outputs.branche }}'),
    ("every push deploys", "suptracker-deploiement.yml", 'VERCEL_GIT_PREVIOUS_SHA="$prev" VERCEL_ENV="$env" bash vercel_ignore.sh', "false"),
    ("no metadata for the next run", "suptracker-deploiement.yml", ' --meta commit="$SHA" --meta branche="$BRANCHE"', ""),
    ("a preview checked as production", "suptracker-deploiement.yml", "steps.cible.outputs.production != 'true'", "true"),
    ("the check run from the pruned folder", "suptracker-deploiement.yml", 'python3 "$RUNNER_TEMP/monitor.py"', "python3 scripts/monitor.py"),
    ("no copy kept before the pruning", "suptracker-deploiement.yml", '          cp scripts/monitor.py "$RUNNER_TEMP/monitor.py"\n', ""),
    ("the deployed commit not asked for", "suptracker-deploiement.yml", ' --expected-commit "$SHA" && exit 0', " && exit 0"),
    ("a site on an older version passes", "suptracker-deploiement.yml", "(suptracker/docs/incident.md)\"\n          exit 1", "(suptracker/docs/incident.md)\""),
    ("no warm-up after production", "suptracker-deploiement.yml", """jq -n '{ref: "main", inputs: {chauffe: "true"}}'""", """jq -n '{ref: "main"}'"""),
    ("the deploy step ungated", "suptracker-deploiement.yml", "        id: deploy\n        if: steps.utile.outputs.deploy == 'true'\n", "        id: deploy\n"),
    ("an unpinned CLI", "suptracker-deploiement.yml", "npm ci --prefix .github/outils ", "npm install -g vercel "),
    ("no fetch before the build", "suptracker-deploiement.yml", "python scripts/entrepot.py recuperer\n", ""),
    ("Vercel builds", "suptracker-deploiement.yml", "url=$(vercel deploy --prebuilt", "url=$(vercel deploy"),
    ("no secret fails", "suptracker-deploiement.yml", 'echo "ok=false" >> "$GITHUB_OUTPUT"', "exit 1"),
    ("no uv for the Python builder", "suptracker-deploiement.yml", "          pip install --require-hashes -r ../.github/outils/requirements.txt", "          true"),
    ("an unpinned uv", "suptracker-deploiement.yml", "pip install --require-hashes -r ../.github/outils/requirements.txt", "pip install uv brotli"),
    ("the ignored files packed", "suptracker-deploiement.yml", "          python scripts/bundle.py --elaguer\n", "          true\n"),
    ("the files pruned before the fetch", "suptracker-deploiement.yml",
     "      - name: Fetch the databases from their release\n", "      - name: Early prune\n        run: python scripts/bundle.py --elaguer\n      - name: Fetch the databases from their release\n"),
    ("a step without the secrets", "suptracker-deploiement.yml", "      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4\n        if: steps.secrets.outputs.ok == 'true'\n",
     "      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4\n"),
]


@check("ET6 mutation test: each seeded bug in the script and the workflows is caught")
def et6(c: Ctx):
    caught, missed = 0, []
    for i, (name, old, new, fn) in enumerate(SCRIPT_MUTANTS):
        if c.src.count(old) != 1:
            missed.append(f"{name} (anchor lost)")
            continue
        try:
            ok, _ = fn(charger(c.src.replace(old, new, 1), f"entrepot_mut{i}"))
        except Exception:  # noqa: BLE001
            ok = False
        finally:
            os.environ.pop("SUPTRACKER_ENTREPOT_BASE", None)
            os.environ.pop("SUPTRACKER_GITHUB_API", None)
        if ok:
            missed.append(name)
        else:
            caught += 1
    for name, k, old, new in WORKFLOW_MUTANTS:
        wf = dict(c.workflows)
        if old not in wf.get(k, ""):
            missed.append(f"{name} (anchor lost)")
            continue
        wf[k] = wf[k].replace(old, new, 1)
        if workflows_ok(wf)[0]:
            missed.append(name)
        else:
            caught += 1
    for i, (name, old, new) in enumerate(PRUNE_MUTANTS):
        if c.bundle.count(old) != 1:
            missed.append(f"{name} (anchor lost)")
            continue
        try:
            ok = prune_ok(charger_bundle(c.bundle.replace(old, new, 1), f"bundle_mut{i}"), c.ignore)[0]
        except Exception:  # noqa: BLE001
            ok = False
        if ok:
            missed.append(name)
        else:
            caught += 1
    for name, kw in (("README", {"readme": ""}), ("CLAUDE.md", {"claude": ""}), ("owner page", {"doc": ""})):
        if docs_ok(c, **kw)[0]:
            missed.append(name)
        else:
            caught += 1
    return not missed, f"mutants caught {caught}/{caught + len(missed)}; missed {missed}"


# ------------------------------------------------------------------------------------------------------------ ET7 prune
# the site's own files (must stay) and files .vercelignore drops (must go), as a deploy checkout holds them
# (every part of the server: one missing file would stop it whole)
PRUNE_KEEP = ("suptracker/api.py", *(f"suptracker/{p.name}" for p in sorted((ROOT / "suptracker").glob("api_*.py"))), "suptracker/static/app.js", "app.py", "requirements.txt", "pyproject.toml", "vercel.json",
              "data/suptracker.duckdb", "data/rapport_textes.duckdb", "data/entrepot.json", "data/calendrier/calendrier.json",
              "data/aides/fetch_log.json")
PRUNE_DROP = ("data/sources_brutes.duckdb", "data/sources/onisep.xml", "data/rapports/harvest/a.csv", "data/fiches/etat.csv",
              "data/calendrier/2027.pdf", "scripts/entrepot.py", "scripts/bundle.py", "tests/test_x.py", "Dockerfile",
              "requirements-pipeline.txt", "data/raw/x.parquet", "data/rncp/x.zip", "docs/brief-ui/x.png")


def charger_bundle(source: str | None = None, nom: str = "bundle_rt"):
    src = source if source is not None else BUNDLE.read_text()
    spec = importlib.util.spec_from_loader(nom, loader=None)
    m = importlib.util.module_from_spec(spec)
    m.__dict__["__file__"] = str(BUNDLE)
    exec(compile(src, str(BUNDLE), "exec"), m.__dict__)          # noqa: S102 (our own file)
    return m


def prune_ok(mod, ignore: str) -> tuple[bool, str]:
    sys.path.insert(0, str(ROOT / "scripts"))
    from redteam_metiers import vercel_ignored
    with tempfile.TemporaryDirectory() as t:
        root = Path(t) / "suptracker"
        for f in PRUNE_KEEP + PRUNE_DROP:
            (root / f).parent.mkdir(parents=True, exist_ok=True)
            (root / f).write_bytes(b"x" * 10)
        (root / ".vercelignore").write_text(ignore)
        n, freed = mod.prune(root)
        left = sorted(str(q.relative_to(root)) for q in root.rglob("*") if q.is_file())
    bad = [f"{f} deleted" for f in PRUNE_KEEP if f not in left]
    bad += [f"{f} kept" for f in PRUNE_DROP if f in left]
    expected = sorted(f for f in PRUNE_KEEP + PRUNE_DROP + (".vercelignore",) if not vercel_ignored(f"suptracker/{f}", ignore))
    if left != expected:
        bad.append(f"left {left} != the independent reading {expected}")
    if n != len(PRUNE_DROP) or freed != 10 * len(PRUNE_DROP):
        bad.append(f"counted {n} files / {freed} bytes")
    return not bad, f"{n} files deleted, {len(left)} left; {bad[:4]}"


@check("ET7 the prune before vercel build: what .vercelignore drops is deleted, the site's files stay")
def et7(c: Ctx):
    return prune_ok(charger_bundle(c.bundle), c.ignore)


PRUNE_MUTANTS = [
    ("nothing deleted", "            q.unlink()\n", "            pass\n"),
    ("tracked files only (the release's databases stay)", 'files = sorted(str(p.relative_to(root)) for p in root.rglob("*")',
     'files = sorted(str(p.relative_to(root)) for p in root.rglob("*") if not p.name.endswith(".duckdb")'),
    ("read from the project folder, not the repository root", '[f"{base}/{f}" for f in files]', "files"),
    ("everything deleted", 'if f"{base}/{f}" in gone:', "if True:"),
]


# ------------------------------------------------------------------------------------------------------------ ET8 deploy target
DEPLOIEMENT = ROOT / "scripts" / "deploiement.py"
SHA_A, SHA_B, SHA_C = "a" * 40, "b" * 40, "c" * 40


def charger_deploiement(source: str | None = None, nom: str = "deploiement_rt"):
    src = source if source is not None else DEPLOIEMENT.read_text()
    spec = importlib.util.spec_from_loader(nom, loader=None)
    m = importlib.util.module_from_spec(spec)
    m.__dict__["__file__"] = str(DEPLOIEMENT)
    exec(compile(src, str(DEPLOIEMENT), "exec"), m.__dict__)          # noqa: S102 (our own file)
    return m


def attendu_cible(event, ref, run, prod):
    """Independent statement of the rule: the branch deployed, production or not, by hand or not; None = refused."""
    if event not in ("push", "workflow_run", "workflow_dispatch"):
        return None
    br = run if event == "workflow_run" else ref
    if not (br == "main" or re.fullmatch(r"claude/[A-Za-z0-9._-]+", br or "")):
        return None
    if event == "workflow_dispatch":
        if prod == "true" and br != "main":
            return None
        return {"branche": br, "production": "true" if prod == "true" else "false", "force": "true"}
    return {"branche": br, "production": "true" if br == "main" else "false", "force": "false"}


def deploy_ok(mod) -> tuple[bool, str]:
    bad = []
    refs = ["main", "claude/vigilant-shannon-dqq1iw", "claude/x.y_z-1", "feature/x", "", "mainx", "claude/", "claude/a/b",
            "claude/a;rm -rf", "claude/$(id)", "refs/heads/main", "Main", "gh-pages", "dependabot/npm"]
    n = 0
    for event in ("push", "workflow_run", "workflow_dispatch", "pull_request", "pull_request_target", "schedule"):
        for ref in refs:
            for run in (["", "main", "claude/b", "evil/x"] if event == "workflow_run" else [""]):
                for prod in ("true", "false", "", "yes"):
                    n += 1
                    want = attendu_cible(event, ref, run, prod)
                    try:
                        got = mod.cible(event, ref, run, prod)
                    except ValueError:
                        got = None
                    if got != want:
                        bad.append((event, ref, run, prod, got, want))
    # the command line: k=v lines for $GITHUB_OUTPUT, exit 1 on a refusal (the workflow stops there)
    import contextlib
    import io
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        rc_ok = mod.main(["cible", "--event", "push", "--ref", "main"])
        rc_bad = mod.main(["cible", "--event", "workflow_dispatch", "--ref", "claude/b", "--production", "true"])
    if rc_ok != 0 or rc_bad != 1 or out.getvalue().split() != ["branche=main", "production=true", "force=false"]:
        bad.append(("command line", rc_ok, rc_bad, out.getvalue()))
    # the previous deployment: the newest READY one of this branch and target that carries our metadata
    d = lambda c, b, t="production", st="READY", ts=1, meta=True: (
        {"uid": f"d{ts}", "readyState": st, "target": t if t != "preview" else None, "created": ts,
         "meta": {"commit": c, "branche": b} if meta else {"githubCommitSha": c}})
    cases = [
        ([d(SHA_A, "main", ts=1), d(SHA_B, "main", ts=3), d(SHA_C, "main", ts=2)], "main", "production", SHA_B),
        ([d(SHA_A, "main", ts=1), d(SHA_B, "main", st="ERROR", ts=3)], "main", "production", SHA_A),
        ([d(SHA_A, "main", ts=1), d(SHA_B, "claude/b", ts=3)], "main", "production", SHA_A),
        ([d(SHA_A, "main", ts=1), d(SHA_B, "main", t="preview", ts=3)], "main", "production", SHA_A),
        ([d(SHA_A, "claude/b", t="preview", ts=1), d(SHA_B, "claude/b", ts=3)], "claude/b", "preview", SHA_A),
        ([d(SHA_A, "main", meta=False, ts=5)], "main", "production", ""),
        ([d("abc", "main", ts=5), d(SHA_A.upper(), "main", ts=6), d(SHA_C, "main", ts=1)], "main", "production", SHA_C),
        ([{"readyState": "READY", "target": "production", "created": "9", "meta": {"commit": SHA_B, "branche": "main"}},
          d(SHA_A, "main", ts=1)], "main", "production", SHA_A),
        ([{"state": "READY", "target": "production", "createdAt": 4, "meta": {"commit": SHA_B, "branche": "main"}}], "main", "production", SHA_B),
        ([None, 3, {"meta": "x"}], "main", "production", ""),
        ({"deployments": []}, "main", "production", ""),
        ([], "main", "production", ""),
    ]
    for deps, br, tgt, want in cases:
        try:
            got = mod.precedent(deps, br, tgt)
        except Exception as e:  # noqa: BLE001
            got = f"crash {type(e).__name__}"
        if got != want:
            bad.append(("precedent", br, tgt, got, want))
    # against a local Vercel API: the query asked, the token sent, an answer read; an error or no token = nothing (deploy)
    vu = {}

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            vu["path"], vu["auth"] = self.path, self.headers.get("Authorization")
            if vu.get("panne"):
                self.send_response(500)
                self.end_headers()
                return
            body = json.dumps({"deployments": [d(SHA_C, "main", ts=7), d(SHA_A, "main", ts=2)]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)
    env0 = {k: os.environ.get(k) for k in ("VERCEL_TOKEN", "VERCEL_PROJECT_ID", "VERCEL_ORG_ID")}
    try:
        with serveur(H) as (_, base):
            mod.API = f"{base}/v6/deployments"
            os.environ.update({"VERCEL_TOKEN": "jeton-test", "VERCEL_PROJECT_ID": "prj_t", "VERCEL_ORG_ID": "team_t"})
            outs = []
            for panne in (False, True):
                vu["panne"] = panne
                o = io.StringIO()
                with contextlib.redirect_stdout(o), contextlib.redirect_stderr(io.StringIO()):
                    rc = mod.main(["precedent", "--branche", "main", "--cible", "production"])
                outs.append((rc, o.getvalue().strip()))
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(vu.get("path", "")).query)
            if outs != [(0, SHA_C), (0, "")]:
                bad.append(("API answers", outs))
            if vu.get("auth") != "Bearer jeton-test" or q.get("projectId") != ["prj_t"] or q.get("teamId") != ["team_t"] \
                    or q.get("target") != ["production"] or q.get("state") != ["READY"]:
                bad.append(("API query", vu.get("auth"), q))
            os.environ.pop("VERCEL_TOKEN")
            o = io.StringIO()
            with contextlib.redirect_stdout(o), contextlib.redirect_stderr(io.StringIO()):
                rc = mod.main(["precedent", "--branche", "main", "--cible", "preview"])
            if (rc, o.getvalue().strip()) != (0, ""):
                bad.append(("no token", rc, o.getvalue()))
    finally:
        for k, v in env0.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return not bad, f"{n} targets replayed, {len(cases)} previous-deployment cases, local API; problems {bad[:4]}"


@check("ET8 deploy target: every event x branch x production replayed against an independent rule; the previous deployment read right")
def et8(c: Ctx):
    return deploy_ok(charger_deploiement())


# ------------------------------------------------------------------------------------------------------------ ET9 step 2
LECTEURS = ("pip install -r requirements", "python scripts/fraicheur.py", "python scripts/browser_nightly.py", "pytest")
# jobs that install the libraries but never open a database, each with its reason
SANS_BASE = {"suptracker-enligne.yml:live": "chauffe.py and vitesse_live.py read the LIVE site over HTTPS only"}


def etape2_ok(c: Ctx, workflows=None, action=None, vercel_json=None, suivis=None) -> tuple[bool, str]:
    import subprocess
    wf = c.workflows if workflows is None else workflows
    action = c.action if action is None else action
    vercel_json = c.vercel_json if vercel_json is None else vercel_json
    suivis = c.suivis if suivis is None else suivis
    bad = []
    if suivis:
        bad.append(f"databases still tracked by git: {suivis}")
    ign = subprocess.run(["git", "check-ignore", *[f"data/{n}" for n in NOMS]], cwd=ROOT, capture_output=True, text=True).stdout.split()
    if sorted(ign) != sorted(f"data/{n}" for n in NOMS):
        bad.append(f"databases not ignored by git: {ign}")
    try:
        if json.loads(vercel_json).get("git") != {"deploymentEnabled": False}:
            bad.append("Vercel's git deployments still on")
    except ValueError:
        bad.append("vercel.json unreadable")
    # the action: cache keyed by the pointer, then fetch AND check (a cached copy is checked like a download), save after
    i_r, i_rec, i_ver, i_s = (action.find(x) for x in ("actions/cache/restore@0057852bfaa89a56745cba8c7296529d2fc39830 # v4", "python3 scripts/entrepot.py recuperer",
                                                         "python3 scripts/entrepot.py verifier", "actions/cache/save@0057852bfaa89a56745cba8c7296529d2fc39830 # v4"))
    if not (0 < i_r < i_rec < i_ver < i_s) or action.count("key: entrepot-${{ hashFiles('suptracker/data/entrepot.json') }}") != 2 \
            or any(action.count(f"suptracker/data/{n}") != 2 for n in NOMS):
        bad.append("the fetch action: cache, recuperer, verifier, save, keyed by the pointer, the three files")
    # every job that reads the databases fetches them first (right after its checkout)
    for k, t in wf.items():
        if "\njobs:\n" not in t:
            continue
        parts = re.split(r"(?m)^  ([A-Za-z0-9_-]+):\n(?=    )", t.split("\njobs:\n", 1)[1])
        for name, body in zip(parts[1::2], parts[2::2]):
            reads = any(x in body for x in LECTEURS) or "jpo_fetch.py" in body or "rapports_harvest.py" in body
            fetch = "uses: ./.github/actions/entrepot" in body or "python scripts/entrepot.py recuperer" in body
            if reads and not fetch and f"{k}:{name}" not in SANS_BASE:
                bad.append(f"{k}:{name} reads the databases without fetching them")
            if fetch and "uses: ./.github/actions/entrepot" in body:
                i_c, i_a = body.find("uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4"), body.find("uses: ./.github/actions/entrepot")
                if not 0 < i_c < i_a:
                    bad.append(f"{k}:{name} calls the fetch before its checkout")
    return not bad, f"problems {bad[:5]}"


@check("ET9 step 2: databases out of git and ignored, git deployments off, every job reading them fetches them (cache checked)")
def et9(c: Ctx):
    return etape2_ok(c)


DEPLOIEMENT_MUTANTS = [
    ("production from any branch by hand", '        if prod and branche != "main":\n            raise', "        if False:\n            raise"),
    ("a push to a claude/ branch goes to production", '        prod = branche == "main"', '        prod = True'),
    ("any branch deployed", 'BRANCHE_RE = re.compile(r"^(main|claude/[A-Za-z0-9._-]+)$")', 'BRANCHE_RE = re.compile(r"^.+$")'),
    ("a pull request deploys", 'EVENTS = {"push", "workflow_run", "workflow_dispatch"}', 'EVENTS = {"push", "workflow_run", "workflow_dispatch", "pull_request"}'),
    ("a data run deploys the ref, not its branch", 'branche = branche_run if event == "workflow_run" else ref', "branche = ref"),
    ("a push forced", '"force": "true" if event == "workflow_dispatch" else "false"', '"force": "true"'),
    ("a failed deployment counts", 'if state != "READY" or tgt != target', "if tgt != target"),
    ("another branch's deployment counts", " or br != branche or", " or"),
    ("the oldest deployment", "if best is None or created > best[0]:", "if best is None or created < best[0]:"),
    ("any commit text", "or not SHA_RE.fullmatch(commit)", "or not commit"),
    ("a refusal exits green", '            print(f"::error::{e}", file=sys.stderr)\n            return 1', '            print(f"::error::{e}", file=sys.stderr)\n            return 0'),
    ("an API error stops the deployment", '        print(f"deploiement: API Vercel illisible ({type(e).__name__}) : déploiement (dans le doute, on déploie)", file=sys.stderr)\n        return 0',
     "        raise"),
    ("the API asked for every state", '"state": "READY", ', ""),
]


@check("ET10 mutation test of the deploy target and step 2: each seeded bug is caught")
def et10(c: Ctx):
    caught, missed = 0, []
    for i, (name, old, new) in enumerate(DEPLOIEMENT_MUTANTS):
        if c.deploiement.count(old) != 1:
            missed.append(f"{name} (anchor lost)")
            continue
        try:
            ok = deploy_ok(charger_deploiement(c.deploiement.replace(old, new, 1), f"deploiement_mut{i}"))[0]
        except BaseException:  # noqa: BLE001 (a mutant that raises is caught)
            ok = False
        if ok:
            missed.append(name)
        else:
            caught += 1
    wf_ci = c.workflows["suptracker.yml"]
    etape2 = [
        ("a database tracked again", dict(suivis=["data/suptracker.duckdb"])),
        ("git deployments back on", dict(vercel_json='{"ignoreCommand": "bash vercel_ignore.sh"}')),
        ("a CI job without the fetch", dict(workflows={**c.workflows, "suptracker.yml": wf_ci.replace(
            "      - uses: ./.github/actions/entrepot", "      - run: true", 1)})),
        ("the freshness check without the fetch", dict(workflows={**c.workflows, "suptracker-fraicheur.yml": c.workflows[
            "suptracker-fraicheur.yml"].replace("      - uses: ./.github/actions/entrepot", "      - run: true", 1)})),
        ("a cached copy not checked", dict(action=c.action.replace("        python3 scripts/entrepot.py verifier\n", ""))),
        ("the cache not keyed by the pointer", dict(action=c.action.replace("hashFiles('suptracker/data/entrepot.json')", "github.sha"))),
        ("a file left out of the cache", dict(action=c.action.replace("          suptracker/data/sources_brutes.duckdb\n", "", 1))),
    ]
    for name, kw in etape2:
        if etape2_ok(c, **kw)[0]:
            missed.append(name)
        else:
            caught += 1
    return not missed, f"mutants caught {caught}/{caught + len(missed)}; missed {missed}"


def run(checks: set | None = None, real: bool = False) -> list[dict]:
    c = Ctx(real)
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t0 = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"crashed: {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail, "s": round(time.time() - t0, 1)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--checks", default="")
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args(argv)
    res = run(set(a.checks.split(",")) - {""} or None, real=a.real)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + f" ({r['s']} s)\n       " + str(r["detail"])[:1500])
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
