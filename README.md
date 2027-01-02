# Daily News Brief

A private morning news brief that ends. Each weekday it reads about 140 sources, picks up to ten
stories, checks every claim against its source, and records a two-host podcast of 6 to 8 minutes.
Then you're done for the day.

<p>
  <img src="docs/screenshots/today-phone.png" width="240" alt="The daily brief on a phone: the ways to today, past days and liked stories, then the date, a sound wave split into numbered stories, and large play controls.">
  <img src="docs/screenshots/story-phone-dark.png" width="240" alt="A story in dark mode: headline, summary, why it matters, its sources, and buttons to like, dislike and save.">
  <img src="docs/screenshots/end-phone.png" width="240" alt="The end of the edition: one thing to remember, and the words You're done for today.">
</p>
<p>
  <img src="docs/screenshots/reads-phone.png" width="240" alt="Weekly reads on a phone, with made-up names: links to its four groups, then an essay by a chief technology officer, what it argues and why to read it.">
  <img src="docs/screenshots/status-phone.png" width="240" alt="Outages on a phone, with made-up names: is anything down, one service with a major problem, one with a smaller one, and what each company says about it.">
  <img src="docs/screenshots/taste-phone.png" width="240" alt="Interests on a phone: what the app has learned from votes, in plain sentences such as You like Cloud services, each with a way to pause or delete it.">
</p>

- **One brief a day**, ready before you leave home. No feed, no streaks, no unread counts. Past days stay for a
  year, and a story you like stays for good.
- **A podcast** in your usual podcast app, through a private link.
- **"Is anything down?"** answered every morning, and an alert when a service you follow breaks.
- **The markets**, if you follow one: how India and the US closed, and what named analysts said about
  shares. It's always their view, with a link, and never advice.
- **Weekly reads**, in a place of their own: every Saturday, about 25 essays, engineering stories,
  outlooks and speeches by the people who run tech, banks and good engineering teams. One tap turns any of
  them into a short podcast. Past weeks stay for a year, and a read you like stays for good.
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

## How it works

Each picture walks through its steps, and everything stays on screen while it does. Tap one to see it larger. The
tags say who does each job: **Code**, an AI model by name, or **You**.

[Cloud architecture](#cloud-architecture) · [Choosing the stories](#choosing-the-days-stories) ·
[Writing and checking](#writing-and-checking) · [The podcast](#the-podcast) · [The markets](#the-markets) ·
[Is anything down?](#is-anything-down) · [Ask and Talk](#ask-and-talk) · [Learning](#learning-what-you-like) ·
[Weekly reads](#weekly-reads)

### Cloud architecture

One Python app on Azure App Service does everything: it serves the pages, keeps the clock and builds each brief. All AI
goes through Microsoft Foundry. Every part signs in to Azure as itself, with no password and no key.

![Animated diagram of the cloud architecture, in ten steps. The public web feeds an App Service that holds the pages, the API, a clock and the runs. The app calls Microsoft Foundry for eight models, seven agents and the voices. It keeps files and tables in Storage and two keys in Key Vault, over an optional private network. Application Insights watches it and sends alerts by email. You sign in through Microsoft Entra ID, and GitHub Actions releases through it too.](docs/diagrams/cloud.gif)

### Choosing the day's stories

About 975 new items a morning become ten stories at most. A small model sorts them, code scores them with a formula
you can change, and a stronger model makes the final choice.

![Animated diagram of how stories are chosen, in seven steps. About 140 sources in ten topics give 975 new items. gpt-6-luna sorts 617 of them, a web search adds six, and reports of one event are joined. Code scores each event: relevance 35 percent, importance 20, pickup 15, freshness 15 and taste 15. The best 42 go on a shortlist, and gpt-6.2-sol chooses 13. Code keeps the rules, such as three at most from one topic.](docs/diagrams/choose.gif)

### Writing and checking

Every story is written from its sources alone, then checked in three different ways. One that fails twice is left out.

![Animated diagram of how a story is written and checked, in eight steps. The app reads the original page and an independent report, and gpt-6.2-sol writes from them. Then come three checks: code looks for every number, date, name and quote, Microsoft-Decision-1.1 scores how well the source supports each claim, and gpt-6.1-terra reads it as a second editor. A story that fails is written once more, then dropped. Of 78 stories on six mornings, 52 passed.](docs/diagrams/check.gif)

### The podcast

Two voices talk through the approved stories. Then the app listens to its own recording, and records a story again if
a word or a number came out wrong.

![Animated diagram of how the podcast is made, in eight steps. gpt-6.2-sol writes a conversation, and every line is checked. Azure HD voices record each story, gpt-transcribe writes down what it hears, and code compares the two. Code then joins the stories, evens out the loudness, and adds chapters and a transcript. The episode goes into a private feed for any podcast app.](docs/diagrams/podcast.gif)

### The markets

If you follow a market, the brief says how it closed and why, and what named analysts said about shares.

![Animated diagram of the markets part, in seven steps, on two tracks. For the close, code finds reports, gpt-6-luna takes out the figures, and two checks make sure they're from the end of the day. For analysts' views, 14 articles are opened, gpt-6.1-terra takes out each view, and one without a name, or without a reason or target, is dropped. Up to six are shown and four are spoken.](docs/diagrams/markets.gif)

### Is anything down?

The app watches the status pages of 11 services, and alerts your phone only when something serious breaks.

![Animated diagram of the outage watch, in seven steps. Every three minutes the app reads 11 status pages and puts them in one shape. A major problem is checked again after a minute. Quiet hours and a daily limit are respected. Then a signed web push goes to your phone, and another when it's fixed. Each morning, the brief opens with the answer.](docs/diagrams/outages.gif)

### Ask and Talk

Type a question, or talk to the brief. It answers from your own briefs first, then from one web search, and always with
links.

![Animated diagram of Ask and Talk, in nine steps. A typed question is matched with your own stories, and gpt-6.1-sol answers from them or from one web search. An answer without a link isn't given. For Talk, the app opens a line to gpt-live-1.2 with its own identity, and sound then runs straight between you and the model. The voice hands every request to the app, which plays, saves, votes or answers.](docs/diagrams/talk.gif)

### Learning what you like

Likes and dislikes change what you get. They never hide the news that matters to everyone.

![Animated diagram of how it learns, in eight steps. A vote teaches the topic, the company, the kind of story and the source. Taste is likes plus one, divided by likes and dislikes plus two, and it's 15 percent of a story's score. The Editor is told in plain words. On Saturday an agent suggests up to three changes, and on Sunday the app checks what it missed.](docs/diagrams/learning.gif)

### Weekly reads

Every Saturday, the best of what leaders and good engineering teams wrote, on a page of its own.

![Animated diagram of Weekly reads, in eight steps. The app looks through 144 blogs and pages and makes three web searches, about 600 pieces in all. gpt-6.1-sol chooses, and code gives each group its places: five for people in charge, eight for engineering, nine for outlooks and three for banks. gpt-6.1-terra sums each one up, and two checks follow. A liked read stays for good, and one tap makes a podcast of it.](docs/diagrams/reads.gif)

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
| Topics, sources and what it has learned | **Interests** in the app |
| Schedule, voices, alerts, limits | **Settings** in the app |
| Everything about you, as one file | **Settings**, then **Download my profile**. Its shape is in [profile.example.yaml](profile.example.yaml) |
| Which model does what, or a different AI region | [config/models.yaml](config/models.yaml) |
| How stories are scored | [config/scoring.yaml](config/scoring.yaml) |
| The shared list of sources | [config/sources.yaml](config/sources.yaml) |
| Where weekly reads come from, and which day | [config/reads.yaml](config/reads.yaml) |
| How the voices say a name | [config/pronunciation.yaml](config/pronunciation.yaml) |
| The instructions each AI agent follows | [app/agents/prompts](app/agents/prompts) |
| The moving diagrams on this page | [docs/diagrams](docs/diagrams) |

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

- [Every step in words](docs/architecture.md), and [why it's built this way](docs/decisions)
- [What to do when it emails you](docs/runbook.md)
- [Research and test results](docs/research.md), [regions](docs/regions.md), [sources](docs/sources.md)
- [The full specification](docs/spec.md)

[MIT licence](LICENSE). Found a security problem? See [SECURITY.md](SECURITY.md).
