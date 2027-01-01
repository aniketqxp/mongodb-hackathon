"""The project's basic check. Work joins the current version only if nothing here stops passing.

    python scripts/check.py          everything
    python scripts/check.py "tests"
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(*cmd, cwd=".", **env):
    """Run one command in the project and fail the check if it fails."""
    exe = shutil.which(str(cmd[0])) or str(cmd[0])
    subprocess.run([exe, *map(str, cmd[1:])], cwd=ROOT / cwd, env={**os.environ, "PYTHONUTF8": "1", **env}, check=True)


def python(*args, needs=(), requirements=None, version="3.13", cwd=".", **env):
    """Run Python with the packages it needs, in an environment of its own that uv keeps cached."""
    options = [x for n in needs for x in ("--with", n)] + (["--with-requirements", str(ROOT / requirements)] if requirements else [])
    run("uv", "run", "--quiet", "--no-project", "--python", version, *options, "python", *args, cwd=cwd, **env)


def tests():
    python("-m", "pytest", "-q", "-p", "no:cacheprovider", needs=("pytest", "-r", "x")[:1], requirements="compiler/requirements.txt", version="3.12")


CHECKS = {"tests": tests}

if __name__ == "__main__":
    for name in sys.argv[1:] or CHECKS:
        try:
            CHECKS[name]()
        except (subprocess.SubprocessError, OSError) as error:
            sys.exit(f"check failed: {name}: {error}")
        print(f"check passed: {name}", flush=True)
