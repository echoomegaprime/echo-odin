"""ODIN THOR 01: fixed global day-ahead screening experiment."""
from datetime import datetime, timezone, timedelta, date
from collections import Counter, defaultdict
from pathlib import Path
import gzip
import json
import math
import random
import statistics

DAY = timedelta(days=1)
UTC = timezone.utc
MISSION = "odin-thor-01"
# Each day is scored once, with only previously available covariates.
PROTOCOL = "M6+ worldwide, two-day lag M1+ peak, 365d warmup, 365d minimum test"


def instant(s):
    t = datetime.fromisoformat(s)
    if t.tzinfo is None:
        raise ValueError("UTC offset required")
    return t.astimezone(UTC)


def number(x):
    if type(x) not in (int, float) or not math.isfinite(x):
        raise ValueError("invalid measurement")
    return x


def catalog(path):
    raw = json.loads(Path(path).read_bytes())
    a, b = (number(raw[k]) for k in ("start", "end"))
    if a % 86400 or b % 86400 or a >= b:
        raise ValueError("catalog needs whole UTC days")
    seen, counts = set(), Counter()
    for key, t, lon, lat, mag in raw["events"]:
        if (not key or key in seen or not a <= number(t) < b or
                abs(number(lon)) > 180 or abs(number(lat)) > 90 or
                not 5 <= number(mag) <= 11):
            raise ValueError("bad or duplicate USGS record")
        seen.add(key)
        if mag >= 6:
            counts[datetime.fromtimestamp(t, UTC).date()] += 1
    if not seen:
        raise ValueError("empty catalog")
    return datetime.fromtimestamp(a, UTC).date(), datetime.fromtimestamp(b, UTC).date(), counts


def inspect_archive(folder):
    # Quality check only. Rolling maxima must never be treated as discrete events.
    days, valid, rejected = set(), 0, 0
    for f in Path(folder).glob("*.gz"):
        try:
            with gzip.open(f) as stream:
                d = json.loads(stream.read(2_000_000))
            acquired = instant(d["pulled_utc"])
            update = instant(d["updated_utc"])
            if not 0 <= (acquired-update).total_seconds() <= 1800:
                raise ValueError("stale")
            if number(d["sun"]["goes_flux"]) <= 0:
                raise ValueError("invalid")
            days.add(acquired.date())
            valid += 1
        except (OSError, EOFError, KeyError, TypeError, ValueError):
            rejected += 1
    return dict(snapshot_days=len(days), valid=valid, rejected=rejected,
                first=str(min(days)) if days else None, last=str(max(days)) if days else None)


def solar(path):
    data = {}
    records = json.loads(Path(path).read_bytes())
    if isinstance(records, dict):
        from .archive import FILES
        if records["hashes"] != FILES or len(records["peaks"]) != 1461:
            raise ValueError("unrecognized archive")
        for i, peak in enumerate(records["peaks"]):
            if peak is not None and not 0 < number(peak) < 1:
                raise ValueError("invalid peak")
            data[date(2022,1,1)+i*DAY] = None if peak is None else int(peak >= 1e-5)
        return data
    for r in records:
        day = date.fromisoformat(r["day"])
        issued = instant(r["available_at"])
        flux = number(r["peak_w_m2"])
        if (day in data or not 0 < flux < 1 or r["complete"] is not True
                or issued.date() <= day or issued > datetime.combine(day+2*DAY, datetime.min.time(), UTC)):
            raise ValueError("invalid, incomplete, late or duplicate GOES day")
        data[day] = int(flux >= 1e-5)
    return data


def rows(cat, exposure):
    a, b, counts = cat
    common = sorted(d for d in exposure if a <= d and d+2*DAY < b)
    if len(common) < 730 or (common[-1]-common[0]).days+1 != len(common):
        raise ValueError(f"need 730 consecutive matched days, found {len(common)} total")
    return [(str(d+2*DAY), int(counts[d]>0), exposure[d], int(counts[d+2*DAY]>0)) for d in common if exposure[d] is not None]


def evaluate(data):
    # Expanding, smoothed Bernoulli models. Both condition on two-day lagged seismicity.
    if len(data)<730:
        raise ValueError("insufficient observed days")
    base, split = defaultdict(Counter), defaultdict(Counter)
    gains, losses, exposed, hits = [], [0., 0.], 0, 0
    for i, (_, quake, flare, y) in enumerate(data):
        x, z = base[quake], split[quake, flare]
        if i == 365 and min(sum(split[q,f].values()) for q in (0,1) for f in (0,1)) < 5:
            raise ValueError("insufficient training support")
        p = (x[1]+1)/(sum(x.values())+2)
        s = (z[1]+20*p)/(sum(z.values())+20)
        if i >= 365:
            l, r = (p-y)**2, (s-y)**2
            losses[0] += l
            losses[1] += r
            gains.append(l-r)
            exposed += flare
            hits += y
        if i:
            _, old_q, old_f, outcome = data[i-1]
            base[old_q][outcome] += 1
            split[old_q, old_f][outcome] += 1
    n = len(gains)
    if min(exposed, n-exposed, hits, n-hits) < 20:
        raise ValueError("insufficient test support")
    rng = random.Random(7301)
    bootstrap = []
    for _ in range(1000):
        sample = []
        while len(sample) < n:
            j = rng.randrange(n)
            sample.extend(gains[(j+k) % n] for k in range(14))
        bootstrap.append(sum(sample[:n])/n)
    bootstrap.sort()
    return dict(test_days=n, first_test=data[365][0], last_test=data[-1][0],
                event_days=hits, exposed_days=exposed, baseline_brier=losses[0]/n,
                solar_brier=losses[1]/n, brier_gain=statistics.mean(gains),
                exploratory_interval=[bootstrap[24], bootstrap[974]],
                interpretation="Experimental retrospective screen only. No alerts or causal inference.")
