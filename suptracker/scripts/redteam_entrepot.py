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
import sys
import tempfile
import threading
import time
import urllib.parse
from contextlib import contextmanager
from pathlib import Path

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
    m.time = type("T", (), {"sleep": staticmethod(lambda s: None), "time": time.time})
    return m


class Ctx:
    def __init__(self, real: bool = False):
        self.real = real
        self.src = SCRIPT.read_text()
        self.bundle = BUNDLE.read_text()
        self.ignore = (ROOT / ".vercelignore").read_text()
        self.workflows = {p.name: p.read_text() for p in sorted(WORKFLOWS.glob("*.yml"))}
        self.readme = (ROOT / "README.md").read_text()
        self.claude = (REPO / "CLAUDE.md").read_text()
        self.durations = (ROOT / "tests" / "durations.json").read_text()
        self.doc = (ROOT / "docs" / "deploiement.md").read_text() if (ROOT / "docs" / "deploiement.md").exists() else ""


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
        # a missing database: nothing created
        (data / "sources_brutes.duckdb").unlink()
        st3 = nouvel_etat()
        with serveur(fake_github(st3)) as (_, base):
            os.environ["SUPTRACKER_GITHUB_API"] = base
            try:
                mod.publier(DEPOT, "jeton", commit, data, dt.date(2026, 12, 30), garder=60)
                bad.append("a missing database is published")
            except mod.Erreur:
                pass
            if st3["create"] or st3["uploads"]:
                bad.append("a release was created for a missing database")
        # another API host: refused
        os.environ["SUPTRACKER_GITHUB_API"] = "http://example.org:80"
        (data / "sources_brutes.duckdb").write_bytes(files["sources_brutes.duckdb"])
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
    i_pub, i_ver = data.find("python scripts/entrepot.py publier"), data.find("python scripts/entrepot.py verifier")
    i_commit = data.find('git commit -m "Refresh SIES warehouse')
    if not (0 < i_pub < i_ver < i_commit):
        bad.append("data workflow: publier then verifier must come before the commit")
    if not re.search(r"git add [^\n]*data/entrepot\.json", data):
        bad.append("data workflow: the pointer is not committed")
    # an unchanged fingerprint skips only once a pointer exists; without one the COMMITTED databases are published
    unchanged = data[data.find('= "$fp" ]; then'): data.find("echo \"$fp\" > data/fingerprint.txt")]
    if not re.search(r'if \[ -f data/entrepot\.json \]; then\n\s+echo "[^"\n]*unchanged[^"\n]*"; exit 0', unchanged):
        bad.append("data workflow: unchanged inputs skip the publication even with no pointer")
    if "git checkout -- data/suptracker.duckdb data/rapport_textes.duckdb data/sources_brutes.duckdb" not in unchanged:
        bad.append("data workflow: with no pointer, an identical rebuild is published instead of the committed databases")
    step = data[data.rfind("- name:", 0, i_pub): i_pub] if i_pub > 0 else ""
    if "GITHUB_TOKEN: ${{ github.token }}" not in step:
        bad.append("data workflow: the publishing step has no token")
    if not re.search(r"(?m)^permissions:\n  contents: write", data):
        bad.append("data workflow: releases need contents: write")
    dep = wf.get("suptracker-deploiement.yml")
    if dep is None:
        return False, "no deploy workflow"
    trg = triggers(dep)
    body = dep.split("\njobs:\n", 1)[-1]
    if "pull_request" in trg or re.search(r"(?m)^\s*(?:pull_request|pull_request_target)\s*:", dep):
        bad.append("deploy: a pull request triggers it (it reads secrets)")
    if not re.search(r'test "\$GITHUB_REF" = "refs/heads/main"', dep) or "if: steps.secrets.outputs.ok == 'true' && inputs.production" not in dep:
        bad.append("deploy: production is not limited to main")
    if not re.search(r"npm install -g vercel@\d+\.\d+\.\d+\n", dep):
        bad.append("deploy: the Vercel CLI is not pinned to an exact version")
    # the Python builder needs uv on the PATH (first run, 2026-12-08: « uv is required but was not found in PATH »)
    i_uv = body.find("pip install uv==")
    if not re.search(r"pip install uv==\d+\.\d+\.\d+\n", dep) or not (0 < i_uv < body.find("vercel build $flag")):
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
    if any("steps.secrets.outputs.ok == 'true'" not in s for s in later):
        bad.append("deploy: a step runs without the secrets")
    if "actions/workflows/suptracker-apercu.yml/dispatches" not in dep or "!inputs.production" not in dep:
        bad.append("deploy: a preview is not checked by suptracker-apercu")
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
    ("a stale asset reused", 'if a.get("size") != info["taille"] or', "if False or", publish_ok),
    ("pruning touches other releases", 'if TAG_RE.fullmatch(r.get("tag_name", ""))', "if True", publish_ok),
    ("pruning keeps the release, deletes only the tag",
     '        _api("DELETE", f"{api}/repos/{depot}/releases/{r[\'id\']}", jeton, attendu=(204, 404))\n', "", publish_ok),
    ("pruning keeps the oldest", "key=lambda r: (r[\"created_at\"], r[\"id\"]), reverse=True)", "key=lambda r: (r[\"created_at\"], r[\"id\"]))", publish_ok),
    ("a missing database published", 'if not f.exists() or f.stat().st_size == 0:\n            raise', "if False:\n            raise", publish_ok),
]
WORKFLOW_MUTANTS = [
    ("publish after the commit", "suptracker-data.yml", "          python scripts/entrepot.py publier\n          python scripts/entrepot.py verifier\n", ""),
    ("the pointer not committed", "suptracker-data.yml", "data/harvest_fingerprint.txt data/entrepot.json", "data/harvest_fingerprint.txt"),
    ("unchanged inputs never publish a missing pointer", "suptracker-data.yml", "            if [ -f data/entrepot.json ]; then\n", "            if true; then\n"),
    ("an identical rebuild published", "suptracker-data.yml",
     "            git checkout -- data/suptracker.duckdb data/rapport_textes.duckdb data/sources_brutes.duckdb data/verification\n", ""),
    ("deploy on pull requests", "suptracker-deploiement.yml", "on:\n  workflow_dispatch:", "on:\n  pull_request:\n  workflow_dispatch:"),
    ("production from any branch", "suptracker-deploiement.yml", 'test "$GITHUB_REF" = "refs/heads/main"', "true"),
    ("an unpinned CLI", "suptracker-deploiement.yml", "npm install -g vercel@66.5.0", "npm install -g vercel"),
    ("no fetch before the build", "suptracker-deploiement.yml", "python scripts/entrepot.py recuperer\n", ""),
    ("Vercel builds", "suptracker-deploiement.yml", "url=$(vercel deploy --prebuilt", "url=$(vercel deploy"),
    ("no secret fails", "suptracker-deploiement.yml", 'echo "ok=false" >> "$GITHUB_OUTPUT"', "exit 1"),
    ("no uv for the Python builder", "suptracker-deploiement.yml", "          pip install uv==0.13.10\n", ""),
    ("an unpinned uv", "suptracker-deploiement.yml", "pip install uv==0.13.10", "pip install uv"),
    ("the ignored files packed", "suptracker-deploiement.yml", "        run: python scripts/bundle.py --elaguer\n", "        run: true\n"),
    ("the files pruned before the fetch", "suptracker-deploiement.yml",
     "      - name: Fetch the databases from their release\n", "      - name: Early prune\n        run: python scripts/bundle.py --elaguer\n      - name: Fetch the databases from their release\n"),
    ("a step without the secrets", "suptracker-deploiement.yml", "      - uses: actions/checkout@v4\n        if: steps.secrets.outputs.ok == 'true'\n",
     "      - uses: actions/checkout@v4\n"),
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
PRUNE_KEEP = ("suptracker/api.py", "suptracker/static/app.js", "app.py", "requirements.txt", "pyproject.toml", "vercel.json",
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
