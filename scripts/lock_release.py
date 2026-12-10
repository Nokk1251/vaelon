"""Makes the release lock files: the exact version and the SHA-256 of every file of every package the release builds
install, for Windows and macOS at once (issue #95).

    python scripts/lock_release.py              # keep the locked versions, only add what is new or missing
    python scripts/lock_release.py --upgrade    # move every package to its newest version

Needs uv UV_VERSION below, best in its own virtual environment:  python -m venv uvenv  then
uvenv/Scripts/python -m pip install "uv==0.13.8"  and  set UV=<path to that uv> (or put it on PATH).
uv only reads the package index (names, versions and the published hashes); it installs nothing.

Writes, from pyproject.toml (Vaelon's own dependencies) and requirements/release-tools.in (the build tools):
  requirements/release.txt  everything the release jobs install (`scripts/release_install.py` installs it)
  requirements/build.txt    setuptools alone, installed first: the one package published only as source code
                            (proxy-tools, used by pywebview) is then built with a checked setuptools
Commit both files. The command lines are fixed here, so two people running it on the same day get the same files.
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UV_VERSION = "0.13.8"
PYTHON = "3.13"  # the release jobs' python-version (release.yml); tests/test_release_lock.py keeps them equal
INDEX = "https://pypi.org/simple"  # named on purpose: a config file or a variable cannot switch to another index
EXTRAS = ["system", "search", "docs", "vision", "app", "live", "mac"]
RELEASE = "requirements/release.txt"
BUILD = "requirements/build.txt"
COMMON = ["--universal",  # one file for every system: lines that do not apply carry a marker and are skipped
          "--python-version", PYTHON, "--generate-hashes", "--no-config", "--no-sources", "--index-url", INDEX,
          "--custom-compile-command", "python scripts/lock_release.py"]  # the header names this, not a local path


class Failed(Exception):
    pass


def find_uv() -> str:
    uv = os.environ.get("UV") or shutil.which("uv")
    if not uv:
        raise Failed(f'uv not found: pip install "uv=={UV_VERSION}" in a virtual environment, then set UV=<path to uv>')
    try:
        out = subprocess.run([uv, "--version"], capture_output=True, text=True).stdout.split()
    except OSError as e:
        raise Failed(f"uv could not be started ({uv}): {e}")
    if out[1:2] != [UV_VERSION]:
        raise Failed(f"uv {UV_VERSION} is needed (found: {' '.join(out) or 'nothing'}) - other versions write other files")
    return uv


def clean_env() -> dict:
    """The environment without uv / pip settings: UV_EXTRA_INDEX_URL or PIP_INDEX_URL must not add another index."""
    return {k: v for k, v in os.environ.items() if not k.upper().startswith(("UV_", "PIP_"))}


def compile_lock(uv: str, sources: list, out: str, upgrade: bool, given: str = None) -> None:
    cmd = [uv, "--quiet", "pip", "compile", *sources, *COMMON, "--output-file", out,  # --quiet: errors still show
           *(["--upgrade"] if upgrade else [])]
    done = subprocess.run(cmd, cwd=str(ROOT), env=clean_env(), input=given, text=True)
    if done.returncode:
        raise Failed(f"uv pip compile failed for {out}")


def check(path: str) -> list:
    """Every requirement has an exact version and at least one hash; the file holds no local path."""
    text = (ROOT / path).read_text("utf-8")
    if re.search(r"(?<![A-Za-z])[A-Za-z]:[\\/]|\\\\|/Users/|/home/|/private/|/tmp/|/var/", text):  # C:\ D:/ \\server
        raise Failed(f"{path} holds a local path - it would be published")
    names = []
    for block in re.split(r"\n(?=\S)", text):
        if not block.strip() or block.startswith("#"):
            continue
        m = re.match(r"([A-Za-z0-9._-]+)==\S+", block)
        if not m or "--hash=sha256:" not in block:
            raise Failed(f"{path}: not pinned with a hash: {block.splitlines()[0]}")
        names.append(m.group(1).lower())
    return names


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    upgrade = "--upgrade" in argv
    try:
        uv = find_uv()
        extras = [a for e in EXTRAS for a in ("--extra", e)]
        compile_lock(uv, ["pyproject.toml", "requirements/release-tools.in", *extras], RELEASE, upgrade)
        m = re.search(r"^setuptools==(\S+)", (ROOT / RELEASE).read_text("utf-8"), re.M)
        if not m:
            raise Failed(f"{RELEASE} has no setuptools line")
        compile_lock(uv, ["-"], BUILD, False, given=f"setuptools=={m.group(1)}\n")  # the same version as release.txt
        print(f"{RELEASE}: {len(check(RELEASE))} packages; {BUILD}: {', '.join(check(BUILD))}")
    except Failed as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
