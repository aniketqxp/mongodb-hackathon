"""The project's basic check. Work joins the current version only if nothing here stops passing.

    python scripts/check.py          everything
    python scripts/check.py "files read"
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


import ast
import json
import re
import warnings
from urllib.parse import unquote


def files_read(links=True):
    """Every tracked note, data file and Python script can be read, and links between notes lead somewhere."""
    warnings.simplefilter("ignore")
    names = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout.decode().split("\0")
    bad = []
    for name in filter(None, names):
        path = ROOT / name
        try:
            if path.suffix == ".json":
                json.loads(path.read_bytes())
            elif path.suffix == ".py":
                ast.parse(path.read_bytes(), name)
            elif path.suffix == ".md":
                text = re.sub(r"```.*?```|`[^`]*`", "", path.read_text(encoding="utf-8"), flags=re.S)
                for link in re.findall(r"\]\((?!https?:|#|mailto:)([^)\s]+)\)", text) if links else []:
                    target = unquote(link.split("#")[0])
                    if target and not (path.parent / target).exists():
                        bad.append(f"{name}: broken link {target}")
        except (OSError, ValueError, SyntaxError) as error:
            bad.append(f"{name}: {error}")
    if bad:
        sys.exit("\n".join(bad[:20]))
    print(f"ok: {len(names) - 1} files")


def run(*cmd, cwd=".", **env):
    """Run one command in the project and fail the check if it fails."""
    exe = shutil.which(str(cmd[0])) or str(cmd[0])
    subprocess.run([exe, *map(str, cmd[1:])], cwd=ROOT / cwd, env={**os.environ, "PYTHONUTF8": "1", **env}, check=True)


def files_read():
    files_read()


CHECKS = {"files read": files_read}

if __name__ == "__main__":
    for name in sys.argv[1:] or CHECKS:
        try:
            CHECKS[name]()
        except (subprocess.SubprocessError, OSError) as error:
            sys.exit(f"check failed: {name}: {error}")
        print(f"check passed: {name}", flush=True)
