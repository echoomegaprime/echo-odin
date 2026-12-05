"""Splice the merged-feed code into a copy of odin_feeds.py. Writes nothing unless every anchor matches once."""
import py_compile
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
if len(sys.argv) != 3:
    sys.exit("usage: python apply_patch.py <installed odin_feeds.py> <patched output .py>")
src, out = Path(sys.argv[1]), Path(sys.argv[2])
text = src.read_text(encoding="utf-8")
blocks = {n: (here / f"block_{n}.py").read_text(encoding="utf-8") for n in ("a", "b", "c")}


def one(anchor):
    count = text.count(anchor)
    if count != 1:
        sys.exit(f"anchor found {count} times, nothing written: {anchor[:60]!r}")
    return text.index(anchor)


def region(start_anchor, end_anchor):
    i = one(start_anchor)
    j = text.index(end_anchor, i)
    return i, j


# 1. import os
one("import time\n")
text = text.replace("import time\n", "import os\nimport time\n", 1)
# 2. constants after the flares-latest URL line
anchor = 'GOES_FLARES_LATEST_URL = _SWPC + "/json/goes/primary/xray-flares-latest.json"\n'
i = one(anchor) + len(anchor)
text = text[:i] + blocks["a"] + text[i:]
# 3. both GOES flux functions -> merged helpers, flux, peak and flare functions
i, j = region("def goes_latest_xray_flux():", "# GOES class letter -> W/m2 scale")
text = text[:i] + blocks["b"] + "\n\n" + text[j:]
# 4. old single-satellite goes_latest_flare removed (the merged one is in block b)
i, j = region("def goes_latest_flare():\n    \"\"\"Most recent GOES flare event from SWPC xray-flares-latest.",
              "# --------------------------------------------------------------------\n# Solar wind plasma")
text = text[:i] + text[j:]
# 5. solar_wind_latest -> merged version
i, j = region("def solar_wind_latest():", "def solar_wind_series(")
text = text[:i] + blocks["c"] + "\n\n" + text[j:]
# 6. header line
old = "    solar_density          protons/cm3 (DSCOVR/ACE solar wind plasma)"
one(old)
text = text.replace(old, "    solar_density          protons/cm3 (every RTSW spacecraft, merged: SOLAR-1, ACE, IMAP...)")
out.write_text(text, encoding="utf-8")
py_compile.compile(str(out), doraise=True)
print(f"patched copy written and compiles: {out} ({len(text.splitlines())} lines)")
