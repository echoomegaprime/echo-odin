"""Output helpers: JSON sanitising, CSV and a hand-drawn Molchan SVG."""
import csv
import json
import math

import numpy as np
from scipy import stats


def clean(o):
    """Make results JSON-safe; drop per-bin arrays."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()
                if k not in ("lam", "f", "y", "in_alarm")}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, np.ndarray):
        return [clean(v) for v in o.tolist()]
    if isinstance(o, (np.floating,)):
        o = float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        if math.isnan(o):
            return None
        if math.isinf(o):
            return "inf" if o > 0 else "-inf"
        return o
    if hasattr(o, "isoformat"):
        return o.isoformat()
    return o


def write_json(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(clean(obj), fh, indent=2)
        fh.write("\n")


def write_csv(path, rows):
    if not rows:
        return
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()})


def critical_nu(n, alpha=0.05, steps=200):
    """Molchan diagram critical line: below it, hits are significant at alpha."""
    pts = []
    for i in range(1, steps + 1):
        tau = i / steps
        h = next((k for k in range(0, n + 1) if stats.binom.sf(k - 1, n, tau) <= alpha), None)
        pts.append((tau, 1 - h / n if h is not None else 0.0))
    return pts


def molchan_svg(path, title, points, curves, n_events, size=420):
    """points: [(label, tau, nu, colour)]; curves: [(label, taus, nus, colour)]."""
    pad = 50
    w = size - 2 * pad

    def xy(tau, nu):
        return pad + tau * w, pad + (1 - nu) * w

    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{size + 230}" height="{size}" '
         f'font-family="sans-serif" font-size="11">',
         f'<rect width="100%" height="100%" fill="white"/>',
         f'<text x="{pad}" y="20" font-size="13">{title}</text>',
         f'<rect x="{pad}" y="{pad}" width="{w}" height="{w}" fill="none" stroke="#333"/>']
    x0, y0 = xy(0, 1)
    x1, y1 = xy(1, 0)
    s.append(f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{y1}" stroke="#999" stroke-dasharray="4 3"/>')
    if n_events:
        crit = critical_nu(n_events)
        d = " ".join(f"{'M' if i == 0 else 'L'}{xy(t, v)[0]:.1f},{xy(t, v)[1]:.1f}"
                     for i, (t, v) in enumerate(crit))
        s.append(f'<path d="{d}" fill="none" stroke="#c88" stroke-width="1"/>')
    for i in range(0, 11, 2):
        v = i / 10
        xa, ya = xy(v, 0)
        s.append(f'<text x="{xa - 8:.1f}" y="{pad + w + 15}">{v:.1f}</text>')
        xb, yb = xy(0, v)
        s.append(f'<text x="{pad - 28}" y="{yb + 4:.1f}">{v:.1f}</text>')
    s.append(f'<text x="{pad + w / 2 - 70}" y="{pad + w + 32}">alarm fraction tau (rate-weighted)</text>')
    s.append(f'<text x="12" y="{pad + w / 2}" transform="rotate(-90 12 {pad + w / 2})">miss rate nu</text>')
    ly = pad
    for label, taus, nus, col in curves:
        d = " ".join(f"{'M' if i == 0 else 'L'}{xy(t, v)[0]:.1f},{xy(t, v)[1]:.1f}"
                     for i, (t, v) in enumerate(zip(taus, nus)))
        s.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="1.5"/>')
        s.append(f'<line x1="{size - 30}" y1="{ly}" x2="{size - 10}" y2="{ly}" stroke="{col}" stroke-width="2"/>')
        s.append(f'<text x="{size - 5}" y="{ly + 4}">{label}</text>')
        ly += 18
    for label, tau, nu, col in points:
        if tau is None or nu is None:
            continue
        x, y = xy(tau, nu)
        s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{col}"/>')
        s.append(f'<circle cx="{size - 20}" cy="{ly}" r="5" fill="{col}"/>')
        s.append(f'<text x="{size - 5}" y="{ly + 4}">{label} (tau {tau:.3g}, nu {nu:.3g})</text>')
        ly += 18
    s.append(f'<line x1="{size - 30}" y1="{ly}" x2="{size - 10}" y2="{ly}" stroke="#999" stroke-dasharray="4 3"/>')
    s.append(f'<text x="{size - 5}" y="{ly + 4}">no skill (nu = 1 - tau)</text>')
    ly += 18
    s.append(f'<line x1="{size - 30}" y1="{ly}" x2="{size - 10}" y2="{ly}" stroke="#c88"/>')
    s.append(f'<text x="{size - 5}" y="{ly + 4}">binomial p = 0.05 line, N = {n_events}</text>')
    s.append("</svg>")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(s) + "\n")
