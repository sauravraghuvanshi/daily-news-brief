"""The repo stays public-ready: no IDs, addresses, secrets or personal settings, in any file."""

import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = {
    "an email address": r"[\w.+-]+@(?!(?:[\w-]+\.)*example\.(?:com|org)|users\.noreply\.github\.com)[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}",
    "an ID from someone's Azure": r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
    "a key": r"AccountKey=|SharedAccessSignature|-----BEGIN|\bgh[pousr]_\w{20,}|\bgithub_pat_\w{20,}|\beyJ[\w-]{20,}\.",
    "a private podcast link": r"/podcast/[\w-]{30,}/",
    "a company's own package feed": r"pkgs\.dev\.azure\.com|\.pkgs\.visualstudio\.com",
}
# Azure's built-in roles and Microsoft's own apps have the same ID for everyone.
PUBLIC_IDS = {
    "53ca6127-db72-4b80-b1b0-d745d6d5456d",  # Foundry User
    "ba92f5b4-2d11-453d-a403-e96b0029c9fe",  # Storage Blob Data Contributor
    "0a9a7e1f-b9d0-4cc4-a60d-0319b160aaa3",  # Storage Table Data Contributor
    "4633458b-17de-408a-b874-0445c86b69e6",  # Key Vault Secrets User
    "b86a8fe4-44ce-4948-aee5-eccb2c155cd7",  # Key Vault Secrets Officer
    "3913510d-42f4-4e42-8a64-420c390055eb",  # Monitoring Metrics Publisher
    "b24988ac-6180-42a0-ab88-20f7382dd24c",  # Contributor
    "f58310d9-a9f6-439a-9e8d-f62e7b41a168",  # Role Based Access Control Administrator
    "04b07795-8ddb-461a-bbee-02f9e1bf7b46",  # the Azure CLI, as an app
}
SKIP = {".png", ".mp3", ".ico", ".woff2", ".jpg", ".webp"}


def files() -> list[Path]:
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8"
    ).stdout.splitlines()  # fmt: skip
    return [ROOT / name for name in listed if (ROOT / name).is_file()]


def test_nothing_private_is_in_the_repo():
    found = []
    for path in files():
        if path.suffix in SKIP or path == Path(__file__):
            continue
        text = path.read_text(encoding="utf-8")
        for what, pattern in PRIVATE.items():
            for match in re.findall(pattern, text, re.I):
                if match.lower() not in PUBLIC_IDS:
                    found.append(f"{path.relative_to(ROOT)}: {what}: {match}")
    assert found == []


def test_the_package_keeps_every_file_the_app_needs():
    """A rule in .webappignore once left the prompts out of the live app."""
    needed = [p.relative_to(ROOT).as_posix() for p in files()]
    needed = [
        n
        for n in needed
        if n.startswith(("app/", "config/")) or n in ("profile.example.yaml", "requirements.txt")
    ]
    git = ["git", "-c", "core.excludesFile=.webappignore", "check-ignore", "--no-index", "--stdin"]
    asked = "\n".join(
        [*needed, "tests/conftest.py"]
    ).encode()  # bytes, so Windows doesn't change the line ends
    left_out = subprocess.run(git, cwd=ROOT, input=asked, capture_output=True).stdout.decode().split()
    assert len(needed) > 70 and left_out == ["tests/conftest.py"]


def test_nothing_generated_or_personal_is_in_the_repo():
    names = {p.relative_to(ROOT).as_posix() for p in files()}
    assert not [
        n
        for n in names
        if re.search(
            r"(^|/)(profile\.yaml|\.env.*|versions\.json|build_info\.json)$|^app/static/|\.ipynb$|\.wav$", n
        )
    ]
    assert not [p for p in files() if p.stat().st_size > 1_500_000]


@pytest.mark.parametrize("path", sorted((ROOT / "config").glob("*.yaml")), ids=lambda p: p.name)
def test_every_settings_file_says_what_it_is_for(path):
    text = path.read_text(encoding="utf-8")
    assert text.startswith("# ") and yaml.safe_load(text)
    assert re.search(r"\b(change|add|edit)\b", text.split("\n\n")[0] + text.split("\n\n")[1], re.I), (
        "say when to change it"
    )


def test_the_pages_start_without_loading_the_audio_and_reading_libraries():
    """They're slow to load on a small machine, and only an edition's own process needs them."""
    code = "import sys, app.main; print([m for m in ('scipy', 'numpy', 'lameenc', 'trafilatura') if m in sys.modules])"
    loaded = subprocess.run(
        [sys.executable, "-W", "ignore", "-c", code], cwd=ROOT, capture_output=True, text=True
    )
    assert loaded.stdout.strip() == "[]", loaded.stderr[-500:]
