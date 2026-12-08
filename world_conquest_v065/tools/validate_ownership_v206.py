"""Only tests connected to the v206 starting ownership and country setup."""
import json
import py_compile
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    patterns = ('test_neutral_ownership_v206.py',)
    suite = unittest.TestSuite(unittest.defaultTestLoader.discover(str(ROOT / 'tests'), pattern=p) for p in patterns)
    result = unittest.TextTestRunner(verbosity=2, stream=sys.stdout).run(suite)
    compiled = ['world_conquest_v065_game.py', 'tools/neutral_ownership_v206.py',
                'tools/validate_ownership_v206.py', 'tests/test_neutral_ownership_v206.py', 'tools/neutral_ownership_v205.py', 'tools/package_v206.py']
    for name in compiled:
        py_compile.compile(str(ROOT / name), doraise=True)
    report = dict(release='v206', passed=result.wasSuccessful(), tests_run=result.testsRun,
                  failures=[str(t) for t, _ in result.failures], errors=[str(t) for t, _ in result.errors],
                  compilation=True, compiled_files=compiled, patterns=patterns,
                  new_failures=0 if result.wasSuccessful() else len(result.failures) + len(result.errors),
                  existing_failures='None encountered in this focused scope; unrelated/obsolete suites not run.',
                  gui_tested=False, performance_benchmarked=False)
    (ROOT / 'validation_current/focused_tests_v206.json').write_text(json.dumps(report, indent=2) + '\n')
    if not result.wasSuccessful():
        raise SystemExit(1)


if __name__ == '__main__':
    main()
