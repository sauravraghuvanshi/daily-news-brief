# How it works

Prefer pictures? [The README](../README.md#how-it-works) shows each part as a moving diagram.

```mermaid
flowchart LR
  sources["About 140 news sources<br/>144 blogs for weekly reads<br/>11 status pages"] --> app
  subgraph group["One resource group in your subscription"]
    app["App Service<br/>pages, API, clock, runs"]
    storage["Storage<br/>editions, audio, votes"]
    vault["Key Vault<br/>two keys"]
    logs["Application Insights<br/>logs and alerts"]
    foundry["Microsoft Foundry<br/>agents, models, voices"]
  end
  app --> storage & vault & logs
  app --> foundry
  phone["Your phone<br/>app, alerts, podcast app"] --> app
  github["GitHub Actions"] --> app
```

One Python app does everything: it serves the pages and the API, keeps the clock, and starts each edition as its own
process. All AI goes through Foundry. Nothing uses a key: the app signs in to each service as itself.

## A morning, step by step

`app/jobs/run_edition.py` runs these steps. Each one saves its result, so a restart carries on from the last finished
step. A run is named after its date, so running it twice gives one edition.

| Step | What happens | Done by |
|---|---|---|
| Collect | Read every source. Keep what's new since the last edition, up to one hour before this one is due | Code |
| Sort | Give each item a topic, a kind, and how relevant and important it is. Search the web for what the feeds missed | gpt-6-luna, Scout |
| Group | Join items about the same event. Drop what an earlier edition carried, unless something new happened | Code, embeddings |
| Choose | Score each event, then pick up to ten, most useful first | Code, Editor |
| Write | Open the original and an independent source, and write the story from those pages only | Editor |
| Check | Run three checks on every claim. A story that fails twice is dropped | Code, Decision, Checker |
| Markets | Find how each market closed and why, and what named analysts said about shares. Check every figure, name and view against its article | gpt-6-luna, gpt-6.1-terra, Code, Decision |
| Publish | Switch the text edition live in one go | Code |
| Script | Turn the approved stories into a conversation, and check every line against its story | Scriptwriter, code |
| Record | Record each story, turn it back into text, and compare. Record again if a word or number differs | Voices, code |
| Mix | Join the stories, set the loudness, and add chapters | Code |

Every half hour the app also reads the lists marked `often` in `config/sources.yaml`, because what they show in the
evening is gone by morning.

A run starts 90 minutes before the edition is due. After ten runs, it starts three times as early as the slowest one,
and never less than 45 minutes.

## The score

```text
score = 0.35 x relevance    how well it fits your topics and work
      + 0.20 x importance   how much it changes for people building on AI and cloud
      + 0.15 x pickup       independent outlets covering it
      + 0.15 x freshness    1 when new, 0 at the start of the window
      + 0.15 x taste        from your votes
```

After three votes on the same thing, the Editor is also told what they taught, in the same sentences **Interests** shows.
It then takes one story more from a topic you like, and one fewer from a topic you want less of.

Votes can't hide a major outage, a new flagship model, a change to prices, a security problem that affects AI apps, or a
new law. One story always comes from outside your topics. If the Editor forgets it, code adds it.

## The three checks

1. **Code.** Every number, date, name, version and quote must be in a source.
2. **A decision model.** How likely is it that the source supports this claim?
3. **A second reader.** A different model looks for old news, a company's claim shown as fact, missing context and loaded
   words.

[Why these three, and how well they do](decisions/fact-checks.md).

## Weekly reads

A list of its own, apart from the brief. `app/jobs/reads.py` makes it early on Saturday, before the weekly review.

1. **Look.** Read the blogs in `config/reads.yaml`, ten at a time, and search the web for letters, speeches and outlooks
   that no blog carries. Keep the last 60 days, without anything an earlier list had.
2. **Choose.** gpt-6.1-sol picks the best for each group, and puts a piece where it fits best. Code gives each group its
   number of places, sites marked `always` theirs first, and takes two at most from one site, the second only after every
   other site has had one. Each of the nine subjects in the outlooks keeps a place of its own.
3. **Read and check.** Open each piece in full, or read it in the site's own feed when the page refuses. gpt-6.1-terra
   sums it up, and the first two checks above apply. A piece that's too short, for subscribers or fails twice makes way
   for the next one.
4. **Fill the gaps.** Running it again on the same day adds only what's missing. The clock does that at 10:00.

A read you like is copied to its own row, which nothing deletes. A podcast of a read is made only when you press the
button: the piece is opened again, turned into a conversation, checked line by line, recorded, and listened to, just like
the brief. [Why it works this way](decisions/reads.md).

## When something goes wrong

Each row has a test that breaks it on purpose, in `tests/unit`: `test_runs_and_api.py`, `test_markets.py` or `test_reads.py`.

| Problem | What the app does |
|---|---|
| A source fails | Carries on without it, and names it at the end of the edition |
| Web search fails | Uses the feeds alone |
| The main model fails | Uses the backup model for that job |
| A story fails its checks | Writes it once more, then drops it and says so |
| The markets can't be read | Publishes without them |
| The chosen voices fail | Records with the backup voices |
| All voices fail | Publishes the text and says there's no audio |
| Nothing passes | Publishes nothing. Today keeps the last edition, clearly marked |
| The app restarts in the middle of a run | Carries on from the last finished step |
| Two runs start together | The second one waits for the lock, then finds nothing to do |
| A status page fails | Shows the last answer with its time, and says it couldn't check |
| A weekly read can't be opened, or fails its checks | The next best one takes its place |
| A podcast of a read fails, or the app restarts while making it | The page says why, and it can be asked for again |
| The daily spending limit is close | Gives things up in order: talk, questions and podcasts of reads, searches, recording again, audio |
| The edition is late | Emails the owner after 15 minutes, and keeps trying for an hour |
| The app was away while recording | Finishes the podcast when it's back, if that's the same day |

## Where your data is

Everything is in one private storage account in your subscription.

| What | Where | Kept for |
|---|---|---|
| Editions, with audio, script and transcript | Blobs, `editions/` | A year |
| Weekly reads, and the podcasts made of them | Blobs, `reads/`, and a table | A year. Reads you like stay for good |
| Your profile, and its earlier versions | Blobs, `profile/` | Until you delete them |
| The steps of a run | Blobs, `runs/` | 14 days |
| Stories, votes, saved links | Tables | A year for stories, and for good when you like one. Always for votes and links |
| Costs, source health, past outages | Tables | A year |

Article text is deleted when a run ends. A read you like keeps our summary, its link and its podcast, but not the
article, which belongs to its publisher. Questions and articles aren't written to logs or kept by Foundry, and talk mode
stores no audio or transcript.

## The code

| Folder | Holds |
|---|---|
| `app/api` | What the pages and the podcast app ask for |
| `app/news` | Collecting, scoring, writing and checking |
| `app/audio` | The script, the voices, mixing and the podcast feed |
| `app/agents` | The Foundry client, the prompts and the shape of each answer |
| `app/jobs` | The clock, runs, outage alerts, the weekly check and weekly reads |
| `app/store` | Files and tables. On a computer they go in `.localdata` |
| `app/security` | Sign-in, safe fetching and the two keys |
| `web` | The pages, in React |
| `config` | Everything you might tune, with a comment on each line |
| `infra` | The Azure setup, in Bicep |
