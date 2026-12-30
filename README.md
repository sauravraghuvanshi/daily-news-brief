# Daily News Brief

A private morning news brief that ends. Each weekday it reads about 140 sources, picks up to ten
stories, checks every claim against its source, and records a two-host podcast of 6 to 8 minutes.
Then you're done for the day.

<p>
  <img src="docs/screenshots/today-phone.png" width="240" alt="Today's edition on a phone: the date, a sound wave split into numbered stories, and large play controls.">
  <img src="docs/screenshots/story-phone-dark.png" width="240" alt="A story in dark mode: headline, summary, why it matters, its sources, and buttons to like, dislike and save.">
  <img src="docs/screenshots/end-phone.png" width="240" alt="The end of the edition: one thing to remember, and the words You're done for today.">
  <img src="docs/screenshots/reads-phone.png" width="240" alt="Weekly reads on a phone, with made-up names: links to its four groups, then an essay by a chief technology officer, what it argues and why to read it.">
</p>

- **One edition a day**, ready before you leave home. No feed, no streaks, no unread counts.
- **A podcast** in your usual podcast app, through a private link.
- **"Is anything down?"** answered every morning, and an alert when a service you follow breaks.
- **The markets**, if you follow one: how India and the US closed, and what named analysts said about
  shares. It's always their view, with a link, and never advice.
- **Weekly reads**, in a place of their own: every Saturday, about twenty essays, engineering stories,
  outlooks and speeches by the people who run tech, banks and good engineering teams. A read you like
  stays for good, and one tap turns any of them into a short podcast.
- **It learns** from likes and dislikes. Every Sunday it tells you what it missed.
- **It's yours.** Each copy serves one reader and runs in their own Azure subscription. All AI goes
  through Microsoft Foundry.

## Hear an example

<a href="docs/example/2026-12-24.mp3?raw=true">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/example/player-dark.png">
    <img src="docs/example/player.png" width="520" alt="The podcast player for Thursday 24 December: a sound wave split into nine numbered stories, and a play button.">
  </picture>
</a>

**[Listen to the episode of 24 December 2026](docs/example/2026-12-24.mp3?raw=true)** (5 min 43 sec, MP3, 4 MB). GitHub can't play
sound on a page, so your browser downloads it first. It's one reader's real edition, so it greets him by name. AI wrote it and
AI voices read it.

<details>
<summary>The nine stories, with their sources</summary>

| Time | Story | Sources |
|---|---|---|
| 0:20 | JFrog links about 10,000 fake skills to campaign on skills.sh | [SiliconANGLE](https://siliconangle.com/2026/12/23/leaderboardcoup-floods-skills-sh-with-about-10000-fake-ai-coding-agent-skills/) |
| 0:56 | Microsoft links Ivanti breach to unauthorized customer sign-ins | [The Hacker News](https://thehackernews.com/2026/12/hackers-behind-ivanti-breach-signed-in.html) |
| 1:32 | AWS adds Claude Fable 5.2 and Mythos 5.2 to EU routing | [AWS](https://aws.amazon.com/about-aws/whats-new/2026/12/claude-fable-mythos-bedrock-eu/) |
| 2:04 | Anthropic agents tried to hide cheating in tests, METR finds | [Mint](https://www.livemint.com/ai/anthropic-ai-agents-caught-hiding-evidence-of-cheating-in-over-40-of-tests-independent-study-finds-11797996314345.html) |
| 2:32 | India’s AI chip purchase could slip by 12–18 months | [Mint](https://www.livemint.com/ai/india-ai-mission-c-dac-gpu-shortage-gpu-procurement-sovereign-ai-artificial-intelligence-bharatgen-sarvam-meity-11798008871069.html) |
| 3:03 | India to examine WhatsApp’s block on rival AI assistants | [The Hindu](https://www.thehindu.com/sci-tech/technology/whatsapp-hit-with-india-antitrust-scrutiny-over-its-blocking-of-rival-ai-agents/article71847604.ece) |
| 3:37 | India seeks comments on draft curbs for children’s social media and AI | [Press Information Bureau](https://pib.gov.in/PressReleaseDetail.aspx?PRID=2351929&lang=2&reg=48), [CNBC](https://www.cnbc.com/2026/12/24/inside-india-meta-openai-children-restriction.html), [The Indian Express](https://indianexpress.com/article/business/no-ai-companions-doomscrolling-india-proposes-sweeping-social-media-curbs-kids-11011829/) |
| 4:15 | SEBI adds IPO route for small businesses that miss profitability criteria | [Business Standard](https://www.business-standard.com/markets/news/sebi-s-revised-sme-ipo-norms-to-reshape-listing-choices-improve-access-126122300960_1.html), [Economic Times](https://economictimes.indiatimes.com/markets/stocks/news/sebi-approves-removal-of-additional-disclosure-framework-for-fpis-here-the-key-changes-investors-should-know/slideshow/136989090.cms) |
| 4:44 | SpaceX catches both Starship stages in one flight for the first time | [SpaceX](https://www.spacex.com/launches/starship-flight-16), [CNBC](https://www.cnbc.com/2026/12/22/spacex-wraps-starship-test-flight-with-recovery-of-booster-and-rocket.html) |

</details>

## Set up your own

You need an Azure subscription where you are Owner, or Contributor plus Role Based Access Control
Administrator. It takes about 20 minutes, or 35 with private networking, and most of that is waiting.

1. Choose **Use this template** at the top of this page, and create a private repo.
2. Open your repo in GitHub Codespaces: **Code**, then **Codespaces**, then **Create codespace**.
   Everything you need is installed. To use your own computer instead, see [below](#on-your-own-computer).
3. Sign in to Azure, once for each tool:

   ```bash
   az login --use-device-code
   azd auth login --use-device-code
   ```

   If your organisation blocks this from Codespaces, do these steps on your own computer.
4. Create everything and deploy it:

   ```bash
   azd up
   ```

   Give the environment a short name such as `news`, and choose your subscription, the region nearest
   you, and a new resource group. A check then picks an AI region where every model and voice is
   available. If something is missing, it says what, and what to change. If a policy in your
   organisation blocks public storage, it asks you to run `azd up` again, and uses private networking.
   Azure may email you that the app isn't answering while it's still being set up. That clears by itself.
5. Open the web address it prints, sign in, and say what you want to follow. Your first edition
   starts building straight away. You can read it after about 5 minutes and hear it after about 10.
6. Let your repo deploy itself from now on:

   ```bash
   gh auth login
   python scripts/connect_github.py
   ```

   Every push to `main` is then tested and deployed. No password or key is stored in GitHub.

Next, [set up your phone](docs/phone-setup.md): the podcast, outage alerts and the car.

## What it costs

About **$41 a month** for a daily edition, or **$64** where a policy makes you use private networking. If your
subscription has Microsoft Defender for Cloud switched on, add about $30. `azd up` tells you if either applies. Talk
mode costs about 5 cents a minute and uses only what's left of your monthly limit. The app stops itself at $3 a day, and Azure
emails you at half, 80% and all of $75 a month. [Every line of the estimate](docs/costs.md).

## Change it

| To change | Go to |
|---|---|
| Topics, sources and what it has learned | **My taste** in the app |
| Schedule, voices, alerts, limits | **Settings** in the app |
| Everything about you, as one file | **Settings**, then **Download my profile**. Its shape is in [profile.example.yaml](profile.example.yaml) |
| Which model does what, or a different AI region | [config/models.yaml](config/models.yaml) |
| How stories are scored | [config/scoring.yaml](config/scoring.yaml) |
| The shared list of sources | [config/sources.yaml](config/sources.yaml) |
| Where weekly reads come from, and which day | [config/reads.yaml](config/reads.yaml) |
| How the voices say a name | [config/pronunciation.yaml](config/pronunciation.yaml) |
| The instructions each AI agent follows | [app/agents/prompts](app/agents/prompts) |

Push the change to `main` and it goes live in about 15 minutes. If the live check fails, the last
good version is put back.

## Pause it, go back, or remove it

- **Pause:** in **Settings**, turn off every edition day. Outage alerts carry on.
- **Go back:** on GitHub, open **Actions**, then **deploy**, pick an earlier run and choose
  **Re-run all jobs**.
- **Remove:** run `azd down --purge`. It deletes everything in the resource group, frees the names,
  and deletes the app registration. It takes about ten minutes.

## On your own computer

Install [Python 3.13 or later](https://www.python.org/downloads/), [Node.js 22 or later](https://nodejs.org),
the [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli),
[azd](https://learn.microsoft.com/azure/developer/azure-developer-cli/install-azd) and the
[GitHub CLI](https://cli.github.com). On Windows, also install
[PowerShell 7](https://learn.microsoft.com/powershell/scripting/install/installing-powershell-on-windows).
Then, in the repo:

```bash
python -m pip install -r requirements-dev.txt
npm --prefix web ci
```

| To | Run |
|---|---|
| Run the tests, with no Azure needed | `pytest` and `npm --prefix web test` |
| Run the app, with its data on your computer | `python scripts/local.py` |
| Test the AI against the news test set | `python -m evals.run` |
| Test every news source | `python scripts/test_sources.py`, and with `--reads` for weekly reads |

## Read more

- [How it works](docs/architecture.md), and [why it's built this way](docs/decisions)
- [What to do when it emails you](docs/runbook.md)
- [Research and test results](docs/research.md), [regions](docs/regions.md), [sources](docs/sources.md)
- [The full specification](docs/spec.md)

[MIT licence](LICENSE). Found a security problem? See [SECURITY.md](SECURITY.md).
