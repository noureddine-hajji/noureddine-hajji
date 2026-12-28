"""The warehouses out of git (sprint A5.2, owner 2026-12-06: release assets + a Vercel deploy from a GitHub Action, history
NOT rewritten).

The three databases the data workflow builds (data/suptracker.duckdb, data/rapport_textes.duckdb, data/sources_brutes.duckdb)
are published as the assets of ONE GitHub release per build (tag « entrepot-<day>-<12 hex of their digests> »); the repository
keeps only a small pointer, data/entrepot.json: the release's tag and each file's SHA-256 and size. Whoever needs the data (a
test runner, the Vercel deploy action, a developer) runs « python scripts/entrepot.py recuperer »: each file is downloaded from
the public release, checked against the pointer's digest and only then moved into place (a file that does not match is never
kept). A file already matching is not downloaded again.

    python scripts/entrepot.py publier          # data workflow: create the release, upload, write data/entrepot.json
    python scripts/entrepot.py recuperer        # download what differs from the pointer, digest checked
    python scripts/entrepot.py verifier         # exit 1 when a local file differs from the pointer

Standard library only (the deploy action and the CI install nothing else to run it). Red team: scripts/redteam_entrepot.py.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import http.client
import json
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
POINTEUR = DATA / "entrepot.json"
FICHIERS = ("suptracker.duckdb", "rapport_textes.duckdb", "sources_brutes.duckdb")
DEPOT = "noureddine-hajji/noureddine-hajji"          # the public repository whose releases hold the files
PREFIXE = "entrepot-"
TAG_RE = re.compile(r"^entrepot-\d{4}-\d{2}-\d{2}-[0-9a-f]{12}$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
DEPOT_RE = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*/[A-Za-z0-9_-][A-Za-z0-9_.-]*")   # never « .. »
GARDER = 60                  # releases kept (the newest by creation); the one just published is never deleted
BLOC = 1 << 20
ESSAIS = 4                   # network tries per file, with a growing wait (2, 4, 8 s)
PAUSE = 10                   # a publication waits longer between two tries (20, 40, 80 s)
SILENCE = 180                # seconds without one byte moving before a call to GitHub is given up; a slow upload that moves goes on
DUREE = 1800                 # no new try and no more bytes after these seconds: DUREE + one silence fit in the data job (red team ET3)
API = "https://api.github.com"
TELECHARGEMENT = "https://github.com"
VERSION = 1


class Erreur(Exception):
    """A refusal said in words: the command exits 1 with it."""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(BLOC), b""):
            h.update(b)
    return h.hexdigest()


def tag_of(digests: dict[str, str], jour: dt.date) -> str:
    """One tag per content: the day it was published and 12 hex of the digests in FICHIERS order."""
    cle = hashlib.sha256("".join(digests[n] for n in FICHIERS).encode()).hexdigest()[:12]
    return f"{PREFIXE}{jour.isoformat()}-{cle}"


def lire_pointeur(path: Path = POINTEUR) -> dict:
    """The pointer, every field checked: a pointer that cannot be read is refused, never half-used."""
    try:
        p = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise Erreur(f"pas de pointeur {path}") from None
    except (OSError, ValueError) as e:
        raise Erreur(f"pointeur illisible {path}: {e}") from None
    if not isinstance(p, dict) or p.get("version") != VERSION:
        raise Erreur("pointeur : version inconnue")
    if not isinstance(p.get("depot"), str) or not DEPOT_RE.fullmatch(p["depot"]):
        raise Erreur("pointeur : dépôt invalide")
    if not isinstance(p.get("tag"), str) or not TAG_RE.fullmatch(p["tag"]):
        raise Erreur("pointeur : tag invalide")
    f = p.get("fichiers")
    if not isinstance(f, dict) or sorted(f) != sorted(FICHIERS):
        raise Erreur(f"pointeur : il faut exactement les fichiers {', '.join(FICHIERS)}")
    for n, v in f.items():
        if not isinstance(v, dict) or not isinstance(v.get("sha256"), str) or not SHA_RE.fullmatch(v["sha256"]) \
                or not isinstance(v.get("taille"), int) or isinstance(v.get("taille"), bool) or v["taille"] <= 0:
            raise Erreur(f"pointeur : {n} sans empreinte ou taille valide")
    return p


def ecrire_pointeur(depot: str, tag: str, infos: dict[str, dict], path: Path = POINTEUR) -> None:
    p = {"version": VERSION, "depot": depot, "tag": tag,
         "fichiers": {n: {"sha256": infos[n]["sha256"], "taille": infos[n]["taille"]} for n in FICHIERS}}
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(p, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    lire_pointeur(path)                                      # what was written reads back


def _base_telechargement() -> str:
    """github.com, or a local test server (the red team): never another host."""
    b = os.environ.get("SUPTRACKER_ENTREPOT_BASE", TELECHARGEMENT).rstrip("/")
    if b != TELECHARGEMENT and not re.fullmatch(r"http://127\.0\.0\.1:\d{2,5}", b):
        raise Erreur(f"adresse de téléchargement refusée : {b}")
    return b


def _base_api() -> str:
    b = os.environ.get("SUPTRACKER_GITHUB_API", API).rstrip("/")
    if b != API and not re.fullmatch(r"http://127\.0\.0\.1:\d{2,5}", b):
        raise Erreur(f"adresse d'API refusée : {b}")
    return b


def _ouvrir(req: urllib.request.Request, timeout: float = 120):
    return urllib.request.urlopen(req, timeout=timeout)  # noqa: S310 (hosts checked by _base_*)


def telecharger(url: str, dest: Path, attendu: dict, essais: int = ESSAIS) -> None:
    """Download into a temporary file beside dest, check size and SHA-256, then rename: dest is replaced only by a good file."""
    derniere = None
    for i in range(essais):
        if i:
            time.sleep(2 ** i)
        fd, tmp = tempfile.mkstemp(prefix=dest.name + ".", suffix=".part", dir=dest.parent)
        try:
            h = hashlib.sha256()
            n = 0
            with os.fdopen(fd, "wb") as out, _ouvrir(urllib.request.Request(url, headers={"User-Agent": "suptracker-entrepot"})) as r:
                for b in iter(lambda: r.read(BLOC), b""):
                    n += len(b)
                    if n > attendu["taille"]:
                        raise Erreur(f"{dest.name} : plus long que le pointeur ({attendu['taille']} octets)")
                    h.update(b)
                    out.write(b)
            if n < attendu["taille"]:                         # a cut connection: tried again
                raise ConnectionError(f"{n} octets reçus sur {attendu['taille']}")
            if h.hexdigest() != attendu["sha256"]:
                raise Erreur(f"{dest.name} : empreinte différente du pointeur")
            os.replace(tmp, dest)
            return
        except Erreur:
            raise                                            # a wrong file is not a network hiccup: never retried
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            derniere = e
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
    raise Erreur(f"{dest.name} : téléchargement impossible ({derniere})")


def recuperer(data: Path = DATA, pointeur: Path | None = None) -> list[str]:
    """Bring every file of the pointer into data/, digest checked; returns the names downloaded."""
    p = lire_pointeur(pointeur or data / "entrepot.json")
    base = _base_telechargement()
    faits = []
    for n in FICHIERS:
        att = p["fichiers"][n]
        dest = data / n
        if dest.exists() and dest.stat().st_size == att["taille"] and sha256(dest) == att["sha256"]:
            continue
        url = f"{base}/{p['depot']}/releases/download/{urllib.parse.quote(p['tag'])}/{urllib.parse.quote(n)}"
        telecharger(url, dest, att)
        faits.append(n)
    return faits


def verifier(data: Path = DATA, pointeur: Path | None = None) -> list[str]:
    """The files that differ from the pointer (missing, other size, other digest)."""
    p = lire_pointeur(pointeur or data / "entrepot.json")
    ecarts = []
    for n in FICHIERS:
        att, f = p["fichiers"][n], data / n
        if not f.exists():
            ecarts.append(f"{n} absent")
        elif f.stat().st_size != att["taille"] or sha256(f) != att["sha256"]:
            ecarts.append(f"{n} différent du pointeur")
    return ecarts


# ------------------------------------------------------------------------------------------------------ publishing (data workflow)
class _Envoi:
    """A file sent block by block: one single write of 80 MB would make SILENCE the time of the whole upload (http.client reads the
    blocks, each with its own wait). Past `fin` the publication stops."""

    def __init__(self, path: Path, fin: float):
        self.f, self.taille, self.fin = open(path, "rb"), path.stat().st_size, fin

    def read(self, n: int = -1) -> bytes:
        if time.monotonic() > self.fin:
            raise Erreur(f"publication trop lente : arrêtée après {DUREE // 60} minutes")
        return self.f.read(n)


def _api(methode: str, url: str, jeton: str, corps=None, type_contenu: str = "application/json", attendu=(200, 201, 204)):
    data = None
    if isinstance(corps, _Envoi):
        data = corps
    elif corps is not None:
        data = corps if isinstance(corps, (bytes, bytearray)) else json.dumps(corps).encode()
    req = urllib.request.Request(url, data=data, method=methode, headers={
        "Authorization": f"Bearer {jeton}", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "suptracker-entrepot", "Content-Type": type_contenu,
        **({"Content-Length": str(corps.taille)} if isinstance(corps, _Envoi) else {})})
    try:
        with _ouvrir(req, timeout=SILENCE) as r:
            body = r.read()
            code = r.status
    except urllib.error.HTTPError as e:
        code, body = e.code, e.read()
    if code >= 500:                                          # GitHub's own trouble: a network hiccup, « publier » starts again
        raise ConnectionError(f"GitHub {methode} {url.split('?')[0]} : {code}")
    if code not in attendu:
        raise Erreur(f"GitHub {methode} {url.split('?')[0]} : {code} {body[:300]!r}")
    return code, (json.loads(body) if body.strip() else None)


def _upload(release: dict, nom: str, path: Path, jeton: str, fin: float) -> dict:
    url = re.sub(r"\{\?[^}]*\}$", "", release["upload_url"]) + "?" + urllib.parse.urlencode({"name": nom})
    if not (url.startswith("https://uploads.github.com/") or re.match(r"http://127\.0\.0\.1:\d{2,5}/", url)):
        raise Erreur(f"adresse d'envoi refusée : {url}")
    envoi = _Envoi(path, fin)
    try:
        _, a = _api("POST", url, jeton, corps=envoi, type_contenu="application/octet-stream", attendu=(201,))
    finally:
        envoi.f.close()
    return a


def _asset_ok(a: dict, info: dict, depot: str, tag: str, nom: str) -> bool:
    """An asset (already there, or just sent) is accepted only when its size matches and its CONTENT is the local file's:
    GitHub's digest when it gives one, else the asset downloaded and hashed (Codex, PR #186: without a digest, a same-size
    wrong asset was accepted and the pointer committed for bytes no one could fetch)."""
    if a.get("size") != info["taille"] or a.get("state", "uploaded") != "uploaded":
        return False
    d = a.get("digest")
    if d:
        return d == f"sha256:{info['sha256']}"
    return _distant_ok(depot, tag, nom, info)


def _distant_ok(depot: str, tag: str, nom: str, info: dict) -> bool:
    """Download the published asset into a temporary folder, size and SHA-256 checked as « recuperer » checks them."""
    if nom not in FICHIERS:
        return False
    url = f"{_base_telechargement()}/{depot}/releases/download/{urllib.parse.quote(tag)}/{urllib.parse.quote(nom)}"
    with tempfile.TemporaryDirectory() as t:
        try:
            telecharger(url, Path(t) / nom, info)
        except Erreur:
            return False
    return True


def publier(depot: str, jeton: str, commit: str | None = None, data: Path = DATA, jour: dt.date | None = None,
            garder: int = GARDER, essais: int = ESSAIS) -> str:
    """Publish, and start again after a network cut (28 December 2026: one upload timed out and a 75-minute build was lost).
    A new try completes the same release: what GitHub holds whole is kept, what it holds in part is replaced. A refusal
    (Erreur) is never tried again."""
    jour = jour or dt.datetime.now(dt.timezone.utc).date()    # one day for every try, so one tag
    derniere, fin, faits = None, time.monotonic() + DUREE, 0
    for i in range(essais):
        if i:
            if time.monotonic() > fin:
                break
            print(f"entrepot: envoi coupé ({derniere}), nouvel essai", file=sys.stderr)
            time.sleep(PAUSE * 2 ** i)
        faits += 1
        try:
            return _publier(depot, jeton, commit, data, jour, garder, fin)
        except (OSError, http.client.HTTPException) as e:     # URLError, TimeoutError and ConnectionError are OSErrors
            derniere = e
    raise Erreur(f"publication impossible après {faits} essais ({derniere})")


def _publier(depot: str, jeton: str, commit: str | None, data: Path, jour: dt.date, garder: int, fin: float) -> str:
    """Create (or complete) the release of these files, write the pointer, then prune the oldest releases. Returns the tag."""
    if not DEPOT_RE.fullmatch(depot):
        raise Erreur(f"dépôt invalide : {depot}")
    infos = {}
    for n in FICHIERS:
        f = data / n
        if not f.exists() or f.stat().st_size == 0:
            raise Erreur(f"{n} absent ou vide : rien n'est publié")
        infos[n] = {"sha256": sha256(f), "taille": f.stat().st_size}
    tag = tag_of({n: infos[n]["sha256"] for n in FICHIERS}, jour)
    api = _base_api()
    code, rel = _api("GET", f"{api}/repos/{depot}/releases/tags/{tag}", jeton, attendu=(200, 404))
    if code == 404:
        corps = {"tag_name": tag, "name": f"Entrepôt de données {tag[len(PREFIXE):len(PREFIXE) + 10]}",
                 "body": "Bases de données construites par le workflow suptracker-data (sprint A5.2). Le pointeur "
                         "suptracker/data/entrepot.json donne l'empreinte SHA-256 de chaque fichier ; "
                         "« python scripts/entrepot.py recuperer » les télécharge et les vérifie.",
                 "draft": False, "prerelease": False, "make_latest": "false"}
        if commit:
            if not re.fullmatch(r"[0-9a-f]{40}", commit):
                raise Erreur(f"commit invalide : {commit}")
            corps["target_commitish"] = commit
        _, rel = _api("POST", f"{api}/repos/{depot}/releases", jeton, corps=corps, attendu=(201,))
    presents = {a["name"]: a for a in rel.get("assets", [])}
    for n in FICHIERS:
        a = presents.get(n)
        if a is not None and _asset_ok(a, infos[n], depot, tag, n):
            continue
        if a is not None:                                    # a half-sent or different file under this name: replaced
            _api("DELETE", f"{api}/repos/{depot}/releases/assets/{a['id']}", jeton, attendu=(204,))
        a = _upload(rel, n, data / n, jeton, fin)
        if not _asset_ok(a, infos[n], depot, tag, n):
            raise Erreur(f"{n} : GitHub a reçu {a.get('size')} octets ({a.get('digest')}), pas le fichier local")
    ecrire_pointeur(depot, tag, infos, data / "entrepot.json")
    elaguer(depot, jeton, garder, garde=tag)
    return tag


def elaguer(depot: str, jeton: str, garder: int, garde: str) -> list[str]:
    """Delete the release AND its tag of every entrepot-* release past the `garder` newest; never `garde`, never another kind."""
    api = _base_api()
    rels, page = [], 1
    while True:
        _, lot = _api("GET", f"{api}/repos/{depot}/releases?per_page=100&page={page}", jeton, attendu=(200,))
        rels += lot
        if len(lot) < 100:
            break
        page += 1
    ent = sorted((r for r in rels if TAG_RE.fullmatch(r.get("tag_name", ""))), key=lambda r: (r["created_at"], r["id"]), reverse=True)
    supprimes = []
    for r in ent[garder:]:
        if r["tag_name"] == garde:
            continue
        # the tag first: a cut between the two leaves the release, which the next try lists again; the other way round the tag stayed for good
        _api("DELETE", f"{api}/repos/{depot}/git/refs/tags/{urllib.parse.quote(r['tag_name'])}", jeton, attendu=(204, 404, 422))
        _api("DELETE", f"{api}/repos/{depot}/releases/{r['id']}", jeton, attendu=(204, 404))
        supprimes.append(r["tag_name"])
    return supprimes


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    pb = sub.add_parser("publier", help="data workflow: create the release, upload, write the pointer")
    pb.add_argument("--depot", default=os.environ.get("GITHUB_REPOSITORY", DEPOT))
    pb.add_argument("--commit", default=os.environ.get("GITHUB_SHA"))
    pb.add_argument("--garder", type=int, default=GARDER)
    sub.add_parser("recuperer", help="download what differs from the pointer, digest checked")
    sub.add_parser("verifier", help="exit 1 when a local file differs from the pointer")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "publier":
            jeton = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
            if not jeton:
                raise Erreur("GITHUB_TOKEN absent : rien n'est publié")
            if a.garder < 5:
                raise Erreur("--garder : au moins 5 releases")
            print(f"entrepot: publié {publier(a.depot, jeton, a.commit, garder=a.garder)}")
        elif a.cmd == "recuperer":
            faits = recuperer()
            print("entrepot: " + (f"téléchargé {', '.join(faits)}" if faits else "fichiers déjà conformes au pointeur"))
        else:
            ecarts = verifier()
            if ecarts:
                print("entrepot: " + " ; ".join(ecarts), file=sys.stderr)
                return 1
            print("entrepot: fichiers conformes au pointeur")
    except Erreur as e:
        print(f"entrepot: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
