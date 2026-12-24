"""The setup hooks wait for Azure only when an update really changed the app's settings."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import settle


@pytest.mark.parametrize(
    ("before", "after", "waits"),
    [
        ({"A": "1"}, {"A": "1"}, False),
        ({"A": "1"}, {"A": "1", "B": "2"}, True),
        ({"A": "1"}, {"A": "2"}, True),
        ({}, {"A": "1"}, False),  # a new app
    ],
)
def test_a_deployment_waits_only_after_a_changed_setting(monkeypatch, before, after, waits):
    saved = {"AZURE_RESOURCE_GROUP": "rg", "WEB_APP_URL": "https://app-x.azurewebsites.net"}
    live, naps = dict(before), []
    monkeypatch.setattr(settle, "setting", lambda name: saved.get(name, ""))
    monkeypatch.setattr(settle, "save_setting", saved.__setitem__)
    monkeypatch.setattr(settle, "az", lambda *_, **__: [{"name": k, "value": v} for k, v in live.items()])
    monkeypatch.setattr(settle.time, "monotonic", lambda: 60.0)
    monkeypatch.setattr(settle.time, "sleep", naps.append)
    settle.remember()
    live.clear()
    live.update(after)
    settle.wait(since=0.0)
    assert naps == ([240.0] if waits else [])
