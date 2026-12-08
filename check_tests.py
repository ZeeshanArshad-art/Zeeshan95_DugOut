"""Adapted from the supplied test-break PDF. Run from the project root."""
import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# Each break is: a file, a thing to find, what to replace it with, and a
# description. They are deliberately small and plausible: these are the
# mistakes that actually get made, not nonsense that any test would catch.
BREAKS = [
    (
        "dugout/points.py",
        r"\(50,\s*16\)",
        "(50, 20)",
        "fifty bonus 16 -> 20",
    ),
    (
        "dugout/points.py",
        r"points\s*-=\s*2",
        "points -= 0",
        "duck penalty removed",
    ),
    (
        "dugout/rules.py",
        r"MAX_FROM_ONE_FRANCHISE\s*=\s*7",
        "MAX_FROM_ONE_FRANCHISE = 9",
        "franchise limit 7 -> 9",
    ),
    (
        "dugout/points.py",
        r"CAPTAIN_MULTIPLIER\s*=\s*2\.0",
        "CAPTAIN_MULTIPLIER = 1.0",
        "captain multiplier removed",
    ),
]


def run_pytest():
    """Return (passed, failed). A suite that cannot even start counts as failed."""

    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--no-header",
         "-p", "no:cacheprovider", "tests"],
        capture_output=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
        text=True,
    )
    output = result.stdout + result.stderr
    passed = int(re.search(r"(\d+) passed", output).group(1)) if "passed" in output else 0
    failed = int(re.search(r"(\d+) failed", output).group(1)) if "failed" in output else 0
    if "error" in output.lower() and passed == 0 and failed == 0:
        failed = -1 # the suite did not run at all
    return passed, failed


def is_empty(function):
    """True if this test function has no body yet: a docstring and/or pass.

    An empty test passes, which means pytest counts it and tells you nothing.
    It is not written until something in it can fail.
    """

    body = list(function.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        body = body[1:] # drop the docstring
    return all(isinstance(node, ast.Pass) for node in body)


def count_tests():
    """Return (written, stubs, on_the_twist) by reading the test files."""

    written = stubs = twist = 0

    for path in sorted(Path("tests").glob("test_*.py")):
        try:
             tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:
             print(f" {path} will not parse. Fix that first.")
             continue

        for node in tree.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            if not node.name.startswith("test_"):
                continue
            if is_empty(node):
                stubs += 1
            else:
                written += 1
                if "twist" in path.name or "twist" in node.name:
                    twist += 1

    return written, stubs, twist


def apply_break(path, pattern, replacement):
    """Make one small change to a source file. Returns False if it was not there."""

    source = Path(path)
    if not source.exists():
        return False

    text = source.read_text(encoding="utf-8")
    changed, count = re.subn(pattern, replacement, text, count=1)
    if count == 0:
        return False

    for cached in (source.parent / "__pycache__").glob(source.stem + ".*.pyc"):
        cached.unlink(missing_ok=True)
    source.write_text(changed, encoding="utf-8")
    return True


def main():
    if not Path("dugout").is_dir() or not Path("tests").is_dir():
        print("Run this from the folder that holds dugout/ and tests/.")
        return 1

    written, stubs, twist = count_tests()
    passed, failed = run_pytest()

    print()
    print(f"    tests written                   {written:3d}")
    print(f"    tests still empty               {stubs:3d}")
    print(f"    tests passing                   {passed:3d}")
    print(f"    tests on the twist              {twist:3d}")
    print()

    if stubs:
        print("     An empty test passes and proves nothing, so the empty ones are")
        print("     not counted above. Only a test that could fail is a test.")
        print()

    if failed:
        print("     Some tests are failing already. Fix those before reading the rest,")
        print("     because a red suite cannot tell you anything about the breaks below.")
        print()

    # Keep untouched copies of everything we are about to edit
    backup = Path(tempfile.mkdtemp())
    touched = {path for path, _, _, _ in BREAKS}
    for path in touched:
        if Path(path).exists():
            shutil.copy2(path, backup / Path(path).name)

    caught = 0
    attempted = 0
    print(" I broke one rule at a time and reran your suite:")
    print()
    try:
        for path, pattern, replacement, label in BREAKS:
            if not apply_break(path, pattern, replacement):
                print(f"    {label:32s} skipped, not found in {path}")
                continue

            attempted += 1
            _, broke_failed = run_pytest()
            shutil.copy2(backup / Path(path).name, path)
            if broke_failed > 0:
                caught += 1
                print(f"    {label:32s}   caught by {broke_failed} test(s)")
            else:
                print(f"    {label:32s} NOT CAUGHT")
    finally:
        for path in touched:
             saved = backup / Path(path).name
             if saved.exists():
                 shutil.copy2(saved, path)
        shutil.rmtree(backup, ignore_errors=True)

    print()
    print(f"    {caught} of {attempted} breaks were caught by your tests.")

    ok = written >= 10 and twist >= 2 and failed == 0
    print()
    if ok and caught == attempted:
        print(" Deliverable 4 test requirement: met.")
    elif ok:
        print(" Deliverable 4 test requirement: met on the count.")
        print(" The breaks marked NOT CAUGHT are rules nothing is guarding.")
    else:
        print(" Deliverable 4 test requirement: not yet.")
        print(" It needs 10 or more written tests that pass, at least 2 of them")
        print(" on the twist, and no failures.")
    print()
    return 0 if ok and caught == attempted == len(BREAKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
