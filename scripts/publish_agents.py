"""Publish the agents in app/agents/prompts to the Foundry project.

Each prompt is a Markdown file with a short header that names its job and tools. A new agent
version is created only when the prompt, tools or model changed. The versions this commit uses
are written to app/agents/versions.json, which ships with the app. So going back to an older
commit also goes back to the agent versions it used.

    python scripts/publish_agents.py          publish what changed
    python scripts/publish_agents.py --list   show each agent and the version in use
"""

from __future__ import annotations

import hashlib
import json
import sys
import urllib.error
import urllib.request

from common import ROOT, az, load_yaml, setting, stop

PROMPTS = ROOT / "app" / "agents" / "prompts"
SCHEMAS = ROOT / "app" / "agents" / "schemas"
VERSIONS = ROOT / "app" / "agents" / "versions.json"


def read_prompt(path) -> tuple[dict, str]:
    """Split a prompt file into its header and its text."""
    import yaml

    _, header, text = path.read_text(encoding="utf-8").split("---\n", 2)
    return yaml.safe_load(header) or {}, text.strip()


def definition(header: dict, text: str, jobs: dict) -> dict:
    job = jobs[header["job"]]
    result = {
        "kind": "prompt",
        "model": job["use"],
        "instructions": text,
    }
    if job.get("effort"):
        result["reasoning"] = {"effort": job["effort"]}
    if header.get("tools"):
        result["tools"] = header["tools"]
    # A call to an agent can't choose its own answer format, so the schema is part of the version.
    schema = json.loads((SCHEMAS / f"{header['schema']}.json").read_text(encoding="utf-8"))
    result["text"] = {
        "format": {"type": "json_schema", "name": header["schema"], "schema": schema, "strict": True}
    }
    return result


class Project:
    def __init__(self, endpoint: str) -> None:
        self.endpoint = endpoint.rstrip("/")
        token = az("account", "get-access-token", "--resource", "https://ai.azure.com")
        self.token = token["accessToken"]

    def call(self, method: str, path: str, body: dict | None = None) -> dict | None:
        request = urllib.request.Request(
            f"{self.endpoint}/{path}{'&' if '?' in path else '?'}api-version=v1",
            method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as reply:
                return json.load(reply)
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            stop(f"Foundry refused {method} {path}: {error.code} {error.read().decode()[:500]}")


def publish(project: Project, name: str, wanted: dict) -> str:
    """Return the version that matches this definition, creating it if there isn't one."""
    mark = hashlib.sha256(json.dumps(wanted, sort_keys=True).encode()).hexdigest()[:16]
    listed = project.call("GET", f"agents/{name}/versions?limit=100") or {}
    for version in listed.get("data", []):
        if (version.get("metadata") or {}).get("content") == mark:
            return str(version["version"])
    made = project.call(
        "POST",
        f"agents/{name}/versions",
        {"definition": wanted, "metadata": {"content": mark, "app": "daily-news-brief"}},
    )
    if made is None:
        stop(f"The Foundry project wasn't found at {project.endpoint}.")
    print(f"Published {name}, version {made['version']}.")
    return str(made["version"])


def main(arguments: list[str]) -> None:
    if "--list" in arguments:
        print(VERSIONS.read_text(encoding="utf-8") if VERSIONS.exists() else "Nothing published yet.")
        return
    endpoint = setting("FOUNDRY_PROJECT_ENDPOINT")
    if not endpoint:
        stop("FOUNDRY_PROJECT_ENDPOINT isn't set. Run `azd provision` first.")
    jobs = load_yaml("config/models.yaml")["jobs"]
    project = Project(endpoint)
    versions = {}
    for path in sorted(PROMPTS.glob("*.md")):
        header, text = read_prompt(path)
        if header.get("agent"):
            versions[header["agent"]] = publish(project, header["agent"], definition(header, text, jobs))
    VERSIONS.write_text(json.dumps(versions, indent=2) + "\n", encoding="utf-8")
    print(f"Agents ready: {len(versions)}.")


if __name__ == "__main__":
    main(sys.argv[1:])
