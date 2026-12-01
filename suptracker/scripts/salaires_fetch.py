"""PR S2 (owner, 2026-12-01): salaries per occupation. Fetches the Insee open data (Licence Ouverte) the job page reads, blocked in
the development sandbox, into suptracker/data/salaires/:

  - « Salaires dans le secteur privé par catégorie socioprofessionnelle détaillée » (data.gouv.fr 67f85d13377ef83a019ac73f);
  - « Salaires dans la fonction publique par catégorie socioprofessionnelle détaillée » (data.gouv.fr 693766ccda0a99f141cb6a2d);
  - the Dares « Portraits statistiques des métiers » (salaries per FAP family, owner 2026-12-01): its page is read and every data
    file it links on the Dares host (xlsx, csv, zip) is downloaded; the page's links are listed in probe/dares_liens.txt.

Each dataset's resource URLs are read from the data.gouv.fr API (never typed), and only Insee hosts are downloaded. A ZIP is
opened and each member kept (gzip, mtime 0: no commit for a date alone); a member over MAX_BYTES is not kept whole: its header
and first PROBE_ROWS lines go to probe/<name>.txt so the reading rules can be written from the real columns first.
versions.csv records when each file was read and its SHA-256. Run by the `suptracker-salaires` workflow (workflow_dispatch, a
monthly schedule, or a push of data/salaires/request.json on a claude/ branch).
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import re
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import httpx

UA = "Mozilla/5.0 (compatible; SupCompass salaires; robot)"
API = "https://www.data.gouv.fr/api/1/datasets/{}/"
DATASETS = {"prive": "67f85d13377ef83a019ac73f", "fonction_publique": "693766ccda0a99f141cb6a2d"}
HOSTS = {"api.insee.fr", "api-diffusion-catalogue-donnees-externe.insee.fr", "www.insee.fr", "dares.travail-emploi.gouv.fr"}
DARES_PAGES = ("https://dares.travail-emploi.gouv.fr/donnees/portraits-statistiques-des-metiers",)
DATA_EXT = (".xlsx", ".xls", ".csv", ".zip", ".ods")
# PR S3: Insee's PCS pages whose own files are kept: the PCS 2003 lists (its groups name the non-salaried professions), the
# PCS-ESE 2017 files (the professions of the Insee salary files) and the tables of correspondence between PCS-ESE versions
INSEE_PAGES = ("https://www.insee.fr/fr/information/2400059", "https://www.insee.fr/fr/information/2912545",
               "https://www.insee.fr/fr/information/3057834", "https://www.insee.fr/fr/information/3637408")
INSEE_INDEX = ()
INSEE_TEXT = ("https://www.insee.fr/fr/information/3637408",)


def _get_retry(client, url: str, tries: int = 4):
    """GET with a growing wait on a server error (the Insee pages answered 500 to a burst of requests)."""
    import time
    r = None
    for i in range(tries):
        try:
            r = client.get(url)
        except httpx.HTTPError:
            r = None
        if r is not None and r.status_code < 500:
            return r
        time.sleep(5 * (i + 1))
    return r


def _title(html: str) -> str:
    m = re.search(r"<title>(.*?)</title>", html or "", flags=re.S)
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
MAX_BYTES = 40_000_000
PROBE_ROWS = 400


def official(url: str) -> bool:
    u = urlparse(url)
    return u.scheme == "https" and u.hostname in HOSTS


def slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", s).strip("_")[:120] or "fichier"


def keep(d: Path, name: str, raw: bytes, log: list) -> None:
    """Writes the member gzipped (or its probe when too big); never rewrites an unchanged file."""
    if len(raw) > MAX_BYTES:
        text = raw[:4_000_000].decode("utf-8-sig", errors="replace").splitlines()[:PROBE_ROWS]
        p = d / "probe" / f"{slug(name)}.txt"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"# {name}: {len(raw)} bytes, first {len(text)} lines\n" + "\n".join(text) + "\n", encoding="utf-8")
        log.append({name: f"probe only ({len(raw)} bytes)"})
        return
    out = d / f"{slug(name)}.gz"
    data = gzip.compress(raw, mtime=0)
    if not (out.exists() and out.read_bytes() == data):
        out.write_bytes(data)
    log.append({name: f"kept ({len(raw)} bytes)"})


def main(out: str) -> int:
    d = Path(out)
    d.mkdir(parents=True, exist_ok=True)
    vf = d / "versions.csv"
    versions = list(csv.DictReader(open(vf, encoding="utf-8"))) if vf.exists() else []
    known = {(v["url"], v["sha256"]) for v in versions}
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    log: list = []
    with httpx.Client(follow_redirects=True, timeout=600, headers={"User-Agent": UA}) as client:
        for key, ds in DATASETS.items():
            try:
                meta = client.get(API.format(ds)).json()
            except (httpx.HTTPError, ValueError) as e:
                log.append({key: f"api error {type(e).__name__}"})
                continue
            for res in meta.get("resources", []):
                url = res.get("url") or ""
                if not official(url):
                    log.append({key: f"skipped host {urlparse(url).hostname}"})
                    continue
                try:
                    r = client.get(url)
                except httpx.HTTPError as e:
                    log.append({url: f"error {type(e).__name__}"})
                    continue
                if r.status_code != 200 or (r.url and not official(str(r.url))):
                    log.append({url: f"status {r.status_code}"})
                    continue
                raw = r.content
                sha = hashlib.sha256(raw).hexdigest()
                base = f"{key}_{slug(url.rsplit('/', 1)[-1])}"
                if raw[:2] == b"PK":
                    with zipfile.ZipFile(io.BytesIO(raw)) as z:
                        for m in z.namelist():
                            if not m.endswith("/"):
                                keep(d, f"{base}__{m}", z.read(m), log)
                else:
                    keep(d, base, raw, log)
                if (url, sha) not in known:
                    versions.append({"url": url, "sha256": sha, "lu_le": now, "titre": res.get("title") or ""})
        # Dares: the page's own data links only (never another host), each file downloaded once per version
        liens = []
        for page in DARES_PAGES:
            try:
                html = client.get(page).text
            except httpx.HTTPError as e:
                log.append({page: f"error {type(e).__name__}"})
                continue
            for href in sorted(set(re.findall(r'href="([^"]+)"', html))):
                url = href if href.startswith("http") else "https://dares.travail-emploi.gouv.fr" + (href if href.startswith("/") else "/" + href)
                liens.append(url)
                if not official(url) or not urlparse(url).path.lower().endswith(DATA_EXT):
                    continue
                try:
                    r = client.get(url)
                except httpx.HTTPError as e:
                    log.append({url: f"error {type(e).__name__}"})
                    continue
                if r.status_code != 200 or not official(str(r.url)):
                    log.append({url: f"status {r.status_code}"})
                    continue
                raw, sha = r.content, hashlib.sha256(r.content).hexdigest()
                base = f"dares_{slug(urlparse(url).path.rsplit('/', 1)[-1])}"
                if raw[:2] == b"PK" and url.lower().endswith(".zip"):
                    with zipfile.ZipFile(io.BytesIO(raw)) as z:
                        for m in z.namelist():
                            if not m.endswith("/"):
                                keep(d, f"{base}__{m}", z.read(m), log)
                else:
                    keep(d, base, raw, log)
                if (url, sha) not in known:
                    versions.append({"url": url, "sha256": sha, "lu_le": now, "titre": "Dares, portraits statistiques des métiers"})
        (d / "probe").mkdir(exist_ok=True)
        (d / "probe" / "dares_liens.txt").write_text("\n".join(liens) + "\n", encoding="utf-8")
        # PR S3: the Insee PCS pages that hold the nomenclature files (PCS 2003 lists, PCS-ESE 2017 lists and the correspondence
        # tables); only the data files these three pages link on the Insee host are kept
        insee = []
        for page in INSEE_PAGES:
            r = _get_retry(client, page)
            if r is None or r.status_code != 200:
                insee.append(f"{page}\t{'error' if r is None else f'status {r.status_code}'}")
                continue
            insee.append(f"{page}\tstatus 200\t{_title(r.text)}")
            # every link of the page that names a file, kept or not (the probe shows what a filter missed)
            for h in sorted(set(re.findall(r'(?:href|data-url|src)=["\']([^"\']+)["\']', r.text))):
                if re.search(r"fichier|\.(xlsx?|csv|zip|ods)\b|/fr/information/\d+$|/fr/metadonnees/", h, flags=re.I):
                    insee.append(f"  vu {h}")
            if page in INSEE_TEXT:          # the page's own text, to read where its tables are
                body = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[^>]*>.*?</\1>", " ", r.text)))
                raw_html = re.sub(r"(?s)<(script|style)[^>]*>.*?</\1>", "", r.text)
                i = raw_html.rfind("2003/2017")
                raw_html = raw_html[max(0, i - 4000): i + 2000] if i >= 0 else raw_html[:20000]
                (d / "probe" / f"insee_{page.rsplit('/', 1)[-1]}.txt").write_text(body[:30000] + "\n----\n" + raw_html + "\n", encoding="utf-8")
            for href, text in sorted(set(re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', r.text, flags=re.S))):
                url = href if href.startswith("http") else "https://www.insee.fr" + (href if href.startswith("/") else "/" + href)
                label = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()
                path = urlparse(url).path
                if not official(url) or not path.startswith("/fr/statistiques/fichier/") or not path.lower().endswith(DATA_EXT):
                    continue
                insee.append(f"  {url}\t{label}")
                f = _get_retry(client, url)
                if f is None or f.status_code != 200 or not official(str(f.url)):
                    log.append({url: "error" if f is None else f"status {f.status_code}"})
                    continue
                raw, sha = f.content, hashlib.sha256(f.content).hexdigest()
                base = f"insee_pcs_{slug(path.rsplit('/', 1)[-1])}"
                if raw[:2] == b"PK" and url.lower().endswith(".zip"):
                    with zipfile.ZipFile(io.BytesIO(raw)) as z:
                        for m in z.namelist():
                            if not m.endswith("/"):
                                keep(d, f"{base}__{m}", z.read(m), log)
                else:
                    keep(d, base, raw, log)
                if (url, sha) not in known:
                    versions.append({"url": url, "sha256": sha, "lu_le": now, "titre": f"Insee, nomenclature PCS : {label}"})
        for page in INSEE_INDEX:
            r = _get_retry(client, page)
            insee.append(f"{page}\t{'error' if r is None else f'status {r.status_code}'}\t{_title(r.text) if r is not None else ''}")
            if r is not None and r.status_code == 200:
                for href, text in sorted(set(re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', r.text, flags=re.S))):
                    if re.match(r"^(https://www\.insee\.fr)?/fr/(information|statistiques/fichier)/", href) \
                            and re.search(r"PCS|passage|correspondance|[Tt]élécharger|fichier", href + text):
                        insee.append(f"  lien {href}\t{re.sub(chr(92) + 's+', ' ', re.sub('<[^>]+>', ' ', text)).strip()}")
        (d / "probe" / "insee_liens.txt").write_text("\n".join(insee) + "\n", encoding="utf-8")
    with open(vf, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["url", "sha256", "lu_le", "titre"])
        w.writeheader()
        w.writerows(versions)
    (d / "log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(log, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "data/salaires"))
