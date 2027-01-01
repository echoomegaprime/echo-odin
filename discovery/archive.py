"""Pin the retrospective NOAA science release. No assumed real-time availability."""
from .odin import datetime, date, DAY, number
from pathlib import Path
import csv
import hashlib
import json
import io

ROOT = 'https://data.ngdc.noaa.gov/platforms/solar-space-observing-satellites/goes/multi/l2/data/xrsf-l2-flrpt_science/csv/'
FILES = {
    'sci_xrsf-l2-flrpt_geo_y2022_v1-0-1.csv': 'd3aaf16d913f496f7f4d614e591fda08027cd6faf6f47d54333bf4886277351a',
    'sci_xrsf-l2-flrpt_geo_y2023_v1-0-1.csv': 'a6203075bc11c43cc4e300b4e1b7af6a5e427e73ab337ac2c329e1043cef20f6',
    'sci_xrsf-l2-flrpt_geo_y2024_v1-0-1.csv': 'bc1ec52fe7ce2a6347d95a4ab1a9120f8d3b696ff31ef365591757198a8a1fc9',
    'sci_xrsf-l2-flrpt_geo_y2025_v1-0-1.csv': '055903293d624c73fd26f3f078f3fb2691b9612fb8bb08117ae3bda20ca770ac',
}


def prepare(folder):
    peaks, seen = {}, set()
    for name, sha in FILES.items():
        raw = (folder/name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError("unexpected science release")
        for r in csv.DictReader(io.StringIO(raw.decode())):
            day = datetime.fromisoformat(r["time"]).date()
            flux = number(float(r["xrsb_irrad"]))
            if r["flare_id"] in seen or not 0 < flux < 1 or str(day.year) not in name:
                raise ValueError("bad GOES row")
            seen.add(r["flare_id"])
            peaks[day] = max(peaks.get(day, 0), flux)
    days = (date(2026,1,1)-date(2022,1,1)).days
    return dict(source="NOAA GOES science 1-0-1 retrospective", hashes=FILES,
                peaks=[peaks.get(date(2022,1,1)+i*DAY) for i in range(days)])


if __name__ == "__main__":
    folder = Path.home()/".local/state/echo-discovery"
    print(json.dumps(prepare(folder), sort_keys=True))
