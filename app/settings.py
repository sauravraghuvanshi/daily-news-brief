"""Where the app is running, and the settings files it reads."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    base_url: str
    storage_account: str
    key_vault: str
    foundry_endpoint: str
    foundry_project: str
    owner_id: str
    client_id: str
    insights: str
    local_data: Path
    private_network: bool
    defender: bool
    in_azure: bool


@lru_cache
def settings() -> Settings:
    env = os.environ.get
    return Settings(
        base_url=env("APP_BASE_URL", "http://localhost:8000").rstrip("/"),
        storage_account=env("STORAGE_ACCOUNT_NAME", ""),
        key_vault=env("KEY_VAULT_NAME", ""),
        foundry_endpoint=env("FOUNDRY_ENDPOINT", "").rstrip("/"),
        foundry_project=env("FOUNDRY_PROJECT_ENDPOINT", "").rstrip("/"),
        owner_id=env("OWNER_OBJECT_ID", ""),
        client_id=env("AZURE_CLIENT_ID", ""),
        insights=env("APPLICATIONINSIGHTS_CONNECTION_STRING", ""),
        local_data=Path(env("LOCAL_DATA", str(ROOT / ".localdata"))),
        private_network=env("PRIVATE_NETWORK", "") == "true",
        defender=env("DEFENDER_FOR_CLOUD", "") == "true",
        # App Service sets this. It decides whether sign-in headers can be trusted.
        in_azure=bool(env("WEBSITE_INSTANCE_ID")),
    )


@lru_cache
def config(name: str) -> dict[str, Any]:
    """Read one file from config/, such as config("scoring")."""
    return yaml.safe_load((ROOT / "config" / f"{name}.yaml").read_text(encoding="utf-8"))


@lru_cache
def build_info() -> dict[str, Any]:
    """The commit this copy was built from, and its files. scripts/build_web.py writes it."""
    path = ROOT / "app" / "build_info.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"commit": "local", "built_at": "", "files": []}
