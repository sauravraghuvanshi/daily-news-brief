"""Delete the app registration after `azd down`. It lives in the tenant, not the resource group."""

from __future__ import annotations

from common import az, run, setting


def main() -> None:
    client = setting("AUTH_CLIENT_ID")
    if not client:
        print("No app registration was saved, so there's nothing to delete.")
        return
    found = az("ad", "app", "show", "--id", client, check=False)
    if not found:
        print("The app registration is already gone.")
        return
    # Never delete one that something else made.
    if not found.get("displayName", "").startswith("Daily News Brief ("):
        print("The app registration wasn't made by this project, so it stays.")
        return
    run("az", "ad", "app", "delete", "--id", client)
    print("Deleted the app registration. Entra keeps it for 30 days in case you need it back.")


if __name__ == "__main__":
    main()
