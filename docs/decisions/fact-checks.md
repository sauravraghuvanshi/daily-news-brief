# Fact checks: three gates, and a story that fails is dropped

**Options.** Code only, a decision model, the same question asked of gpt-6-luna, or a second writing model.

**Pick.** All claims pass three gates, cheapest first.

1. **Code.** Every number, date, name, version and quote must be in the source.
2. **Microsoft-Decision-1.1.** How likely is it that the source supports this claim? It must be 0.65 or more.
3. **gpt-6.1-terra.** A second reader looks for old news, a company's claim shown as fact, missing context and
   loaded words.

A story that fails is written once more with the problems listed. If it fails again, it's dropped, and the
edition says so. The podcast script goes through the first two gates again, and each recording is turned
back into text and compared with its script.

**Why.** In the [news test set](../../evals), 30 of 30 planted mistakes were caught and 30 of 30 true claims
were kept. False claims scored below 0.46 on the second gate and true ones above 0.69. The first setting,
0.85, was too strict and lost true stories. The gates cost about 5 cents an edition.

**What the test doesn't show.** The set has 60 short claims. Real articles are longer and messier, so a
mistake can still get through. That's what corrections are for.

**What would change it.** Any false claim let through in a live edition. Add it to `evals/claims.yaml` first.
