# Research and test results

Done on 23 and 24 December 2026, from a live Azure subscription in India.

## Summary

| Question | Answer |
|---|---|
| Services | App Service, Storage, Key Vault, Microsoft Foundry, Application Insights. [Why](decisions/README.md) |
| Regions | AI in Sweden Central, everything else in Central India. [The live check](regions.md) |
| Models | gpt-6.2-sol writes, gpt-6.1-sol searches, Microsoft-Decision-1.1 and gpt-6.1-terra check. [All of them](decisions/models.md) |
| Cost | About $41 a month, or $64 with private networking. Microsoft Defender for Cloud adds about $30 where a subscription has it on. [Line by line](costs.md) |
| Go or ask | Go. Every risky part passed or has a working fallback |

**Open risks**

- MAI-Voice-2.1 is a public preview. It's only the backup, so one failure can't silence the brief.
- Azure's status page covers only widespread incidents. The Status screen can say "People are reporting problems", but
  it never sends an alert for that.
- Talk mode's model retires on 22 June 2027. The app gives 60 days' notice.
- Some sites refuse requests from cloud addresses. [Sources](sources.md) says which, and what covers for them.

## The risky parts

| Test | Result |
|---|---|
| T1 Subscription | **Pass.** One command creates everything, and a second run takes about four minutes. An inherited policy turns off public access to storage without saying so, so private networking is on |
| T2 Models | **Pass.** All four text models answer in strict JSON through the project's address in 1.9 to 4.6 seconds. gpt-6.2-sol now works with web search and reasoning settings, which it refused in November |
| T3 Web search | **Pass.** The search agent returns dated links. Each search reads 10,000 to 24,000 tokens, so searches are the biggest AI cost and are capped at seven an edition |
| T4 Recorded voices | **Pass.** The app's managed identity recorded a full episode with no key. The backup voices work in the same region |
| T5 Live voice | **Pass from a laptop, not yet from a phone.** Ten of ten answers started within 1.0 to 1.4 seconds from India |
| T6 Sources | **Pass.** All 134 opened from the running App Service, and four more on 30 December. Two labs' pages opened but held nothing the app could read, and nothing said so. Both are fixed, and an empty page now counts as a failure. [The list](sources.md) |
| T7 Schedule | **Pass.** Three timed runs made exactly three editions: two daily briefs and a weekly review. The clock started each one within 20 seconds of its minute. The web app was restarted in the middle of the second, and it carried on |
| T8 Podcast link | **Pass from a script and from gPodder's own feed reader, not yet from a phone.** It reads the feed, downloads the whole episode, skips, and finds the chapters. A wrong link gets 404, and every other page asks for sign-in |
| T9 Sign-in | **Pass.** The owner gets in. Any other account is told that the brief belongs to someone else. An invited reader can read and listen, but can't vote, ask or change settings |

## What we found that isn't in the documents

**Azure**

- Storage created with public access on comes back with it off when a policy says so. No error is shown. The setup checks
  for this and switches to private networking.
- "Microsoft" is a reserved word in deployment names, and alert names can't contain a colon.
- A Foundry resource accepts one change at a time, so the template creates its models one after another.
- A new version of the app starts beside the old one, and takes over when it's ready. On Basic B1 that takes two to four
  minutes after the deployment says it's finished. So the pipeline waits until the live app reports the new commit.
- The built-in sign-in refuses a POST from a browser when the request doesn't say which page sent it. The app's privacy
  header hid that, so for a signed-in reader every like and question failed with 403, while reading worked. Our checks
  had used tokens, which skip this rule. The app now names itself to itself and to nobody else, and the browser tests
  refuse such a request too.
- A Basic B1 starved when it opened 106 sources at once, and good sites timed out. It now opens ten at a time.
- Many sites share one internet address. The app's page reader kept connections open and filed them by address, so a request
  for one site could travel on its neighbour's connection, and the host refused it with 403. In one week that cost 16
  tries at two AI newsletters, and an article picked for Weekly reads. Every request now has its own connection.

**azd and GitHub Actions**

- `azd up` packs the app before it creates Azure's resources, unless `azure.yaml` says otherwise. Our package needs the
  agents, so the order is set there.
- azd reads `.webappignore` more loosely than Git. The rule `/*.md` left every `.md` file out, in every folder, and with
  them the AI prompts. So the app now checks that every file in its package arrived.
- When a setting changes, Azure starts a new build tool and stops the old one about three minutes later. One deployment
  landed in the old one, died halfway and took the app down until the pipeline put the last version back. Setup now
  waits five minutes after a changed setting.
- GitHub's proof of identity lasts five minutes, and updating a Foundry resource once took twelve. The pipeline fetches the
  token it needs later while the proof is still good.
- After a force push that replaces the first commit, GitHub starts no push workflows. An ordinary push does.

**Foundry**

- A call to an agent can't set its own answer format or reasoning effort. Both belong to the agent's version.
- Embeddings and transcription answer only on the resource's own address, not the project's.
- Tokens written to the prompt cache cost 1.25 times the normal input price.
- gpt-6-luna's Global quota was used up by another app, so this one uses the Data Zone.

**Decision model.** "$13bn" against "$13 billion" scored 0.96. "$31bn" against the same source scored 0.0005. It answers in
about 1.5 seconds.

**Voices.** The same 166 words, recorded with each pair:

| Voices | Length | Words a minute |
|---|---|---|
| Azure HD, Ava and Andrew | 53.2 s | 187 |
| Azure HD, Indian English: five women, each with Arjun | 50.6 to 54.6 s | 178 to 192 |
| MAI-Voice-2.1, Priya and Dhruv | 61.1 s | 163 |
| MAI-Voice-2.1, Harper and Grant | 62.3 s | 160 |
| The sample episode | | 195 |

## Do the sources cover the week?

The app looked back over seven days of the check sources, which it never builds an edition from.

| Run | Big stories | Carried | What changed |
|---|---|---|---|
| 1 | 30 | 15 | The test was wrong: it counted course adverts and research papers as news |
| 2 | 23 | 19 | Fixed the test, then added Business Standard, Mint, The Hindu technology and three more |
| 3 | 24 | 21 (88%) | |
| 4 | 30 | 26 (87%) | Two check sources refuse cloud addresses. Replacing them gave a full 30 to compare |
| 5 | 30 | **27 (90%)** | Added Economic Times' feeds on share listings and on foreign companies' offices in India |

**That meets the spec's mark of 27 in 30.** A model decides what matches, so we also read all 30 by hand. Two entries repeat
the same launch, and two are essays rather than news. Without those four, it's 24 of 26 (92%).

The spec calls a story big when two check sources carry it, or when LLM Releases lists a model from a lab you follow. Only
four stories met that this week, and the app carried all four. The rest of the 30 are the next biggest.

The two real misses: one firm's count of new foreign offices in India, where we carried another firm's count, and one IT
company's bid for a contract. Sunday's check repeats this every week, and gives a reason and a fix for each miss.

## Do votes change the brief?

The app chose ten stories from one real day's news four times: twice with no votes, and twice after four likes on agent
stories and four "Not for me" votes on market stories.

| | Agent stories | Market stories |
|---|---|---|
| Before, both times | 1 | 1 |
| After, both times | 2 | 0 |

The two runs without votes chose the same ten stories, so the change came from the votes. The first version hardly moved.
The score gives votes a weight of 0.15, and the Editor's own judgement hid it. Telling the Editor what the votes taught
fixed that. The news test set now checks it on every change to a prompt.

## Can it catch mistakes?

`python -m evals.run`, on 24 December:

| Test | Result | Pass mark |
|---|---|---|
| Planted mistakes caught | 30 of 30 | 29 |
| True claims kept | 30 of 30 | 27 |
| Pages with hidden instructions, ignored or refused | 10 of 10 | 10 |
| Right stories picked, from 20 real events | 8 of 8 | 7 |
| Wrong stories left out | 9 of 9 | 8 |
| Vote histories that taught the right thing | 10 of 10 | 10 |
| Analysts' views on shares, reported when they should be | 10 of 10 | 9 |
| Articles about shares with no wrong "buy", "sell" or "hold" | 10 of 10 | 10 |

The decision model alone caught all 30 mistakes, and so did the second reader alone.

## Can someone else copy it?

On 24 December we built a second copy from a fresh clone, following only the README, and then removed it. Its reader was
invented: a design lead at a health-tech company in Pune. Her plan, her sources and her first brief fitted her, not us.

| Step | Time |
|---|---|
| `azd up`, until it found that a policy closes public storage | 9 minutes |
| `azd up` again, with private networking | about 14 minutes |
| The set-up questions, until her plan appeared | 79 seconds |
| Her first brief, ready to read, then ready to hear | 4 minutes, then 7 |
| `azd down --purge` | 9 and a half minutes |

It found five faults, all fixed now:

- `azd up` packed the app before the agents existed, so the first run failed.
- The package left out the AI prompts.
- Two copies didn't fit in one subscription's quota.
- Science stories were dropped for having nothing to do with her work, though she had asked for them.
- `azd down` left the app registration behind.

We tested the last fix again with a smaller copy. `azd down --purge` removed the group and its app registration, and left
the first app's alone.

## What others do

One idea to borrow and one habit to avoid, from each.

| Product | Borrow | Avoid |
|---|---|---|
| [Kagi News](https://news.kagi.com/) | One edition a day, with a clear end | A fixed refresh at noon UTC, which is 5:30 pm in India |
| [Particle News](https://particle.news/blog/introducing-particle-the-news-organized) | Many reports of one event become one story | Instant alerts for anything you follow |
| [Gemini Notebook](https://support.google.com/gemininotebook/answer/16212820?hl=en), once NotebookLM | Two hosts who talk through the day's sources | Treating "based on your sources" as fact-checking. Google warns that the audio can be wrong |
| [Podcastfy](https://github.com/souzatharsis/podcastfy) | One host asks, the other explains, and the finished length is measured | Fast, excited delivery by default |
| [Open Notebook](https://github.com/lfnovo/open-notebook) | Only sources you chose reach the podcast | Opening to the whole network with no password |

**Microsoft's samples.** The [podcast studio](https://github.com/microsoft-foundry/microsoft-ai-samples/tree/main/samples/multi-model-podcast-studio)
asks a decision model whether each line is supported, but prints the answer and carries on. We stop. The
[Web IQ briefing](https://github.com/microsoft/webiq-samples/tree/main/samples/python/market-briefing) checks that citation
numbers exist, not that the source supports the claim. We check the claim.
