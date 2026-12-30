# The moving diagrams

Each one in the [README](../../README.md#how-it-works) is drawn from a file in [drawings](drawings), so changing it means
changing a few words and making it again. When you change a model, a weight or a step, change its drawing too.

```bash
npm --prefix web ci                       # once, for the fonts and the browser
npx --prefix web playwright install chromium

node docs/diagrams/make.mjs podcast --still stills    # a picture of each step in a folder, to look at first
node docs/diagrams/make.mjs podcast                   # the GIF, in about 20 seconds
node docs/diagrams/make.mjs                           # all nine
```

It says so when text doesn't fit in its box. To use a browser you already have, set `BROWSER` to `msedge` or `chrome`.

| File | Holds |
|---|---|
| [drawings](drawings) | One file for each diagram: its boxes, its arrows, and the caption for each step |
| [stage.mjs](stage.mjs) | What they share: the look, the arrows and the moving dots |
| [gif.mjs](gif.mjs) | Writes the GIF. Each frame stores only what changed, so all nine come to about 4.5 MB |
| [icons](icons) | Microsoft's own Azure icons, unchanged. [Its terms](https://learn.microsoft.com/azure/architecture/icons/) allow them in architecture diagrams |

The counts of news items and stories are averages of six real mornings, 25 to 30 December 2026.
