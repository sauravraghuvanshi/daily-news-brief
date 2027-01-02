# Weekly reads: a short list, kept apart from the brief

<img src="../screenshots/reads-phone.png" width="240" alt="Weekly reads on a phone, with made-up names: links to its four groups, then an essay by a chief technology officer, what it argues and why to read it.">

**Options.** Add long reads to the daily brief, show every new post from a list of blogs, or pick a few each week.

**Pick.** About 25 each Saturday, on a page of their own. The brief is for news and has to end in ten minutes. A feed
of every post never ends. A short list that's been read and checked respects both.

**Where they come from.** 144 blogs and pages in [config/reads.yaml](../../config/reads.yaml), in four groups: people
running tech and AI, engineering and startups, outlooks and predictions, and banks and markets. Three web searches a
week look for letters, speeches, op-eds and banks' outlooks that no blog carries. Nothing here enters the brief.

**Sites that always get a place.** One marked `always` is on every list, as long as it has something new that passes the
checks. The first version picked on merit alone, and left out every site its reader had asked for by name.

**Where a piece goes.** In the group it fits best, whichever group its site belongs to. Outlooks cover nine subjects,
from India's stock market to memory chips, and each keeps its own place: when one piece can't be opened, the next on that
subject takes over. What technology leaders predict is the ninth. Without a place of its own, "Tech predictions for 2027
and beyond" by Amazon's chief technology officer was passed over, though the app follows his blog.

**Many voices.** Two at most from one site, and nobody's second piece comes before someone else's first.

**Outlooks are views.** Each is given as its author's: who expects what, by when, and what it rests on or what would
prove it wrong. The page says that forecasts are often wrong, and never advice.

**Rules.** A piece gets on the list only when all of these are true:

1. Anyone can open it. Half a paid article isn't a read.
2. It's from the last 60 days, and no earlier list had it.
3. It holds an argument, a lesson or an explanation. Adverts, launches and customer stories are left out twice: once by
   title, and again after the whole text has been read.
4. Every number, name, date and quote in our summary is in the piece, and the decision model agrees that the piece
   supports each sentence. A view is always given as its author's.

**When a page refuses.** Some sites keep programs out of their pages, yet publish each article in full in their own
feed. The app reads it there. It never tries to get past a bot check.

**When a place stays empty.** The job runs again at 10:00, and only fills the places that the first run left empty.

**Past weeks stay.** Every list stays for a year with its podcasts, under **Past weeks** at the top of the page. At first
the only way to an older list was a link below the last read. Its reader never saw it, and thought that last week's list
was lost. The daily brief now has the same shape: see [Sections and their names](sections.md).

**Liked means kept.** A read you like stays for good, with our summary, its link and its podcast. The article itself stays
with its publisher, so a page that's taken down is gone.

**Podcasts only when asked for.** Each costs about 12 cents and takes about four minutes. Making one of
every read would cost far more than finding them. The script is checked line by line against the piece, and a line that
still fails is cut. Finished ones also appear in your podcast app, named "Read:".

**Posts on X and LinkedIn.** Those sites don't allow apps, and this app never reads social networks. But many leaders
publish the same text on a site of their own, so the app follows more than forty people there. Mustafa Suleyman's
"15 Predictions for AI in 2027" was a post on X, and reached the list from his own site a day later. Those who write only
on X are out of reach for free. X does sell posts one by one, with the full text of long ones: half a cent each on
30 December. That needs a developer account in the reader's name, so it isn't built.

**How good is it?** On 30 December, three lists in a row were made in a rehearsal, each from about 550 pieces. None
repeated a read, and the third was still worth an evening: predictions for 2027 by the CEO of Microsoft AI, how Uber
tests a million calls by its agents, a forecast for AI servers, and the case for Indian shares in 2027. Each took about
five minutes and 55 cents.

**What would change it.** Too few liked reads. Change what each group looks for in `config/reads.yaml`.
