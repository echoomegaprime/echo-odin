"""Watch the public OdinThor snapshot and alert the fleet when it goes stale.

Run it on a short timer (every five minutes) on a host that is independent of the
model producer. Each run reads the public snapshot, decides whether to alert, and
records what it did in a small state file:

* stale (or unreachable) on two consecutive checks: alert. One late tick
  does not alert, so the alert does not flap; with the five-minute timer the
  alert goes out about 20 minutes after the last model update;
* still stale: alert again every hour until it recovers;
* fresh again after an alert: send one recovery notice.

The page's red STALE strip is separate and shows at 15 minutes, on the
first stale reading.

Delivery is configured by environment so no host details live in the repository:

ODIN_ESH_CMD          JSON argv of the ESH CLI, e.g. ["python", "-m", "esh"]; the
                      alert goes to `lyra` with ESH `msg send`.
ODIN_FLEET_ALERT_CMD  optional JSON argv of any other alert command; the message is
                      appended as its last argument.

Every alert is also written to stderr, so it reaches the host log even when no
delivery command is configured. Exit status: 0 fresh, 3 stale, 1 on a usage error.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.request import Request, urlopen

from staleness import STALE_AFTER_SECONDS, assess, format_age, parse_utc

LOG = logging.getLogger("odinthor.staleness")
DEFAULT_URL = "https://odinthor.echo-op.com/snapshot.json"
REALERT_SECONDS = 3600
CONFIRM_CHECKS = 2  # consecutive stale checks before the first alert
DEFAULT_REF = "odinthor-staleness"


def _iso(now):
    return now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_snapshot(url, timeout=20):
    request = Request(url, headers={"User-Agent": "OdinThor staleness watch/1",
                                    "Cache-Control": "no-cache"})
    with urlopen(request, timeout=timeout) as response:
        return json.loads(response.read(2_000_001))


def decide(previous, stale, now, realert_seconds=REALERT_SECONDS, confirm_checks=CONFIRM_CHECKS):
    """Return the action for this run: "alert", "realert", "recover" or None.

    `previous` is the saved state of the last run. An alert needs `confirm_checks`
    consecutive stale checks, counting this one; a recovery notice goes out only
    when an alert was raised for this outage.
    """
    if not stale:
        return "recover" if previous.get("alerting") else None
    if stale_count(previous, stale) < confirm_checks:
        return None
    if not previous.get("alerting"):
        return "alert"
    last = parse_utc(previous.get("alerted_utc"))
    if last is None or (now - last).total_seconds() >= realert_seconds:
        return "realert"
    return None


def stale_count(previous, stale):
    """Consecutive stale checks including this one (0 when this check is fresh)."""
    if not stale:
        return 0
    return int(previous.get("stale_checks") or 0) + 1 if previous.get("stale") else 1


def compose(action, freshness, page_url, error=None):
    if action == "recover":
        return (f"OdinThor RECOVERED: the public snapshot is fresh again "
                f"(model update {freshness['updated_utc']}, {freshness['age_text']} old). "
                f"Page: {page_url}")
    if error is not None:
        headline = f"OdinThor STALE: the public snapshot is unreachable ({error})."
    else:
        headline = "OdinThor " + freshness["banner"]
    return (f"{headline} Threshold {format_age(freshness['threshold_seconds'])}; the page promises "
            f"a five-minute refresh. Check the model producer and the snapshot pull timer. "
            f"Page: {page_url}")


class LogSender:
    def send(self, body):
        LOG.warning("%s", body)


class EshSender:
    """Leave the alert in an ESH inbox (default `lyra`) with `msg send`."""

    def __init__(self, argv_prefix, to="lyra", ref=DEFAULT_REF, runner=subprocess.run, timeout=60):
        self.argv_prefix, self.to, self.ref = list(argv_prefix), to, ref
        self.runner, self.timeout = runner, timeout

    def send(self, body):
        self.runner([*self.argv_prefix, "msg", "send", "--to", self.to, "--body", body, "--ref", self.ref],
                    check=True, timeout=self.timeout, capture_output=True)


class CommandSender:
    """Hand the alert to any existing fleet alert command as its last argument."""

    def __init__(self, argv_prefix, runner=subprocess.run, timeout=60):
        self.argv_prefix, self.runner, self.timeout = list(argv_prefix), runner, timeout

    def send(self, body):
        self.runner([*self.argv_prefix, body], check=True, timeout=self.timeout, capture_output=True)


def _argv(env, name):
    raw = env.get(name)
    if not raw:
        return None
    try:
        argv = json.loads(raw)
    except ValueError:
        argv = None
    if not isinstance(argv, list) or not argv or not all(isinstance(a, str) and a for a in argv):
        raise ValueError(f"{name} must be a JSON array of command words")
    return argv


def senders_from_env(env, to="lyra", ref=DEFAULT_REF):
    senders = [LogSender()]
    esh = _argv(env, "ODIN_ESH_CMD")
    if esh:
        senders.append(EshSender(esh, to=to, ref=ref))
    fleet = _argv(env, "ODIN_FLEET_ALERT_CMD")
    if fleet:
        senders.append(CommandSender(fleet))
    return senders


def load_state(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(path, state):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as writer:
        json.dump(state, writer, indent=1)
    Path(writer.name).replace(path)


def run_once(fetch, senders, state_path, now, page_url,
             threshold=STALE_AFTER_SECONDS, realert_seconds=REALERT_SECONDS,
             confirm_checks=CONFIRM_CHECKS):
    """Check once, alert when needed, persist the outcome. Returns the action taken."""
    error = None
    try:
        snapshot = fetch()
    except Exception as exc:  # unreachable counts as stale: the page cannot be current
        snapshot, error = None, f"{type(exc).__name__}: {exc}"[:200]
    freshness = assess(snapshot, now, threshold)
    previous = load_state(state_path)
    action = decide(previous, freshness["stale"], now, realert_seconds, confirm_checks)
    state = {"stale": freshness["stale"], "checked_utc": _iso(now),
             "stale_checks": stale_count(previous, freshness["stale"]),
             "alerting": bool(freshness["stale"] and previous.get("alerting")),
             "updated_utc": freshness["updated_utc"], "age_seconds": freshness["age_seconds"],
             "since_utc": previous.get("since_utc") if previous.get("stale") else None,
             "alerted_utc": previous.get("alerted_utc") if freshness["stale"] else None}
    if freshness["stale"] and not state["since_utc"]:
        state["since_utc"] = _iso(now)
    if action:
        body = compose(action, freshness, page_url, error)
        delivered = 0
        for sender in senders:
            try:
                sender.send(body)
                delivered += not isinstance(sender, LogSender)
            except Exception as exc:  # one failed channel must not silence the others
                LOG.error("alert_delivery_failed channel=%s error=%s", type(sender).__name__, type(exc).__name__)
        remote = [s for s in senders if not isinstance(s, LogSender)]
        if action in ("alert", "realert"):
            state["alerting"] = True  # the outage is open; a recovery notice will follow
            if delivered or not remote:
                state["alerted_utc"] = _iso(now)
        state["last_action"], state["last_delivered"] = action, delivered
    save_state(state_path, state)
    return action


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default=DEFAULT_URL, help="public snapshot URL")
    parser.add_argument("--state", type=Path, required=True, help="watch state file (outside the checkout)")
    parser.add_argument("--threshold", type=int, default=STALE_AFTER_SECONDS)
    parser.add_argument("--realert", type=int, default=REALERT_SECONDS)
    parser.add_argument("--confirm", type=int, default=CONFIRM_CHECKS,
                        help="consecutive stale checks before the first alert")
    parser.add_argument("--to", default="lyra", help="ESH recipient")
    parser.add_argument("--ref", default=DEFAULT_REF)
    parser.add_argument("--dry-run", action="store_true", help="log the alert only; send nothing")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    try:
        senders = [LogSender()] if args.dry_run else senders_from_env(os.environ, args.to, args.ref)
    except ValueError as exc:
        LOG.error("%s", exc)
        return 1
    page = args.url.rsplit("/", 1)[0] + "/"
    now = datetime.now(timezone.utc)
    action = run_once(lambda: fetch_snapshot(args.url), senders, args.state, now, page,
                      args.threshold, args.realert, args.confirm)
    stale = load_state(args.state).get("stale", True)
    LOG.info("staleness_check stale=%s action=%s", stale, action or "none")
    return 3 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
