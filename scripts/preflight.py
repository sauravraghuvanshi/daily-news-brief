"""Check that this subscription can run the app, before anything is created.

azd runs this first. It fills in the settings azd doesn't know, then picks an AI region where
every model in config/models.yaml, both voice families and the web app's plan are available.
If something is missing, it says what.

    python scripts/preflight.py                      check, and save the answers for azd
    python scripts/preflight.py --region southindia  check one region only
    python scripts/preflight.py --table              print the region table as Markdown
"""

from __future__ import annotations

import argparse
import json
from datetime import date

import settle
from common import az, in_pipeline, load_yaml, run, save_setting, setting, stop

# In order of preference for a reader in India. Any of these can serve the web app.
CANDIDATES = [
    "swedencentral",
    "francecentral",
    "southindia",
    "canadacentral",
    "eastus2",
    "westus3",
]


def region_report(region: str, config: dict, already: dict[str, int]) -> dict[str, str]:
    """What each part needs in this region: 'yes', or the reason it won't work."""
    models = az("cognitiveservices", "model", "list", "--location", region, check=False) or []
    usage = az("cognitiveservices", "usage", "list", "--location", region, check=False) or []
    offered: dict[tuple[str, str], set[str]] = {}
    for entry in models:
        model = entry["model"]
        key = (model["name"], str(model.get("version")))
        offered.setdefault(key, set()).update(s["name"] for s in model.get("skus") or [])
    room = {u["name"]["value"]: u["limit"] - u["currentValue"] for u in usage}

    report = {}
    for want in config["deployments"]:
        name, version, sku = want["model"], str(want["version"]), want["sku"]
        if want["name"] in already:
            report[name] = "yes"
            continue
        skus = offered.get((name, version))
        if skus is None:
            report[name] = "not offered here"
        elif sku not in skus:
            report[name] = f"no {sku}"
        else:
            prefix = "OpenAI" if want["format"] == "OpenAI" else "AIServices"
            left = room.get(f"{prefix}.{sku}.{name}")
            if left is not None and left < want["capacity"]:
                report[name] = f"quota left: {left:g}, needs {want['capacity']}"
            else:
                report[name] = "yes"
    for family, regions in config["voices"]["regions"].items():
        report[f"{family} voices"] = "yes" if region in regions else "not listed here"
    return report


def existing_deployments(group: str) -> tuple[str, dict[str, int]]:
    """Our own models use quota too, so a second run must not count them as missing."""
    accounts = az("cognitiveservices", "account", "list", "-g", group, check=False) or []
    for account in accounts:
        if (account.get("tags") or {}).get("app") == "daily-news-brief":
            found = (
                az(
                    "cognitiveservices",
                    "account",
                    "deployment",
                    "list",
                    "-g",
                    group,
                    "-n",
                    account["name"],
                    check=False,
                )
                or []
            )
            return account["location"], {d["name"]: d["sku"]["capacity"] for d in found}
    return "", {}


def check_pipeline() -> None:
    """The pipeline has rights on one resource group, so it can only check its own settings."""
    needed = ["AUTH_CLIENT_ID", "OWNER_OBJECT_ID", "AZURE_RESOURCE_GROUP"]
    missing = [name for name in needed if not setting(name)]
    if missing:
        stop(f"These repo variables are missing: {', '.join(missing)}. Run scripts/connect_github.py.")
    save_setting("DEPLOYER_TYPE", "ServicePrincipal")
    print("Preflight: pipeline settings are all here.")


def check_web_plan(location: str) -> None:
    regions = az("appservice", "list-locations", "--sku", "B1", "--linux-workers-enabled") or []
    if location not in {r["name"].replace(" ", "").lower() for r in regions}:
        stop(f"App Service has no Linux B1 plan in {location}. Choose another AZURE_LOCATION.")


def check_defender() -> None:
    """It's switched on for a whole subscription, and then it charges for this app too."""
    answer = az("security", "pricing", "list", check=False)
    if answer is None:
        return
    on = {p["name"] for p in answer.get("value", []) if p.get("pricingTier") == "Standard"}
    found = bool(on & {"AppServices", "StorageAccounts", "KeyVaults"})
    save_setting("DEFENDER_FOR_CLOUD", str(found).lower())
    if found:
        usd = load_yaml("config/prices.yaml")["defender"]
        print(
            f"Note: Microsoft Defender for Cloud is on for this subscription. It adds about ${usd:.0f} a month."
        )


def print_table(config: dict) -> None:
    regions = [*CANDIDATES, setting("AZURE_LOCATION", "centralindia")]
    reports = {region: region_report(region, config, {}) for region in regions}
    parts = list(next(iter(reports.values())))
    print(f"Checked {date.today().isoformat()} from this subscription.\n")
    print("| Part | " + " | ".join(regions) + " |")
    print("|---|" + "---|" * len(regions))
    for part in parts:
        print(f"| {part} | " + " | ".join(reports[r][part] for r in regions) + " |")


def main() -> None:
    options = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    options.add_argument("--region", help="check only this AI region")
    options.add_argument("--table", action="store_true", help="print the region table and stop")
    args = options.parse_args()

    if not args.region and not args.table:
        settle.remember()
    if in_pipeline() and not args.region:
        check_pipeline()
        return

    config = load_yaml("config/models.yaml")
    account = az("account", "show", check=False)
    if not account:
        stop("Sign in first: az login")
    if setting("AZURE_SUBSCRIPTION_ID"):
        run("az", "account", "set", "--subscription", setting("AZURE_SUBSCRIPTION_ID"))
    if args.table:
        print_table(config)
        return

    person = az("ad", "signed-in-user", "show", check=False) or {}
    if person.get("id") and not setting("OWNER_OBJECT_ID"):
        save_setting("OWNER_OBJECT_ID", person["id"])
    if not setting("ALERT_EMAIL"):
        email = person.get("mail") or person.get("userPrincipalName") or ""
        if email:
            save_setting("ALERT_EMAIL", email)
    if not setting("OWNER_OBJECT_ID"):
        stop("Couldn't read your account. Set it by hand: azd env set OWNER_OBJECT_ID <object id>")

    location = setting("AZURE_LOCATION", "centralindia")
    save_setting("AZURE_LOCATION", location)
    check_web_plan(location)
    check_defender()

    group = setting("AZURE_RESOURCE_GROUP")
    current, already = existing_deployments(group) if group else ("", {})
    wanted = args.region or current or setting("AZURE_AI_LOCATION")
    regions = [wanted] if wanted else CANDIDATES

    problems = {}
    for region in regions:
        report = region_report(region, config, already)
        missing = {part: why for part, why in report.items() if why != "yes"}
        if not missing:
            if not args.region:
                save_setting("AZURE_AI_LOCATION", region)
            print(f"Preflight: every model, voice and plan is available. AI region: {region}.")
            return
        problems[region] = missing
    print(json.dumps(problems, indent=2))
    stop(
        "No region has everything. The list above names what is missing. For quota, lower that "
        "model's capacity in config/models.yaml, free some up or ask for more. For a model that "
        "isn't offered, choose another one there."
    )


if __name__ == "__main__":
    main()
