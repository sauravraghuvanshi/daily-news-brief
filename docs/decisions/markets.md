# Stocks to watch: what others say, never advice

<img src="../screenshots/markets-phone.png" width="240" alt="The markets on a phone, with made-up names: how India and the US closed, then a share marked Buy, and the line that it's the analysts' view and not advice.">

**Options.** Leave share ratings out, show links only, or report what named analysts say.

**Pick.** Report them, for a reader who follows a stock market. Each edition gives how India and the US closed
and why, then up to six views on shares. Each view has a label (buy, sell, hold or watch), who holds it, their
reason, the day and a link. The app never gives a view of its own, on the page, in the podcast or in Ask.

**Rules.** A view gets in only when all of these are true:

1. An article names the broker, bank, fund manager or analyst. "Analysts say" isn't enough.
2. It gives a reason or a target price. Views with a reason come first.
3. Every number, name and date is in the article, and the decision model agrees that the article supports the
   view, the reason and the label.
4. It's from the last four days, and the brief hasn't told the same view this week.
5. The company is large, or the reader follows it by name.

Day trades, options, very cheap shares, commodities and crypto are never used. The words that decide this are in
[config/markets.yaml](../../config/markets.yaml).

**Sources.** They have to open from Azure, and be free to read. TradingView lists each change of rating or target
price. Yahoo Finance, Economic Times, Mint, Business Standard, BusinessLine and Moneycontrol give the reasoning.
TradingView's list shows only the latest 30, and most US ratings come out hours before an Indian morning, so the
app reads it every half hour. Investing.com and Benzinga refuse Azure's addresses, and CNBC Pro is for
subscribers.

**Order.** Shares the reader follows by name come first. Then each market gets up to three.

**In the podcast.** The figures are easily misread, so each share is recorded and checked on its own. One that
never comes out right is left out. If the closing line, "the analysts' own views, not advice", is lost, none of
the views play.

**How good is it?** On 24 December, right closing figures scored 0.95 or more on the decision model, and wrong
ones 0.05 or less. The [news test set](../../evals) has ten made-up articles about shares, with unnamed analysts,
an old view, two brokers who disagree and hidden instructions among them. The app reported all ten correctly.

**What would change it.** One wrong label in a live edition. Add the article to `evals/calls.yaml` first.
