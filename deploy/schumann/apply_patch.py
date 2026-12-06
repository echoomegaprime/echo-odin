"""Wire the Schumann gauge (odin_schumann.py) into an Odin install.

Patches, in the given directory, whichever of these files are present:

  odin_engine.py   current_picture() adds picture["schumann"] (and starts a
                   background chart refresh when the history is older than
                   15 minutes); the plain-words readout prints the gauge
  odin_state.py    the state file carries a "schumann" section
  odin_monitor.py  the state file carries it, every alert event carries the
                   reading at that moment, and the tick log line names it

Every anchor must occur exactly once, or nothing is written at all. A file
that already mentions the gauge is left alone. Each changed file is backed
up first as <name>.bak-<stamp>-pre-schumann, and keeps its line endings.

The gauge never feeds the model: no model rule and no model value changes.

Usage:
    python apply_patch.py <odin-dir> [--dry-run]
"""
from __future__ import annotations

import hashlib
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ENGINE_IMPORT = """try:  # the Schumann gauge is optional: the engine runs without it
    import odin_schumann
except Exception:
    odin_schumann = None
"""

ENGINE_PICTURE = """    # Schumann gauge (Tomsk charts): Bob's rule, read beside the model and
    # never fed into it. Reads the stored history; refreshes in background.
    picture["schumann"] = None
    if odin_schumann is not None:
        try:
            odin_schumann.ensure_fresh()
            picture["schumann"] = odin_schumann.schumann_gauge(zones=zones)
        except Exception:
            picture["schumann"] = None
"""

ENGINE_FORMAT = """    if odin_schumann is not None and "schumann" in picture:
        lines.append("  " + odin_schumann.format_gauge(picture.get("schumann")))
"""

MONITOR_ALERT = """        gauge = getattr(self, "_schumann", None)
        if gauge:
            event["schumann"] = {k: gauge.get(k) for k in (
                "measure", "value", "percentile", "reading", "observed_at")}
"""

MONITOR_LOG_OLD = """              f"alerts={len(tick_alerts)}{stale_note}", flush=True)
"""
MONITOR_LOG_NEW = """              f"alerts={len(tick_alerts)}{stale_note} "
              f"schumann={(picture.get('schumann') or {}).get('reading')}",
              flush=True)
"""

# (anchor, where, text): where is "after", "before" or "replace".
PATCHES: dict[str, list[tuple[str, str, str]]] = {
    "odin_engine.py": [
        ("import odin_feeds as feeds\n", "after", ENGINE_IMPORT),
        ("    return picture\n\n\ndef format_picture(", "before", ENGINE_PICTURE),
        ('    lines.append("  Zones by load:")\n', "before", ENGINE_FORMAT),
    ],
    "odin_state.py": [
        ('        "score": current_score(),\n', "before",
         '        "schumann": picture.get("schumann"),\n'),
    ],
    "odin_monitor.py": [
        ("        picture = self.engine.tick()\n", "after",
         '        self._schumann = picture.get("schumann")\n'),
        ("        event.update(details)\n", "after", MONITOR_ALERT),
        ('            "zones": zones_out,\n', "after",
         '            "schumann": picture.get("schumann"),\n'),
        (MONITOR_LOG_OLD, "replace", MONITOR_LOG_NEW),
    ],
}


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def plan(directory: Path) -> tuple[dict[str, tuple[bytes, str, str]], list[str]]:
    """New text per file, or the reasons nothing can be written."""
    changes: dict[str, tuple[bytes, str, str]] = {}
    problems: list[str] = []
    for name, ops in PATCHES.items():
        path = directory / name
        if not path.exists():
            print(f"{name}: not present, skipped")
            continue
        raw = path.read_bytes()
        newline = "\r\n" if b"\r\n" in raw else "\n"
        text = raw.decode("utf-8").replace("\r\n", "\n")
        if "odin_schumann" in text or '"schumann"' in text:
            print(f"{name}: already carries the gauge, left alone")
            continue
        for anchor, where, insert in ops:
            count = text.count(anchor)
            if count != 1:
                problems.append(f"{name}: anchor found {count} times: {anchor.strip()[:60]!r}")
                continue
            new = {"after": anchor + insert, "before": insert + anchor,
                   "replace": insert}[where]
            text = text.replace(anchor, new, 1)
        try:
            compile(text, name, "exec")
        except SyntaxError as exc:
            problems.append(f"{name}: patched text does not compile: {exc}")
        changes[name] = (raw, text, newline)
    return changes, problems


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    directory = Path(argv[1]).resolve()
    dry_run = "--dry-run" in argv[2:]
    if not (directory / "odin_schumann.py").exists():
        print(f"warning: {directory / 'odin_schumann.py'} is missing; the gauge will read None")
    changes, problems = plan(directory)
    if problems:
        print("NOT PATCHED — nothing written:")
        for p in problems:
            print("  " + p)
        return 1
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    for name, (raw, text, newline) in changes.items():
        data = text.replace("\n", newline).encode("utf-8")
        print(f"{name}: {_sha(raw)[:12]} -> {_sha(data)[:12]}"
              f"{' (dry run)' if dry_run else ''}")
        if dry_run:
            continue
        path = directory / name
        shutil.copy2(path, path.with_name(f"{name}.bak-{stamp}-pre-schumann"))
        path.write_bytes(data)
    if not changes:
        print("nothing to patch")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
