"""Tests for the merged Odin feeds: every RTSW spacecraft and both GOES satellites."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import pytest

import odin_feeds as feeds

T0 = datetime(2026, 11, 26, 0, 30, tzinfo=timezone.utc)


def row(craft: str, minute: int, density: float, active: bool = False) -> dict[str, Any]:
    t = T0 + timedelta(minutes=minute)
    return {"time_tag": t.strftime("%Y-%m-%dT%H:%M:%S"), "source": craft, "active": active,
            "proton_density": density, "proton_speed": 360.0, "proton_temperature": 30000.0}


def quiet(craft: str, minutes: range, density: float, active: bool = False) -> list[dict[str, Any]]:
    return [row(craft, m, density, active) for m in minutes]


def test_one_minute_blip_on_one_spacecraft_is_set_aside() -> None:
    # Nov 26 2026: ACE read 74.1 for one minute (01:07Z) while SOLAR-1 read about 2.2.
    rows = quiet("SOLAR1", range(0, 41), 2.2, active=True) + quiet("ACE", range(0, 41), 4.0)
    rows[41 + 37] = row("ACE", 37, 74.1)
    reading, details = feeds.merge_density_rows(rows, rule="confirmed")
    assert reading["spacecraft"] == "SOLAR1" and reading["density"] == 2.2 and not reading["event"]
    assert details["set_aside"] == [{"spacecraft": "ACE", "time": "2026-11-26T01:07:00Z",
                                     "density": 74.1, "held_min": 1}]
    union, _ = feeds.merge_density_rows(rows, rule="union")
    assert union["spacecraft"] == "ACE" and union["density"] == 74.1 and union["event"]


def test_a_reading_held_five_minutes_counts_even_if_only_one_spacecraft_is_up() -> None:
    rows = quiet("ACE", range(0, 30), 4.0) + quiet("ACE", range(30, 36), 12.5)
    reading, details = feeds.merge_density_rows(rows, rule="confirmed")
    assert reading["event"] and reading["density"] == 12.5 and reading["counted_because"] == "held 6 min"
    assert details["set_aside"] == []


def test_a_short_reading_seen_by_a_second_spacecraft_counts() -> None:
    rows = quiet("SOLAR1", range(0, 40), 3.0, active=True) + quiet("ACE", range(0, 40), 3.5)
    rows[31] = row("SOLAR1", 31, 11.0, active=True)
    rows[40 + 36] = row("ACE", 36, 13.0)
    reading, _ = feeds.merge_density_rows(rows, rule="confirmed")
    assert reading["event"] and reading["spacecraft"] == "ACE" and reading["density"] == 13.0
    assert reading["counted_because"] == "also seen by SOLAR1"


def test_an_event_between_ticks_is_not_missed() -> None:
    # 10+ for 6 minutes ending 4 minutes before the newest row: the latest reading is quiet.
    rows = quiet("SOLAR1", range(0, 20), 4.0, active=True) + quiet("SOLAR1", range(20, 26), 15.0, active=True)
    rows += quiet("SOLAR1", range(26, 30), 5.0, active=True)
    reading, _ = feeds.merge_density_rows(rows)
    assert reading["event"] and reading["density"] == 15.0


def test_without_an_event_the_active_spacecraft_newest_reading_wins() -> None:
    rows = quiet("SOLAR1", range(0, 20), 2.0, active=True) + quiet("ACE", range(0, 21), 3.0)
    reading, _ = feeds.merge_density_rows(rows)
    assert reading["spacecraft"] == "SOLAR1" and reading["active_spacecraft"] and not reading["event"]


def test_a_stale_window_still_returns_the_newest_counted_reading() -> None:
    # The only reading in the window is a blip; the newest counted reading is older.
    rows = quiet("ACE", range(0, 10), 3.3) + [row("ACE", 25, 40.0)]
    reading, details = feeds.merge_density_rows(rows)
    assert reading["density"] == 3.3 and len(details["set_aside"]) == 1


def test_no_rows_gives_no_reading() -> None:
    assert feeds.merge_density_rows([])[0] is None
    assert feeds.merge_density_rows([{"time_tag": None, "proton_density": None}])[0] is None


def _fake_get_json(payloads: dict[str, Any]) -> Any:
    return lambda url, params=None: payloads.get(url.rsplit("/json/goes/", 1)[-1])


def flare(sat: int, max_time: str, peak: float, cls: str) -> dict[str, Any]:
    return {"satellite": sat, "begin_time": "2026-12-05T22:26:00Z", "max_time": max_time,
            "end_time": None, "max_class": cls, "max_xrlong": peak}


def test_same_flare_on_both_satellites_is_one_flare_with_the_larger_peak(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(feeds, "_get_json", _fake_get_json({
        "primary/xray-flares-latest.json": [flare(18, "2026-12-05T22:54:00Z", 1.58e-6, "C1.5")],
        "secondary/xray-flares-latest.json": [flare(19, "2026-12-05T22:55:00Z", 1.71e-6, "C1.7")]}))
    got, prov = feeds.goes_latest_flare()
    assert got["max_time"] == "2026-12-05T22:54:00Z" and got["peak_flux"] == 1.71e-6 and got["class"] == "C1.7"
    assert got["satellites"] == [18, 19] and prov["satellites_read"] == ["primary", "secondary"]


def test_a_flare_only_the_secondary_caught_is_returned(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(feeds, "_get_json", _fake_get_json({
        "primary/xray-flares-latest.json": [flare(18, "2026-12-05T20:00:00Z", 1.2e-5, "M1.2")],
        "secondary/xray-flares-latest.json": [flare(19, "2026-12-05T22:55:00Z", 2.0e-5, "M2.0")]}))
    got, _ = feeds.goes_latest_flare()
    assert got["class"] == "M2.0" and got["satellites"] == [19]
    monkeypatch.setattr(feeds, "_get_json", _fake_get_json({
        "secondary/xray-flares-latest.json": [flare(19, "2026-12-05T22:55:00Z", 2.0e-5, "M2.0")]}))
    got, prov = feeds.goes_latest_flare()
    assert got["class"] == "M2.0" and prov["satellites_read"] == ["secondary"]


def test_xray_flux_reads_both_satellites(monkeypatch: pytest.MonkeyPatch) -> None:
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    t1, t2 = (now - timedelta(minutes=2)).strftime("%Y-%m-%dT%H:%M:%SZ"), now.strftime("%Y-%m-%dT%H:%M:%SZ")
    band = "0.1-0.8nm"
    monkeypatch.setattr(feeds, "_get_json", _fake_get_json({
        "primary/xrays-6-hour.json": [{"time_tag": t1, "energy": band, "flux": 3e-6, "satellite": 18}],
        "secondary/xrays-6-hour.json": [{"time_tag": t2, "energy": band, "flux": 2e-6, "satellite": 19},
                                        {"time_tag": t2, "energy": "0.05-0.4nm", "flux": 9e-6, "satellite": 19}],
        "primary/xrays-7-day.json": [{"time_tag": t1, "energy": band, "flux": 3e-6, "satellite": 18}],
        "secondary/xrays-7-day.json": [{"time_tag": t2, "energy": band, "flux": 5e-6, "satellite": 19}]}))
    flux, prov = feeds.goes_latest_xray_flux()
    assert flux == 2e-6 and prov["satellite"] == 19  # the newest minute, from the secondary
    peak, prov = feeds.goes_peak_flux(hours=24)
    assert peak == 5e-6 and prov["satellite"] == 19 and prov["peak_time"] == t2
    monkeypatch.setattr(feeds, "_get_json", lambda url, params=None: None)
    assert feeds.goes_latest_xray_flux()[0] is None and feeds.goes_peak_flux()[0] is None
