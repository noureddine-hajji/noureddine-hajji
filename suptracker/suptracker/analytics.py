"""First-party, privacy-first audience measurement.

Design (each point is checked by scripts/redteam_analytics.py):

* No cookie, no client identifier, no IP address and no user agent is ever stored. A visitor is
  a daily pseudonym: HMAC(secret, day | ip | user agent), truncated, that rotates every day and
  cannot be linked across days. It is only used to count distinct visitors (HyperLogLog) and to
  de-duplicate counts.
* Only aggregated daily counters are stored, never an event log. Free text is limited to search
  queries; they are folded, emails, URLs and digit runs are masked, and a query is only shown on
  the dashboard once at least K_ANON distinct visitors typed it on one same day (SC-12).
* Every client field is validated against a closed list: an unknown event, route, reason or
  referrer cannot create a new counter (bounded cardinality), and invalid payloads are only
  counted.
* Do-Not-Track / Global Privacy Control are honoured; bots are filtered; each pseudonym has a
  daily event budget; measurement fails open (an analytics error never breaks the app).

Storage: Upstash Redis over its REST API when UPSTASH_REDIS_REST_URL/TOKEN (or Vercel KV's
KV_REST_API_URL/TOKEN) are set, otherwise a local SQLite file (Docker, dev, tests). Both run the
same operations, so the dashboard reads the same structure from either.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
import re
import secrets
import sqlite3
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

try:
    from zoneinfo import ZoneInfo
    _TZ = ZoneInfo("Europe/Paris")
except Exception:  # noqa: BLE001 - no tz database on the host: Paris winter time is close enough
    _TZ = timezone(timedelta(hours=1))

PREFIX = "st"
RETENTION_DAYS = 400            # > 1 year: a full Parcoursup cycle can be compared year on year
QUERY_RETENTION_DAYS = 62       # typed search words (sprint A4, owner 2026-12-05): two dashboard months, never a year
K_ANON = 3                      # distinct visitor-days before a fiche is shown; for a query, distinct visitors on ONE same day
DAILY_EVENT_BUDGET = 300        # events per pseudonym per day; the rest is counted as rate-limited
SEEN_TTL = 172800                # seconds the day's pseudonym stays beside what it was counted for (privacy page reads it)
HASH_FIELD_CAP = 5000           # max distinct queries / fiches per day (cardinality bound)
MAX_BODY = 2048
MAX_QUERY = 80

ROUTES = ("home", "info", "search", "fiche", "evolution", "compare", "specialites", "qualite", "parcours", "stats", "glossaire",
          "voeux", "metiers", "carte", "comprendre", "selectivite", "observatoire", "reorientation",
          "calendrier", "accompagner", "premiere", "liste", "profil", "guide", "projet", "portesouvertes", "transfert", "kit", "apresjuin", "chiffres", "diplome", "unepage", "interets", "metiersapres")
DEVICES = ("mobile", "tablet", "desktop")
FEEDBACK_PAGES = ("fiche", "parcours", "search", "voeux", "reorientation")
# sprint 18 (owner, 2026-11-11): three student actions, counted without the formation they concern
ACTIONS = ("voeu", "planb", "onglet")          # vœu added to the list, Plan B opened, a formation-page tab opened
FICHE_TABS = ("admission", "jury", "cout", "reussite", "emploi", "historique")   # V1: "cout" (Combien ça coûte)
FEEDBACK_REASONS = ("utile", "introuvable", "incomprehensible", "manque_info", "erreur_donnees", "lent")
# Traffic sources: anything else is "autre", so a spoofed referrer cannot mint counters.
# Sprint « fiabilité et vitesse », PR B (owner, 2026-11-30): the speed real visitors live, one beacon per page load, in BANDS
# only (never a time, never a formation): the page's own measures (Core Web Vitals, read by the browser) cut at fixed limits.
# band i = the value is at most CUTS[i-1] (the last band: beyond the last cut). Bands 1-2 are Google's « bon », the last two
# (VITAL_POOR and beyond) « lent »: LCP 2.5 / 4 s, INP 200 / 500 ms, CLS 0.1 / 0.25, TTFB 0.8 / 1.8 s.
VITALS = {"lcp": (1000, 2500, 4000, 8000),     # largest drawing, ms
          "inp": (100, 200, 500),              # slowest answer to a tap or a key, ms
          "cls": (0.05, 0.1, 0.25),            # how much the page jumps while it draws
          "ttfb": (200, 800, 1800, 4000)}      # first byte of the page from the server, ms
VITAL_GOOD = 2                                 # bands 1..2 = « bon »
VITAL_POOR = {"lcp": 4, "inp": 4, "cls": 4, "ttfb": 4}   # this band and beyond = « lent »
VITAL_MIN = 50                                 # page loads before a band is read (p75): fewer = « insuffisant »
REFERRERS = {
    "google": "moteur", "bing": "moteur", "qwant": "moteur", "duckduckgo": "moteur", "ecosia": "moteur",
    "yahoo": "moteur", "lilo": "moteur", "parcoursup": "parcoursup", "onisep": "onisep",
    "education": "education", "ac-": "ent", "ent": "ent", "monlycee": "ent", "pronote": "ent",
    "index-education": "ent", "facebook": "social", "instagram": "social", "tiktok": "social",
    "snapchat": "social", "linkedin": "social", "youtube": "social", "reddit": "social",
    "twitter": "social", "x": "social", "t": "social", "whatsapp": "social", "discord": "social",
}
SOURCES = ("direct", "moteur", "parcoursup", "onisep", "education", "ent", "social", "autre")
STAGES = ("search", "fiche", "out")    # funnel stages counted as distinct visitors
BOT_RX = re.compile(r"bot|crawl|spider|slurp|preview|headless|lighthouse|python|curl|wget|httpx|"
                    r"axios|go-http|java/|monitor|uptime|pingdom|scrapy|facebookexternalhit", re.I)

# ---------------------------------------------------------------------------- privacy helpers
_EMAIL = re.compile(r"\S+@\S+")
_URL = re.compile(r"(https?://|www\.)\S+")
_DIGITS = re.compile(r"\d[\d .-]{3,}\d|\d{5,}")


def clean_query(q: str) -> str:
    """Fold a search query and mask anything that could identify a person."""
    q = _URL.sub(" [url] ", q or "")
    q = _EMAIL.sub(" [email] ", q)
    q = _DIGITS.sub(" [num] ", q)
    q = unicodedata.normalize("NFKD", q).encode("ascii", "ignore").decode().lower()
    q = re.sub(r"[^a-z0-9\[\] '-]+", " ", q)
    return re.sub(r"\s+", " ", q).strip()[:MAX_QUERY]


def today() -> date:
    return datetime.now(_TZ).date()


_SECRET = os.environ.get("SUPTRACKER_ANALYTICS_SALT", "").encode() or None
_EPHEMERAL_SECRET = secrets.token_bytes(32)


def visitor_id(ip: str, ua: str, day: date) -> str:
    """Daily pseudonym. Without a configured salt a per-process random one is used: still
    private, but the same visitor may be counted once per server instance."""
    key = _SECRET or _EPHEMERAL_SECRET
    return hmac.new(key, f"{day.isoformat()}|{ip}|{ua}".encode(), hashlib.sha256).hexdigest()[:20]


PEER_KEY = "\x00peer"   # not a valid HTTP header name: only the server can set it


def client_ip(headers) -> str:
    # x-real-ip is set by Vercel; x-forwarded-for's first hop behind other proxies; else the peer
    return (headers.get("x-real-ip") or headers.get("x-forwarded-for", "").split(",")[0]
            or headers.get(PEER_KEY, "")).strip()


def opted_out(headers) -> bool:
    return headers.get("dnt") == "1" or headers.get("sec-gpc") == "1"


def is_bot(ua: str) -> bool:
    return not ua or bool(BOT_RX.search(ua))


def source_of(ref: str | None) -> str:
    if not ref:
        return "direct"
    host = re.sub(r"^www\.", "", str(ref).lower())[:80]
    if not re.fullmatch(r"[a-z0-9.-]+", host):
        return "autre"
    for label in host.split("."):
        for k, v in REFERRERS.items():
            if label == k or (k.endswith("-") and label.startswith(k)):
                return v
    return "autre"


# ---------------------------------------------------------------------------- storage
# One event = a list of operations, applied atomically with the per-visitor budget:
#   ("h", key, field)                  HINCRBY key field 1
#   ("p", key, member)                 PFADD key member
#   ("o", key, field, setkey, token)   HINCRBY once per token (SADD setkey token == 1),
#                                      and only while the hash has < HASH_FIELD_CAP fields
#   ("w", key, field, setkey, token)   the same for TYPED WORDS: the key expires after QUERY_RETENTION_DAYS, not RETENTION_DAYS
# The day's `seen` set expires SEEN_TTL after its FIRST token, never pushed back by later events (Codex, PR #151): every
# pseudonym in it is gone at most SEEN_TTL after it was added, as the privacy page says. A HyperLogLog keeps no member.
# The store bills every command, those inside a script included (audit 12, lot 6): an expiry is set only when the command before it
# says that something new was written, which a new key always does, so no key is ever without one. A day key is written during its
# day alone: its last new field is at most a day older than its last event.
_LUA = """
local ttl = tonumber(ARGV[3])
local n = redis.call('INCR', ARGV[1])
if n == 1 then redis.call('EXPIRE', ARGV[1], %t) end
if n > tonumber(ARGV[2]) then
  if redis.call('HINCRBY', ARGV[4], 'q:ratelimited', 1) == 1 then redis.call('EXPIRE', ARGV[4], ttl) end
  return 0
end
local i = 5
while i <= #ARGV do
  local op, k, f = ARGV[i], ARGV[i+1], ARGV[i+2]
  if op == 'h' then if redis.call('HINCRBY', k, f, 1) == 1 then redis.call('EXPIRE', k, ttl) end
  elseif op == 'p' then if redis.call('PFADD', k, f) == 1 then redis.call('EXPIRE', k, ttl) end
  elseif op == 'o' or op == 'w' then
    local kt = ttl
    if op == 'w' then kt = %w end
    if redis.call('SADD', ARGV[i+3], ARGV[i+4]) == 1 then
      if redis.call('TTL', ARGV[i+3]) < 0 then redis.call('EXPIRE', ARGV[i+3], %t) end
      if redis.call('HINCRBY', k, f, 1) == 1 then
        if redis.call('HLEN', k) > %d then redis.call('HDEL', k, f) else redis.call('EXPIRE', k, kt) end
      end
    end
  end
  i = i + 5
end
return 1
"""


def lua_script() -> str:
    return (_LUA.replace("%d", str(HASH_FIELD_CAP)).replace("%t", str(SEEN_TTL))
            .replace("%w", str(QUERY_RETENTION_DAYS * 86400)))


def _key(*parts) -> str:
    return ":".join([PREFIX, *map(str, parts)])


QUERY_KINDS = ("q", "q0")       # the day keys that hold typed words


def query_day_kept(d: date, now: date | None = None) -> bool:
    """A day's typed words are read only while they are younger than QUERY_RETENTION_DAYS (Codex, PR #173: keys written before
    the 62-day rule kept a 400-day expiry; the dashboard reads up to 360 days back)."""
    return ((now or today()) - d).days < QUERY_RETENTION_DAYS


def old_query_key(k: str, now: date | None = None) -> bool:
    """True for a typed-words day key older than QUERY_RETENTION_DAYS (`st:q:YYYY-MM-DD`, `st:q0:YYYY-MM-DD`)."""
    parts = k.split(":")
    if len(parts) != 3 or parts[0] != PREFIX or parts[1] not in QUERY_KINDS:
        return False
    try:
        return not query_day_kept(date.fromisoformat(parts[2]), now)
    except ValueError:
        return False


def closed_query_key(k: str, now: date | None = None) -> bool:
    """SC-12: True for a typed-words day key strictly before today (no more visitors can arrive for that day)."""
    parts = k.split(":")
    if len(parts) != 3 or parts[0] != PREFIX or parts[1] not in QUERY_KINDS:
        return False
    try:
        return date.fromisoformat(parts[2]) < (now or today())
    except ValueError:
        return False


class Store:
    kind = "abstract"
    persistent = True

    def apply(self, rl_key: str, day_key: str, ops: list[tuple]) -> bool: ...
    def bump(self, key: str, *fields: str) -> None: ...
    def hgetall_many(self, keys: list[str]) -> list[dict[str, int]]: ...
    def pfcount_many(self, groups: list[list[str]]) -> list[int]: ...  # distinct members of each union
    def purge_old_queries(self) -> int: ...  # typed-words day keys past QUERY_RETENTION_DAYS deleted; their count


class SqliteStore(Store):
    kind = "sqlite"

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.persistent = not os.environ.get("VERCEL")      # /tmp on a serverless host is wiped
        self._lock = threading.Lock()
        with self._db() as c:
            c.executescript("""
              CREATE TABLE IF NOT EXISTS h (k TEXT, f TEXT, n INTEGER, exp REAL, PRIMARY KEY (k, f));
              CREATE TABLE IF NOT EXISTS s (k TEXT, m TEXT, exp REAL, PRIMARY KEY (k, m));
              CREATE TABLE IF NOT EXISTS c (k TEXT PRIMARY KEY, n INTEGER, exp REAL);""")
            self._forget_old_members(c)
            self._purge_queries(c)

    @staticmethod
    def _forget_old_members(c) -> None:
        """Distinct visitors are counted per day key (`pc:<key>`), the members kept SEEN_TTL only (Codex, PR #151: they were
        kept RETENTION_DAYS). A file written before keeps its counts: they move to the counters, the members' expiry is cut."""
        now = time.time()
        old = c.execute("SELECT k, count(*) FROM s WHERE exp > ? GROUP BY k", [now + SEEN_TTL + 60]).fetchall()
        if not old:
            return
        c.execute("BEGIN IMMEDIATE")
        for k, n in old:
            c.execute("INSERT INTO h VALUES (?, 'n', ?, ?) ON CONFLICT (k, f) DO UPDATE SET n = max(n, excluded.n)",
                      [f"pc:{k}", n, now + RETENTION_DAYS * 86400])
        c.execute("UPDATE s SET exp = ? WHERE exp > ?", [now + SEEN_TTL, now + SEEN_TTL + 60])
        c.execute("COMMIT")

    @staticmethod
    def _purge_queries(c) -> int:
        """Typed words older than QUERY_RETENTION_DAYS are deleted, whatever expiry an earlier version wrote (Codex, PR #173).
        SC-12: singleton/sub-k typed queries on closed past days (< today) are also pruned so they are not kept for 62 days."""
        qkeys = [k for (k,) in c.execute("SELECT DISTINCT k FROM h WHERE k GLOB ? OR k GLOB ?",
                                         [f"{PREFIX}:q:*", f"{PREFIX}:q0:*"])]
        old = [k for k in qkeys if old_query_key(k)]
        for k in old:
            c.execute("DELETE FROM h WHERE k = ?", [k])
        old_set = set(old)
        for k in qkeys:
            if k not in old_set and closed_query_key(k):
                c.execute("DELETE FROM h WHERE k = ? AND n < ?", [k, K_ANON])
        return len(old)

    def purge_old_queries(self):
        with self._lock, self._db() as c:
            return self._purge_queries(c)

    @contextmanager
    def _db(self):
        c = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        try:
            c.execute("PRAGMA journal_mode=WAL")
            yield c
        except Exception:
            if c.in_transaction:
                c.execute("ROLLBACK")
            raise
        finally:
            c.close()

    def apply(self, rl_key, day_key, ops):
        now, ttl = time.time(), RETENTION_DAYS * 86400
        with self._lock, self._db() as c:
            c.execute("BEGIN IMMEDIATE")
            c.execute("DELETE FROM c WHERE exp < ?", [now])
            c.execute("INSERT INTO c VALUES (?, 1, ?) ON CONFLICT (k) DO UPDATE SET n = n + 1", [rl_key, now + SEEN_TTL])
            if c.execute("SELECT n FROM c WHERE k = ?", [rl_key]).fetchone()[0] > DAILY_EVENT_BUDGET:
                self._hincr(c, day_key, "q:ratelimited", now + ttl)
                c.execute("COMMIT")
                return False
            for op in ops:
                if op[0] == "h":
                    self._hincr(c, op[1], op[2], now + ttl)
                elif op[0] == "p":                  # the member SEEN_TTL only, its day key's count kept RETENTION_DAYS
                    if c.execute("INSERT OR IGNORE INTO s VALUES (?, ?, ?)", [op[1], op[2], now + SEEN_TTL]).rowcount:
                        self._hincr(c, f"pc:{op[1]}", "n", now + ttl)
                elif op[0] in ("o", "w"):           # "w": typed words, kept QUERY_RETENTION_DAYS only
                    new = c.execute("INSERT OR IGNORE INTO s VALUES (?, ?, ?)", [op[3], op[4], now + SEEN_TTL]).rowcount
                    if new:
                        exists = c.execute("SELECT 1 FROM h WHERE k = ? AND f = ?", [op[1], op[2]]).fetchone()
                        size = c.execute("SELECT count(*) FROM h WHERE k = ?", [op[1]]).fetchone()[0]
                        if exists or size < HASH_FIELD_CAP:
                            kt = QUERY_RETENTION_DAYS * 86400 if op[0] == "w" else ttl
                            self._hincr(c, op[1], op[2], now + kt)
            c.execute("DELETE FROM s WHERE exp < ?", [now])         # pseudonyms: gone at the first write after SEEN_TTL
            if secrets.randbelow(200) == 0:                         # occasional retention sweep of the counters
                c.execute("DELETE FROM h WHERE exp < ?", [now])
            c.execute("COMMIT")
        return True

    @staticmethod
    def _hincr(c, k, f, exp):
        c.execute("INSERT INTO h VALUES (?, ?, 1, ?) ON CONFLICT (k, f) DO UPDATE SET n = n + 1, exp = ?",
                  [k, f, exp, exp])

    def bump(self, key, *fields):
        with self._lock, self._db() as c:
            for field in fields:
                self._hincr(c, key, field, time.time() + RETENTION_DAYS * 86400)

    def hgetall_many(self, keys):
        with self._db() as c:
            out = []
            for k in keys:
                # sprint A4 (elite red team): an expired row is never read, even before the random sweep deletes it (the typed
                # words' QUERY_RETENTION_DAYS hold on a low-traffic self-hosted site too)
                out.append({f: n for f, n in c.execute("SELECT f, n FROM h WHERE k = ? AND (exp IS NULL OR exp >= ?)", [k, time.time()])})
            return out

    def pfcount_many(self, groups):
        """A group is day keys of one stage; the pseudonym changes each day, so its union is the sum of the days' counts."""
        with self._db() as c:
            def one(k):
                kept = c.execute("SELECT n FROM h WHERE k = ? AND f = 'n'", [f"pc:{k}"]).fetchone()
                return kept[0] if kept else 0
            return [sum(one(k) for k in dict.fromkeys(g)) for g in groups]

    def dump(self) -> str:
        """Everything stored, as text (used by the red team to prove no PII is kept)."""
        with self._db() as c:
            return "\n".join(" ".join(map(str, r)) for t in ("h", "s", "c") for r in c.execute(f"SELECT * FROM {t}"))


class Coupe(Exception):
    """The counting is paused: the store did not answer, or too many counts are already waiting for it."""


# Audit 10, PR 13 (ingénierie 5): each count is sent from one of the server's 40 threads, the pages' own. A store that accepts the call and
# never answers held one for 1.5 s: at 35 counts a second every page waited. Now at most COMPTE_MAX counts are on their way at once (one
# more is dropped), and after COUPE_APRES failures in a row nothing is sent for COUPE_S seconds, then ONE count tries again.
COMPTE_MAX, COUPE_APRES, COUPE_S = 8, 3, 60.0


def adresse_sure(url: str) -> str:
    """The store's address, https only (audit 11, PR 7): the token and the messages never travel in clear; this machine excepted (tests)."""
    u = urllib.parse.urlsplit(url)
    if u.scheme != "https" and not (u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost")):
        raise ValueError("l'adresse du stockage doit commencer par https://")
    return url.rstrip("/")


class UpstashStore(Store):
    kind = "upstash"

    def __init__(self, url: str, token: str, timeout: float = 1.5):
        self.url, self.token, self.timeout = adresse_sure(url), token, timeout
        self._places, self._lock = threading.BoundedSemaphore(COMPTE_MAX), threading.Lock()
        self._echecs, self._reprise = 0, 0.0

    def _compte(self, path: str, body) -> list:
        """`_call` for a count of a visitor's page: never waits its turn. The dashboard and the monitor call `_call` itself."""
        now = time.monotonic()
        with self._lock:
            if self._echecs >= COUPE_APRES:
                if now < self._reprise:
                    raise Coupe()
                self._reprise = now + COUPE_S              # this count is the trial; the others keep waiting for its result
        if not self._places.acquire(blocking=False):
            raise Coupe()
        try:
            res = self._call(path, body)
        except Exception:
            with self._lock:
                self._echecs += 1
                self._reprise = time.monotonic() + COUPE_S
            raise
        finally:
            self._places.release()
        with self._lock:
            self._echecs = 0
        return res

    def _call(self, path: str, body) -> list:
        req = urllib.request.Request(f"{self.url}{path}", data=json.dumps(body).encode(), method="POST",
                                     headers={"Authorization": f"Bearer {self.token}",
                                              "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:  # noqa: S310 - configured https URL
            res = json.loads(r.read())
        # a refused command may come inside a 200 (one item per command): a store that refuses everything must not read as healthy
        faux = next((x["error"] for x in (res if isinstance(res, list) else [res]) if isinstance(x, dict) and x.get("error")), None)
        if faux:
            raise RuntimeError(f"store refused a command: {str(faux)[:120]}")
        return res

    def apply(self, rl_key, day_key, ops):
        argv = [rl_key, str(DAILY_EVENT_BUDGET), str(RETENTION_DAYS * 86400), day_key]
        for op in ops:
            argv += list(op) + [""] * (5 - len(op))
        res = self._compte("", ["EVAL", lua_script(), "0", *argv])
        return res.get("result") == 1

    def bump(self, key, *fields):
        self._compte("/pipeline", [*(["HINCRBY", key, f, "1"] for f in fields), ["EXPIRE", key, str(RETENTION_DAYS * 86400)]])

    def hgetall_many(self, keys):
        if not keys:
            return []
        res = self._call("/pipeline", [["HGETALL", k] for k in keys])
        out = []
        for r in res:
            flat = r.get("result") or []
            out.append({flat[i]: int(flat[i + 1]) for i in range(0, len(flat), 2)})
        return out

    def purge_old_queries(self):
        """SCAN the typed-words day keys and DEL those past QUERY_RETENTION_DAYS (keys written before the 62-day rule kept a
        400-day expiry: Codex, PR #173). SC-12: also HDEL sub-K_ANON singletons on closed past days. Once a day for all the
        instances (28 December 2026: each new one read every closed day again); marked done at the end only."""
        fait = _key("purge", today())
        if self._call("", ["GET", fait]).get("result") == "fait":
            return 0
        old, closed = [], []
        for kind in QUERY_KINDS:
            cur = "0"
            for _ in range(1000):                       # bounded: ~800 day keys exist at most
                res = self._call("", ["SCAN", cur, "MATCH", f"{PREFIX}:{kind}:*", "COUNT", "1000"]).get("result") or ["0", []]
                cur, keys = str(res[0]), res[1] or []
                for k in keys:
                    if old_query_key(k):
                        old.append(k)
                    elif closed_query_key(k):
                        closed.append(k)
                if cur == "0":
                    break
        if old:
            self._call("/pipeline", [["DEL", k] for k in old])
        if closed:
            hashes = self.hgetall_many(closed)
            hdels = [["HDEL", k, *drop] for k, h in zip(closed, hashes)
                     if (drop := [f for f, v in h.items() if v < K_ANON])]
            if hdels:
                self._call("/pipeline", hdels)
        self._call("", ["SET", fait, "fait", "EX", str(SEEN_TTL)])
        return len(old)

    def pfcount_many(self, groups):
        groups = [g for g in groups]
        res = self._call("/pipeline", [["PFCOUNT", *g] for g in groups if g]) if any(groups) else []
        it = iter(res)
        return [int(next(it).get("result") or 0) if g else 0 for g in groups]


_STORE: Store | None = None
_STORE_LOCK = threading.Lock()


def store() -> Store:
    global _STORE
    with _STORE_LOCK:
        if _STORE is None:
            url = os.environ.get("UPSTASH_REDIS_REST_URL") or os.environ.get("KV_REST_API_URL")
            tok = os.environ.get("UPSTASH_REDIS_REST_TOKEN") or os.environ.get("KV_REST_API_TOKEN")
            if url and tok:
                _STORE = UpstashStore(url, tok)
            else:
                from . import config              # Docker: the persistent SUPTRACKER_DATA volume
                default = Path("/tmp/suptracker-analytics") if os.environ.get("VERCEL") else config.DATA_DIR / "analytics"
                _STORE = SqliteStore(Path(os.environ.get("SUPTRACKER_ANALYTICS_DIR", default)) / "counters.sqlite")
        return _STORE


def reset_store(s: Store | None = None) -> None:
    global _STORE
    with _STORE_LOCK:
        _STORE = s


def enabled() -> bool:
    """Off by choice, or on a Vercel preview: it holds the live site's store, and only our own checks open it (28 December 2026: from
    30 November to 27 December, each preview checked counted as a visitor of the live site)."""
    return os.environ.get("SUPTRACKER_ANALYTICS", "on").lower() not in ("off", "0", "false") and os.environ.get("VERCEL_ENV") != "preview"


# ---------------------------------------------------------------------------- recording
def _day_keys(day: date) -> dict[str, str]:
    d = day.isoformat()
    return {"d": _key("d", d), "u": _key("u", d), "q": _key("q", d), "q0": _key("q0", d),
            "f": _key("f", d), "seen": _key("seen", d), "rl": _key("rl", d)}


class Rejected(ValueError):
    pass


def validate_client_event(e: dict) -> tuple[str, dict]:
    """Closed-list validation of a beacon. Returns (type, clean props) or raises Rejected."""
    if not isinstance(e, dict):
        raise Rejected("payload")
    t = e.get("t")
    if t == "view":
        r, dev = e.get("route"), e.get("device")
        if r not in ROUTES or dev not in DEVICES:
            raise Rejected("view")
        out = {"route": r, "device": dev, "source": source_of(e.get("ref")) if e.get("first") is True else None}
        cod = e.get("cod")
        if r == "fiche":
            if not (isinstance(cod, str) and cod.isdigit() and len(cod) <= 9):
                raise Rejected("cod")
            out["cod"] = cod
        return t, out
    if t == "out":
        cod = e.get("cod")
        return t, {"cod": cod if isinstance(cod, str) and cod.isdigit() and len(cod) <= 9 else None}
    if t == "feedback":
        page, vote, reason = e.get("page"), e.get("vote"), e.get("reason")
        if page not in FEEDBACK_PAGES or vote not in ("up", "down") or (reason is not None and reason not in FEEDBACK_REASONS):
            raise Rejected("feedback")
        return t, {"page": page, "vote": vote, "reason": reason}
    if t == "journey":                 # sprint 10: sent by "Mon parcours" (its answers are CDN-cached)
        st = e.get("stage")
        if st not in ("stage1", "stage2"):
            raise Rejected("journey")
        return t, {"stage": st}
    if t == "action":                  # never a formation code: the list a student considers is never counted
        a, tab = e.get("a"), e.get("tab")
        if a not in ACTIONS or (a == "onglet") != (tab is not None) or (tab is not None and tab not in FICHE_TABS):
            raise Rejected("action")
        return t, {"a": a, "tab": tab}
    if t == "liste":                   # PR 1.2b: does the student's list hold at least one SURE safety? oui / non, never the list
        sure = e.get("sure")
        if not isinstance(sure, bool) or set(e) - {"t", "sure"}:
            raise Rejected("liste")
        return t, {"sure": sure}
    if t == "vitesse":                 # PR B: bands of the page's own measures, the landing route and the device class only
        if set(e) - {"t", "page", "device", *VITALS}:
            raise Rejected("vitesse")
        page, dev = e.get("page"), e.get("device")
        if page not in ROUTES or dev not in DEVICES:
            raise Rejected("vitesse")
        out = {"page": page, "device": dev}
        for m, cuts in VITALS.items():
            b = e.get(m)
            if b is not None and (type(b) is not int or not 1 <= b <= len(cuts) + 1):
                raise Rejected("vitesse")
            out[m] = b
        if all(out[m] is None for m in VITALS):
            raise Rejected("vitesse")
        return t, out
    if t == "jserr":
        r = e.get("route")
        return t, {"route": r if r in ROUTES else "home"}
    raise Rejected("type")


def ops_for(t: str, p: dict, vid: str, day: date) -> list[tuple]:
    k = _day_keys(day)
    ops: list[tuple] = []
    h = lambda f: ops.append(("h", k["d"], f))  # noqa: E731
    # Anyone who produced an event that day is a visitor, so every funnel stage is a subset of
    # the visitor population (an outbound click after midnight or a lost view beacon included).
    ops.append(("p", k["u"], vid))
    if t == "view":
        h("pv"); h(f"pv:{p['route']}")
        ops.append(("o", k["d"], f"dev:{p['device']}", k["seen"], f"dev|{vid}"))
        if p.get("source"):
            ops.append(("o", k["d"], f"src:{p['source']}", k["seen"], f"src|{vid}"))
        if p["route"] == "fiche":
            ops.append(("p", f"{k['u']}:fiche", vid))
            ops.append(("o", k["f"], p["cod"], k["seen"], f"f|{p['cod']}|{vid}"))
    elif t == "out":
        h("out"); ops.append(("p", f"{k['u']}:out", vid))
    elif t == "feedback":
        tok = f"fb|{p['page']}|{vid}"                                  # first vote of the day wins
        ops.append(("o", k["d"], f"fb:{p['page']}:{p['vote']}", k["seen"], tok))
        if p["reason"]:
            ops.append(("o", k["d"], f"fbr:{p['reason']}", k["seen"], f"{tok}|{p['reason']}"))
    elif t == "jserr":
        ops.append(("o", k["d"], "err:js", k["seen"], f"js|{vid}|{p['route']}"))
    elif t == "search":
        h("search")
        if p["partial"]:
            h("search_partial")
        ops.append(("p", f"{k['u']}:search", vid))
        if p["q"]:
            ops.append(("w", k["q"], p["q"], k["seen"], f"q|{p['q']}|{vid}"))
            if p["total"] == 0:
                h("search_zero")
                ops.append(("w", k["q0"], p["q"], k["seen"], f"q0|{p['q']}|{vid}"))
    elif t == "refine":
        h("search_refine")
    elif t == "journey":
        h(f"journey:{p['stage']}"); ops.append(("p", f"{k['u']}:journey", vid))
    elif t == "vitesse":               # counted per page load (no visitor token: a visitor's every load is a sample)
        h(f"vit:n:{p['device']}")
        for m in VITALS:
            if p[m] is not None:
                h(f"vit:{m}:{p['device']}:{p[m]}")
        if p["lcp"] is not None:
            h(f"vit:lcp@{p['page']}:{p['lcp']}")
    elif t == "liste":                 # one answer per visitor and day: the first reading of the day counts
        ops.append(("o", k["d"], "liste:oui" if p["sure"] else "liste:non", k["seen"], f"liste|{vid}"))
    elif t == "action":
        h(f"act:{p['a']}")
        ops.append(("o", k["d"], f"actu:{p['a']}", k["seen"], f"act|{p['a']}|{vid}"))      # distinct visitors per action
        if p["a"] == "voeu":
            ops.append(("p", f"{k['u']}:voeu", vid))
        if p["tab"]:
            ops.append(("o", k["d"], f"tab:{p['tab']}", k["seen"], f"tab|{p['tab']}|{vid}"))
    return ops


def record(t: str, props: dict, headers) -> str:
    """Record one event. Returns what happened ('ok', 'optout', 'bot', 'limited', 'off', 'error');
    never raises."""
    try:
        if not enabled():
            return "off"
        day = today()
        k = _day_keys(day)
        s = store()
        if opted_out(headers):
            s.bump(k["d"], "q:optout")
            return "optout"
        ua = headers.get("user-agent", "")
        if is_bot(ua):
            s.bump(k["d"], "q:bot")
            return "bot"
        vid = visitor_id(client_ip(headers), ua, day)
        return "ok" if s.apply(k["rl"] + ":" + vid, k["d"], ops_for(t, props, vid, day)) else "limited"
    except Exception:  # noqa: BLE001 - measurement must never break the app
        return "error"


def record_invalid(headers) -> None:
    try:
        if enabled() and not is_bot(headers.get("user-agent", "")):
            store().bump(_day_keys(today())["d"], "q:invalid")
    except Exception:  # noqa: BLE001
        pass


_AIDES = ("rows", "_rows", "_fingerprint_now", "once")       # helpers every page shares: their name says nothing of the cause


def signature_erreur(exc: BaseException | None, statut: int, route: str | None) -> str:
    """Where the server failed, in names of our own code only: `KeyError in journey.stage2, /api/journey/stage2`, or `500, /api/x` for
    an answer returned as a failure. Never a value: no message, no address asked, no formation (audit 12, lot 2)."""
    ou = aide = ""
    tb = getattr(exc, "__traceback__", None)
    while tb is not None:                           # the deepest function of our own package
        f = Path(tb.tb_frame.f_code.co_filename)
        if f.parent == Path(__file__).parent:
            nom = tb.tb_frame.f_code.co_name
            aide = f" in {f.stem}.{nom}"
            ou = ou if nom in _AIDES else aide
        tb = tb.tb_next
    ou = ou or aide
    return re.sub(r"[^A-Za-z0-9_.,/{} -]", "", f"{type(exc).__name__ if exc else statut}{ou}, {route or 'unknown route'}")[:120]


def record_server_error(occupe: bool = False, signature: str | None = None) -> None:
    """`occupe`: the site's own « très demandé, réessayez » (503 with Retry-After), counted apart from a real failure."""
    try:
        if enabled():
            store().bump(_day_keys(today())["d"], *(["err:occupe", f"occ:{datetime.now(_TZ):%H}"] if occupe else ["err:server"] + ([f"esg:{signature}"] if signature else [])))
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------------------- statistics
def wilson(k: int, n: int, z: float = 1.96) -> tuple[float | None, float | None]:
    if not n:
        return None, None
    p = min(1.0, max(0.0, k / n))         # defensive: never a domain error on a stray numerator
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def two_prop_p(k1: int, n1: int, k2: int, n2: int) -> float | None:
    """Two-sided p-value of a two-proportion z-test (None when undefined)."""
    if not n1 or not n2:
        return None
    p = (k1 + k2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    if se == 0:
        return None
    return math.erfc(abs(k1 / n1 - k2 / n2) / se / math.sqrt(2))


def poisson_p(a: int, b: int) -> float | None:
    """Two-sided test that two equal-length periods share a rate (conditional binomial,
    normal approximation): is a change in a count more than noise?"""
    n = a + b
    if n < 10:
        return None
    return math.erfc(abs(a - n / 2) / math.sqrt(n / 4) / math.sqrt(2))


def holm(kpis: list[dict], alpha: float = 0.05) -> None:
    """Holm-Bonferroni across the KPIs tested together: six tests at 5 % would otherwise flag a
    'significant' change by chance in about one period out of four."""
    tested = sorted((k for k in kpis if k["p"] is not None and not k["low_n"]), key=lambda k: k["p"])
    m, stop = len(tested), False
    for k in kpis:
        k["significant"], k["p_adj"] = False, None
    for i, k in enumerate(tested):
        k["p_adj"] = min(1.0, k["p"] * (m - i))
        if not stop and k["p"] <= alpha / (m - i):
            k["significant"] = True
        else:
            stop = True


# Parcoursup calendar (indicative dates, repeated every year): what traffic should follow
PHASES = [
    ((12, 17), (1, 14), "Découverte des formations"),
    ((1, 15), (3, 13), "Formulation des vœux"),
    ((3, 14), (4, 2), "Confirmation des vœux"),
    ((6, 1), (7, 11), "Phase d'admission principale"),
    ((7, 12), (9, 12), "Phase complémentaire"),
]


def phase_of(d: date) -> str | None:
    md = (d.month, d.day)
    for a, b, name in PHASES:
        if (a <= md <= b) if a <= b else (md >= a or md <= b):
            return name
    return None


def _sum(dicts: list[dict], prefix: str | None = None) -> dict[str, int]:
    out: dict[str, int] = {}
    for d in dicts:
        for f, n in d.items():
            if prefix is None or f.startswith(prefix):
                out[f] = out.get(f, 0) + int(n)
    return out


def vital_read(counts: list[int], m: str) -> dict:
    """One metric's bands: the counts, the share « bon » and the band holding the 75th percentile (Google's reading of a
    page's speed: 3 visitors out of 4 do at least this well); under VITAL_MIN loads, no reading."""
    n = sum(counts)
    if n < VITAL_MIN:
        return {"n": n, "bands": counts if n >= K_ANON else None, "good": None, "p75": None, "verdict": "insuffisant"}
    acc, p75 = 0, len(counts)
    for i, c in enumerate(counts, 1):
        acc += c
        if acc >= 0.75 * n:
            p75 = i
            break
    verdict = "bon" if p75 <= VITAL_GOOD else "lent" if p75 >= VITAL_POOR[m] else "moyen"
    return {"n": n, "bands": counts, "good": sum(counts[:VITAL_GOOD]) / n, "p75": p75, "verdict": verdict}


def vitals_of(C: dict[str, int]) -> dict:
    """The dashboard's speed block from summed day counters: per device and metric, and per landing page (LCP)."""
    out = {"devices": {}, "pages": {}, "loads": {d: C.get(f"vit:n:{d}", 0) for d in DEVICES}}
    for d in DEVICES:
        out["devices"][d] = {m: vital_read([C.get(f"vit:{m}:{d}:{b}", 0) for b in range(1, len(c) + 2)], m) for m, c in VITALS.items()}
    nb = len(VITALS["lcp"]) + 1
    for r in ROUTES:
        x = vital_read([C.get(f"vit:lcp@{r}:{b}", 0) for b in range(1, nb + 1)], "lcp")
        if x["n"] >= VITAL_MIN:
            out["pages"][r] = x
    return out


VITAL_ORDER = ("bon", "moyen", "lent")
HEALTH_RECENT, HEALTH_REF = 2, 7               # today and yesterday, against the seven days before


def vitals_health(end: date | None = None) -> dict:
    """The public health reading of the speed real visitors live (/api/sante/vitesse, read by the monitor): per device class,
    the LCP and INP verdicts of the last two days and of the seven days before, and `degrade` when a verdict got worse with
    enough loads on both sides. Verdicts only: no count, no page, no visitor."""
    if not enabled():
        return {"mesure": False}
    s = store()
    _purge_queries_daily(s)
    end = end or today()
    recent = [end - timedelta(days=i) for i in range(HEALTH_RECENT)]
    ref = [end - timedelta(days=HEALTH_RECENT + i) for i in range(HEALTH_REF)]
    keys = [_day_keys(d)["d"] for d in recent + ref]
    got = s.hgetall_many(keys)
    R, F = _sum(got[:len(recent)], "vit:"), _sum(got[len(recent):], "vit:")
    out = {"mesure": True, "jours": {"recent": HEALTH_RECENT, "reference": HEALTH_REF}, "appareils": {}, "degrade": False}
    for d in DEVICES:
        row = {}
        for m in ("lcp", "inp"):
            nb = len(VITALS[m]) + 1
            a = vital_read([R.get(f"vit:{m}:{d}:{b}", 0) for b in range(1, nb + 1)], m)["verdict"]
            b_ = vital_read([F.get(f"vit:{m}:{d}:{b}", 0) for b in range(1, nb + 1)], m)["verdict"]
            worse = a in VITAL_ORDER and b_ in VITAL_ORDER and VITAL_ORDER.index(a) > VITAL_ORDER.index(b_)
            row[m] = {"recent": a, "reference": b_, "degrade": worse}
            out["degrade"] = out["degrade"] or worse
        out["appareils"][d] = row
    out["erreurs"] = _erreurs(got[:len(recent)], got[len(recent):])
    out["nouvelles"] = _nouvelles(got[:len(recent)], got[len(recent):])
    return out


OCCUPE_PART = 0.03                      # audit 11: « très demandé » in more than 3 answers per 100 pages seen, from 20 in two days
OCCUPE_HEURE = 30                       # or 30 times within one hour: an hour of crowd drowns in two days of pages
ERR_MIN, ERR_FOIS = 20, 3               # an alarm needs 20 errors in two days, three times as often per page seen as the week before


def _erreurs(recent: list[dict], ref: list[dict]) -> dict:
    """{"serveur": bool, "js": bool}: are failures clearly more frequent than in the seven days before? Yes or no only, never a count
    (audit 10, PR 13, ingénierie 8: they were read on the owner's dashboard alone). `occupe` (audit 11): the site turned visitors away
    often enough to say it is too small for its peak; its own share, or its worst hour, no week before needed."""
    out = {}
    for nom, k in (("serveur", "err:server"), ("js", "err:js")):
        a, va = (sum(h.get(x, 0) for h in recent) for x in (k, "pv"))
        b, vb = (sum(h.get(x, 0) for h in ref) for x in (k, "pv"))
        out[nom] = a >= ERR_MIN and a * max(vb, 1) > ERR_FOIS * b * max(va, 1)
    refus, vues = (sum(h.get(x, 0) for h in recent) for x in ("err:occupe", "pv"))
    pire = max((v for h in recent for k, v in h.items() if k.startswith("occ:")), default=0)       # the worst hour, by day and by hour
    out["occupe"] = pire >= OCCUPE_HEURE or (refus >= ERR_MIN and refus > OCCUPE_PART * vues)
    return out


NOUV_MIN, NOUV_MAX = 3, 5                # a new failure is named from 3 times in two days; five names at most
NOUV_FOIS = 10                           # a known one is named again when ten times more frequent than on the seven days before together


def _nouvelles(recent: list[dict], ref: list[dict]) -> list[str]:
    """The failures of our own code met at least NOUV_MIN times in the last two days and new: `ref` (the seven days before, the latest
    first) holds none, or an unbroken run up to now that the two OLDEST days do not know (« absent from the whole week before » would
    have gone silent after two days). One that comes and goes is known, unless NOUV_FOIS times more frequent. No count leaves the server."""
    if any(h.get("err:server") and not any(k.startswith("esg:") for k in h) for h in ref):
        return []                                   # days counted before the names existed: nothing can be called new
    n: dict = {}
    for h in recent:
        for k, v in h.items():
            if k.startswith("esg:"):
                n[k] = n.get(k, 0) + v

    def connue(k: str) -> bool:
        jours = [k in h for h in ref]
        suite = jours.index(False) if False in jours else len(jours)          # days in a row up to now
        return (any(jours[-2:]) or any(jours[suite:])) and n[k] < NOUV_FOIS * sum(h.get(k, 0) for h in ref)
    vues = sorted((k for k, v in n.items() if v >= NOUV_MIN and not connue(k)), key=lambda k: (-n[k], k))
    return [k[4:] for k in vues[:NOUV_MAX]]


_PURGED_ON: list = []


def _purge_queries_daily(s: Store) -> None:
    """The typed words past their retention are deleted, once a day (fail-open): on the dashboard's read, and on the
    speed check the monitor asks every four hours (health): never only when the owner opens the dashboard (audit 10, PR 7)."""
    if _PURGED_ON == [today(), id(s)]:
        return
    try:
        s.purge_old_queries()
        _PURGED_ON[:] = [today(), id(s)]
    except Exception:  # noqa: BLE001 - analytics never break the dashboard
        pass


def summarize(days: int = 30, end: date | None = None, labels=None) -> dict:
    """Dashboard payload for the last `days` days and the period just before (for deltas).
    `labels(cods) -> {cod: {...}}` names the most viewed formations."""
    s = store()
    end = end or today()
    cur = [end - timedelta(days=i) for i in range(days - 1, -1, -1)]
    prev = [d - timedelta(days=days) for d in cur]
    K = {d: _day_keys(d) for d in cur + prev}
    _purge_queries_daily(s)
    keys = []
    for d in cur + prev:
        keys += [K[d]["d"], K[d]["f"]] + ([K[d]["q"], K[d]["q0"]] if query_day_kept(d) else [])
    got = s.hgetall_many(keys)
    H = {k: v for k, v in zip(keys, got)}
    for d in cur + prev:                            # typed words past QUERY_RETENTION_DAYS are never read (Codex, PR #173)
        if not query_day_kept(d):
            H[K[d]["q"]] = H[K[d]["q0"]] = {}

    def grp(ds, stage=""):
        return [K[d]["u"] + (f":{stage}" if stage else "") for d in ds]

    groups = {f"day:{d}": [K[d]["u"]] for d in cur}
    for per, ds in (("cur", cur), ("prev", prev)):
        groups[f"{per}:"] = grp(ds)
        for st in (*STAGES, "journey", "voeu"):
            groups[f"{per}:{st}"] = grp(ds, st)
    names = list(groups)
    U = dict(zip(names, s.pfcount_many([groups[n] for n in names])))

    def uniq(ds, stage=""):
        return U[f"{'cur' if ds is cur else 'prev'}:{stage}"]

    daily = []
    for d in cur:
        c = H[K[d]["d"]]
        daily.append({"day": d.isoformat(), "visitors": U[f"day:{d}"], "pageviews": c.get("pv", 0),
                      "searches": c.get("search", 0), "zero": c.get("search_zero", 0), "phase": phase_of(d)})
    C, P = _sum([H[K[d]["d"]] for d in cur]), _sum([H[K[d]["d"]] for d in prev])

    def kpi(name, a, b, unit="n", k=None, n=None, kb=None, nb=None, good="up"):
        out = {"name": name, "value": a, "previous": b, "unit": unit, "good": good}
        if unit == "rate":
            out["ci"] = wilson(k, n)
            out["n"] = n
            out["p"] = two_prop_p(k, n, kb, nb)
            out["low_n"] = n < 30
        else:
            out["p"] = poisson_p(a or 0, b or 0)
            out["low_n"] = (a or 0) + (b or 0) < 10
        return out

    v_cur, v_prev = uniq(cur), uniq(prev)
    srch, srch_p = C.get("search", 0), P.get("search", 0)
    z, z_p = C.get("search_zero", 0), P.get("search_zero", 0)
    up = sum(n for f, n in C.items() if f.startswith("fb:") and f.endswith(":up"))
    fb = sum(n for f, n in C.items() if f.startswith("fb:"))
    up_p = sum(n for f, n in P.items() if f.startswith("fb:") and f.endswith(":up"))
    fb_p = sum(n for f, n in P.items() if f.startswith("fb:"))
    out_u, out_u_p = uniq(cur, "out"), uniq(prev, "out")
    vx_u, vx_u_p = uniq(cur, "voeu"), uniq(prev, "voeu")
    kpis = [
        kpi("Visiteurs uniques (visiteurs-jours)", v_cur, v_prev),
        kpi("Pages vues", C.get("pv", 0), P.get("pv", 0)),
        kpi("Recherches", srch, srch_p),
        kpi("Recherches sans résultat", z / srch if srch else None, z_p / srch_p if srch_p else None, "rate",
            z, srch, z_p, srch_p, good="down"),
        kpi("Avis positifs", up / fb if fb else None, up_p / fb_p if fb_p else None, "rate", up, fb, up_p, fb_p),
        kpi("Visiteurs allant sur Parcoursup", out_u / v_cur if v_cur else None, out_u_p / v_prev if v_prev else None,
            "rate", out_u, v_cur, out_u_p, v_prev),
        kpi("Visiteurs ajoutant un vœu", vx_u / v_cur if v_cur else None, vx_u_p / v_prev if v_prev else None,
            "rate", vx_u, v_cur, vx_u_p, v_prev),
    ]

    holm(kpis)

    funnel = [{"stage": "Visite", "visitors": v_cur}]
    for st, lab in (("search", "Recherche"), ("fiche", "Fiche consultée"), ("out", "Clic vers Parcoursup")):
        funnel.append({"stage": lab, "visitors": uniq(cur, st)})

    def top(kind, n=25):
        day_maps = [H[K[d][kind]] for d in cur]
        agg = _sum(day_maps)
        ok = (lambda f, c: c >= K_ANON and max((m.get(f, 0) for m in day_maps), default=0) >= K_ANON) if kind in QUERY_KINDS else (lambda _f, c: c >= K_ANON)
        return [{"key": f, "visitor_days": c} for f, c in sorted(agg.items(), key=lambda x: (-x[1], x[0])) if ok(f, c)][:n], sum(1 for f, c in agg.items() if not ok(f, c))

    tq, tq_hidden = top("q")
    zq, zq_hidden = top("q0")
    tf, tf_hidden = top("f", 15)
    if labels and tf:
        names = labels([x["key"] for x in tf])
        for x in tf:
            x.update(names.get(x["key"], {}))

    feedback = []
    for pg in FEEDBACK_PAGES:
        u, dn = C.get(f"fb:{pg}:up", 0), C.get(f"fb:{pg}:down", 0)
        lo, hi = wilson(u, u + dn)
        feedback.append({"page": pg, "up": u, "down": dn, "share_up": u / (u + dn) if u + dn else None,
                         "ci": [lo, hi], "low_n": u + dn < 30})
    reasons = {r: C.get(f"fbr:{r}", 0) for r in FEEDBACK_REASONS}
    routes = {r: C.get(f"pv:{r}", 0) for r in ROUTES}
    devices = {d: C.get(f"dev:{d}", 0) for d in DEVICES}
    sources = {x: C.get(f"src:{x}", 0) for x in SOURCES}
    journey = {st: C.get(f"journey:{st}", 0) for st in ("stage1", "stage2")}
    actions = {a: {"events": C.get(f"act:{a}", 0), "visitors": C.get(f"actu:{a}", 0)} for a in ACTIONS}
    tabs = {t: C.get(f"tab:{t}", 0) for t in FICHE_TABS}
    # the success indicator (roadmap, owner 2026-11-29): lists read with at least one sure safety, per visitor-day; under
    # K_ANON readings nothing is shown, not even the two counts
    oui, non = C.get("liste:oui", 0), C.get("liste:non", 0)
    liste = ({"oui": oui, "non": non, "share": oui / (oui + non), "ci": list(wilson(oui, oui + non)), "hidden": False}
             if oui + non >= K_ANON else {"oui": None, "non": None, "share": None, "ci": None, "hidden": oui + non > 0})
    quality = {"bots_filtered": C.get("q:bot", 0), "opt_out": C.get("q:optout", 0),
               "invalid": C.get("q:invalid", 0), "rate_limited": C.get("q:ratelimited", 0),
               "js_errors": C.get("err:js", 0), "server_errors": C.get("err:server", 0), "occupe": C.get("err:occupe", 0),
               "occupe_heures": [C.get(f"occ:{h:02d}", 0) for h in range(24)],
               "hidden_queries": tq_hidden, "hidden_zero_queries": zq_hidden, "hidden_fiches": tf_hidden}
    res = {
        "period": {"start": cur[0].isoformat(), "end": end.isoformat(), "days": days,
                   "previous_start": prev[0].isoformat(), "previous_end": prev[-1].isoformat()},
        "store": {"kind": s.kind, "persistent": s.persistent, "salt_configured": _SECRET is not None},
        "k_anon": K_ANON, "query_retention_days": QUERY_RETENTION_DAYS,
        "kpis": kpis, "daily": daily, "funnel": funnel, "top_queries": tq,
        "zero_queries": zq, "top_fiches": tf, "feedback": feedback, "reasons": reasons, "routes": routes,
        "devices": devices, "sources": sources, "journey": journey, "actions": actions, "tabs": tabs, "liste": liste, "quality": quality,
        "vitesse": vitals_of(C), "vitesse_avant": vitals_of(P),
        "phases": [{"start": f"{a[0]:02d}-{a[1]:02d}", "end": f"{b[0]:02d}-{b[1]:02d}", "name": n} for a, b, n in PHASES],
    }
    res["insights"] = insights(res)
    return res


def insights(r: dict) -> list[dict]:
    """Plain-language findings, each with the evidence behind it and the action it calls for."""
    out = []
    K = {k["name"]: k for k in r["kpis"]}
    vis = K["Visiteurs uniques (visiteurs-jours)"]
    if not vis["value"]:
        return [{"level": "info", "text": "Aucune visite mesurée sur la période.",
                 "action": "Vérifiez que la mesure est active (SUPTRACKER_ANALYTICS) et que le stockage est persistant."}]
    if not r["store"]["persistent"]:
        out.append({"level": "warn", "text": "Le stockage des mesures est éphémère (serveur sans disque persistant) : "
                    "les chiffres repartent de zéro à chaque redémarrage.",
                    "action": "Connectez Upstash Redis (Vercel → Storage) : UPSTASH_REDIS_REST_URL et _TOKEN."})
    if not r["store"]["salt_configured"]:
        out.append({"level": "warn", "text": "Pas de sel configuré : un même visiteur peut être compté une fois par instance du serveur.",
                    "action": "Définissez SUPTRACKER_ANALYTICS_SALT (une valeur aléatoire longue, gardée secrète)."})
    for k in r["kpis"]:
        if k["significant"] and k["previous"]:
            rise = (k["value"] or 0) > k["previous"]
            good = rise == (k["good"] == "up")
            pval = "p < 0,001" if k["p"] < 0.001 else f"p = {k['p']:.3f}".replace(".", ",")
            val = (lambda v: f"{100 * v:.1f} %".replace(".", ",")) if k["unit"] == "rate" else (lambda v: f"{v:,}".replace(",", " "))
            out.append({"level": "good" if good else "bad",
                        "text": f"{k['name']} : {val(k['value'])} contre {val(k['previous'])} sur la période précédente "
                                f"(variation significative, {pval}).",
                        "action": None if good else "Cherchez la cause dans les recherches sans résultat et les avis négatifs."})
    zk = K["Recherches sans résultat"]
    if zk["value"] is not None and zk["n"] >= 30 and zk["ci"][0] > 0.05:
        out.append({"level": "bad", "text": f"Au moins {100 * zk['ci'][0]:.0f} % des recherches ne trouvent rien (borne basse de l'IC 95 %).",
                    "action": "Ajoutez les requêtes les plus fréquentes du tableau « sans résultat » au gold set de la recherche, puis corrigez-les."})
    f = r["funnel"]
    if f[0]["visitors"] >= 30 and f[1]["visitors"] / f[0]["visitors"] < 0.4:
        out.append({"level": "bad", "text": f"Seuls {100 * f[1]['visitors'] / f[0]['visitors']:.0f} % des visiteurs lancent une recherche.",
                    "action": "Rendez la recherche plus visible sur l'accueil (exemples de requêtes cliquables)."})
    worst = [x for x in r["feedback"] if not x["low_n"] and x["ci"][1] is not None and x["ci"][1] < 0.6]
    for x in worst:
        out.append({"level": "bad", "text": f"Page « {x['page']} » : moins de 60 % d'avis positifs (IC 95 % {100 * x['ci'][0]:.0f}–{100 * x['ci'][1]:.0f} %).",
                    "action": "Lisez les motifs d'avis négatifs et testez la page avec 3 élèves."})
    q = r["quality"]
    tot = vis["value"] + q["bots_filtered"]
    if q["js_errors"] and q["js_errors"] / max(1, vis["value"]) > 0.02:
        out.append({"level": "bad", "text": f"{q['js_errors']} erreurs JavaScript pour {vis['value']} visiteurs-jours.",
                    "action": "Reproduisez sur mobile (le navigateur le plus fréquent) et corrigez avant toute nouvelle fonctionnalité."})
    if tot and q["bots_filtered"] / tot > 0.5:
        out.append({"level": "info", "text": f"{q['bots_filtered']} requêtes de robots ont été écartées des chiffres.", "action": None})
    if not out:
        out.append({"level": "info", "text": "Aucune variation significative ni signal d'alerte sur la période.", "action": None})
    return out
