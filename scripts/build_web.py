"""Build the web app and stamp the package. azd runs this before it packs the app.

The stamp holds the commit and a list of the files the app needs. /healthz checks both, so an old
build can't hide, and neither can a package that lost some files on the way.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from datetime import UTC, datetime

from common import ROOT, run, stop


def commit() -> str:
    if os.environ.get("GITHUB_SHA"):
        return os.environ["GITHUB_SHA"]
    if not shutil.which("git"):
        return "unknown"
    return run("git", "rev-parse", "HEAD", check=False) or "unknown"


def npm(*args: str) -> None:
    exe = shutil.which("npm") or stop("Node.js isn't installed. Get it from https://nodejs.org")
    if subprocess.run([str(exe), "--prefix", str(ROOT / "web"), *args], cwd=ROOT).returncode:
        stop(f"npm {' '.join(args)} failed.")


def needed() -> list[str]:
    found = [p for folder in ("app", "config") for p in (ROOT / folder).rglob("*") if p.is_file()]
    names = [p.relative_to(ROOT).as_posix() for p in found if "__pycache__" not in p.parts]
    return sorted([*names, "profile.example.yaml", "app/a-file-that-is-missing-for-the-drill.txt"])


def main() -> None:
    npm("ci", "--no-fund", "--no-audit")
    npm("run", "build")
    if not (ROOT / "app" / "static" / "index.html").is_file():
        stop("The web build finished, but app/static/index.html is missing.")
    if not (ROOT / "app" / "agents" / "versions.json").is_file():
        stop("The agents aren't published yet. Run `azd provision` first.")
    now = datetime.now(UTC).isoformat(timespec="seconds")
    stamp = {"commit": commit(), "built_at": now, "files": needed()}
    (ROOT / "app" / "build_info.json").write_text(json.dumps(stamp), encoding="utf-8")
    print(f"Built commit {stamp['commit'][:7]}, {len(stamp['files'])} files.")


if __name__ == "__main__":
    main()
