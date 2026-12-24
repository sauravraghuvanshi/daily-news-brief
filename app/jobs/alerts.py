"""Send a notification to every phone and browser that asked for them."""

from __future__ import annotations

import json
from typing import Any

from pywebpush import WebPushException, webpush

from ..security.keys import ALERT_KEY, secret
from ..settings import settings
from ..store.tables import Tables
from ..telemetry import log


def send(tables: Tables, message: dict[str, Any]) -> int:
    """Returns how many devices accepted it. A device that has gone is forgotten."""
    # Push services want a way to reach the sender, and it must be https.
    contact = settings().base_url if settings().base_url.startswith("https:") else "https://localhost"
    sent = 0
    for device in tables.rows("devices", "device"):
        try:
            webpush(
                subscription_info=device["subscription"],
                data=json.dumps(message),
                vapid_private_key=secret(ALERT_KEY),
                vapid_claims={"sub": contact},
                ttl=3600,
                timeout=15,
            )
            sent += 1
        except WebPushException as problem:
            code = problem.response.status_code if problem.response is not None else 0
            if code in (404, 410):
                tables.delete("devices", "device", device["id"])
            else:
                log.warning("ALERT_FAILED code=%d", code)
        except OSError as problem:
            log.warning("ALERT_FAILED %s", type(problem).__name__)
    log.info("ALERT_SENT devices=%d tag=%s", sent, message.get("tag", ""))
    return sent
