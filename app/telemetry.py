"""Traces and log lines for Application Insights.

Each step of a run is a span with its model, tokens, cost and time. The reader's questions, their
voice and the text of articles are never logged. Three log lines have a job of their own, because
an alert counts them: EDITION_LATE, STATUS_CHECK_DONE and SPENDING_LIMIT.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from opentelemetry import trace

from .settings import build_info, settings

log = logging.getLogger("dnb")
_tracer = trace.get_tracer("daily-news-brief")


def start() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s")
    log.setLevel(logging.INFO)
    here = settings()
    if not here.insights:
        return
    from azure.monitor.opentelemetry import configure_azure_monitor
    from opentelemetry.sdk.resources import Resource

    from .store import credential

    configure_azure_monitor(
        connection_string=here.insights,
        credential=credential(),
        logger_name="dnb",
        resource=Resource.create(
            {"service.name": "daily-news-brief", "service.version": build_info()["commit"][:12]}
        ),
        # The app names its own steps. Automatic traces would record addresses people paste.
        instrumentation_options={
            name: {"enabled": False}
            for name in ("azure_sdk", "fastapi", "requests", "urllib", "urllib3", "httpx")
        },
        enable_live_metrics=False,
    )
    for noisy in ("azure", "httpx", "opentelemetry"):
        logging.getLogger(noisy).setLevel(logging.ERROR)


@contextmanager
def step(name: str, **facts: Any) -> Iterator[trace.Span]:
    """Trace one step. Facts are plain values such as counts, never text from a source."""
    with _tracer.start_as_current_span(name) as span:
        for key, value in facts.items():
            span.set_attribute(key, value)
        yield span
