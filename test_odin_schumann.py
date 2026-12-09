"""Tests for odin_schumann.

The chart tests draw a synthetic chart in the Tomsk layout (same size,
label rows, colours and 5x9 digit font) with known traces, then read it
back. No network and no copy of the observatory's images is needed.
"""
from __future__ import annotations

import importlib.util
import io
import json
import math
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

import odin_schumann as sr

W, H = sr._SIZE
COLOURS = {1: (255, 255, 255), 2: (232, 237, 140), 3: (160, 45, 45), 4: (80, 200, 80)}
GRID = (46, 94, 52)
# (top label value, step between labels) for each mode, like the srf chart.
AXES = {1: (8.17, 0.19), 2: (14.70, 0.26), 3: (21.30, 0.38), 4: (26.50, 0.50)}
FIRST_DAY = date(2026, 12, 4)


def true_value(mode: int, x: int) -> float:
    top, step = AXES[mode]
    mid = top - 2.5 * step
    return mid + 1.6 * step * math.sin(2 * math.pi * (x - 71) / 200.0 + mode)


def value_to_row(mode: int, value: float) -> float:
    top, step = AXES[mode]
    return sr._LABEL_ROWS[mode][0] + (top - value) / step * 20.0


def draw_text(canvas: np.ndarray, text: str, x: int, y: int, colour: tuple[int, int, int]) -> None:
    for ch in text:
        if ch == ".":
            canvas[y + 7:y + 9, x:x + 2] = colour
            x += 4
            continue
        width, bits = sr._DIGITS[ch]
        glyph = np.array([b == "1" for b in bits]).reshape(9, 5)
        glyph = glyph[:, 1:4] if width == 3 else glyph
        canvas[y:y + 9, x:x + glyph.shape[1]][glyph] = colour
        x += glyph.shape[1] + 2


def make_chart(last_column: int = 724, dates: bool = True, logo: bool = True,
               fmt: str = "PNG", specks: tuple[tuple[int, int], ...] = ()) -> bytes:
    image = Image.new("RGB", (W, H), (0, 0, 0))
    draw = ImageDraw.Draw(image)
    for y in range(30, 311, 20):
        for x in range(sr._DAY_COLUMNS[0], sr._DAY_COLUMNS[-1], 6):
            draw.line([(x, y), (x + 2, y)], fill=GRID)
    for x in sr._DAY_COLUMNS:
        draw.line([(x, 30), (x, 328)], fill=GRID)
    for mode in (1, 2, 3, 4):
        points = [(x, value_to_row(mode, true_value(mode, x)))
                  for x in range(sr._DAY_COLUMNS[0] + 1, last_column + 1)]
        draw.line(points, fill=COLOURS[mode], width=1)
    canvas = np.asarray(image).copy()
    for mode in (1, 2, 3, 4):
        top, step = AXES[mode]
        x0 = sr._LABEL_SIDE[mode][0] + 4
        for k, row in enumerate(sr._LABEL_ROWS[mode]):
            draw_text(canvas, f"{top - k * step:.2f}", x0, row - 4, COLOURS[mode])
    if dates:
        for k, start in enumerate((190, 478, 766)):
            d = FIRST_DAY + timedelta(days=k)
            draw_text(canvas, f"{d.day}.{d.month:02d}.{d.year}", start, 7, (255, 255, 255))
    if logo:  # the SOS70 logo hides the top-right corner and mode 2's top label
        canvas[0:100, 905:1006] = (255, 255, 255)
    for x, y in specks:
        canvas[y, x] = (255, 255, 255)
    buf = io.BytesIO()
    # The live charts are JPEG quality 90. Their label strokes keep their
    # colour through 4:2:0 chroma subsampling; these synthetic 1-pixel
    # strokes do not, so the synthetic JPEG keeps full chroma and tests
    # compression noise only. Label colour on the live charts was checked
    # on the 2026-12-06 srf/sra/srq charts (23 of 24 labels; the miss was
    # the one under the logo).
    Image.fromarray(canvas).save(buf, format=fmt, **(
        {"quality": 90, "subsampling": 0} if fmt == "JPEG" else {}))
    return buf.getvalue()


def column_of(t: datetime) -> int:
    start = datetime(FIRST_DAY.year, FIRST_DAY.month, FIRST_DAY.day, tzinfo=sr.TOMSK)
    return sr._DAY_COLUMNS[0] + round((t - start).total_seconds() / 300.0)


NOW = datetime(2026, 12, 5, 23, 45, tzinfo=timezone.utc)   # 06:45 Tomsk on 6.12


@pytest.mark.parametrize("fmt,pixels", [("PNG", 1.5), ("JPEG", 2.5)])
def test_every_mode_reads_back(fmt, pixels):
    series, info = sr.read_chart(make_chart(fmt=fmt), NOW)
    assert info["dates"] == "read off the chart"
    assert info["skipped_modes"] == []
    for mode in (1, 2, 3, 4):
        top, step = AXES[mode]
        tol = pixels * step / 20.0
        points = series[mode]
        assert len(points) > 600
        errors = [abs(v - true_value(mode, column_of(t))) for t, v in points]
        assert max(errors) <= tol, (mode, max(errors), tol)


def test_time_axis_is_tomsk_dates_in_utc():
    series, _ = sr.read_chart(make_chart(), NOW)
    first, last = series[1][0][0], series[1][-1][0]
    assert first == datetime(2026, 12, 3, 17, 5, tzinfo=timezone.utc)   # 00:05 Tomsk on 4.12
    assert last == datetime(2026, 12, 5, 23, 25, tzinfo=timezone.utc)   # column 724
    assert all(t.minute % 5 == 0 for t, _ in series[1])


def test_logo_hidden_label_is_dropped_and_axis_still_fits():
    _, info = sr.read_chart(make_chart(), NOW)
    labels = info["axes"][2]["labels"]
    assert labels[0] != pytest.approx(14.70)
    assert labels[1:] == pytest.approx([14.44, 14.18, 13.92, 13.66, 13.40])
    assert info["axes"][2]["per_pixel"] == pytest.approx(-0.013, abs=1e-4)


def test_dates_fall_back_to_fetch_time_when_unreadable():
    _, info = sr.read_chart(make_chart(dates=False), NOW)
    assert info["dates"] == "assumed from the fetch time"
    assert info["first_day_tomsk"] == "2026-12-04"


def test_chart_not_rolled_over_is_shifted_back_a_day():
    # Data runs to the end of Tomsk's third day; it is now just after
    # Tomsk midnight, so the chart still shows 4-6.12, not 5-7.12.
    just_after_midnight = datetime(2026, 12, 6, 17, 10, tzinfo=timezone.utc)  # 00:10 on 7.12
    series, info = sr.read_chart(make_chart(last_column=934, dates=False), just_after_midnight)
    assert "shifted back one day" in info["dates"]
    assert series[3][-1][0] == datetime(2026, 12, 6, 16, 55, tzinfo=timezone.utc)


def test_lone_speck_after_a_gap_is_ignored():
    series, _ = sr.read_chart(make_chart(last_column=600, specks=((700, 200),)), NOW)
    assert max(column_of(t) for t, _ in series[1]) == 600


def history(tmp_path: Path, values: list[float], end: datetime, measure: str = "f1") -> Path:
    path = tmp_path / "schumann-history.json"
    records = {sr._iso(end - timedelta(minutes=5 * (len(values) - 1 - i))): {measure: v}
               for i, v in enumerate(values)}
    path.write_text(json.dumps({"records": records, "updated_at": sr._iso(end)}))
    return path


@pytest.mark.parametrize("newest,reading", [(7.55, "sun-facing side"),
                                            (7.80, "between"),
                                            (8.08, "poles")])
def test_gauge_follows_bobs_rule(tmp_path, newest, reading):
    base = [7.5 + 0.6 * (i % 60) / 59.0 for i in range(800)]   # 7.5 .. 8.1 Hz
    path = history(tmp_path, base + [newest], NOW)
    gauge = sr.schumann_gauge(path, now=NOW + timedelta(minutes=20))
    assert gauge["reading"] == reading
    assert gauge["value"] == newest
    assert gauge["feeds_model"] is False
    assert gauge["age_minutes"] == 20.0 and gauge["stale"] is False
    assert 0.0 <= gauge["percentile"] <= 100.0


def test_gauge_says_building_history_when_short(tmp_path):
    gauge = sr.schumann_gauge(history(tmp_path, [7.8] * 10, NOW), now=NOW)
    assert gauge["percentile"] is None and gauge["reading"] is None
    assert "building history" in sr.format_gauge(gauge)


def test_gauge_is_none_without_history_and_never_raises(tmp_path):
    assert sr.schumann_gauge(tmp_path / "missing.json", now=NOW) is None
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    assert sr.schumann_gauge(bad, now=NOW) is None
    assert sr.format_gauge(None) == "Schumann gauge (Tomsk): no reading yet."


def test_gauge_marks_stale_readings(tmp_path):
    gauge = sr.schumann_gauge(history(tmp_path, [7.8] * 50, NOW), now=NOW + timedelta(hours=5))
    assert gauge["stale"] is True
    assert "stale" in sr.format_gauge(gauge)


def test_schumann_at_takes_the_nearest_within_the_window(tmp_path):
    path = history(tmp_path, [7.6, 7.7, 7.8], NOW)
    hit = sr.schumann_at(NOW - timedelta(minutes=6), path)
    assert hit["time"] == sr._iso(NOW - timedelta(minutes=5)) and hit["f1"] == 7.7
    assert sr.schumann_at(NOW + timedelta(hours=1), path) is None


def test_subsolar_point_matches_known_geometry():
    lat, lon = sr.subsolar_point(datetime(2026, 12, 6, 0, 0, tzinfo=timezone.utc))
    assert -22.7 < lat < -22.2          # December declination
    assert 177.0 < lon < 179.0          # midnight UTC, sun running about 9 min fast
    lat, lon = sr.subsolar_point(datetime(2026, 6, 21, 12, 0, tzinfo=timezone.utc))
    assert 23.3 < lat < 23.5
    assert -1.0 < lon < 1.0


def test_sun_facing_zones_at_midnight_utc(tmp_path):
    zones = [{"name": "Vanuatu", "latitude": -13.9, "longitude": 167.1},
             {"name": "Japan Izu/Bonin", "latitude": 30.5, "longitude": 140.8},
             {"name": "NZ Hikurangi", "latitude": -37.6, "longitude": 178.3},
             {"name": "Midland", "latitude": 32.0, "longitude": -102.1}]
    when = datetime(2026, 12, 6, 0, 0, tzinfo=timezone.utc)
    gauge = sr.schumann_gauge(history(tmp_path, [7.8] * 50, when), now=when, zones=zones)
    assert gauge["sun_facing_zones"] == ["Vanuatu", "Japan Izu/Bonin", "NZ Hikurangi"]


def test_refresh_merges_charts_into_history_offline(tmp_path, monkeypatch):
    chart = make_chart(fmt="JPEG")
    monkeypatch.setattr(sr, "_get", lambda url: chart)
    path = tmp_path / "schumann-history.json"
    prov = sr.refresh(path, now=NOW)
    assert prov["new_points"] > 600
    data = json.loads(path.read_text())
    assert data["updated_at"] == sr._iso(NOW)
    sample = data["records"][sr._iso(datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc))]
    assert set(sample) >= {"f1", "f2", "f3", "f4", "a1", "q1"}
    count = len(data["records"])
    sr.refresh(path, now=NOW)
    assert len(json.loads(path.read_text())["records"]) == count


def test_refresh_keeps_history_when_the_site_is_down(tmp_path, monkeypatch):
    path = history(tmp_path, [7.8] * 40, NOW)
    monkeypatch.setattr(sr, "_get", lambda url: None)
    prov = sr.refresh(path, now=NOW + timedelta(hours=1))
    assert prov["new_points"] == 0
    data = json.loads(path.read_text())
    assert len(data["records"]) == 40 and data["updated_at"] == sr._iso(NOW)
    assert data["last_refresh"]["charts"]["srf"] == "no chart"


def test_ensure_fresh_runs_in_the_background_once(tmp_path, monkeypatch):
    path = history(tmp_path, [7.8] * 40, NOW - timedelta(hours=1))
    calls = []

    def slow_refresh(p, now=None):
        time.sleep(0.5)
        calls.append(p)

    monkeypatch.setattr(sr, "refresh", slow_refresh)
    monkeypatch.setattr(sr, "_last_attempt", None)
    started = time.monotonic()
    assert sr.ensure_fresh(path, now=NOW) is True
    assert time.monotonic() - started < 0.3          # never blocks the tick
    assert sr.ensure_fresh(path, now=NOW) is False    # one refresh at a time
    deadline = time.monotonic() + 5
    while not calls and time.monotonic() < deadline:
        time.sleep(0.05)
    time.sleep(0.1)
    assert calls == [path]
    assert not sr._lock_path(path).exists()


def test_ensure_fresh_skips_when_history_is_fresh(tmp_path, monkeypatch):
    path = history(tmp_path, [7.8] * 40, NOW)
    monkeypatch.setattr(sr, "_last_attempt", None)
    assert sr.ensure_fresh(path, now=NOW + timedelta(minutes=5)) is False


def test_format_gauge_line():
    gauge = {"label": "mode 1 frequency", "unit": "Hz", "value": 8.1617,
             "observed_at": "2026-12-05T23:30:00Z", "stale": False, "age_minutes": 30,
             "percentile": 99.4, "reading": "poles", "window_hours": 72,
             "sun_facing_zones": ["Vanuatu", "NZ Hikurangi"]}
    line = sr.format_gauge(gauge)
    assert line == ("Schumann gauge (Tomsk mode 1 frequency): 8.16 Hz at 2026-12-05T23:30:00Z"
                    " — 99th percentile of the last 72 h — the poles absorb more;"
                    " sun-facing now: Vanuatu, NZ Hikurangi.")


# --------------------------------------------------------------------------- wiring
PATCH_SCRIPT = Path(__file__).resolve().parent / "deploy" / "schumann" / "apply_patch.py"

FAKE_ENGINE = """import odin_feeds as feeds


def current_picture(zones=None):
    picture = {"generated_at": "x"}
    return picture


def format_picture(picture):
    lines = []
    lines.append("  Zones by load:")
    return lines
"""


def load_patch_script():
    if not PATCH_SCRIPT.exists():
        pytest.skip("deploy/schumann/apply_patch.py is not next to this test")
    spec = importlib.util.spec_from_file_location("schumann_apply_patch", PATCH_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_patch_script_wires_an_engine_once(tmp_path):
    patch = load_patch_script()
    (tmp_path / "odin_engine.py").write_text(FAKE_ENGINE)
    assert patch.main(["apply_patch.py", str(tmp_path)]) == 0
    text = (tmp_path / "odin_engine.py").read_text()
    assert text.count("import odin_schumann") == 1
    assert 'picture["schumann"] = odin_schumann.schumann_gauge(zones=zones)' in text
    assert len(list(tmp_path.glob("odin_engine.py.bak-*-pre-schumann"))) == 1
    assert patch.main(["apply_patch.py", str(tmp_path)]) == 0
    assert (tmp_path / "odin_engine.py").read_text() == text


def test_patch_script_writes_nothing_when_an_anchor_is_missing(tmp_path):
    patch = load_patch_script()
    broken = FAKE_ENGINE.replace('    lines.append("  Zones by load:")\n', "")
    (tmp_path / "odin_engine.py").write_text(broken)
    assert patch.main(["apply_patch.py", str(tmp_path)]) == 1
    assert (tmp_path / "odin_engine.py").read_text() == broken
    assert not list(tmp_path.glob("*.bak-*"))


def test_patch_script_keeps_windows_line_endings(tmp_path):
    patch = load_patch_script()
    (tmp_path / "odin_engine.py").write_bytes(FAKE_ENGINE.replace("\n", "\r\n").encode())
    assert patch.main(["apply_patch.py", str(tmp_path)]) == 0
    raw = (tmp_path / "odin_engine.py").read_bytes()
    assert b"import odin_schumann" in raw
    assert b"\n" not in raw.replace(b"\r\n", b"")


def test_engine_readout_shows_the_gauge_and_leaves_the_model_lines_alone():
    import odin_engine
    if getattr(odin_engine, "odin_schumann", None) is None:
        pytest.skip("this odin_engine.py is not wired to the gauge")
    gauge = {"label": "mode 1 frequency", "unit": "Hz", "value": 7.62,
             "observed_at": "2026-12-05T23:30:00Z", "stale": False, "age_minutes": 30,
             "percentile": 12.0, "reading": "sun-facing side", "window_hours": 72}
    picture = {"generated_at": "2026-12-06T00:00:00Z", "flare": None, "density": 3.0,
               "speed": 400.0, "kp": 2.0, "polar_share": 0.7, "ground_share": 0.3,
               "ranked_zones": [], "forecasts": {}, "schumann": gauge}
    lines = odin_engine.format_picture(picture).splitlines()
    polar = lines.index("  Poles absorb 70% \u2014 ground takes 30%.")
    assert lines[polar + 1] == "  " + sr.format_gauge(gauge)
    del picture["schumann"]
    assert "Schumann" not in odin_engine.format_picture(picture)
