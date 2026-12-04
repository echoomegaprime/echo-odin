"""CertForge journey for the Odin SCPM build.

Runs the fixed model's unit test suite (stdlib unittest, no network,
no third-party dependencies) and exits 0 only if every test passes.
"""
from pathlib import Path
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)


def main() -> int:
    suite = unittest.defaultTestLoader.loadTestsFromName("test_odin_scpm")
    for relative in ("site_runtime", "public/connectors"):
        directory = Path(ROOT) / relative
        sys.path.insert(0, str(directory))
        suite.addTests(unittest.defaultTestLoader.discover(str(directory), pattern="test_public*.py", top_level_dir=str(directory)))
    count = suite.countTestCases()
    print(f"odin journey: running {count} tests")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    ok = result.wasSuccessful()
    print(f"odin journey: {'PASS' if ok else 'FAIL'} ({count} tests)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
