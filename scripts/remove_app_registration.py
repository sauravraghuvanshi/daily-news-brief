"""Delete the app registration after `azd down`. It lives in the tenant, not the resource group.

azd forgets what the template told it before the last hook runs. So this runs twice: with
--remember before anything is deleted, to keep the ID, and again at the end.
"""

from __future__ import annotations

import sys

from common import az, run, save_setting, setting

KEPT = "APP_REGISTRATION_TO_REMOVE"


def main() -> None:
    if "--remember" in sys.argv:
        save_setting(KEPT, setting("AUTH_CLIENT_ID"))
        return
    client = setting(KEPT)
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
    save_setting(KEPT, "")
    print("Deleted the app registration. Entra keeps it for 30 days in case you need it back.")


if __name__ == "__main__":
    main()
