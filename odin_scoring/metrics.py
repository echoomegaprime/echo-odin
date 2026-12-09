"""Scoring metrics: Molchan points and curves, binomial p-values,
Bernoulli log-likelihood, Rhoades information gain per earthquake.

- Molchan, G. M. (1990), PEPI 61, 84-98, doi:10.1016/0031-9201(90)90097-H.
- Zechar, J. D. and Jordan, T. H. (2008), GJI 172, 715-724,
  doi:10.1111/j.1365-246X.2007.03676.x: alarm fraction measured against
  a reference model's rate; one-sided binomial test.
- Rhoades, D. A. et al. (2011), Acta Geophysica 59(4), 728-747,
  doi:10.2478/s11600-011-0013-5: information gain per earthquake
  I = (1/N) sum_i ln(lam_A,i / lam_B,i) - (N_A - N_B) / N and the
  paired t-test on the per-event terms.
"""
import math

import numpy as np
from scipy import stats


def alarm_fraction(coverage, ref_expected):
    """Rate-weighted alarm fraction tau = sum(f * ref) / sum(ref)."""
    f = np.asarray(coverage, float)
    r = np.asarray(ref_expected, float)
    tot = r.sum()
    return float((f * r).sum() / tot) if tot > 0 else 0.0


def molchan_point(hits, n_events, tau):
    """Miss rate, probability gain and one-sided binomial p-value."""
    if n_events == 0:
        return {"hits": hits, "n": 0, "tau": tau, "nu": None, "gain": None,
                "p_value": None}
    nu = 1.0 - hits / n_events
    gain = (hits / n_events) / tau if tau > 0 else (math.inf if hits else 0.0)
    if hits == 0:
        p = 1.0
    elif tau <= 0:
        p = 0.0
    else:
        p = float(stats.binom.sf(hits - 1, n_events, tau))
    return {"hits": hits, "n": n_events, "tau": tau, "nu": nu, "gain": gain,
            "p_value": p}


def molchan_curve(score, ref_expected, event_bins):
    """Molchan trajectory from a per-bin score.

    Bins are alarmed in descending score; ties enter together.
    Returns (tau, nu) arrays starting at (0, 1) and ending at (1, 0)
    (when every event bin has a finite score).
    """
    score = np.asarray(score, float)
    ref = np.asarray(ref_expected, float)
    ev = np.zeros(len(score))
    for b in event_bins:
        ev[b] += 1
    n = ev.sum()
    tot = ref.sum()
    tau, nu = [0.0], [1.0]
    levels = np.unique(score)[::-1]
    cum_r, cum_e = 0.0, 0.0
    for lv in levels:
        sel = score == lv
        cum_r += ref[sel].sum()
        cum_e += ev[sel].sum()
        tau.append(cum_r / tot if tot > 0 else 0.0)
        nu.append(1.0 - cum_e / n if n > 0 else 0.0)
    return np.array(tau), np.array(nu)


def bernoulli_loglik(p, y):
    p = np.clip(np.asarray(p, float), 1e-300, 1.0)
    y = np.asarray(y, int)
    q = np.clip(1.0 - p, 1e-300, 1.0)
    return float(np.sum(np.where(y > 0, np.log(p), np.log(q))))


def rhoades_ig(log_ratio_at_events, expected_a, expected_b):
    """Information gain per earthquake of A over B, with paired t-test.

    log_ratio_at_events: ln(lam_A / lam_B) at each target earthquake.
    expected_a/b: total expected numbers of A and B over the test.
    """
    x = np.asarray(log_ratio_at_events, float)
    n = len(x)
    if n == 0:
        return {"n": 0, "ig_per_eq": None, "t_stat": None, "p_two_sided": None,
                "p_one_sided": None, "ci95": None}
    terms = x - (expected_a - expected_b) / n
    ig = float(terms.mean())
    if n < 2 or np.allclose(terms, terms[0]):
        return {"n": n, "ig_per_eq": ig, "t_stat": None, "p_two_sided": None,
                "p_one_sided": None, "ci95": None}
    s = terms.std(ddof=1)
    t = ig / (s / math.sqrt(n))
    half = stats.t.ppf(0.975, n - 1) * s / math.sqrt(n)
    return {"n": n, "ig_per_eq": ig, "t_stat": float(t),
            "p_two_sided": float(2 * stats.t.sf(abs(t), n - 1)),
            "p_one_sided": float(stats.t.sf(t, n - 1)),
            "ci95": (ig - half, ig + half)}


def oracle_gain(hits, expected_in_alarm):
    """Maximum-likelihood rate multiplier inside alarms: G* = h / E_alarm."""
    if expected_in_alarm <= 0:
        return None
    return hits / expected_in_alarm


def reliability_table(p, y, edges):
    p = np.asarray(p, float)
    y = np.asarray(y, int)
    rows = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        sel = (p >= lo) & ((p < hi) if hi < edges[-1] else (p <= hi))
        k = int(sel.sum())
        rows.append({"bin": (lo, hi), "n": k,
                     "mean_forecast": float(p[sel].mean()) if k else None,
                     "observed": int((y[sel] > 0).sum()),
                     "observed_rate": float((y[sel] > 0).mean()) if k else None,
                     "expected": float(p[sel].sum())})
    return rows
