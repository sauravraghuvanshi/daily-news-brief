# Schedule: a clock inside the app

**Options.** A clock inside the app, App Service WebJobs, Foundry routines, an Azure Functions timer, or a
GitHub schedule.

**Pick.** A clock inside the app. It looks every 30 seconds for what's due and starts each edition as
its own process. A lock on a file in Blob Storage lets only one run work at a time.

**Why.** It's the fewest parts, and it works the same on a laptop. Every step saves its result, so a run
that is cut short carries on from the last finished step. A run's ID is its date, so running twice gives one
edition. WebJobs stop a job that is quiet for two minutes, and a Python build can hide them. GitHub's
schedule can start late. Azure's own time zone setting is ignored on Linux, so times are worked out in
code from the profile.

**What would change it.** More than one instance of the app, which the lock would allow, or a job that must
run while the app is stopped.
