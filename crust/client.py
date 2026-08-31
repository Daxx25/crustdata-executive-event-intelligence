
"""
import os
import json
import time
import hashlib
import sqlite3
import threading
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

BASE = "https://api.crustdata.com"
API_VERSION = "2025-11-01"

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "db" / "pipeline.db"
CACHE_DIR = ROOT / "cache"
OUT_DIR = ROOT / "out"


def init_db():
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript((ROOT / "db" / "schema.sql").read_text())
    conn.commit()
    return conn


def getpath(obj, path, default=None):
    """Safe dotted access: getpath(rec, 'basic_info.name')."""
    cur = obj
    for part in path.split("."):
        if isinstance(cur, dict):
            cur = cur.get(part)
        elif isinstance(cur, list) and part.isdigit():
            idx = int(part)
            cur = cur[idx] if idx < len(cur) else None
        else:
            return default
        if cur is None:
            return default
    return cur


def first(obj, *paths, default=None):
    """Try several field paths, return the first that resolves."""
    for p in paths:
        v = getpath(obj, p)
        if v not in (None, "", [], {}):
            return v
    return default


def extract_records(resp):
    """Response envelopes vary. Find the list of records."""
    if isinstance(resp, list):
        return resp
    if not isinstance(resp, dict):
        return []
    for key in ("results", "data", "companies", "people", "profiles",
                "records", "items", "jobs"):
        val = resp.get(key)
        if isinstance(val, list):
            return val
        if isinstance(val, dict):
            for k2 in ("results", "data", "records", "items"):
                if isinstance(val.get(k2), list):
                    return val[k2]
    return []


class CreditLedger:
    def __init__(self, conn, budget=850.0, reserve=60.0):
        self.conn = conn
        self.budget = budget
        self.reserve = reserve
        self.lock = threading.Lock()

    def record(self, endpoint, credits, results, note=""):
        with self.lock:
            self.conn.execute(
                "INSERT INTO credit_log VALUES (?,?,?,?,?)",
                (time.time(), endpoint, credits, results, note),
            )
            self.conn.commit()

    def spent(self):
        row = self.conn.execute(
            "SELECT COALESCE(SUM(credits),0) FROM credit_log").fetchone()
        return float(row[0])

    def remaining(self):
        return self.budget - self.spent()

    def guard(self, estimated):
        if self.remaining() - estimated < self.reserve:
            raise RuntimeError(
                f"BLOCKED: {estimated:.2f} credits would breach the "
                f"{self.reserve} reserve floor. Remaining: {self.remaining():.2f}"
            )

    def cached_savings(self):
        row = self.conn.execute(
            "SELECT COALESCE(SUM(est_credits),0) FROM cache_log").fetchone()
        return float(row[0])

    def cold_cost(self):
        """What this pipeline costs when nothing is cached. The honest unit cost."""
        return self.spent() + self.cached_savings()

    def report(self):
        rows = self.conn.execute(
            "SELECT endpoint, COUNT(*), SUM(credits), SUM(results) "
            "FROM credit_log GROUP BY endpoint ORDER BY SUM(credits) DESC"
        ).fetchall()
        lines = ["", "CREDIT LEDGER", "-" * 62,
                 f"{'endpoint':<38}{'calls':>6}{'credits':>9}{'recs':>9}",
                 "-" * 62]
        for ep, calls, cr, res in rows:
            lines.append(f"{ep:<38}{calls:>6}{(cr or 0):>9.2f}{(res or 0):>9}")
        lines += ["-" * 62,
                  f"{'TOTAL SPENT':<38}{'':>6}{self.spent():>9.2f}",
                  f"{'ACTUAL SPEND':<38}{'':>6}{self.spent():>9.2f}",
                  f"{'SERVED FROM CACHE (saved)':<38}{'':>6}{self.cached_savings():>9.2f}",
                  f"{'COLD-RUN COST':<38}{'':>6}{self.cold_cost():>9.2f}",
                  f"{'REMAINING':<38}{'':>6}{self.remaining():>9.2f}", ""]
        return "\n".join(lines)


class RateLimiter:
    """Docs: 10 rpm on live endpoints up to 45 rpm on autocomplete."""
    DEFAULT_RPM = {
        "/company/search": 20, "/person/search": 20, "/job/search": 20,
        "/company/enrich": 15, "/person/enrich": 15,
        "/company/search/autocomplete": 45, "/person/search/autocomplete": 45,
        "/web/search/live": 10,
    }

    def __init__(self):
        self.last = {}
        self.lock = threading.Lock()

    def wait(self, endpoint):
        rpm = self.DEFAULT_RPM.get(endpoint, 15)
        with self.lock:
            gap = 60.0 / rpm
            elapsed = time.time() - self.last.get(endpoint, 0.0)
            if elapsed < gap:
                time.sleep(gap - elapsed)
            self.last[endpoint] = time.time()


class CrustClient:
    def __init__(self, budget=850.0, reserve=60.0, verbose=True):
        key = os.environ.get("CRUSTDATA_API_KEY")
        if not key:
            raise SystemExit("Set CRUSTDATA_API_KEY in .env")
        self.key = key
        self.conn = init_db()
        self.ledger = CreditLedger(self.conn, budget, reserve)
        self.limiter = RateLimiter()
        self.session = requests.Session()
        self.verbose = verbose
        CACHE_DIR.mkdir(exist_ok=True)
        OUT_DIR.mkdir(exist_ok=True)

    def _headers(self):
        return {
            "authorization": f"Bearer {self.key}",
            "content-type": "application/json",
            "x-api-version": API_VERSION,
        }

    def _cache_path(self, method, path, payload):
        blob = json.dumps({"m": method, "p": path, "b": payload}, sort_keys=True)
        return CACHE_DIR / f"{hashlib.sha256(blob.encode()).hexdigest()}.json"

    def call(self, method, path, payload=None, est_credits=0.0,
             note="", use_cache=True, raise_on_error=True):
        cp = self._cache_path(method, path, payload)
        if use_cache and cp.exists():
            if self.verbose:
                print(f"  [cache] {path} (would cost {est_credits:.2f})")
            self.conn.execute("INSERT INTO cache_log VALUES (?,?,?,?)",
                              (time.time(), path, est_credits, note))
            self.conn.commit()
            return json.loads(cp.read_text())

        self.ledger.guard(est_credits)
        self.limiter.wait(path)

        url = f"{BASE}{path}"
        resp = None
        for attempt in range(4):
            if method == "GET":
                resp = self.session.get(url, headers=self._headers(), timeout=60)
            else:
                resp = self.session.post(url, headers=self._headers(),
                                         json=payload, timeout=90)
            if resp.status_code == 429:
                wait = 3 * (2 ** attempt)
                print(f"  [429] backing off {wait}s")
                time.sleep(wait)
                continue
            break

        used = resp.headers.get("X-Credits-Used") or resp.headers.get("x-credits-used")
        used = float(used) if used else 0.0

        try:
            body = resp.json()
        except Exception:
            body = {"_raw_text": resp.text[:2000]}

        if resp.status_code >= 400:
            self.ledger.record(path, used, 0, f"ERR {resp.status_code} {note}")
            msg = f"{resp.status_code} on {path}: {json.dumps(body)[:600]}"
            if raise_on_error:
                raise RuntimeError(msg)
            print(f"  [error] {msg}")
            return {"_error": True, "_status": resp.status_code, "_body": body}

        n = len(extract_records(body))
        self.ledger.record(path, used, n, note)
        if self.verbose:
            print(f"  [ok] {path} -> {n} records, {used:.2f} credits "
                  f"(remaining {self.ledger.remaining():.2f})")
        cp.write_text(json.dumps(body))
        return body

    def post(self, path, payload, **kw):
        return self.call("POST", path, payload, **kw)

    def get(self, path, **kw):
        return self.call("GET", path, None, **kw)

    def search_paged(self, path, filters, target, page=100, note=""):
        """Page through a search with next_cursor until `target` records.
        Stops early on an empty page, a missing cursor, or the reserve floor."""
        out, cursor, pages = [], None, 0
        while len(out) < target:
            body = {"filters": filters, "limit": min(page, target - len(out))}
            if cursor:
                body["cursor"] = cursor
            try:
                r = self.post(path, body, est_credits=body["limit"] * 0.03,
                              note=f"{note} p{pages}", raise_on_error=False)
            except RuntimeError as e:
                print(f"  [stop] {e}")
                break
            if isinstance(r, dict) and r.get("_error"):
                if pages == 0:
                    return [], None, r
                break
            recs = extract_records(r)
            total = r.get("total_count") if isinstance(r, dict) else None
            out.extend(recs)
            pages += 1
            cursor = r.get("next_cursor") if isinstance(r, dict) else None
            print(f"  [page {pages}] +{len(recs)} -> {len(out)}/{target} "
                  f"(total_count={total})")
            if not recs or not cursor:
                break
        return out, total, None