# Runbook

What each email from Azure means, where to look, and how to fix it.

**Where to look.** Open **About this brief** in the app first: it shows the last run, the sources that failed, and this
month's cost. For more, open the Application Insights resource, `appi-dnb-…`, in the Azure portal. Choose **Logs**, and
paste a query from this page.

```kusto
AppTraces
| where TimeGenerated > ago(1d)
| where SeverityLevel >= 2 or Message matches regex "^[A-Z_]{6,}"
| project TimeGenerated, Message
| order by TimeGenerated desc
```

## An edition is late

**It means** an edition wasn't finished 15 minutes after its set time. The app keeps trying for an hour. Until then,
Today shows the last edition and says so.

**Look:** the query above shows how far the run got. Every line for it has `run=2027-01-04`, or whatever the date is.

| You see | Do |
|---|---|
| `RUN_FAILED` with a model error | Check [Azure's status](https://azure.status.microsoft/en-us/status). Each job in `config/models.yaml` has a backup, so this means both failed. Change one, and push |
| `nothing to publish` | No story passed its checks. Look for `CHECK_FAILED` lines. If a source changed its layout, run `python scripts/test_sources.py` |
| `Another run is working` again and again | A run is stuck. Restart the app: `az webapp restart -n <app> -g <resource group>` |
| Nothing at all for today | The app wasn't running. See the next entry |

Once the hour is over, **Today** says the edition didn't finish and offers to make it again. It takes about ten minutes.

## The health check is failing

**It means** `/healthz` hasn't answered for five minutes. Azure restarts the app by itself, so this often clears.

**Look:** open `https://<your app>/healthz`. Then read the app's own output:

```bash
az webapp log tail -n <app> -g <resource group>
```

| You see | Do |
|---|---|
| It started after a deployment | Go back: on GitHub, open **Actions**, **deploy**, pick the last good run and choose **Re-run all jobs** |
| `No module named 'app'` in the output | A deployment was cut off halfway. Do the same: **Re-run all jobs** on the last good run |
| `files: 3 missing` | The package lost some files. The log names them after `FILES_MISSING`. A rule in `.webappignore` is the likely cause |
| `storage: failed` | A policy may have turned off public access. Run `azd env set USE_PRIVATE_NETWORK true`, then `azd up` |
| `model: failed` | The AI resource isn't answering, or its role is missing. Run `azd provision` to put the roles back |
| Out of memory | Move to a bigger plan: change `sku` in `infra/modules/web.bicep` to `P0v3`. It costs about 4.6 times as much |

## The status check has stopped

**It means** no status page has been read for 15 minutes, so an outage could be missed.

**Look:** the first query, for `STATUS_CHECK_FAILED` or `SCHEDULER_FAILED`.

| You see | Do |
|---|---|
| No lines at all since it stopped | The app itself is down. Open it in a browser. That starts it in about three minutes, and it finishes the edition it was making. Then read the note below |
| Lines with one of those names | Restart the app. If it happens again, a status page has probably changed its format. The Status screen shows which service it couldn't check. Fix its reader in `app/news/sources/status.py` |

**Will it start by itself next time?** When Azure replaces the machine, the app starts again only if **Always On** is on:

```bash
az webapp config show -n <app> -g <resource group> --query alwaysOn
```

`infra/modules/web.bicep` turns it on, but an organisation's policy can turn it off again later. If that's on purpose, ask
for an exemption. If not, `azd provision --no-state` puts it back. A release doesn't, unless something in `infra` changed.

## The daily spending limit was reached

**It means** the app has spent its daily limit on AI, $3 unless you changed it. It has stopped talk mode, questions,
extra searches and audio, in that order. Everything starts again tomorrow.

**Look:** what used the money.

```kusto
AppDependencies
| where TimeGenerated > ago(1d)
| where Name startswith "ai."
| summarize Calls = count(), Dollars = sum(todouble(Properties.usd)) by Name
| order by Dollars desc
```

**Fix:** if an edition ran again and again, find out why in the first entry on this page. If it was you talking to the
brief, raise the limit in **Settings**.

## The budget has reached 50%, 80% or 100%

**It means** the resource group has cost that share of $75 this month. Azure's figures are up to a day behind.

**Look:** in the Azure portal, open the resource group and choose **Cost analysis**. Compare it with
[the estimate](costs.md).

**Fix:** 50% by mid-month is normal. If it comes early, look at the day-by-day chart for the service that jumped. With
private networking and Microsoft Defender for Cloud, a normal month is about $98, so expect all three emails. To move the
alert, run `azd env set MONTHLY_BUDGET_USD 110`, then `azd provision`, then `python scripts/connect_github.py`.

## GitHub says a run failed

**It means** a new version didn't pass its checks. Your brief carries on: either nothing was deployed, or the pipeline
put the last good version back.

**Look:** open the link in the email. The step with the red cross is the reason.

| The step | Do |
|---|---|
| `Scan every commit up to this one for secrets` | If it's a real secret, replace it first. If it's a false alarm, copy the fingerprint from the log into a file called `.gitleaksignore`, and push |
| `Update Azure and publish the agents`, with `InsufficientQuota` | Another app is using the AI quota. Free some up, or lower `capacity` in `config/models.yaml`, then choose **Re-run failed jobs** |
| `Check the live app` | The new version was faulty. Fix it and push again |
| Any step on a pull request from Dependabot | The newer package doesn't work here yet. Close the pull request |

**To stop these emails:** open your [notification settings](https://github.com/settings/notifications) on GitHub, and find
**Actions**.

## Jobs you may need to do

| To | Do this |
|---|---|
| Pause editions | In **Settings**, under **When it arrives**, turn off every day |
| Stop everything | `az webapp stop -n <app> -g <resource group>`. You'll get one email about the health check |
| Fix a wrong fact | You don't need to. If a newer source shows it was wrong, the app corrects the story and says so in the next edition |
| Replace a model that's retiring | Change its line in `config/models.yaml`, run `python -m evals.run`, and push |
| Move the AI to another region | Run the **preflight** workflow for that region. Then set `AZURE_AI_LOCATION` with `azd env set`, delete the old AI resource, and run `azd up` |
| Get your data out | In **Settings**, under **Your data**, choose **Download all my data** |
| Remove it all | `azd down --purge` |
