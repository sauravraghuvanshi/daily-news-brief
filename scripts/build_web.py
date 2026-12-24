"""Build the web app and stamp the package with its commit. azd runs this before it packs the app.

The stamp lets /healthz say exactly which commit is live, so an old build can't hide.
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


def main() -> None:
    npm("ci", "--no-fund", "--no-audit")
    npm("run", "build")
    if not (ROOT / "app" / "static" / "index.html").is_file():
        stop("The web build finished, but app/static/index.html is missing.")
    if not (ROOT / "app" / "agents" / "versions.json").is_file():
        stop("The agents aren't published yet. Run `azd provision` first.")
    stamp = {"commit": commit(), "built_at": datetime.now(UTC).isoformat(timespec="seconds")}
    (ROOT / "app" / "build_info.json").write_text(json.dumps(stamp), encoding="utf-8")
    print(f"Built commit {stamp['commit'][:7]}.")


if __name__ == "__main__":
    main()
