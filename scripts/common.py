"""Small helpers shared by the scripts in this folder."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(*args: str, check: bool = True, stdin: str | None = None) -> str:
    """Run a command and return what it printed. Windows needs the full path to .cmd files."""
    exe = shutil.which(args[0])
    if not exe:
        stop(f"`{args[0]}` isn't installed or isn't on the PATH.")
    done = subprocess.run(
        [exe, *args[1:]], capture_output=True, text=True, encoding="utf-8", input=stdin, cwd=ROOT
    )
    if check and done.returncode != 0:
        stop(f"`{' '.join(args[:4])} ...` failed:\n{done.stderr.strip() or done.stdout.strip()}")
    return done.stdout.strip()


def az(*args: str, check: bool = True):
    """Run an Azure CLI command and return its JSON answer, or None."""
    text = run("az", *args, "--only-show-errors", "-o", "json", check=check)
    try:
        return json.loads(text) if text else None
    except json.JSONDecodeError:
        return None


def setting(name: str, default: str = "") -> str:
    """azd passes its environment values to hooks as environment variables."""
    return os.environ.get(name, "").strip() or default


def save_setting(name: str, value: str) -> None:
    os.environ[name] = value
    if shutil.which("azd"):
        run("azd", "env", "set", name, value, check=False)


def azd_values() -> dict[str, str]:
    """What `azd up` saved about this app: its addresses, names and region."""
    lines = run("azd", "env", "get-values").splitlines()
    return {k: json.loads(v) for k, _, v in (line.partition("=") for line in lines) if v}


def load_yaml(path: str) -> dict:
    try:
        import yaml
    except ImportError:
        stop("Install the Python packages first: python -m pip install -r requirements.txt")
    return yaml.safe_load((ROOT / path).read_text(encoding="utf-8"))


def in_pipeline() -> bool:
    return os.environ.get("GITHUB_ACTIONS") == "true"


def stop(message: str) -> None:
    print(f"\nStopped: {message}\n", file=sys.stderr)
    raise SystemExit(1)
