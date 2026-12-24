"""Check the live app after a deployment.

    python scripts/smoke.py --url https://... --expect-commit <sha>

It checks the live commit, that every file arrived, storage, one small model call, the sign-in wall
and the podcast path. It needs no rights: everything it reads is open, or should refuse it.
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request

from common import setting, stop


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def get(url: str, headers: dict[str, str] | None = None) -> tuple[int, dict[str, str], str]:
    request = urllib.request.Request(url, headers={"User-Agent": "daily-news-brief-smoke", **(headers or {})})
    try:
        with OPENER.open(request, timeout=60) as reply:
            return reply.status, dict(reply.headers), reply.read(5000).decode(errors="replace")
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), error.read(2000).decode(errors="replace")
    except OSError as error:
        return 0, {}, str(error)


def wait_for(url: str, commit: str, minutes: float) -> dict[str, str]:
    """An old build can keep answering for a while, so wait for the right commit to appear."""
    end = time.time() + minutes * 60
    last = "no answer"
    while time.time() < end:
        code, _, body = get(f"{url}/healthz")
        try:
            facts = json.loads(body) if code == 200 else {}
        except json.JSONDecodeError:
            facts = {}
        last = f"{code}: {facts or body[:120]}"
        right = not commit or facts.get("commit") == commit
        if facts and right and "checking" not in (facts.get("storage"), facts.get("model")):
            return facts
        time.sleep(10)
    stop(f"The expected version didn't come up in {minutes:.0f} minutes. Last answer: {last}")
    return {}


def main() -> None:
    options = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    options.add_argument("--url", default=setting("WEB_APP_URL"))
    options.add_argument("--expect-commit", default="")
    options.add_argument("--minutes", type=float, default=12)
    args = options.parse_args()
    url = (args.url or stop("Give the app's address with --url.")).rstrip("/")

    facts = wait_for(url, args.expect_commit, args.minutes)
    problems = [
        f"{part}: {facts.get(part)}" for part in ("files", "storage", "model") if facts.get(part) != "ok"
    ]

    for path in ("/", "/api/today", "/api/profile", "/api/settings"):
        code, headers, _ = get(f"{url}{path}")
        to_sign_in = code in (302, 303) and "login" in headers.get("Location", "")
        if not to_sign_in and code != 401:
            problems.append(f"{path} answered {code}, but it should ask for sign-in")
    # A made-up sign-in header must not get anyone in.
    code, _, _ = get(f"{url}/api/today", {"X-MS-CLIENT-PRINCIPAL": "eyJjbGFpbXMiOltdfQ=="})
    if code == 200:
        problems.append("a forged sign-in header was accepted")
    code, _, _ = get(f"{url}/podcast/wrong-link/feed.xml")
    if code != 404:
        problems.append(f"a wrong podcast link answered {code}, not 404")

    if problems:
        stop("The live app has problems:\n- " + "\n- ".join(problems))
    print(
        f"Live and healthy: commit {facts['commit'][:7]}. Files, storage and model ok, sign-in wall up, podcast path closed."
    )


if __name__ == "__main__":
    main()
