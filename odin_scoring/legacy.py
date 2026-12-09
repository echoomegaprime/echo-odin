"""Old-rule regression: reproduce the existing counts exactly.

- Jason's dataset under odin_score.py (the Dec 3 rule): 2 hits of 10.
- The live ledger snapshot as written by the live odin_usgs.match_ledger.
"""
import json
from collections import Counter
from datetime import datetime, timezone

import odin_score

UTC = timezone.utc


def dataset_score(path):
    data = odin_score.parse_dataset(path)
    results = odin_score.score_all(data)
    hits = [r for r in results if r["hit"]]
    return {"n": len(results), "hits": len(hits),
            "hit_quakes": [r["quake"] for r in hits], "results": results,
            "data": data}


def read_ledger(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(l) for l in fh if l.strip()]


def ledger_counts(path):
    rows = read_ledger(path)
    out = Counter(r["outcome"] for r in rows)
    return {"rows": len(rows), "outcomes": dict(sorted(out.items())),
            "hit_ids": [r["quake_id"] for r in rows if r["outcome"] == "hit"]}


def _t(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(UTC)


def prospective_check(row):
    """Was the quake still in the future when the ledger judged it?

    The live ledger judges each newly seen quake against the picture of
    the tick that first saw it, and anchors the window on the flare
    maximum time. A quake that happened before that tick was not
    predicted by the reading that opened the window.
    """
    q = _t(row["time_utc"])
    rec = _t(row["recorded_utc"])
    return {"quake_after_record": q > rec,
            "quake_minus_record_min": (q - rec).total_seconds() / 60.0,
            "window_start": row.get("window_start_utc"),
            "window_end": row.get("window_end_utc")}
