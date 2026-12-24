"""Run the app on your computer. Its data stays in .localdata, and the AI is your Foundry project.

    python scripts/local.py            open http://localhost:8000
    python scripts/local.py --build    build today's edition first, with live models (about $1)

Run `azd up` first, so there's a Foundry project to use. The clock stays off on a computer, so
nothing is built or spent unless you ask.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys

from common import ROOT, azd_values, stop


def main() -> None:
    options = argparse.ArgumentParser(description="Run the app on your computer.")
    options.add_argument("--build", action="store_true", help="build today's edition first")
    options.add_argument("--port", default="8000")
    chosen = options.parse_args()
    found = azd_values()
    # Only the AI comes from Azure. Naming the storage account too would write to the live app's data.
    wanted = {name: found.get(name, "") for name in ("FOUNDRY_ENDPOINT", "FOUNDRY_PROJECT_ENDPOINT")}
    if not all(wanted.values()):
        stop("There's no Foundry project yet. Run `azd up` first.")
    env = {**os.environ, **wanted, "APP_BASE_URL": f"http://localhost:{chosen.port}"}
    if not (ROOT / "app" / "static" / "index.html").is_file():
        print("The pages aren't built yet. Run: npm --prefix web ci && npm --prefix web run build")
    if chosen.build:
        from datetime import date

        job = [sys.executable, "-m", "app.jobs.run_edition", "--date", date.today().isoformat()]
        if subprocess.run(job, cwd=ROOT, env=env).returncode:
            stop("The edition didn't finish. The lines above say why.")
    server = [sys.executable, "-m", "uvicorn", "app.main:app", "--port", chosen.port, "--reload"]
    raise SystemExit(subprocess.run(server, cwd=ROOT, env=env).returncode)


if __name__ == "__main__":
    main()
