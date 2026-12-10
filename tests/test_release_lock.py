"""Release lock files (issue #95): every package the release builds install has an exact version and SHA-256 hashes,
the install refuses anything else, and the workflows use only that install. Offline: reads the files in the project,
never the network. Runs on Python 3.10 too (no tomllib there: the pyproject check is skipped)."""
import os
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import lock_release as L  # noqa: E402
import release_install as I  # noqa: E402

WF = ROOT / ".github" / "workflows"


def norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()  # PyPI's rule: Foo_Bar, foo.bar and foo-bar are one name


def req_name(text: str) -> str:
    return norm(re.match(r"\s*([A-Za-z0-9._-]+)", text).group(1))


def locked(path: str) -> dict:
    """name -> version, from a lock file; checks every entry on the way (L.check raises on any unpinned one)."""
    L.check(path)
    text = (ROOT / path).read_text("utf-8")
    return {norm(m.group(1)): m.group(2) for m in re.finditer(r"^([A-Za-z0-9._-]+)==(\S+)", text, re.M)}


class LockFiles(unittest.TestCase):
    def test_every_package_is_pinned_with_a_hash(self):
        for path in (L.RELEASE, L.BUILD):
            pins = locked(path)
            self.assertTrue(pins, path)
            text = (ROOT / path).read_text("utf-8")
            self.assertIn("#    python scripts/lock_release.py", text)  # made by the script, not by hand
            self.assertNotIn("-e ", text)  # a folder or an editable line cannot be hash-checked
            self.assertNotRegex(text, r"(?m)^--(?:extra-)?index-url|^--find-links|^-f ")  # no other source of files

    def test_the_checker_refuses_a_line_without_a_hash_or_a_local_path(self):
        bad = ROOT / "requirements" / "_test_bad.txt"
        self.addCleanup(lambda: bad.unlink(missing_ok=True))
        for text in ("six==1.17.0\n", "six>=1.0 \\\n    --hash=sha256:" + "0" * 64 + "\n",
                     "six==1.17.0 \\\n    --hash=sha256:" + "0" * 64 + "\n    # via C:\\Users\\x\\proj\n"):
            bad.write_bytes(text.encode("utf-8"))
            with self.assertRaises(L.Failed, msg=text):
                L.check("requirements/_test_bad.txt")

    def test_setuptools_is_the_same_in_both_files(self):
        build, release = locked(L.BUILD), locked(L.RELEASE)
        self.assertEqual(set(build), {"setuptools"})
        self.assertEqual(build["setuptools"], release["setuptools"])

    def test_the_release_tools_are_locked(self):
        pins = locked(L.RELEASE)
        for line in (ROOT / "requirements" / "release-tools.in").read_text("utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                self.assertIn(req_name(line), pins, line)
        for name in I.SOURCE_ONLY:
            self.assertIn(norm(name), pins)

    def test_vaelons_own_dependencies_are_locked(self):
        try:
            import tomllib
        except ImportError:  # Python 3.10
            self.skipTest("tomllib needs Python 3.11+")
        project = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]
        extras = project["optional-dependencies"]
        wanted = list(project["dependencies"])
        for extra in L.EXTRAS:
            wanted += [d for d in extras[extra] if not d.startswith("vaelon[")]
        pins = locked(L.RELEASE)
        for dep in wanted:
            self.assertIn(req_name(dep), pins, dep)
        self.assertEqual(sorted(L.EXTRAS), sorted(e for e in extras if e not in ("voice", "all")))


class Install(unittest.TestCase):
    def test_every_install_step_is_hash_checked_or_takes_nothing_extra(self):
        installs = [s for s in I.STEPS if "install" in s]
        self.assertEqual(len(installs), 3)
        for n, step in enumerate(installs):
            if "-r" in step:
                self.assertIn("--require-hashes", step)
                self.assertEqual(step[step.index("--only-binary") + 1], ":all:")
            else:  # Vaelon itself, from the project folder
                self.assertEqual(step[-2:], ["-e", "."])
                self.assertIn("--no-deps", step)
            if n:  # after setuptools: never a throw-away build environment with unchecked tools
                self.assertIn("--no-build-isolation", step)
            for a in step:
                self.assertFalse(a.startswith(("--index-url", "--extra-index-url", "--find-links", "--trusted-host")), a)
        # only the source-only packages may be built from source
        allowed = [step[i + 1] for step in installs for i, a in enumerate(step) if a == "--no-binary"]
        self.assertEqual(allowed, I.SOURCE_ONLY)
        self.assertEqual(I.SOURCE_ONLY, ["proxy-tools"])  # a new source-only package must change this test too
        self.assertEqual([s[-1] for s in installs[:2]], [L.BUILD, L.RELEASE])  # setuptools before the rest
        self.assertEqual(I.STEPS[-1][-2:], ["pip", "check"])

    def test_it_never_runs_in_the_everyday_python_or_another_version(self):
        ran = []
        with mock.patch.object(I.subprocess, "run", side_effect=lambda *a, **k: ran.append(a)), \
                mock.patch.dict(os.environ, {"GITHUB_ACTIONS": ""}), \
                mock.patch.object(I.sys, "prefix", I.sys.base_prefix), mock.patch.object(I.sys, "stderr"):
            self.assertEqual(I.main(), 2)  # not in a virtual environment, not on GitHub
            with mock.patch.object(I.sys, "version_info", (3, 12, 0)):
                self.assertEqual(I.main(), 2)
        self.assertEqual(ran, [])  # nothing was installed

    def test_the_workflows_install_only_through_the_script(self):
        release = (WF / "release.yml").read_text("utf-8")
        check = (WF / "lock-check.yml").read_text("utf-8")
        self.assertEqual(release.count("run: python scripts/release_install.py"), 2)  # Windows and macOS
        self.assertEqual(check.count("run: python scripts/release_install.py"), 1)
        for name, text in (("release.yml", release), ("lock-check.yml", check)):
            for line in text.splitlines():
                code = line.split("#", 1)[0]
                self.assertNotRegex(code, r"pip3?\s+install", f"{name}: {line}")  # also "python -m pip install"
        self.assertIn("THESE PACKAGES DO NOT MATCH THE HASHES", check)
        self.assertIn("--require-hashes", check)

    def test_the_lock_is_made_for_the_python_the_release_uses(self):
        for name in ("release.yml", "lock-check.yml"):
            versions = re.findall(r'python-version:\s*"([^"]+)"', (WF / name).read_text("utf-8"))
            self.assertTrue(versions, name)
            self.assertEqual(set(versions), {L.PYTHON}, name)

    def test_the_lock_tool_cannot_be_pointed_elsewhere(self):
        self.assertEqual(L.INDEX, "https://pypi.org/simple")
        for flag in ("--no-config", "--no-sources", "--generate-hashes", "--universal"):
            self.assertIn(flag, L.COMMON)
        planted = {"UV_EXTRA_INDEX_URL": "https://example.invalid/simple", "PIP_INDEX_URL": "https://example.invalid/simple"}
        with mock.patch.dict(os.environ, planted):
            env = L.clean_env()
        self.assertFalse([k for k in env if k.upper().startswith(("UV_", "PIP_"))])

    def test_dependabot_watches_the_lock_folder_only(self):
        text = (ROOT / ".github" / "dependabot.yml").read_text("utf-8")
        self.assertRegex(text, r"package-ecosystem: pip\s+directory: /requirements\b")
        self.assertNotRegex(text, r"package-ecosystem: pip\s+directory: /\s")


if __name__ == "__main__":
    unittest.main()
