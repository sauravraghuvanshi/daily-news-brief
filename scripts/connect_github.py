"""Let this repo's main branch deploy the app, without storing a secret.

    python scripts/connect_github.py

It works out the repo's permanent ID, creates an identity that only this repo's main branch can use,
gives it rights on this one resource group, and saves the settings the workflow needs as repo
variables. Run it once, after `azd up`.
"""

from __future__ import annotations

import json
import os
import subprocess

from common import ROOT, az, azd_values, run, save_setting, setting, stop

VARIABLES = [
    "AZURE_ENV_NAME",
    "AZURE_LOCATION",
    "AZURE_AI_LOCATION",
    "AZURE_RESOURCE_GROUP",
    "AZURE_SUBSCRIPTION_ID",
    "AUTH_CLIENT_ID",
    "OWNER_OBJECT_ID",
    "USE_PRIVATE_NETWORK",
    "DEFENDER_FOR_CLOUD",
    "MONTHLY_BUDGET_USD",
    "WEB_APP_URL",
    "FOUNDRY_ENDPOINT",
    "FOUNDRY_PROJECT_ENDPOINT",
]


def main() -> None:
    values = azd_values()
    if not values.get("WEB_APP_URL"):
        stop("Run `azd up` first, so there's an app to deploy to.")
    repo = json.loads(run("gh", "repo", "view", "--json", "nameWithOwner,isPrivate"))["nameWithOwner"]
    facts = json.loads(run("gh", "api", f"repos/{repo}"))
    # Names can be reused by someone else. IDs can't, so the trust is tied to both.
    owner, name = repo.split("/")
    subject = f"repo:{owner}@{facts['owner']['id']}/{name}@{facts['id']}:ref:refs/heads/main"
    print(f"Trusting {repo}, branch main.")

    if values.get("GITHUB_SUBJECT") != subject or not values.get("GITHUB_CLIENT_ID"):
        save_setting("GITHUB_SUBJECT", subject)
        print("Creating the deployment identity. This takes about four minutes.")
        if subprocess.run(["azd", "provision", "--no-prompt"], cwd=ROOT, env=os.environ).returncode:
            stop("`azd provision` failed. Fix the problem above and run this again.")
        values = azd_values()

    values["AZURE_CLIENT_ID"] = values["GITHUB_CLIENT_ID"]
    values["AZURE_TENANT_ID"] = setting("AZURE_TENANT_ID") or az("account", "show")["tenantId"]
    values.setdefault("USE_PRIVATE_NETWORK", "false")
    values.setdefault("DEFENDER_FOR_CLOUD", "false")
    values.setdefault("MONTHLY_BUDGET_USD", "75")
    for key in ["AZURE_CLIENT_ID", "AZURE_TENANT_ID", *VARIABLES]:
        run("gh", "variable", "set", key, "--repo", repo, "--body", values.get(key, ""))
    # The address isn't a password, but as a secret it stays out of the logs.
    if values.get("ALERT_EMAIL"):
        run("gh", "secret", "set", "ALERT_EMAIL", "--repo", repo, "--body", values["ALERT_EMAIL"])
    print("Done. From now on, every push to main tests and deploys itself.")


if __name__ == "__main__":
    main()
