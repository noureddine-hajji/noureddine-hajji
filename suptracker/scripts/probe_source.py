"""Download every file linked from an HTML page whose href matches a regex.

Used by the `suptracker-probe` workflow to bring a new official source into the repository
for inspection. Writes the page itself (page.html), the files and an index.json
(url, file, bytes, sha256).
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from moisson import SUFFIXES  # noqa: E402

MAX_FILES = 20
MAX_BYTES = 30_000_000


def dest_name(url: str, taken: set[str]) -> str:
    """A file name for `url` that no other downloaded URL uses: same-basename links (other year
    folder, other query string) get a short URL hash so none overwrites another."""
    # plain letters and an ending the writing job accepts (moisson.py); index.json keeps the address, hence the true name
    name = unicodedata.normalize("NFKD", unquote(Path(urlparse(url).path).name)).encode("ascii", "ignore").decode()
    name = re.sub(r"\.{2,}", ".", re.sub(r"[^A-Za-z0-9_.\-]", "_", name)).strip(".").lstrip(".-") or "file"
    if not name.lower().endswith(SUFFIXES):
        name += ".txt"
    if name in taken:
        stem, dot, ext = name.rpartition(".")
        tag = hashlib.sha256(url.encode()).hexdigest()[:8]
        name = f"{stem}-{tag}.{ext}" if dot and stem else f"{name}-{tag}"
    taken.add(name)
    return name


def main(page: str, pattern: str, out: str) -> None:
    dest = Path(out)
    dest.mkdir(parents=True, exist_ok=True)
    with httpx.Client(follow_redirects=True, timeout=60, headers={"User-Agent": "suptracker-probe"}) as http:
        resp = http.get(page).raise_for_status()
        if "html" not in resp.headers.get("content-type", "html"):
            # the "page" is itself a file (a PDF behind a site the runner cannot reach directly, read through the
            # Internet Archive): kept as it is, with its index entry
            name = dest_name(page, {"page.html", "index.json"})
            (dest / name).write_bytes(resp.content)
            (dest / "index.json").write_text(json.dumps([{"url": page, "file": name, "bytes": len(resp.content),
                                                         "sha256": hashlib.sha256(resp.content).hexdigest()}], indent=2), encoding="utf-8")
            print(f"{name}: {len(resp.content)} bytes")
            return
        html = resp.text
        (dest / "page.html").write_text(html, encoding="utf-8")
        hrefs = re.findall(r'href="([^"]+)"', html)
        rx = re.compile(pattern, re.I)
        urls = list(dict.fromkeys(urljoin(page, h) for h in hrefs if rx.search(h)))[:MAX_FILES]
        index, taken = [], {"page.html", "index.json"}
        for url in urls:
            name = dest_name(url, taken)
            body = http.get(url).raise_for_status().content
            if len(body) > MAX_BYTES:
                print(f"skip {url}: {len(body)} bytes")
                continue
            (dest / name).write_bytes(body)
            index.append({"url": url, "file": name, "bytes": len(body),
                          "sha256": hashlib.sha256(body).hexdigest()})
            print(f"{name}: {len(body)} bytes")
    (dest / "index.json").write_text(json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8")
    # every link of the page, so that a download without a file extension (or behind a button) can be found
    (dest / "links.json").write_text(json.dumps(sorted(set(urljoin(page, h) for h in hrefs)), indent=1, ensure_ascii=False),
                                     encoding="utf-8")
    if not index:
        print("no file matched: page.html and links.json are committed for inspection")


if __name__ == "__main__":
    main(*sys.argv[1:4])
