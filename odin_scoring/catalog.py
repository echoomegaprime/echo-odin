"""USGS ComCat targets: query URLs, cached downloads, parsing, duplicates
and zone tagging.

API shape from the FDSN event service docs, read 2026-12-09
(https://earthquake.usgs.gov/fdsnws/event/1/): `query` with `format=csv`,
`starttime`/`endtime` (ISO 8601, UTC), circle search with `latitude`,
`longitude`, `maxradiuskm`, `minmagnitude`, `eventtype=earthquake`,
`orderby=time-asc`. `limit` may not exceed 20000. Radius searches are
asked to stay within 1,830 days, so long ranges are split.
"""
import csv
import hashlib
import io
import json
import math
import os
import urllib.request
from datetime import datetime, timedelta, timezone

UTC = timezone.utc
FDSN_QUERY = "https://earthquake.usgs.gov/fdsnws/event/1/query"
RADIUS_KM = 500.0
EARTH_RADIUS_KM = 6371.0
USER_AGENT = "odin-scoring-harness/1.0"

# The live watch zones, identical to odin_engine.ZONES (a test checks it).
ZONES = [
    {"name": "Vanuatu", "latitude": -13.9, "longitude": 167.1},
    {"name": "Japan Izu/Bonin", "latitude": 30.5, "longitude": 140.8},
    {"name": "NZ Hikurangi", "latitude": -37.6, "longitude": 178.3},
    {"name": "Midland", "latitude": 32.0, "longitude": -102.1},
    {"name": "California target", "latitude": 40.2, "longitude": -121.4},
]

# Completeness floors (docs/ACCURACY_RESEARCH.md section 5.1 and section 9):
# ComCat is complete offshore only from about M4.
MC_FLOOR = {
    "Vanuatu": 4.0,
    "Japan Izu/Bonin": 4.0,
    "NZ Hikurangi": 4.0,
    "Midland": 2.5,
    "California target": 2.5,
}
INDUCED_FLAG = {"Midland"}


def _iso(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S")


def comcat_query_url(start, end, latitude, longitude, maxradiuskm, minmagnitude):
    """One FDSN query URL, parameters in a fixed order (reproducible)."""
    def num(x):
        return ("%g" % x)
    return (f"{FDSN_QUERY}?format=csv&eventtype=earthquake&orderby=time-asc"
            f"&limit=20000&starttime={_iso(start)}&endtime={_iso(end)}"
            f"&latitude={num(latitude)}&longitude={num(longitude)}"
            f"&maxradiuskm={num(maxradiuskm)}&minmagnitude={num(minmagnitude)}")


def time_chunks(start, end, max_days=366):
    """Split [start, end) into contiguous chunks of at most max_days."""
    out, s = [], start
    step = timedelta(days=max_days)
    while s < end:
        e = min(end, s + step)
        out.append((s, e))
        s = e
    return out


def _parse_time(text):
    text = text.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    t = datetime.fromisoformat(text)
    if t.tzinfo is None:
        t = t.replace(tzinfo=UTC)
    return t.astimezone(UTC)


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def parse_comcat_csv(text):
    """ComCat CSV rows -> list of event dicts (UTC-aware times)."""
    rows = []
    for r in csv.DictReader(io.StringIO(text)):
        if not r.get("id"):
            continue
        rows.append({
            "id": r["id"],
            "time": _parse_time(r["time"]),
            "latitude": _f(r["latitude"]),
            "longitude": _f(r["longitude"]),
            "depth": _f(r.get("depth")),
            "mag": _f(r.get("mag")),
            "magType": r.get("magType"),
            "net": r.get("net"),
            "updated": _parse_time(r["updated"]) if r.get("updated") else None,
            "place": r.get("place"),
            "type": r.get("type"),
            "status": r.get("status"),
        })
    return rows


def haversine_km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def dedup(events, max_dt_s=16.0, max_km=100.0):
    """Merge cross-network duplicates.

    Two events within max_dt_s seconds and max_km kilometres are one
    event; the larger magnitude is kept (first listed on a tie).
    Returns (kept, dropped) with dropped = [(dropped_id, kept_id), ...].
    """
    ev = sorted(events, key=lambda e: e["time"])
    gone = set()
    dropped = []
    for i, a in enumerate(ev):
        if a["id"] in gone:
            continue
        for b in ev[i + 1:]:
            if (b["time"] - a["time"]).total_seconds() > max_dt_s:
                break
            if b["id"] in gone:
                continue
            if haversine_km(a["latitude"], a["longitude"],
                            b["latitude"], b["longitude"]) > max_km:
                continue
            ma = a["mag"] if a["mag"] is not None else -9.0
            mb = b["mag"] if b["mag"] is not None else -9.0
            if mb > ma:
                gone.add(a["id"])
                dropped.append((a["id"], b["id"]))
                break
            gone.add(b["id"])
            dropped.append((b["id"], a["id"]))
    kept = [e for e in ev if e["id"] not in gone]
    return kept, dropped


def tag_nearest_zone(events, zones=ZONES, radius_km=RADIUS_KM):
    """Tag each event with its nearest zone within radius (else None)."""
    out = []
    for e in events:
        best, best_d = None, None
        for z in zones:
            d = haversine_km(e["latitude"], e["longitude"],
                             z["latitude"], z["longitude"])
            if d <= radius_km and (best_d is None or d < best_d):
                best, best_d = z["name"], d
        out.append(dict(e, zone=best, distance_km=best_d))
    return out


def _default_fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read()


class Cache:
    """Download cache under a git-ignored directory with a manifest.

    Every first download records url, file, bytes, sha256 and the UTC
    retrieval time in <cache_dir>/MANIFEST.jsonl. Later calls read the
    file and do not refetch.
    """

    def __init__(self, cache_dir, fetcher=None):
        self.dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)
        self.fetch = fetcher or _default_fetch
        self.manifest_path = os.path.join(cache_dir, "MANIFEST.jsonl")

    def get(self, url, name):
        path = os.path.join(self.dir, name)
        if os.path.exists(path):
            with open(path, "rb") as fh:
                return fh.read()
        data = self.fetch(url)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)
        entry = {"url": url, "file": name, "bytes": len(data),
                 "sha256": hashlib.sha256(data).hexdigest(),
                 "retrieved_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}
        with open(self.manifest_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")
        return data

    def register(self, url, name, retrieved_utc, note=None):
        """Record a file fetched outside get() (e.g. a rolling 24 h snapshot)."""
        path = os.path.join(self.dir, name)
        with open(path, "rb") as fh:
            data = fh.read()
        if self.entry_for(name):
            return self.entry_for(name)
        entry = {"url": url, "file": name, "bytes": len(data),
                 "sha256": hashlib.sha256(data).hexdigest(),
                 "retrieved_utc": retrieved_utc}
        if note:
            entry["note"] = note
        with open(self.manifest_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")
        return entry

    def manifest(self):
        if not os.path.exists(self.manifest_path):
            return []
        with open(self.manifest_path, encoding="utf-8") as fh:
            return [json.loads(l) for l in fh if l.strip()]

    def entry_for(self, name):
        hits = [m for m in self.manifest() if m["file"] == name]
        return hits[-1] if hits else None


def fetch_zone_catalog(cache, zone, start, end, minmag, radius_km=RADIUS_KM,
                       max_days=366):
    """All ComCat events for one zone circle, split into <= max_days queries."""
    events, urls = [], []
    for s, e in time_chunks(start, end, max_days):
        url = comcat_query_url(s, e, zone["latitude"], zone["longitude"],
                               radius_km, minmag)
        tag = zone["name"].replace(" ", "_").replace("/", "-")
        name = f"comcat/{tag}_M{minmag:g}_{s:%Y%m%d}_{e:%Y%m%dT%H%M}.csv"
        text = cache.get(url, name).decode("utf-8")
        chunk = parse_comcat_csv(text)
        if len(chunk) >= 20000:
            raise RuntimeError(f"ComCat limit reached for {url}; split further")
        events.extend(chunk)
        urls.append((url, name))
    # Chunk edges are inclusive on both sides in FDSN; drop repeats by id.
    seen, uniq = set(), []
    for ev in events:
        if ev["id"] not in seen:
            seen.add(ev["id"])
            uniq.append(ev)
    return uniq, urls
