# Decisions

One short record for each choice that matters: the options, the pick, the reason, and what would change
it. They were made from 23 to 30 December 2026, from live tests in an Azure subscription in India.

| Choice | Pick |
|---|---|
| [Web app](web-app.md) | App Service Basic B1, Linux, Python code. React for the pages |
| [Schedule](schedule.md) | A clock inside the app, with a storage lock |
| [Data](data.md) | Table Storage and private Blob Storage |
| [Networking](networking.md) | Public where allowed, private endpoints where a policy needs them |
| [Regions](regions.md) | AI in Sweden Central, everything else in Central India |
| [Models](models.md) | Six text models by job, with a backup for each |
| [Agents](agents.md) | Seven Foundry prompt agents, called by plain Python steps |
| [Fact checks](fact-checks.md) | Code, then a decision model, then a second reader |
| [Recorded voices](voices.md) | Azure HD voices, with MAI-Voice as the backup |
| [Talk mode](talk.md) | GPT-Live-1.2, with our app doing the work |
| [Sign-in](sign-in.md) | Microsoft Entra ID with no client secret |
| [Pipeline](pipeline.md) | GitHub Actions with a short-lived token |
| [News sources](news-sources.md) | About 140 feeds and pages, within each site's rules |
| [Stocks to watch](markets.md) | What named analysts say, never advice |
| [Weekly reads](reads.md) | About twenty a week in a place of their own, and a podcast only when asked for |
| [Spending limits](spending.md) | The app gives things up in order, and the brief goes last |

## Where the app differs from the spec

- `python scripts/connect_github.py` replaces `azd pipeline config`. See [Pipeline](pipeline.md).
- Azure HD voices are the default and MAI-Voice is the backup, because they come closest to the sample episode's pace.
  See [Voices](voices.md).
- Talk mode and questions also stop when the month's budget is needed for the editions still to come.
- Turning off every edition day pauses the weekly review and the weekly check too.
- Browser tests live in `web/tests`, next to the pages they test.
- For a reader who follows a stock market, the brief also reports what named analysts say about shares. The spec had only
  the market close. See [Stocks to watch](markets.md).
- Weekly reads are new. The spec had no reading list. See [Weekly reads](reads.md).
- `scripts/preflight.py --table` prints the region table, so there's no separate script for it.
