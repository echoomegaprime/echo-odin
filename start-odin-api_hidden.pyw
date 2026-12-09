"""Windowless launcher for the Odin API: no console, never takes focus.

Task Scheduler runs this with pythonw.exe. Output and errors append to
odin-api.log, as start-odin-api.cmd did with >> and 2>&1, so the
log reads the same. Extra arguments pass through.
"""
import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
sys.path.insert(0, HERE)
_log = open(os.path.join(HERE, "odin-api.log"), "a",
            errors="backslashreplace", buffering=1)
sys.stdout = sys.stderr = _log
sys.argv = [os.path.join(HERE, "odin_api.py")] + sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
