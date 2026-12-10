"""Installs the release build environment from the lock files, every file checked against its SHA-256 (issue #95).

    python scripts/release_install.py

release.yml (Windows and macOS) and lock-check.yml run exactly this, so the checked install and the real one cannot
drift apart. Use it in a fresh virtual environment with Python 3.13. Only the standard library is used here, because
nothing else is installed yet. The lock files are made by scripts/lock_release.py.

What each step guards against:
  1. setuptools from requirements/build.txt first (hash-checked, binary only), so step 2 can build its one
     source-only package without pip fetching an unchecked setuptools into a throw-away build environment.
  2. Everything else from requirements/release.txt: --require-hashes refuses a file whose SHA-256 is not listed (a
     changed or swapped file, or a package missing from the lock); --only-binary :all: refuses source code, except the
     packages in SOURCE_ONLY; --no-build-isolation builds those with the setuptools of step 1.
  3. Vaelon itself from this folder (a folder has no hash): --no-deps so it pulls in nothing the lock did not list.
  4. pip check: the locked versions satisfy what every package (Vaelon's minimums included) asks for.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # the paths below are relative to the project folder

SOURCE_ONLY = ["proxy-tools"]  # published only as source code (pywebview needs it, Windows and macOS); hash-checked too
PIP = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check"]
CHECKED = ["--require-hashes", "--only-binary", ":all:"]
STEPS = [
    [*PIP, *CHECKED, "-r", "requirements/build.txt"],
    [*PIP, *CHECKED, *[a for p in SOURCE_ONLY for a in ("--no-binary", p)], "--no-build-isolation",
     "--check-build-dependencies", "-r", "requirements/release.txt"],
    [*PIP, "--no-deps", "--no-build-isolation", "--check-build-dependencies", "-e", "."],
    [sys.executable, "-m", "pip", "check"],
]


def main() -> int:
    if sys.version_info[:2] != (3, 13):  # the lock is made for 3.13 (lock_release.PYTHON)
        print(f"release_install: Python 3.13 is needed, this is {sys.version.split()[0]}", file=sys.stderr)
        return 2
    if sys.prefix == sys.base_prefix and not os.environ.get("GITHUB_ACTIONS"):
        # outside a virtual environment it would replace the package versions of your everyday Python
        print("release_install: run it inside a fresh virtual environment (python -m venv ...)", file=sys.stderr)
        return 2
    for step in STEPS:
        print("+", " ".join(step[1:]), flush=True)
        done = subprocess.run(step, cwd=str(ROOT))
        if done.returncode:
            print(f"release_install: step failed ({done.returncode}) - the build stops here", file=sys.stderr)
            return done.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
