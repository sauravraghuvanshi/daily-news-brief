# Pipeline: GitHub Actions with a short-lived token

**Options.** `azd pipeline config`, or a small script of our own.

**Pick.** `scripts/connect_github.py`. It creates a managed identity that only this repo's `main` branch can use,
and saves the settings as repo variables.

**Why.** `azd pipeline config` asks questions as it goes, and gives the pipeline more rights than it needs. Our
identity has rights on one resource group, and can give out only the five roles the app uses. It trusts
the repo by its permanent ID, so someone who later takes the same name gets nothing. The trust is tied to
`main` rather than a GitHub environment, because environments need a paid plan on private repos.

**If a deployment is bad.** The pipeline checks the live app for the exact commit, every file in its package,
storage, one small model call and the sign-in wall. If any of them fails, it puts the last good version back
and marks the run as failed. Basic B1 has no staging slots, but the old version keeps answering until the new
one is ready.

**What would change it.** `azd` learning to use narrower rights.
