# News sources: many, and within each site's rules

**Pick.** About 100 sources in `config/sources.yaml`. Every lab and cloud can be seen in two ways: its own
page and an independent one. Web search fills gaps and finds the original of a story, in at most seven
searches an edition.

**Rules.** The app follows `robots.txt`, waits between requests to the same site, says who it is, and keeps
only short snippets. It never opens a social network.

| Left out or changed | Why |
|---|---|
| The Register, Lobsters, MediaNama | Their rules don't allow this use |
| The Indian Express, ChinAI, VentureBeat, Scroll | They open from a home connection but refuse cloud addresses such as Azure's |
| Hacker News | Read through its search service, which gives points and dates in one request |
| Claude and GitHub status | Read from the public page, because `robots.txt` closes their data addresses |
| Gemini status | Read through Google Cloud's list, because AI Studio's page needs a browser |

**How good is it?** For seven days in December, the sources carried 21 of 24 stories that the check sources
reported, and 3 of the 3 that met the spec's test for a big story. See [Research](../research.md).

**What would change it.** Sunday's check. For each story missed, it gives the reason and a fix.
