"""Sprint A2 « Tenir le pic » (owner, 2026-12-05): a heavy answer is computed once, by few requests at a time.

The audit of 2026-12-05 measured the map's zones route (`/api/carte/zones`): about 2 seconds and 180 MB of memory for each
request the CDN does not already hold, and nothing bounded how many ran at once. Any unknown parameter made a new address
the CDN had never seen, so a handful of made-up addresses a second was enough to fill the function's memory. The answer
depends on a COARSE profile only (series, two specialties, mention band, diploma): a few thousand values in all.

`Memo` keeps such answers already serialised (the bytes the route sends), for one warehouse at a time:

* one build per key: requests for the same key wait for the first and share its bytes;
* at most `parallel` builds at once, whatever their keys; a build waits at most `wait` seconds for its turn, then gives up
  with `Occupe` (the route answers 503 with Retry-After, never cached);
* at most `queue` requests wait at once (for a turn, or for another request's build): one more is refused AT ONCE. Each
  waiter holds one of the server's worker threads (40 in all): the red team of A2 stalled every route of the site with 60
  waiting requests, each answered after 12 to 19 seconds. A request for another's build waits `wait` seconds too, no longer;
* never more than `max_bytes` kept: the least recently used answers leave first; an answer larger than a quarter of the
  budget is served and not kept;
* a new warehouse (another `stamp`) empties it.

`run` gives the same bound to an answer that must NOT be kept (one read for a student's average: personal, never shared).

Nothing personal is ever kept here: the route passes only the coarse keys the CDN itself may share (cache.py: PUBLIC).

`Fils` gives a route's waiting requests threads of their own, so that a long queue takes none of the 40 the other routes answer with.
"""
from __future__ import annotations

import asyncio
import threading
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context


class Occupe(Exception):
    """Too many heavy answers are being computed: the request gave up waiting for its turn."""


class _Flight:
    __slots__ = ("done", "value", "error")

    def __init__(self):
        self.done = threading.Event()
        self.value = None
        self.error = None


class Memo:
    def __init__(self, max_bytes: int, parallel: int, wait: float, queue: int = 8):
        if max_bytes <= 0 or parallel <= 0 or wait < 0 or queue < 0:
            raise ValueError("Memo: a positive budget and at least one build at a time")
        self.max_bytes, self.parallel, self.wait, self.queue = max_bytes, parallel, wait, queue
        self._lock = threading.Lock()
        self._turn = threading.BoundedSemaphore(parallel)
        self._stamp = None
        self._kept: OrderedDict = OrderedDict()
        self._size = 0
        self._flights: dict = {}
        # what the red team and the load test read
        self.builds = self.hits = self.shared = self.refused = 0
        self.running = self.peak = 0
        self.waiting = self.waiting_peak = 0

    def _queue(self) -> None:
        """One more waiting request, or Occupe at once when `queue` already wait (never a worker thread held for nothing)."""
        with self._lock:
            if self.waiting >= self.queue:
                self.refused += 1
                raise Occupe()
            self.waiting += 1
            self.waiting_peak = max(self.waiting_peak, self.waiting)

    def _unqueue(self) -> None:
        with self._lock:
            self.waiting -= 1

    # -------------------------------------------------------------- the bound on simultaneous builds
    def run(self, build):
        """build(), by at most `parallel` requests at once; Occupe after `wait` seconds without a turn."""
        if not self._turn.acquire(blocking=False):         # a free turn is taken without queueing
            self._queue()
            try:
                got = self._turn.acquire(timeout=self.wait)
            finally:
                self._unqueue()
            if not got:
                with self._lock:
                    self.refused += 1
                raise Occupe()
        try:
            with self._lock:
                self.builds += 1
                self.running += 1
                self.peak = max(self.peak, self.running)
            return build()
        finally:
            with self._lock:
                self.running -= 1
            self._turn.release()

    # -------------------------------------------------------------- kept answers
    def get(self, stamp, key, build) -> bytes:
        """The bytes of `key` for the warehouse `stamp`: kept, or being built by another request (shared), or built here."""
        with self._lock:
            if stamp != self._stamp:                       # another warehouse: nothing kept may be served for it
                self._stamp, self._kept, self._size = stamp, OrderedDict(), 0
            v = self._kept.get(key)
            if v is not None:
                self._kept.move_to_end(key)
                self.hits += 1
                return v
            flight = self._flights.get((stamp, key))
            mine = flight is None
            if mine:
                flight = self._flights[(stamp, key)] = _Flight()
        if not mine:
            self._queue()
            try:
                done = flight.done.wait(self.wait)
            finally:
                self._unqueue()
            if not done:
                with self._lock:
                    self.refused += 1
                raise Occupe()
            if flight.error is not None:
                raise flight.error
            with self._lock:
                self.shared += 1
            return flight.value
        try:
            value = self.run(build)
            if not isinstance(value, bytes):
                raise TypeError("Memo keeps bytes only")
            flight.value = value
            with self._lock:
                if stamp == self._stamp and len(value) <= self.max_bytes // 4:
                    self._kept[key] = value
                    self._size += len(value)
                    while self._size > self.max_bytes:
                        _, old = self._kept.popitem(last=False)
                        self._size -= len(old)
            return value
        except BaseException as exc:
            flight.error = exc
            raise
        finally:
            with self._lock:
                self._flights.pop((stamp, key), None)
            flight.done.set()

    def peek(self, stamp, key) -> bytes | None:
        """The kept bytes of `key` for this warehouse, or None. No turn taken: what is known never waits."""
        with self._lock:
            v = self._kept.get(key) if stamp == self._stamp else None
            if v is not None:
                self._kept.move_to_end(key)
                self.hits += 1
            return v

    def keep(self, stamp, key, value: bytes) -> None:
        """Keep bytes built inside a `run` (an answer made of several parts, built in one turn), within the same budget."""
        if not isinstance(value, bytes):
            raise TypeError("Memo keeps bytes only")
        with self._lock:
            if stamp != self._stamp:
                self._stamp, self._kept, self._size = stamp, OrderedDict(), 0
            if len(value) > self.max_bytes // 4:
                return
            self._size += len(value) - len(self._kept.pop(key, b""))
            self._kept[key] = value
            while self._size > self.max_bytes:
                _, old = self._kept.popitem(last=False)
                self._size -= len(old)

    def stats(self) -> dict:
        with self._lock:
            return {"gardes": len(self._kept), "octets": self._size, "calculs": self.builds, "relus": self.hits,
                    "partages": self.shared, "refus": self.refused, "pointe": self.peak,
                    "attente": self.waiting_peak}

    def clear(self) -> None:
        with self._lock:
            self._stamp, self._kept, self._size = None, OrderedDict(), 0
            self.builds = self.hits = self.shared = self.refused = self.peak = self.waiting_peak = 0


class Fils:
    """Threads for one route whose requests may wait (30 December 2026). `places`: how many its Memo lets work or wait at once; EN_PLUS more
    answer the refusals and the errors at once, whatever the queue. A thread is only started when a request needs it."""
    EN_PLUS = 4

    def __init__(self, nom: str, places: int):
        self.places = places
        self._threads = ThreadPoolExecutor(places + self.EN_PLUS, thread_name_prefix=nom)

    async def appeler(self, travail):
        """travail() in one of these threads, with the request's own context, as the server does for its other routes."""
        return await asyncio.get_running_loop().run_in_executor(self._threads, copy_context().run, travail)
