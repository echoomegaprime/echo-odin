"""Scoreboard output format: information gain over ETAS replaces the hit
percentage as the headline. Harness output only; the live page is not
changed here (that waits for deploy approval).

Rules carried over from docs/ACCURACY_RESEARCH.md section 9: each row has
its version, target definition, N, hits, misses, false alarms, tau, nu,
gain and p-values; misses are listed by USGS event ID with the same
prominence as hits; published rows are never edited (a re-score is a
new labelled row).
"""
import json

COLUMNS = [
    ("label", "Row"),
    ("period", "Period"),
    ("targets", "Targets"),
    ("ig_vs_etas", "IG/eq vs ETAS (nats)"),
    ("ig_t_p", "t-test p"),
    ("ig_vs_poisson", "IG/eq vs Poisson"),
    ("n_events", "N"),
    ("hits", "Hits"),
    ("misses", "Misses"),
    ("false_alarms", "False alarms"),
    ("tau", "tau"),
    ("nu", "nu"),
    ("gain", "Gain"),
    ("p_molchan", "Molchan p"),
    ("version", "Version"),
]


def row(label, version, period, targets, n_events, hits, misses, false_alarms,
        tau, nu, gain, p_molchan, ig_vs_etas, ig_t_p, ig_vs_poisson,
        hit_ids, miss_ids, **extra):
    r = {"label": label, "version": version, "period": period,
         "targets": targets, "n_events": n_events, "hits": hits,
         "misses": misses, "false_alarms": false_alarms, "tau": tau, "nu": nu,
         "gain": gain, "p_molchan": p_molchan, "ig_vs_etas": ig_vs_etas,
         "ig_t_p": ig_t_p, "ig_vs_poisson": ig_vs_poisson,
         "hit_ids": list(hit_ids), "miss_ids": list(miss_ids)}
    r.update(extra)
    return r


def _fmt(v):
    if v is None:
        return "n/a"
    if isinstance(v, float):
        if v != v:
            return "n/a"
        if v == float("inf"):
            return "inf"
        if v == float("-inf"):
            return "-inf"
        return f"{v:.4g}"
    return str(v)


def render_markdown(rows):
    head = "| " + " | ".join(h for _, h in COLUMNS) + " |"
    sep = "|" + "|".join("---" for _ in COLUMNS) + "|"
    lines = [head, sep]
    for r in rows:
        lines.append("| " + " | ".join(_fmt(r.get(k)) for k, _ in COLUMNS) + " |")
    lines.append("")
    for r in rows:
        lines.append(f"**{r['label']} ({r['period']}, {r['targets']})**")
        lines.append(f"- Hits ({len(r['hit_ids'])}): "
                     + (", ".join(r["hit_ids"]) if r["hit_ids"] else "none"))
        lines.append(f"- Misses ({len(r['miss_ids'])}): "
                     + (", ".join(r["miss_ids"]) if r["miss_ids"] else "none"))
        lines.append("")
    return "\n".join(lines)


def render_json(rows):
    return json.dumps(rows, indent=2, default=str)
