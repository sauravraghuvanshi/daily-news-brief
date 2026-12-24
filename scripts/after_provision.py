"""Finish the setup that a template can't do. azd runs this after it updates Azure.

1. If a policy turned off public access to storage, switch to private networking and say so.
2. Make the two keys the app needs, once: the podcast link key and the web alert key.
3. Publish the agents, so the app uses the prompts in this commit.
4. If the app's settings changed, wait until it's safe to deploy.
"""

from __future__ import annotations

import base64
import json
import secrets
import tempfile
import time
from pathlib import Path

import settle
from common import az, in_pipeline, run, save_setting, setting, stop

# Order of the P-256 curve. A web alert key is a random number from 1 to this, less one.
P256_ORDER = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551


def base64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def new_link_key() -> str:
    return base64url(secrets.token_bytes(48))


def new_alert_key() -> str:
    return base64url((secrets.randbelow(P256_ORDER - 1) + 1).to_bytes(32, "big"))


def check_network() -> None:
    if setting("USE_PRIVATE_NETWORK").lower() == "true":
        return
    account = az("storage", "account", "show", "-n", setting("STORAGE_ACCOUNT_NAME"))
    if account.get("publicNetworkAccess") == "Disabled":
        save_setting("USE_PRIVATE_NETWORK", "true")
        stop(
            "A policy in your organisation turned off public access to storage. The app can use "
            "private networking instead, which adds about $23 a month. That is now switched on: "
            "run `azd up` again."
        )


def make_keys() -> None:
    """Keys go through Azure's management API, so this works when the vault is private."""
    group = setting("AZURE_RESOURCE_GROUP")
    vault = az("keyvault", "show", "-n", setting("KEY_VAULT_NAME"), "-g", group)
    for name, make in {"podcast-link-key": new_link_key, "web-alert-key": new_alert_key}.items():
        url = f"https://management.azure.com{vault['id']}/secrets/{name}?api-version=2023-07-01"
        if az("rest", "--method", "get", "--url", url, check=False):
            continue
        with tempfile.TemporaryDirectory() as folder:
            body = Path(folder) / "body.json"
            body.write_text(json.dumps({"properties": {"value": make()}}), encoding="utf-8")
            run("az", "rest", "--method", "put", "--url", url, "--body", f"@{body}", "-o", "none")
        print(f"Made a new {name}.")


def main() -> None:
    updated = time.monotonic()
    check_network()
    if not in_pipeline():
        make_keys()
    import publish_agents

    publish_agents.main([])
    settle.wait(since=updated)


if __name__ == "__main__":
    main()
