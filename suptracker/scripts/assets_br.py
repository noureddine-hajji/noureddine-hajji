"""Audit 8 ninth pass (lot W, speed): brotli copies of the front-end files, written at DEPLOY time beside them.

    python scripts/assets_br.py            writes static/<name>.br and static/<name>.br.sha256 for app.js, stats.js, style.css
    python scripts/assets_br.py --verifier checks that every copy decodes to its file's exact bytes (exit 1 otherwise)

The serving code (api.static_asset) sends <name>.br only when the browser accepts brotli AND the .sha256 still names the
file's own SHA-256: a stale copy never reaches a browser, a missing one falls back to the file (gzip by the middleware).
Nothing here is committed (.gitignore); the deploy workflow runs it before `vercel build`. Brotli is a build-time library
only: the serving code never decompresses or compresses anything.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "suptracker" / "static"
ASSETS = ("app.js", "stats.js", "style.css")
QUALITY = 11


def write(static: Path = STATIC) -> list[tuple[str, int, int]]:
    import brotli
    out = []
    for name in ASSETS:
        raw = (static / name).read_bytes()
        br = brotli.compress(raw, quality=QUALITY)
        if brotli.decompress(br) != raw:
            raise SystemExit(f"{name}: the brotli copy does not decode to the file")
        (static / f"{name}.br").write_bytes(br)
        (static / f"{name}.br.sha256").write_text(hashlib.sha256(raw).hexdigest() + "\n")
        out.append((name, len(raw), len(br)))
    return out


def verifier(static: Path = STATIC) -> list[str]:
    import brotli
    bad = []
    for name in ASSETS:
        raw = (static / name).read_bytes()
        try:
            br = (static / f"{name}.br").read_bytes()
            sha = (static / f"{name}.br.sha256").read_text().strip()
        except OSError:
            bad.append(f"{name}: no brotli copy")
            continue
        if sha != hashlib.sha256(raw).hexdigest() or brotli.decompress(br) != raw:
            bad.append(f"{name}: the brotli copy is not this file")
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verifier", action="store_true")
    a = ap.parse_args(argv)
    if a.verifier:
        bad = verifier()
        print("\n".join(bad) or "brotli copies: OK")
        return 1 if bad else 0
    for name, n, b in write():
        print(f"{name}: {n:,} -> {b:,} bytes (brotli {QUALITY})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
