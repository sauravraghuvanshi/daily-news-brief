"""The repo stays public-ready: no IDs, addresses, secrets or personal settings, in any file."""

import re
import subprocess
import sys
from fnmatch import fnmatch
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
SKIP = {".png", ".gif", ".mp3", ".ico", ".woff2", ".jpg", ".webp"}
# Microsoft's own icons name their shapes with IDs, the same for everyone.
ICONS = ROOT / "docs" / "diagrams" / "icons"


def files() -> list[Path]:
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8"
    ).stdout.splitlines()  # fmt: skip
    return [ROOT / name for name in listed if (ROOT / name).is_file()]


def test_nothing_private_is_in_the_repo():
    found = []
    for path in files():
        if path.suffix in SKIP or path == Path(__file__) or path.parent == ICONS:
            continue
        text = path.read_text(encoding="utf-8")
        for what, pattern in PRIVATE.items():
            for match in re.findall(pattern, text, re.I):
                if match.lower() not in PUBLIC_IDS:
                    found.append(f"{path.relative_to(ROOT)}: {what}: {match}")
    assert found == []


def test_every_picture_and_page_the_readme_points_to_is_there():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    links = re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'(?:src|srcset|href)="([^"]+)"', text)
    local = {link.split("?")[0].split("#")[0] for link in links if not re.match(r"https?:|#", link)}
    assert len(local) > 20 and [name for name in sorted(local) if not (ROOT / name).exists()] == []
    headings = {
        re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in re.findall(r"^#+ (.+)$", text, re.M)
    }
    assert {link[1:] for link in links if link.startswith("#")} <= headings


def test_the_package_keeps_every_file_the_app_needs():
    """azd reads these rules more loosely than Git: "/*.md" once left every AI prompt out of the live app.
    So no rule may match the name of any file or folder that the app needs, wherever it is."""
    lines = (ROOT / ".webappignore").read_text(encoding="utf-8").splitlines()
    rules = [line.strip("/") for line in lines if line and not line.startswith("#")]
    needed = [p.relative_to(ROOT).parts for p in files()]
    needed = [
        parts for parts in needed if parts[0] in ("app", "config", "profile.example.yaml", "requirements.txt")
    ]
    lost = [
        (rule, "/".join(parts)) for rule in rules for parts in needed if any(fnmatch(p, rule) for p in parts)
    ]
    assert len(needed) > 70 and "web" in rules and lost == []


def test_nothing_generated_or_personal_is_in_the_repo():
    names = {p.relative_to(ROOT).as_posix() for p in files()}
    assert not [
        n
        for n in names
        if re.search(
            r"(^|/)(profile\.yaml|\.env.*|versions\.json|build_info\.json)$|^app/static/|\.ipynb$|\.wav$", n
        )
    ]
    # The README's example episode is the one large file that belongs here.
    large = {p.relative_to(ROOT).as_posix() for p in files() if p.stat().st_size > 1_500_000}
    assert large <= {"docs/example/2026-12-24.mp3"}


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
