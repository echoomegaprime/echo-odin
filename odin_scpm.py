# Odin SCPM — Solar-Capacitor Projection Model
# Credits: Jason — Coding Innovator and Designer (author of the original
# model and the theory it implements). Echo — Builder and Finisher
# (built out and finished the program around Jason's model).
# See CREDITS.md.

import math
import os
from datetime import datetime

# ---- ODIN-SCPM FIXED BUILD (2026-12-03) ----
# Derived from Jason's original odin_scpm_0_yrhk.py, which stays frozen
# and untouched. This file carries Lyra's core fixes only:
#   1. ground_adjusted_lag now passes its base_constant through to
#      calculate_charging_speed (the tuning knob was dead on the
#      ground path).
#   2. Verdicts are built from machine step codes (DIRECT / GRID /
#      GHOST), never parsed back out of label strings. A ground
#      adjustment moves the release call, but the label says so
#      plainly and never borrows the geometry's wording: a Direct
#      verdict fires only when the deviation actually earns it
#      (<= 1.2 degrees), and a ground upgrade out of Ghost is
#      labelled a ground-adjusted Grid call, not a geometric Grid
#      match.
#   3. Thor is a SEPARATE axis with its own corridor and verdicts.
#      Its meridian was held unset until Bob named the point; Bob
#      pinned it 2026-12-04: thor_axis_meridian = +29.5, with the
#      Odin-Thor junction at the mountain in Antarctica at the
#      magnetic point, lat -78.0, lon 110.0. (The junction
#      coordinates live on the God's-eye map, not in this model —
#      verdicts need only the meridian.) Thor verdicts now compute
#      off +29.5 with the same geometry gating as Odin off -120.5.
#      Passing thor_axis_meridian=None explicitly still holds the
#      Thor slot empty.
#   4. Wet release keeps its cliff at the saturation threshold
#      (Bob's ruling: the ground acts like a dry capacitor, instant
#      drop-off when the circuit completes). Below the threshold the
#      leak is now graded: wet_leak_rate gives the fraction of
#      stored charge leaking per hour, rising with saturation.
# Every other rule — thresholds, lag math, 42-day storage, polar
# absorption, flare charge in M1.0 units — is unchanged from v1.

def calculate_charging_speed(solar_density, base_constant=1450):
    # Threshold 28.4 -> 10: Jason's call 2026-12-01 ("lets see what happens").
    if solar_density < 10:
        return None
    time_lag = base_constant / solar_density
    return time_lag

def evaluate_extended_grid_deviation(longitude, odin_axis_meridian=-120.5):
    deviation = abs(longitude - odin_axis_meridian)
    if deviation > 180:
        deviation = 360 - deviation
    if deviation <= 1.2:
        return f"Direct Match: Core Odin Axis Corridor (Deviation: {deviation:.2f}°)", deviation
    elif deviation <= 10.0:
        return f"Grid Match: Within 10-Degree Geometric Limit (Deviation: {deviation:.2f}°)", deviation
    else:
        return f"Ghost Deviation: External to Axis Node (Deviation: {deviation:.2f}°)", deviation

def calculate_antipodal_pair(latitude, longitude):
    antipodal_lat = -latitude
    if longitude <= 0:
        antipodal_lon = longitude + 180.0
    else:
        antipodal_lon = longitude - 180.0
    return antipodal_lat, antipodal_lon

# ---- VERDICT STEP CODES (2026-12-03 fix) ----
# Verdicts are decided as codes first; labels are generated FROM the
# codes, never parsed back out of label text. DIRECT is geometry-
# gated: it fires only when the deviation itself is <= 1.2 degrees.
# A ground adjustment can move the call one step, but it can never
# manufacture a Direct the numbers have not earned.

DIRECT = "DIRECT"
GRID = "GRID"
GHOST = "GHOST"

_STEP_ORDER = [DIRECT, GRID, GHOST]
_STEP_NAMES = {DIRECT: "Direct", GRID: "Grid", GHOST: "Ghost"}
_STEP_LABELS = {
    DIRECT: "Direct Match: Core Odin Axis Corridor (Deviation: {dev:.2f}°)",
    GRID: "Grid Match: Within 10-Degree Geometric Limit (Deviation: {dev:.2f}°)",
    GHOST: "Ghost Deviation: External to Axis Node (Deviation: {dev:.2f}°)",
}

def geometric_verdict_code(deviation):
    """The verdict the geometry alone earns, by deviation in degrees."""
    if deviation <= 1.2:
        return DIRECT
    if deviation <= 10.0:
        return GRID
    return GHOST

def verdict_codes(longitude, absorption, axis_meridian=-120.5):
    """(geometric_code, adjusted_code, deviation) for one axis.

    The geometric code is what the deviation earns on its own. The
    adjusted code applies the ground step (absorption >= 1.0 upgrades
    one step, < 0.25 downgrades one step), with one discipline rule:
    the adjusted code can be DIRECT only if the geometric code is
    DIRECT — ground can support a call, it cannot invent a corridor.
    absorption None = no adjustment.
    """
    deviation = abs(longitude - axis_meridian)
    if deviation > 180:
        deviation = 360 - deviation
    geo = geometric_verdict_code(deviation)
    if absorption is None:
        return geo, geo, deviation
    step = _STEP_ORDER.index(geo)
    if absorption >= 1.0:
        step = max(0, step - 1)
    elif absorption < 0.25:
        step = min(2, step + 1)
    adjusted = _STEP_ORDER[step]
    if adjusted == DIRECT and geo != DIRECT:
        adjusted = GRID
    return geo, adjusted, deviation

def _verdict_label(geo_code, adjusted_code, deviation):
    """Label generated from codes. When ground moved the call, the
    label says exactly that and keeps the geometric verdict visible —
    it never restates the geometry's corridor claim for a step the
    deviation did not earn."""
    if adjusted_code == geo_code:
        return _STEP_LABELS[geo_code].format(dev=deviation)
    return (
        f"{_STEP_NAMES[adjusted_code]} call (ground-adjusted from "
        f"{_STEP_NAMES[geo_code]}): geometric deviation {deviation:.2f}° "
        f"stands — ground absorption moved the release call only."
    )

def axis_verdicts(longitude, absorption=None,
                  odin_axis_meridian=-120.5, thor_axis_meridian=29.5):
    """Verdicts for BOTH axes, kept separate, each with its own
    corridor. Returns {"odin": {...}, "thor": {...} or None}.
    Thor's meridian is pinned at +29.5 (Bob, 2026-12-04); the thor
    entry is None only when None is passed explicitly."""
    def _one(axis_meridian):
        geo, adjusted, deviation = verdict_codes(
            longitude, absorption, axis_meridian)
        return {
            "geometric_code": geo,
            "adjusted_code": adjusted,
            "deviation": deviation,
            "label": _verdict_label(geo, adjusted, deviation),
        }
    return {
        "odin": _one(odin_axis_meridian),
        "thor": None if thor_axis_meridian is None else _one(thor_axis_meridian),
    }

# ---- GROUND EXTENSION (2026-11-25) ----
# Jason: add BOTH ground inputs — telluric current strength at the nearest
# station AND conductivity under the target. First-pass scaling only;
# Jason corrects the numbers. Original v1 functions above untouched.
# Theory in his words: ground affects absorption and effect.

def ground_absorption(telluric_mV_per_km, conductivity_S_per_m,
                      telluric_ref=1.5, conductivity_ref=0.01):
    """Dimensionless absorption score from the two ground inputs.

    telluric_mV_per_km: earth-current strength at the nearest station.
    conductivity_S_per_m: ground conductivity under the target.
    Refs are quiet-day typical values; score 1.0 = typical ground.
    telluric_ref 1.5 mV/km is the measured CONUS median of the SWPC
    Empirical EMTF 3D geoelectric field on quiet days (1.83 and 1.11
    mV/km, 2026-12-08/09); it was 100 mV/km, 30-100x the measured
    quiet range of 1-6 mV/km (finding F7, docs/ACCURACY_RESEARCH.md).
    Higher score = ground absorbs more charge.
    """
    if telluric_mV_per_km is None or conductivity_S_per_m is None:
        return None
    return (telluric_mV_per_km / telluric_ref) * (conductivity_S_per_m / conductivity_ref)


def ground_adjusted_lag(solar_density, absorption, base_constant=1450):
    """Charging lag with ground absorption applied.

    Stronger absorption charges faster, so the lag shortens.
    absorption None (no ground data) = plain v1 lag.
    FIX (2026-12-03): base_constant is passed through to
    calculate_charging_speed — in v1 it was silently dropped, so
    tuning the constant changed nothing on the ground path.
    """
    lag = calculate_charging_speed(solar_density, base_constant)
    if lag is None:
        return None
    if absorption is None:
        return lag
    return lag / (1.0 + absorption)


def ground_adjusted_verdict(longitude, absorption, odin_axis_meridian=-120.5):
    """Where-verdict with ground effect applied.

    absorption >= 1.0 upgrades one step (Ghost -> Grid, Grid -> Direct).
    absorption < 0.25 downgrades one step (Direct -> Grid, Grid -> Ghost).
    absorption None = plain v1 verdict.
    FIX (2026-12-03): the step is decided by verdict_codes, not by
    parsing label strings, and DIRECT is geometry-gated — a ground
    upgrade cannot label a far-off-axis zone a corridor match. When
    ground moves the call, the label says so and shows the geometric
    deviation it stands on. The third parameter is simply the axis
    meridian, so the same function serves the Thor axis once its
    meridian is named.
    """
    geo, adjusted, deviation = verdict_codes(
        longitude, absorption, odin_axis_meridian)
    return _verdict_label(geo, adjusted, deviation), deviation


# ---- CAPACITOR STORAGE (2026-11-25) ----
# Jason: the ground acts as dry capacitors, storing charge for up to
# 6 weeks during dry season. First-pass scaling only; Jason corrects
# the numbers. Original v1 functions and ground extension above untouched.
# Theory in his words: quakes charged for time then seemingly random
# are not random — the charge was stored, then discharged.
# Release: see WET RELEASE (2026-11-27) below — dry holds, wet connects,
# saturation releases.

def capacitor_hold_days(conductivity_S_per_m,
                        conductivity_ref=0.01, max_hold_days=42.0):
    """How long dry ground can store charge, in days.

    Dry ground = low conductivity = long hold, capped at 42 days
    (6 weeks, dry season). Wetter ground leaks faster, so the hold
    shortens in proportion to conductivity over the reference.
    conductivity None (no ground data) = None.
    """
    if conductivity_S_per_m is None or conductivity_S_per_m <= 0:
        return None
    return min(max_hold_days,
               max_hold_days * (conductivity_ref / conductivity_S_per_m))


def capacitor_discharge_window(lag_minutes, hold_days):
    """When a stored charge can discharge, in minutes after charging starts.

    Earliest = the charging lag; latest = lag + hold time.
    A quake anywhere inside this window was charged, not random.
    lag None (dissipating) or hold None = None.
    """
    if lag_minutes is None or hold_days is None:
        return None
    return (lag_minutes, lag_minutes + hold_days * 1440.0)


def charge_still_stored(elapsed_minutes, hold_days):
    """Is banked charge still in the ground this long after charging?

    True while elapsed time is inside the hold window, else False.
    hold None (no ground data) = None.
    """
    if hold_days is None:
        return None
    return elapsed_minutes <= hold_days * 1440.0


# ---- WET RELEASE (2026-11-27) ----
# Jason: the ground being dry would hold the charge, the wet layer
# would be the connection, so as the ground gets more saturated
# that's how it releases the charge. Graded by wetness: only a
# little wet, the charge leaks off slow — small tremors. Wet enough
# to instantly complete the circuit, the whole charge goes at once.
# That's why a quake can come with no signs: the rain saturated the
# ground and finally made a connection strong enough to release the
# charge. First-pass scaling only; Jason corrects the numbers.
# Original v1, ground extension, and capacitor storage above untouched.
# Bob's ruling (2026-12-03): the instant drop-off at the threshold is
# the physics — the ground acts like a dry capacitor — so the cliff
# STAYS. The 2026-12-03 fix grades only the leak BELOW the threshold.

def wet_release_mode(saturation, release_threshold=0.8):
    """How stored charge releases, by ground saturation.

    saturation: 0.0 = dry, 1.0 = fully saturated (from rainfall /
    soil-moisture data under the target).
    Below the threshold the wet layer is only partly connected: the
    charge leaks off slow — small tremors. At or above the threshold
    the circuit completes at once and the whole charge goes — full
    release. The cliff at the threshold is by design (dry capacitor).
    saturation None (no ground data) = None.
    """
    if saturation is None:
        return None
    return "full" if saturation >= release_threshold else "leak"


def wet_leak_rate(saturation, release_threshold=0.8, max_leak_rate=0.5):
    """Fraction of stored charge leaked per hour BELOW the threshold.

    The release mode below the threshold is still "leak" — but the
    leak is graded, not flat: the wetter the ground, the faster the
    charge bleeds off. Rate rises with the square of saturation
    relative to the threshold: dry ground (0.0) leaks nothing, and
    just under the threshold the leak approaches max_leak_rate per
    hour. At or above the threshold there is no leak to grade — the
    release is full — so this returns None, as it does for missing
    data. First-pass scaling; Jason corrects the numbers.
    """
    if saturation is None:
        return None
    if saturation >= release_threshold:
        return None
    if saturation <= 0:
        return 0.0
    return max_leak_rate * (saturation / release_threshold) ** 2


# ---- PREDICTION LAYER (2026-12-03) ----
# Jason: the model should predict activity, and the path of the energy —
# how much the poles absorb vs how much the ground stores, and which
# zone releases, when. Built as a layer ON TOP of the frozen model:
# every function above is untouched; this only calls them.
# First-pass scaling only; Jason corrects the numbers.
# Theory in his words: flare first, then density charges the ground;
# the poles absorb much of it, and when the field gets low the charge
# can directly impact; dry ground stores it, wet ground releases it.
# NOTE: the model uses NO vibration input — ground shake is not a
# signal here. (Jason lives by train tracks, with a 24-hour car
# load/unload area a couple hundred yards away — his local ground
# always shakes. If vibration sensing were ever added, that noise
# would swamp it.)

def polar_absorption_share(kp, base_share=0.9, kp_step=0.1):
    """Fraction of incoming energy the poles absorb, by Kp.

    Kp 0 (quiet field) -> poles take the base share (0.9).
    Each Kp step lowers the polar share: the field is disturbed,
    less gets absorbed at the poles, more reaches the ground direct.
    Kp 9 -> poles take ~0, ground takes it all.
    kp None (no Kp data) = None.
    """
    if kp is None:
        return None
    share = base_share - kp_step * kp
    return max(0.0, min(1.0, share))


def flare_charge_units(peak_flux, m1_flux=1e-6):
    """Charging strength of a flare in M1.0 units.

    peak_flux: W/m2 in the 0.1-0.8 nm band (GOES X-ray).
    M1.0 = 1.0, M9.8 = 9.8, X1.1 = 11.0. Bigger flare, more charge.
    peak_flux None or <= 0 = None.
    """
    if peak_flux is None or peak_flux <= 0:
        return None
    return peak_flux / m1_flux


def predict_zone_release(zone_name, longitude, solar_density, flare_flux,
                         kp, saturation, telluric_mV_per_km=None,
                         conductivity_S_per_m=None, base_constant=1450,
                         thor_axis_meridian=29.5):
    """Forward prediction for one zone after a flare.

    Returns a dict: load, verdict, earliest release, window, release
    mode, and the path the energy takes to get there.
    Density below 10 = dissipating: the flare fired but the wind is
    calm, so nothing is stored and there is nothing to release.
    The verdict is the Odin-axis call; thor_verdict carries the
    separate Thor-axis call off the pinned Thor meridian (+29.5),
    and stays None only when None is passed explicitly.
    """
    polar = polar_absorption_share(kp)
    ground_share = None if polar is None else 1.0 - polar
    charge = flare_charge_units(flare_flux)
    absorption = ground_absorption(telluric_mV_per_km, conductivity_S_per_m)
    lag = ground_adjusted_lag(solar_density, absorption, base_constant)
    if lag is None:
        return {
            "zone": zone_name,
            "status": "dissipating",
            "polar_share": polar,
            "ground_share": ground_share,
            "charge_units": charge,
            "load": 0.0,
            "lag_minutes": None,
            "window_minutes": None,
            "verdict": None,
            "verdict_code": None,
            "geometric_verdict": None,
            "thor_verdict": None,
            "release": None,
            "leak_rate_per_hour": None,
            "saturation": saturation,
        }
    hold = capacitor_hold_days(conductivity_S_per_m)
    window = capacitor_discharge_window(lag, hold)
    verdict, deviation = ground_adjusted_verdict(longitude, absorption)
    geo_code, adj_code, _ = verdict_codes(longitude, absorption)
    geo_label, _ = evaluate_extended_grid_deviation(longitude)
    thor = axis_verdicts(longitude, absorption,
                         thor_axis_meridian=thor_axis_meridian)["thor"]
    release = wet_release_mode(saturation)
    leak_rate = wet_leak_rate(saturation) if release == "leak" else None
    uptake = 1.0 if absorption is None else (1.0 + absorption)
    if charge is None or ground_share is None:
        load = None
    else:
        load = charge * ground_share * uptake
    return {
        "zone": zone_name,
        "status": "charging",
        "polar_share": polar,
        "ground_share": ground_share,
        "charge_units": charge,
        "load": load,
        "lag_minutes": lag,
        "window_minutes": window,
        "verdict": verdict,
        "verdict_code": adj_code,
        "geometric_verdict": geo_label,
        "thor_verdict": None if thor is None else thor["label"],
        "release": release,
        "leak_rate_per_hour": leak_rate,
        "saturation": saturation,
    }


def predict_activity(flare_peak_flux, solar_density, kp, zones):
    """Rank all zones after a flare: which releases, when, how.

    zones: list of dicts with name, longitude, saturation, and
    optional telluric_mV_per_km and conductivity_S_per_m.
    Returns the polar split plus zones ranked by load, highest first.
    """
    polar = polar_absorption_share(kp)
    ground_share = None if polar is None else 1.0 - polar
    predictions = [
        predict_zone_release(
            z["name"], z["longitude"], solar_density, flare_peak_flux, kp,
            z.get("saturation"),
            telluric_mV_per_km=z.get("telluric_mV_per_km"),
            conductivity_S_per_m=z.get("conductivity_S_per_m"),
        )
        for z in zones
    ]
    ranked = sorted(predictions,
                    key=lambda p: (p["load"] if p["load"] is not None else 0.0),
                    reverse=True)
    return {"polar_share": polar, "ground_share": ground_share, "zones": ranked}


def format_prediction(prediction, flare_label):
    """Plain-words readout of a prediction: the energy path first,
    then each zone ranked by load with its window and release mode.
    """
    lines = [f"PREDICTION after {flare_label}:"]
    if prediction["polar_share"] is not None:
        lines.append(
            f"  Poles absorb {prediction['polar_share'] * 100:.0f}%"
            f" — ground takes {prediction['ground_share'] * 100:.0f}%.")
    for p in prediction["zones"]:
        if p["status"] == "dissipating":
            lines.append(
                f"  {p['zone']}: dissipating — flare fired, wind calm,"
                f" nothing stored.")
            continue
        if p["window_minutes"] is not None:
            win = (f"release window {p['window_minutes'][0]:.0f}"
                   f"–{p['window_minutes'][1]:.0f} min after flare peak")
        else:
            win = (f"earliest release {p['lag_minutes']:.0f} min after"
                   f" flare peak (no hold data)")
        load = f"{p['load']:.1f}" if p["load"] is not None else "unknown"
        verdict = p["verdict"].split(":")[0] if p["verdict"] else "no verdict"
        release = p["release"] if p["release"] else "release unknown"
        sat = p["saturation"] if p["saturation"] is not None else "n/a"
        lines.append(
            f"  {p['zone']}: load {load} — {verdict} — {win}"
            f" — {release} (saturation {sat}).")
    return "\n".join(lines)


# ---- SATURATION FORECAST (2026-12-03) ----
# Jason: 24-hour notice on mega quakes / charging danger areas.
# The prediction layer says when charge is banked and where it is
# loaded. This says when it releases: rain in the next 24 hours
# pushes a zone's saturation over the full-release line, and the
# stored charge goes at once. First-pass; Jason corrects the numbers.
# Jason's rule: when the resonance is weak, there is a lot charging —
# the poles are not strong enough to deflect. The resonance feed
# (Tomsk) is dark, so resonance cannot drive the model yet; Kp is
# the working lever until that source is back. The forecast check
# uses outside data (Open-Meteo forecast) — the model still runs on
# outside feeds today, and Jason wishes it did not have to.

def forecast_release_window(saturation_now, saturation_forecast_24h,
                            release_threshold=0.8):
    """When banked charge releases, by the 24-hour saturation forecast.

    saturation_now: current saturation (0.0-1.0).
    saturation_forecast_24h: forecast saturation one value per hour
    for the next 24 hours, same 0.0-1.0 scale.
    Returns (hours_until_full, mode): hours until saturation first
    reaches the threshold, or None if it never does in 24h; mode is
    "full" if it crosses in 24h, "leak" if it stays below.
    Saturation already at or above the threshold = 0 hours, full.
    saturation_now None (no data) = (None, None).
    """
    if saturation_now is None:
        return None, None
    if saturation_now >= release_threshold:
        return 0, "full"
    if not saturation_forecast_24h:
        return None, "leak"
    for hour, value in enumerate(saturation_forecast_24h, start=1):
        if value is None:
            continue
        if value >= release_threshold:
            return hour, "full"
    return None, "leak"


def format_forecast_warning(zone_name, hours_until_full, mode):
    """One plain-words line: when this zone releases, if it does."""
    if mode is None:
        return f"  {zone_name}: no saturation data — no forecast."
    if hours_until_full == 0:
        return f"  {zone_name}: already full — release now."
    if hours_until_full is None:
        return f"  {zone_name}: stays leak for the next 24 hours."
    return (f"  {zone_name}: goes full in about {hours_until_full} hours"
            f" — release inside the next 24 hours.")


def save_model_run_to_file(filename, dataset_log):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with open(filename, "a") as f:
            f.write(f"\n=========================================\n")
            f.write(f"ODIN-SCPM RUN TIMESTAMP: {timestamp}\n")
            f.write(f"=========================================\n")
            f.write(dataset_log)
            f.write("\n")
        print(f"--> [SUCCESS] Data successfully appended to local file: {filename}")
    except Exception as e:
        print(f"--> [ERROR] Failed to write log data to file: {e}")

if __name__ == "__main__":
    output_log_file = "odin_scpm_master_log.txt"
    dutchsinse_target_lat = 40.2
    dutchsinse_target_lon = -121.4
    current_solar_density = 58.9
    lag_mins = calculate_charging_speed(current_solar_density)
    grid_verdict, dev_degrees = evaluate_extended_grid_deviation(dutchsinse_target_lon)
    anti_lat, anti_lon = calculate_antipodal_pair(dutchsinse_target_lat, dutchsinse_target_lon)
    anti_lat_label = f"{abs(anti_lat):.1f}°{'N' if anti_lat >= 0 else 'S'}"
    anti_lon_label = f"{abs(anti_lon):.1f}°{'E' if anti_lon >= 0 else 'W'}"
    log_output = (
        f"MODEL FRAMEWORK: The Odin Solar-Capacitor Projection Model (Odin-SCPM)\n"
        f"HYBRID EXTENSION: Applied Dutchsinse Craton Pathway Metrics\n"
        f"AFTERSHOCK STATUS: Pure Direct-Cause Filter Applied [Strict Exclusion Line]\n\n"
        f"INPUTS:\n"
        f"  - Local Craton Node Target : {dutchsinse_target_lat}°N, {dutchsinse_target_lon}°W\n"
        f"  - Solar Plasma Density (Np): {current_solar_density} protons/cm³\n\n"
        f"CALCULATED METRICS:\n"
        f"  - SCPM Charging Time-Lag  : {f'{lag_mins:.2f} minutes' if lag_mins else 'Dissipating'}\n"
        f"  - 10° Axis Deviation Test  : {grid_verdict}\n"
        f"  - Alternative Conductor Path: {anti_lat_label}, {anti_lon_label} (Southern Indian Ocean Axis)"
    )
    print(log_output)
    print("-" * 41)
    save_model_run_to_file(output_log_file, log_output)
