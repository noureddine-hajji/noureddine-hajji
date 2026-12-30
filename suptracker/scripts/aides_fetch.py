"""Sprint F (financer ses études): fetch the OFFICIAL texts that set the student aids (blocked in the development sandbox).
    python scripts/aides_fetch.py data/aides
Reads data/aides/request.json ({"urls": [...]}), downloads each page of an official host only (Légifrance, service-public,
etudiant.gouv.fr, parcoursup.gouv.fr, the ministry) and writes its extracted text with its digest. Every address of a chain of redirects
is checked before it is asked for: an address elsewhere is refused and never receives a request.
The amounts the site shows are read from these files by fixed rules (`aides.py`), never typed from a press article.
When no page could be read, the previous log is kept and the script fails (an empty log would empty the card).
An official host that refuses robots a page (parcoursup.gouv.fr answers 403 to its HTML pages) is never read around that refusal:
the page is then read from the copy the owner saved in a browser and committed under data/aides/depot/ (`depot_answer`), only when that
copy's own canonical link is the requested URL; the log says `via` "depot" (lot 1, PR 12, owner 2026-11-26). On 29 December
2026 the same pages answered our robot with a redirect to the sign-in page of dossier.parcoursup.fr: the same refusal, the same copy.
An official PDF is read too (pdfplumber, the library calendrier_fetch.py uses, pinned in requirements-pipeline.lock): its text page
by page, never the file itself (its illustrations are not under the Licence Ouverte). An address in .pdf that answers anything
else than a PDF is refused, so a sign-in or error page is never kept as a document.
Every address is read in its own child process (`url_row`), under one time limit and one memory limit that cover everything: the
network, the decoding, the PDF library, the regular expressions. An answer that is too slow, too heavy, or that raises any error is
one named row of the log, never the end of the run; its text read before stays. So does an answer without text, of another type, cut
short, or under half as long as the text kept. To accept a page that was really shortened, a person deletes the kept .txt file named
in the row, on a work branch, and runs the workflow there. The run has a time limit too (`MAX_RUN_S`): the
addresses not reached by then are named in the log and what was read is written, before the workflow's job is stopped.
"""
from __future__ import annotations

import hashlib
import html as htmlmod
import io
import json
import multiprocessing
import re
import resource
import sys
import tempfile
import time
import zlib
from datetime import datetime, timezone
from pathlib import Path

import httpx

ALLOWED = ("https://www.legifrance.gouv.fr/", "https://www.service-public.gouv.fr/", "https://www.etudiant.gouv.fr/",
           "https://www.parcoursup.gouv.fr/", "https://www.enseignementsup-recherche.gouv.fr/", "https://cvec.etudiant.gouv.fr/",
           "https://www.messervices.etudiant.gouv.fr/")
# The only redirect that may leave ALLOWED: Parcoursup's own site without « www », for the same address with « www » (`redirect_ok`).
# dossier.parcoursup.fr is not named here on purpose: it is the candidates' sign-in page, never the document asked for.
PARCOURSUP, PARCOURSUP_REDIRECT = "https://www.parcoursup.gouv.fr/", "https://parcoursup.gouv.fr/"


# Limits: the workflow's job is stopped at 10 minutes, its installation included, and a stopped job loses every page it had read.
MAX_RUN_S = 420                             # the whole run: past it no address is asked for, and the log is written
MAX_URL_S, MAX_MEM = 90, 2_000_000_000      # the child process that reads one address: seconds in all, bytes of memory
TIMEOUT = httpx.Timeout(30, connect=8)      # an official host answers in under a second, or not at all (29 December 2026)
MAX_HOPS = 5                                # redirects followed for one address
MAX_BYTES = 40_000_000                      # of one answer, counted once decompressed, while it arrives
MAX_PAGES = 300                             # of one PDF: a presentation has dozens of pages
MAX_KEPT = 5_000_000                        # of the text and links kept from one address (moisson.py limits what it packs)


class Limit(Exception):
    """An answer that is not kept: its message is the status written in the log."""


class Elsewhere(Exception):
    """A redirect to an address that is not asked for."""


def redirect_ok(url: str, to: str) -> bool:
    """True when `to`, met on the way from `url`, may be asked for: on an official host (ALLOWED), or the same address without « www »
    on Parcoursup's site. A folder above the address asked for (« / », « /fr » for « /fr/aide... ») is a home page, never the document asked for."""
    return to == url.replace(PARCOURSUP, PARCOURSUP_REDIRECT, 1) or (to.startswith(ALLOWED) and not above(url, to))


def above(url: str, to: str) -> bool:
    folder, path = httpx.URL(to).path.rstrip("/") + "/", httpx.URL(url).path
    return path.rstrip("/") + "/" != folder and path.startswith(folder)


def answer(client: httpx.Client, url: str) -> httpx.Response:
    """The last answer after the redirects, its body not read yet. The body of a redirect is never read: it has no limit in httpx."""
    req = client.build_request("GET", url)
    for _ in range(MAX_HOPS + 1):
        r = client.send(req, stream=True, follow_redirects=False)
        if r.next_request is None:
            return r
        r.close()
        req = r.next_request
        if not redirect_ok(url, str(req.url)):
            raise Elsewhere(f"redirected to {req.url.host}" + (" (home page)" if above(url, str(req.url)) else ""))
    raise Limit(f"refused: over {MAX_HOPS} redirects")


def body_of(r: httpx.Response) -> bytes:
    """The whole body, read piece by piece and dropped as soon as it is too big. httpx raises when a body stops before its announced end,
    but it accepts a body with no announced end and a gzip stream cut short: both are refused here."""
    coding = r.headers.get("content-encoding", "").strip().lower()
    if coding not in ("", "identity", "gzip"):
        raise Limit("refused: a compression not asked for")
    gz = zlib.decompressobj(zlib.MAX_WBITS | 16) if coding == "gzip" else None
    if not gz and "content-length" not in r.headers and "transfer-encoding" not in r.headers:
        raise Limit("refused: nothing says where the answer ends")
    out = bytearray()
    for piece in r.iter_raw():
        try:
            out += gz.decompress(piece, MAX_BYTES + 1) if gz else piece
        except zlib.error:
            raise Limit("refused: damaged compression") from None
        if len(out) > MAX_BYTES:
            raise Limit(f"refused: body over {MAX_BYTES} bytes")
    if gz and (not gz.eof or gz.unused_data):
        raise Limit("refused: incomplete answer")
    return bytes(out)


def pdf_text(content: bytes) -> tuple[str, int]:
    """The text of a PDF, page by page (written as calendrier_fetch.py writes it), and its number of pages."""
    import pdfplumber
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        if len(pdf.pages) > MAX_PAGES:
            raise Limit(f"refused: PDF of {len(pdf.pages)} pages, over {MAX_PAGES}")
        pages = []
        for p in pdf.pages:
            pages.append(p.extract_text() or "")
            p.close()                              # a presentation has dozens of heavy pages: each is let go once read
    return "\n\n".join(f"--- page {i + 1} ---\n{t}" for i, t in enumerate(pages)) + "\n", len(pages)


def pdf_answer(final: str, content: bytes) -> dict:
    """What is read of an address that is, or should be, a PDF."""
    if not content.startswith(b"%PDF"):
        raise Limit("refused: not a PDF")
    text, n = pdf_text(content)
    if not re.sub(r"--- page \d+ ---", "", text).strip():
        raise Limit("error PDF without text")
    return {"status": 200, "final_url": final, "kind": "pdf", "pages": n, "pdf_sha256": hashlib.sha256(content).hexdigest(), "text": text}


def page_text(html: str) -> str:
    """The visible text of an HTML page, one block per line (scripts, styles and tags dropped, entities decoded)."""
    t = re.sub(r"<(script|style|noscript|svg)\b.*?</\1>", " ", html, flags=re.S | re.I)
    t = re.sub(r"<br\s*/?>|</(p|div|li|tr|h[1-6]|td|th|section|article)>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    t = htmlmod.unescape(t).replace("\xa0", " ").replace(" ", " ")
    t = re.sub(r"[ \t]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n", "\n".join(x.strip() for x in t.splitlines())).strip() + "\n"


def page_links(html: str, base: str) -> list:
    """[text, absolute https URL] of every link of the page, in order, deduplicated (the card links only what an official
    page links: the simulator, the online services)."""
    out, seen = [], set()
    for href, inner in re.findall(r'<a\b[^>]*?href="([^"]+)"[^>]*>(.*?)</a>', html, flags=re.S | re.I):
        try:                       # audit PR 6: etudiant.gouv.fr printed « https://MesServicesEtudiant.gouv.fr\xa0 »: one bad
            url = str(httpx.URL(base).join(htmlmod.unescape(href)))     # link is skipped, it never stops the whole fetch
        except (httpx.InvalidURL, ValueError):
            continue
        text = re.sub(r"\s+", " ", htmlmod.unescape(re.sub(r"<[^>]+>", " ", inner))).strip()
        if url.startswith("https://") and (text, url) not in seen:
            seen.add((text, url))
            out.append([text, url])
    return out


DEPOT = "depot"


def canonical(html: str) -> str | None:
    m = re.search(r'<link\b[^>]*rel="canonical"[^>]*href="([^"]+)"', html) or re.search(r'<link\b[^>]*href="([^"]+)"[^>]*rel="canonical"', html)
    return htmlmod.unescape(m.group(1)) if m else None


def depot_answer(d: Path, url: str, live_status) -> dict | None:
    """The owner's saved copy of an official page the host refuses to robots, read like a fetched page; None when no copy in
    data/aides/depot/ names `url` as its canonical link."""
    for f in sorted((d / DEPOT).glob("*.html")) if (d / DEPOT).is_dir() else []:
        html = f.read_text(encoding="utf-8", errors="replace")
        if canonical(html) != url or not url.startswith(ALLOWED):
            continue
        return {"status": 200, "final_url": url, "via": DEPOT, "depot": f.name, "live_status": live_status,
                "text": page_text(html), "links": page_links(html, url)}
    return None


def name_of(url: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", url.split("://", 1)[-1])[:140] + ".txt"


def read_url(client: httpx.Client, d: Path, url: str) -> dict:
    """What one address answers: its log row's own fields, with its "text" (and a page's "links") when it was read. The owner's copy is
    read only when the host refuses the robot (403, or a redirect elsewhere): after a passing failure the text read before stays."""
    try:
        r = answer(client, url)
    except Elsewhere as e:
        return depot_answer(d, url, str(e)) or {"status": f"refused: {e}"}
    try:
        final = str(r.url)
        if r.status_code != 200:
            return (r.status_code == 403 and depot_answer(d, url, 403)) or {"status": r.status_code, "final_url": final, "text": ""}
        content = body_of(r)
    finally:
        r.close()
    if content.startswith(b"%PDF") or httpx.URL(url).path.lower().endswith(".pdf"):
        return pdf_answer(final, content)
    if not re.match(r"(text/html|application/xhtml\+xml)\b", r.headers.get("content-type", ""), re.I):
        raise Limit("refused: neither a web page nor a PDF")
    html = content.decode(r.encoding or "utf-8", errors="replace")
    return {"status": 200, "final_url": final, "text": page_text(html), "links": page_links(html, final)}


def child(d: Path, url: str, out: Path) -> None:
    """The child process of one address: what it answered, or the name of what went wrong, as JSON in `out`."""
    resource.setrlimit(resource.RLIMIT_AS, (MAX_MEM, MAX_MEM))
    try:
        with httpx.Client(timeout=TIMEOUT,
                          headers={"User-Agent": "Mozilla/5.0 (compatible; SupCompass official-texts fetch; robot)",
                                   "Accept-Language": "fr-FR,fr;q=0.9", "Accept-Encoding": "gzip"}) as client:
            got = read_url(client, d, url)
    except Limit as e:
        got = {"status": str(e)}
    except Exception as e:  # noqa: BLE001  (a network failure, an unreadable charset, a damaged or locked PDF: whatever is raised)
        got = {"status": f"error {type(e).__name__}"}
    raw = json.dumps(got, ensure_ascii=False).encode("utf-8", "replace")          # half a character could not be written
    if len(raw) > MAX_KEPT:
        raw = json.dumps({"status": f"refused: text over {MAX_KEPT} bytes"}).encode()
    out.write_bytes(raw)


def not_better(text: str, kept: Path) -> str | None:
    """Why `text` does not replace the text kept, or None. In 52 real changes up to December 2026, no page lost more
    than 16 % of its text."""
    if not text.strip():
        return "error page without text"
    old = len(kept.read_text().strip()) if kept.exists() else 0
    if 2 * len(text.strip()) < old:
        return f"refused: {len(text.strip())} characters, under half of the {old} kept (delete {kept.name} to accept)"
    return None


def url_row(d: Path, url: str, seconds: float) -> dict:
    """The log row of one address, read in a child process that is killed after `seconds`. The files are written here, from a
    complete answer that `not_better` accepts only: anything else leaves the text read before."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "answer.json"
        p = multiprocessing.get_context("fork").Process(target=child, args=(d, url, out))
        p.start()
        p.join(seconds)
        if p.is_alive():
            p.kill()
            p.join()
            return {"url": url, "status": f"error too long: over {seconds:.0f} s"}
        if p.exitcode != 0:
            return {"url": url, "status": f"error reader stopped (code {p.exitcode})"}
        got = json.loads(out.read_text(encoding="utf-8"))
    text, links = got.pop("text", None), got.pop("links", None)
    if got["status"] == 200 and (why := not_better(text, d / name_of(url))):
        return {"url": url, "status": why}
    row = {"url": url, **got}
    if text is not None:
        row["sha256"] = hashlib.sha256(text.encode()).hexdigest()         # of the text read: a page's tokens change daily
        row["fetched"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if row["status"] == 200:
        (d / name_of(url)).write_text(text)
        if links is not None:
            (d / name_of(url).replace(".txt", ".links.json")).write_text(json.dumps(links, ensure_ascii=False, indent=0) + "\n")
        row["file"] = name_of(url)
    return row


def main(out: str) -> int:
    d = Path(out)
    req = json.loads((d / "request.json").read_text())
    log, end = [], time.monotonic() + MAX_RUN_S
    for url in req["urls"]:
        left = end - time.monotonic()
        if not url.startswith(ALLOWED):
            log.append({"url": url, "status": "refused: not an official host"})
        elif left <= 0:
            log.append({"url": url, "status": f"error not asked: the run took over {MAX_RUN_S} s"})
        else:
            log.append(url_row(d, url, min(MAX_URL_S, left)))
        if "under half of the" in str(log[-1]["status"]):               # week after week, the text kept may be the wrong one: said on the run's page
            print(f"::warning::{url}: {log[-1]['status']}")
    if not any(row.get("status") == 200 for row in log):
        print("no official page could be read: the previous log is kept", file=sys.stderr)
        print(json.dumps(log, ensure_ascii=False, indent=1), file=sys.stderr)
        return 1
    old = d / "fetch_log.json"
    strip = lambda rows: [{k: v for k, v in r.items() if k != "fetched"} for r in rows]       # noqa: E731
    if old.exists() and strip(json.loads(old.read_text())) == strip(log):
        return 0                                # same pages: no new commit, no warehouse rebuild for a date
    old.write_text(json.dumps(log, ensure_ascii=False, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
