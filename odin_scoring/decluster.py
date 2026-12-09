"""Gardner & Knopoff (1974) window declustering.

Source: Gardner, J. K. and Knopoff, L. (1974), BSSA 64(5), 1363-1367,
doi:10.1785/BSSA0640051363. Window sizes as given by van Stiphout,
Zhuang and Marsan (2012), "Seismicity declustering", CORSSA,
doi:10.5078/corssa-52382934, equation 1:

    d = 10^(0.1238 M + 0.983) km
    t = 10^(0.032 M + 2.7389) days  if M >= 6.5
        10^(0.5409 M - 0.547) days  otherwise

CORSSA section 5.1: "Foreshocks are treated in the same way as
aftershocks, i.e., if the largest earthquake occurs later in the
sequence, the foreshock is treated as an aftershock." This is the
largest-first form: events are taken in descending magnitude; each
event not yet assigned becomes a mainshock and every unassigned event
inside its space-time window, before or after it, becomes dependent.
"""
import numpy as np

EARTH_RADIUS_KM = 6371.0


def gk_window(m):
    """(distance km, duration days) for magnitude m."""
    d = 10 ** (0.1238 * m + 0.983)
    if m >= 6.5:
        t = 10 ** (0.032 * m + 2.7389)
    else:
        t = 10 ** (0.5409 * m - 0.547)
    return d, t


def _dist_km(lat0, lon0, lats, lons):
    p0 = np.radians(lat0)
    p = np.radians(lats)
    dl = np.radians(lons - lon0)
    a = np.sin((p - p0) / 2) ** 2 + np.cos(p0) * np.cos(p) * np.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.minimum(1.0, np.sqrt(a)))


def gardner_knopoff(times_days, lats, lons, mags):
    """Boolean mask: True for mainshocks (independent events)."""
    t = np.asarray(times_days, dtype=float)
    la = np.asarray(lats, dtype=float)
    lo = np.asarray(lons, dtype=float)
    m = np.asarray(mags, dtype=float)
    n = len(t)
    main = np.zeros(n, dtype=bool)
    assigned = np.zeros(n, dtype=bool)
    order = np.lexsort((t, -m))  # descending magnitude, then earlier first
    for i in order:
        if assigned[i]:
            continue
        main[i] = True
        assigned[i] = True
        dkm, ddays = gk_window(m[i])
        cand = np.where(~assigned & (np.abs(t - t[i]) <= ddays))[0]
        if len(cand):
            near = _dist_km(la[i], lo[i], la[cand], lo[cand]) <= dkm
            assigned[cand[near]] = True
    return main
