"""Don't deploy while Azure is still swapping its build tool.

When a setting of the web app changes, Azure starts a new build tool and stops the old one about three
minutes later. A deployment can land in the old one, die halfway and take the app down with it. So azd's
hooks call remember() before an update and wait() after it.
"""

from __future__ import annotations

import hashlib
import json
import time
from urllib.parse import urlparse

from common import az, save_setting, setting

BEFORE = "SETTINGS_BEFORE_UPDATE"
MINUTES = 5


def fingerprint() -> str:
    """The app's settings as one number, so no value is saved or printed. Empty when there's no app yet."""
    group, host = setting("AZURE_RESOURCE_GROUP"), urlparse(setting("WEB_APP_URL")).hostname or ""
    if not group or not host:
        return ""
    found = az("webapp", "config", "appsettings", "list", "-g", group, "-n", host.split(".")[0], check=False)
    pairs = sorted((s["name"], s["value"]) for s in found or [])
    return hashlib.sha256(json.dumps(pairs).encode()).hexdigest() if pairs else ""


def remember() -> None:
    save_setting(BEFORE, fingerprint())


def wait(since: float) -> None:
    """A new app has no old build tool, and an update that changed no setting swaps nothing."""
    before = setting(BEFORE)
    if not before or before == fingerprint():
        return
    left = since + MINUTES * 60 - time.monotonic()
    if left > 0:
        print(
            f"The app's settings changed, so Azure is swapping its build tool. Waiting {left / 60:.0f} minutes."
        )
        time.sleep(left)
