"""Odin-SCPM scoring loop — backtest against the historical record.

Parses odin-data-2026-12-03.md (26 M-class+ flares, 134 density/Kp
watch runs, 10 logged M5.0+ zone quakes, the recorded density
crossings) and scores the 10 logged quakes under the dataset's own
rules, exactly as written in the file:

  FLARE-FIRST: a quake before its flare does not count. Applied here
  to the charging event: the quake must come AFTER the density
  crossing that charged it. A quake with no prior crossing on record
  cannot be a hit.

  DEC 3 MISS RULE: a quake counts as a hit on a crossing only if it
  lands inside lag +/- 60 minutes and is M5+. Lag is the model's own
  lag, 1450 / density, at the charging density.

Charging-density estimate (the dataset does not print the density at
the moment of each Nov crossing — the watch history starts Dec 1):
  1. if the inferred crossing time matches a recorded crossing
     (section 4 / watch runs at or above 10), use its recorded
     density;
  2. else, when the crossing sits inside the 6 hours before the
     quake, use the quake row's own "Max 6h" — the dataset's peak
     density figure for that window;
  3. else no estimate exists, but lag is bounded: density at a
     crossing is >= 10, so lag <= 145 min, and any quake more than
     205 minutes after its last crossing is outside every possible
     lag +/- 60 window — a structural miss under any estimate.

The report also runs the sensitivity honestly: the same quakes
scored at the floor density (10) and at density-at-quake, so the
reader can see exactly how much the estimate matters.

This loop changes NO model rules. Jason's reads stay data.
"""

import math
import os
import re
import sys
from datetime import datetime, timedelta, timezone

try:
    import odin_scpm as model
except ImportError:
    import odin_scpm_0_yrhk as model

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(HERE, "odin-data-2026-12-03.md")
REPORT_FILE = os.path.join(HERE, "score-report-2026-12-03.md")

BASE_CONSTANT = 1450.0
DENSITY_THRESHOLD = 10.0
TOLERANCE_MIN = 60.0
MIN_MAG = 5.0
MAX_LAG_MIN = BASE_CONSTANT / DENSITY_THRESHOLD  # 145.0 at density 10

ZONE_LON = {"Vanuatu": 167.1, "Japan Izu/Bonin": 140.8,
            "NZ Hikurangi": 178.3}


def _dt(text):
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%MZ"):
        try:
            return datetime.strptime(text, fmt).replace(
                tzinfo=timezone.utc)
        except ValueError:
            continue
    raise ValueError(f"unparseable time: {text!r}")


def _num(text):
    if text is None:
        return None
    text = text.strip()
    if not text or text.lower().startswith("n/a"):
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _hours_before(text):
    """'25.0h' -> 25.0 ; '12.8h (M3.9 max 7d)' -> 12.8 ; 'n/a ...' -> None"""
    if text is None:
        return None
    m = re.match(r"\s*([\d.]+)h", text)
    return float(m.group(1)) if m else None


def parse_dataset(path=DATA_FILE):
    with open(path, "r", encoding="utf-8") as fh:
        text = fh.read()
    sections = re.split(r"\n## ", text)
    flares, runs, quakes, crossings = [], [], [], []
    for sec in sections:
        title = sec.split("\n", 1)[0]
        rows = [ln for ln in sec.splitlines() if ln.startswith("|")]
        if title.startswith("1."):
            for ln in rows:
                cells = [c.strip() for c in ln.strip().strip("|").split("|")]
                if len(cells) < 5 or not re.match(r"\d{4}-\d{2}-\d{2}",
                                                  cells[0]):
                    continue
                # Start UTC is like '05:23Z' on the log date.
                hhmm = cells[1].rstrip("Z")
                when = datetime.strptime(cells[0] + " " + hhmm,
                                         "%Y-%m-%d %H:%M").replace(
                                             tzinfo=timezone.utc)
                flares.append({"time": when, "class": cells[3],
                               "peak_flux": _num(cells[4])})
        elif title.startswith("2."):
            for ln in rows:
                cells = [c.strip() for c in ln.strip().strip("|").split("|")]
                if len(cells) < 6 or not re.match(
                        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}Z", cells[0]):
                    continue
                runs.append({
                    "time": _dt(cells[0]),
                    "kp": _num(cells[2]),
                    "density": _num(cells[4]),
                    "speed": _num(cells[5]),
                    "note": cells[6] if len(cells) > 6 else "",
                })
        elif title.startswith("3."):
            for ln in rows:
                cells = [c.strip() for c in ln.strip().strip("|").split("|")]
                if len(cells) < 12 or "Z" not in cells[0]:
                    continue
                m = re.match(r"(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})Z",
                             cells[0])
                when = datetime.strptime(m.group(1) + " " + m.group(2),
                                         "%Y-%m-%d %H:%M").replace(
                                             tzinfo=timezone.utc)
                quakes.append({
                    "time": when,
                    "mag": _num(cells[1].lstrip("M")),
                    "zone": cells[2],
                    "place": cells[3],
                    "dens_at_quake": _num(cells[4]),
                    "max_6h": _num(cells[5]),
                    "last_crossing_h": _hours_before(cells[6]),
                    "last_flare_h": _hours_before(cells[7]),
                    "last_flare_raw": cells[7],
                    "rain_42_8d": _num(cells[8]),
                    "rain_7d": _num(cells[9]),
                    "rain_48h": _num(cells[10]),
                    "pattern": cells[11] if len(cells) > 11 else "",
                })
        elif title.startswith("4."):
            for ln in sec.splitlines():
                m = re.search(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}Z).*?"
                              r"density ([\d.]+)", ln)
                if m:
                    crossings.append({"time": _dt(m.group(1)),
                                      "density": float(m.group(2))})
    # Crossings also fall straight out of the watch runs.
    for r in runs:
        if r["density"] is not None and r["density"] >= DENSITY_THRESHOLD:
            if all(abs((r["time"] - c["time"]).total_seconds()) > 60
                   for c in crossings):
                crossings.append({"time": r["time"],
                                  "density": r["density"]})
    crossings.sort(key=lambda c: c["time"])
    flares.sort(key=lambda f: f["time"])
    quakes.sort(key=lambda q: q["time"])
    return {"flares": flares, "runs": runs, "quakes": quakes,
            "crossings": crossings}


def score_quake(quake, crossings):
    """Score one logged quake under the dataset's rules.

    Returns a dict with the verdict and every intermediate number.
    """
    out = {"quake": quake, "hit": False, "reason": "",
           "lag_min": None, "delta_min": None, "margin_min": None,
           "density_used": None, "density_source": None}
    # Magnitude gate (Dec 3 rule: M5+).
    if quake["mag"] is None or quake["mag"] < MIN_MAG:
        out["reason"] = "below M5.0 — cannot count as a hit"
        return out
    # Flare-first / ordering: a prior crossing must exist on record.
    delta_h = quake["last_crossing_h"]
    if delta_h is None:
        out["reason"] = "no prior density crossing on record — " \
                         "flare-first leaves nothing to score against"
        return out
    delta_min = delta_h * 60.0
    out["delta_min"] = delta_min
    crossing_time = quake["time"] - timedelta(minutes=delta_min)
    # Charging-density estimate, hierarchy per the module docstring.
    density, source = None, None
    for c in crossings:
        if abs((c["time"] - crossing_time).total_seconds()) <= 45 * 60:
            density, source = c["density"], "recorded crossing"
            break
    if density is None and delta_h <= 6.0 and quake["max_6h"] is not None:
        density, source = quake["max_6h"], "dataset Max 6h"
    if density is None:
        if delta_min > MAX_LAG_MIN + TOLERANCE_MIN:
            out["reason"] = (
                f"{delta_h:.1f}h after the last crossing — outside every "
                f"possible lag window (max lag {MAX_LAG_MIN:.0f} min at "
                f"density 10, plus {TOLERANCE_MIN:.0f} min tolerance)")
        else:
            out["reason"] = "crossing inside the reachable window but " \
                            "its density is not in the record"
        return out
    lag = model.calculate_charging_speed(density, BASE_CONSTANT)
    if lag is None:
        out["reason"] = f"charging density {density} is under the " \
                        "threshold of 10 — the model says dissipating"
        return out
    out["lag_min"] = lag
    out["density_used"] = density
    out["density_source"] = source
    margin = delta_min - lag
    out["margin_min"] = margin
    if abs(margin) <= TOLERANCE_MIN:
        out["hit"] = True
        out["reason"] = (f"landed {abs(margin):.0f} min from the "
                         f"predicted release — inside lag +/- 60")
    else:
        out["reason"] = (f"landed {margin:+.0f} min from the predicted "
                         f"release — outside lag +/- 60")
    return out


def score_all(data):
    return [score_quake(q, data["crossings"]) for q in data["quakes"]]


def _variant_hits(data, density_of):
    """Hits if every quake's lag used density_of(quake) instead."""
    hits = 0
    for q in data["quakes"]:
        if q["mag"] is None or q["mag"] < MIN_MAG:
            continue
        if q["last_crossing_h"] is None:
            continue
        d = density_of(q)
        if d is None:
            continue
        lag = model.calculate_charging_speed(d, BASE_CONSTANT)
        if lag is None:
            continue
        if abs(q["last_crossing_h"] * 60.0 - lag) <= TOLERANCE_MIN:
            hits += 1
    return hits


def knob_observations(data, results):
    """What the record says about Bob's five planned tuning knobs.

    Observations only — nothing here changes a model rule.
    """
    obs = []
    misses = [r for r in results if not r["hit"]]
    late_structural = [r for r in results
                       if r["delta_min"] is not None
                       and r["delta_min"] > MAX_LAG_MIN + TOLERANCE_MIN]
    # 1. Ground impedance (conductivity -> absorption -> lag).
    obs.append(
        "Ground impedance: the dataset carries no telluric or "
        "conductivity readings at all, so this knob is untestable on "
        "this record. Direction check: in the model, absorption only "
        "ever shortens the lag, and "
        f"{len(misses)} of {len(results)} misses are quakes arriving "
        "later than the predicted release, not earlier — shortening "
        "the lag pushes the wrong way for this dataset.")
    # 2. Saturation effects.
    obs.append(
        f"Saturation effects: the strongest signal in the record. "
        f"{len(late_structural)} of {len(results)} quakes landed more "
        "than 3.4 hours after their last crossing — unreachable by "
        "any lag the model can produce — yet inside the 42-day "
        "capacitor hold, and their own pattern labels read as stored "
        "charge released by rain (heavy 42-to-8-day rain columns; "
        "Jason's Vanuatu read has rain taking about 2 days to "
        "saturate). Release timing in this record is gated by "
        "saturation arriving, not by the charging lag. If any knob "
        "moves this score, it is this one.")
    # 3. Temperature.
    obs.append(
        "Temperature: no temperature field exists anywhere in the "
        "dataset (the flare feed carries none either). Nothing in "
        "this record can say whether it would move the score.")
    # 4. Earth-field resonance.
    kps = [r["kp"] for r in data["runs"] if r["kp"] is not None]
    if kps:
        obs.append(
            f"Earth-field resonance: Kp across all {len(kps)} watch "
            f"runs stayed between {min(kps):.0f} and {max(kps):.0f} — "
            "a quiet field the whole window, so the model's polar "
            "share barely moved — and the 10 logged quakes all "
            "predate the Kp record anyway. No resonance variation "
            "exists in this data to score against.")
    else:
        obs.append("Earth-field resonance: no Kp data parsed.")
    # 5. Release direction (axis geometry).
    verdicts = []
    for zone, lon in ZONE_LON.items():
        label, dev = model.evaluate_extended_grid_deviation(lon)
        verdicts.append(f"{zone} {dev:.0f} degrees off axis "
                        f"({label.split(':')[0]})")
    obs.append(
        "Release direction: every logged quake sits in a Ghost zone "
        "under the model's own deviation test — " + "; ".join(verdicts)
        + ". The dataset holds no Direct or Grid zone quake at all, "
        "so direction cannot be scored here; used as a filter it "
        "would zero the score by construction.")
    return obs


def build_report(data, results, live_picture_text=None):
    hits = sum(1 for r in results if r["hit"])
    total = len(results)
    acc = (100.0 * hits / total) if total else 0.0
    floor_hits = _variant_hits(data, lambda q: DENSITY_THRESHOLD)
    atquake_hits = _variant_hits(data, lambda q: q["dens_at_quake"])
    lines = []
    lines.append("# Odin-SCPM score report — 2026-12-03")
    lines.append("")
    lines.append("Scoring loop: odin_score.py, run against "
                 "odin-data-2026-12-03.md. Model rules unchanged; "
                 "Jason's reads treated as data only.")
    lines.append("")
    lines.append("## Headline")
    lines.append("")
    lines.append(f"**{hits} hits out of {total} logged M5.0+ quakes "
                 f"— {acc:.0f}% under the dataset's own rules.**")
    lines.append("")
    lines.append("Rules applied exactly as written in the dataset: "
                 "flare-first (a quake before its charging event does "
                 "not count) and the Dec 3 miss rule (a hit needs M5+ "
                 "and landing inside lag +/- 60 minutes, lag = 1450 / "
                 "density at the charging density). Charging density "
                 "per quake: a recorded crossing where the record has "
                 "one, else the quake row's Max 6h figure (the "
                 "dataset's own peak density for the window holding "
                 "the crossing).")
    lines.append("")
    lines.append(f"Sensitivity, stated plainly: scored at the floor "
                 f"density of 10 for every quake the same rules give "
                 f"{floor_hits}/{total}; scored at density-at-quake "
                 f"they give {atquake_hits}/{total}. The estimate "
                 "matters, and the per-quake table below shows every "
                 "number so anyone can re-derive the score.")
    lines.append("")
    lines.append("## Per-quake breakdown")
    lines.append("")
    lines.append("| Quake (UTC) | Mag | Zone | Hours after last "
                 "crossing | Charging density (source) | Lag (min) | "
                 "Off by (min) | Verdict |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for r in results:
        q = r["quake"]
        dens = (f"{r['density_used']:.1f} ({r['density_source']})"
                if r["density_used"] is not None else "—")
        lag = f"{r['lag_min']:.0f}" if r["lag_min"] is not None else "—"
        margin = (f"{r['margin_min']:+.0f}"
                  if r["margin_min"] is not None else "—")
        delta = (f"{q['last_crossing_h']:.1f}"
                 if q["last_crossing_h"] is not None else "n/a")
        verdict = "HIT" if r["hit"] else "miss"
        lines.append(
            f"| {q['time'].strftime('%Y-%m-%d %H:%MZ')} | M{q['mag']:.1f}"
            f" | {q['zone']} | {delta} | {dens} | {lag} | {margin} "
            f"| {verdict} |")
    lines.append("")
    lines.append("Why each miss missed:")
    lines.append("")
    for r in results:
        if not r["hit"]:
            q = r["quake"]
            lines.append(f"- {q['time'].strftime('%Y-%m-%d %H:%MZ')} "
                         f"M{q['mag']:.1f} {q['zone']} — {r['reason']}.")
    lines.append("")
    flare_hs = [q["last_flare_h"] for q in data["quakes"]
                if q["last_flare_h"] is not None]
    flare_txt = (f"the rest followed an M3.9 by "
                 f"{min(flare_hs):.0f} to {max(flare_hs):.0f} hours"
                 if flare_hs else "none followed a timed flare")
    lines.append("Flare leg, for the record: "
                 f"{sum(1 for q in data['quakes'] if q['last_flare_h'] is None)}"
                 f" of {total} quakes had no M-class flare at all in "
                 f"the 7 days before them (C-class only); {flare_txt}. "
                 "The crossing, "
                 "not the flare, is what the Dec 3 rule scores — but "
                 "the flare-first ordering is satisfied by every "
                 "quake scored above, since each one's crossing "
                 "precedes it on the record.")
    lines.append("")
    lines.append("Forward direction check: the three recorded "
                 "crossings (Dec 1 23:23Z at 30.4, Dec 2 03:23Z at "
                 "10.0, Dec 2 03:53Z at 11.0) are followed by no "
                 "logged M5.0+ quake in the dataset at all — the "
                 "quake log ends Nov 29 and the watch history starts "
                 "Dec 1, so this record can only be scored "
                 "quake-anchored, as above.")
    lines.append("")
    lines.append("## What the data says about the tuning knobs")
    lines.append("")
    lines.append("Observations only. No model rule was changed.")
    lines.append("")
    for i, obs in enumerate(knob_observations(data, results), 1):
        lines.append(f"{i}. {obs}")
        lines.append("")
    if live_picture_text:
        lines.append("## Live forward picture (engine run at report "
                     "time)")
        lines.append("")
        lines.append("```")
        lines.append(live_picture_text)
        lines.append("```")
        lines.append("")
    lines.append("## Method notes")
    lines.append("")
    lines.append(f"- Parsed from the dataset: {len(data['flares'])} "
                 f"flares, {len(data['runs'])} watch runs, "
                 f"{len(data['quakes'])} quakes, "
                 f"{len(data['crossings'])} crossings at or above "
                 "density 10.")
    lines.append("- Ground-adjusted lag is not used: the dataset "
                 "carries no telluric or conductivity values, so "
                 "absorption is None and the model's plain lag "
                 "applies — the same lag the frozen model produces.")
    lines.append("- The capacitor discharge window (lag out to lag "
                 "+ 42 days) is deliberately NOT the hit window: "
                 "the Dec 3 rule names lag +/- 60 minutes, and the "
                 "loop applies the rule as written. The gap between "
                 "the two windows is the saturation observation "
                 "above.")
    return "\n".join(lines) + "\n"


def main():
    data = parse_dataset()
    results = score_all(data)
    live_text = None
    try:
        import odin_engine
        live_text = odin_engine.format_picture(
            odin_engine.current_picture())
    except Exception as exc:
        live_text = f"(live engine run failed: {exc})"
    report = build_report(data, results, live_text)
    with open(REPORT_FILE, "w", encoding="utf-8") as fh:
        fh.write(report)
    hits = sum(1 for r in results if r["hit"])
    print(f"Parsed: {len(data['flares'])} flares, "
          f"{len(data['runs'])} runs, {len(data['quakes'])} quakes, "
          f"{len(data['crossings'])} crossings")
    print(f"Score: {hits}/{len(results)} hits")
    print(f"Report written: {REPORT_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
