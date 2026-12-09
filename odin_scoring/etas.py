"""Temporal ETAS reference model (Ogata 1988), fitted by maximum likelihood.

    lambda(t) = mu + sum_{t_j < t} K exp(alpha (m_j - mc)) (t - t_j + c)^(-p)

for 0 < t - t_j <= tmax. Times are in days. This is Ogata's original
K/(t + c)^p form. With the kernel truncated at tmax (365 days by
default, in both the fit and the forecasts) it is integrable for any
p > 0, so p <= 1 is allowed. Source: Ogata, Y. (1988), JASA 83(401),
9-27, doi:10.1080/01621459.1988.10478560.

Amendment A1 (docs/PREREG_B1_B2.md): the first real-data fit used the
normalised kernel (p - 1) c^(p - 1) (t + c)^(-p) with p > 1; it ended at
the p > 1 bound in all five zones, so the reference was reparameterised
to this form before any information-gain value was read.

Why not the `etas` package (Mizrahi et al., v4.1.0, docs read
2026-12-09)? It is spatio-temporal only (mu per km^2, a spatial kernel
and a region polygon), its forecasts come from catalogue simulations,
and it needs geopandas, pyproj and shapely. Here the forecast unit is a
500 km zone circle and an hour, for which the temporal form is enough.
"""
import math
from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize

LN10 = math.log(10.0)
P_BOUNDS = (0.3, 3.0)


def _G(tau, c, p, tmax):
    """Integral of (s + c)^(-p) over [0, min(tau, tmax)]; tau >= 0."""
    tau = np.asarray(tau, dtype=float)
    if tmax is not None:
        tau = np.minimum(tau, tmax)
    tau = np.maximum(tau, 0.0)
    if abs(p - 1.0) < 1e-9:
        return np.log((tau + c) / c)
    return ((tau + c) ** (1.0 - p) - c ** (1.0 - p)) / (1.0 - p)


@dataclass
class TemporalETAS:
    mu: float
    k: float
    alpha: float
    c: float
    p: float
    mc: float
    tmax_days: float = 365.0
    loglik_value: float = None
    n_fit: int = None
    converged: bool = None

    def _kappa(self, m):
        return self.k * np.exp(self.alpha * (np.asarray(m, float) - self.mc))

    def rate(self, t, hist_t, hist_m):
        """Intensity (events/day) at time t from history strictly before t."""
        ht = np.asarray(hist_t, float)
        hm = np.asarray(hist_m, float)
        sel = ht < t
        if self.tmax_days is not None:
            sel &= (t - ht) <= self.tmax_days
        dt = t - ht[sel]
        return float(self.mu + np.sum(self._kappa(hm[sel]) * (dt + self.c) ** (-self.p)))

    def expected(self, t0, t1, hist_t, hist_m):
        """Expected count in [t0, t1) from history strictly before t0.

        Events inside the interval do not trigger within it (first-order
        approximation, adequate for short bins).
        """
        ht = np.asarray(hist_t, float)
        hm = np.asarray(hist_m, float)
        sel = ht < t0
        if self.tmax_days is not None:
            sel &= (t0 - ht) <= self.tmax_days
        ht, hm = ht[sel], hm[sel]
        trig = self._kappa(hm) * (_G(t1 - ht, self.c, self.p, self.tmax_days)
                                  - _G(t0 - ht, self.c, self.p, self.tmax_days))
        return float(self.mu * (t1 - t0) + np.sum(trig))

    def expected_bins(self, edges, hist_t, hist_m):
        """Expected counts for consecutive bins [edges[i], edges[i+1])."""
        ht = np.asarray(hist_t, float)
        hm = np.asarray(hist_m, float)
        order = np.argsort(ht)
        ht, hm = ht[order], hm[order]
        out = np.empty(len(edges) - 1)
        for i in range(len(edges) - 1):
            out[i] = self.expected(edges[i], edges[i + 1], ht, hm)
        return out

    def loglik(self, t, m, T0, T1):
        theta = np.array([math.log(self.mu), math.log(self.k) if self.k > 0 else -50.0,
                          self.alpha, math.log(self.c), self.p])
        return _loglik(theta, _Prepared(np.asarray(t, float), np.asarray(m, float),
                                        self.mc, T0, T1, self.tmax_days))


def branching_ratio(k, alpha, b, c, p, tmax_days):
    """Expected direct aftershocks per event, GR magnitudes with b-value b:
    K E[exp(alpha (m - mc))] times the kernel integral over [0, tmax]."""
    beta = b * LN10
    if alpha >= beta:
        return math.inf
    if tmax_days is None:
        if p <= 1.0:
            return math.inf
        integral = c ** (1.0 - p) / (p - 1.0)
    else:
        integral = float(_G(tmax_days, c, p, None))
    return k * beta / (beta - alpha) * integral


def aki_b_value(m, mc, delta_m=0.0):
    """Aki (1965) maximum-likelihood b-value with Utsu's bin correction."""
    m = np.asarray(m, float)
    m = m[m >= mc - 1e-9]
    return math.log10(math.e) / (m.mean() - (mc - delta_m / 2.0))


class _Prepared:
    """Pair structure for the likelihood: targets in [T0, T1), any history."""

    def __init__(self, t, m, mc, T0, T1, tmax):
        order = np.argsort(t)
        t, m = t[order], m[order]
        keep = t < T1
        self.t, self.m = t[keep], m[keep]
        self.mc, self.T0, self.T1, self.tmax = mc, T0, T1, tmax
        tgt = np.where(self.t >= T0)[0]
        self.n_targets = len(tgt)
        lo = (np.searchsorted(self.t, self.t[tgt] - tmax, side="left")
              if tmax is not None else np.zeros(len(tgt), dtype=int))
        hi = np.searchsorted(self.t, self.t[tgt], side="left")  # strictly earlier
        counts = np.maximum(hi - lo, 0)
        self.pair_i = np.repeat(np.arange(len(tgt)), counts)
        starts = np.repeat(lo, counts)
        offs = np.arange(counts.sum()) - np.repeat(np.cumsum(counts) - counts, counts)
        self.pair_j = starts + offs
        self.dt = self.t[tgt][self.pair_i] - self.t[self.pair_j]
        self.dm = self.m[self.pair_j] - mc
        # integral terms: every event before T1 is a parent (G truncates)
        self.int_dm = self.m - mc
        self.int_hi = T1 - self.t
        self.int_lo = np.maximum(T0 - self.t, 0.0)


def _loglik(theta, P):
    log_mu, log_k, alpha, log_c, p = theta
    mu, k, c = math.exp(log_mu), math.exp(log_k), math.exp(log_c)
    lam = np.full(P.n_targets, mu)
    np.add.at(lam, P.pair_i, k * np.exp(alpha * P.dm) * (P.dt + c) ** (-p))
    integral = mu * (P.T1 - P.T0) + np.sum(
        k * np.exp(alpha * P.int_dm)
        * (_G(P.int_hi, c, p, P.tmax) - _G(P.int_lo, c, p, P.tmax)))
    return float(np.sum(np.log(lam)) - integral)


def fit(t, m, mc, T0, T1, tmax_days=365.0, starts=None):
    """Maximum-likelihood temporal ETAS on targets in [T0, T1).

    Events before T0 act as triggering history only (auxiliary window).
    """
    t = np.asarray(t, float)
    m = np.asarray(m, float)
    sel = m >= mc - 1e-9
    P = _Prepared(t[sel], m[sel], mc, T0, T1, tmax_days)
    n = P.n_targets
    base = max(n / (T1 - T0), 1e-6)
    if starts is None:
        starts = [
            (math.log(0.5 * base), math.log(0.01), 1.0, math.log(0.01), 1.1),
            (math.log(0.8 * base), math.log(0.003), 1.5, math.log(0.001), 1.0),
            (math.log(0.3 * base), math.log(0.03), 0.6, math.log(0.05), 1.3),
        ]
    bounds = [(math.log(1e-6), math.log(1e4)), (math.log(1e-8), math.log(50.0)),
              (0.0, 3.5), (math.log(1e-6), math.log(2.0)), P_BOUNDS]
    best = None
    for s in starts:
        res = minimize(lambda th: -_loglik(th, P), np.array(s, float),
                       method="L-BFGS-B", bounds=bounds)
        if best is None or res.fun < best.fun:
            best = res
    log_mu, log_k, alpha, log_c, p = best.x
    return TemporalETAS(mu=math.exp(log_mu), k=math.exp(log_k), alpha=float(alpha),
                        c=math.exp(log_c), p=float(p), mc=mc, tmax_days=tmax_days,
                        loglik_value=-float(best.fun), n_fit=n,
                        converged=bool(best.success))


def simulate(mu, k, alpha, c, p, mc, b, T, rng, tmax_days=365.0):
    """Branching simulation of temporal ETAS on [0, T); GR magnitudes.

    Children of an event of magnitude m: Poisson with mean
    K exp(alpha (m - mc)) G(tmax); delays drawn from the truncated kernel.
    """
    beta = b * LN10
    if tmax_days is None:
        if p <= 1.0:
            raise ValueError("an untruncated kernel needs p > 1")
        gtot = c ** (1.0 - p) / (p - 1.0)
    else:
        gtot = float(_G(tmax_days, c, p, None))
    n0 = rng.poisson(mu * T)
    times = list(rng.uniform(0, T, n0))
    mags = list(mc + rng.exponential(1.0 / beta, n0))
    queue = list(range(n0))
    while queue:
        nxt = []
        for i in queue:
            nk = rng.poisson(k * math.exp(alpha * (mags[i] - mc)) * gtot)
            if nk == 0:
                continue
            u = rng.uniform(size=nk) * gtot
            if abs(p - 1.0) < 1e-9:      # invert G(tau) = u
                dt = c * np.exp(u) - c
            else:
                dt = (c ** (1.0 - p) + (1.0 - p) * u) ** (1.0 / (1.0 - p)) - c
            for d in dt:
                tc = times[i] + d
                if tc < T:
                    times.append(tc)
                    mags.append(mc + rng.exponential(1.0 / beta))
                    nxt.append(len(times) - 1)
        queue = nxt
    t = np.array(times)
    mm = np.array(mags)
    order = np.argsort(t)
    return t[order], mm[order]
