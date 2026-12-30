// Makes the animated diagrams in the README.
//
//   npm --prefix web ci                       once, for the fonts and the browser
//   npx --prefix web playwright install chromium
//   node docs/diagrams/make.mjs               all of them
//   node docs/diagrams/make.mjs podcast       only one
//   node docs/diagrams/make.mjs podcast --still <folder>   one picture for each step, to look at first
import { mkdirSync, readdirSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { writeGif } from './gif.mjs';
import { CYCLE, pageOf } from './stage.mjs';

const here = fileURLToPath(new URL('.', import.meta.url));
const { chromium } = createRequire(join(here, '../../web/package.json'))('@playwright/test');
const still = process.argv.indexOf('--still');
const folder = still > 0 ? process.argv[still + 1] : '';
const wanted = process.argv.slice(2, still > 0 ? still : undefined);
const names = readdirSync(join(here, 'drawings')).map((f) => f.replace('.mjs', '')).filter((n) => !wanted.length || wanted.includes(n));
const FRAME = 80; // milliseconds
const WIDE = 1000;

const browser = await chromium.launch({ channel: process.env.BROWSER || undefined });
for (const name of names) {
  const { default: diagram } = await import(`./drawings/${name}.mjs`);
  // Long enough to read each caption.
  for (const step of diagram.steps) step.ms ??= Math.round(Math.max(2800, 900 + step.say.split(' ').length * 200) / CYCLE) * CYCLE;
  const page = await browser.newPage({ viewport: { width: WIDE, height: diagram.height }, deviceScaleFactor: 1.6 });
  page.on('pageerror', (e) => console.error(name, e.message));
  await page.setContent(pageOf(diagram));
  await page.evaluate(() => document.fonts.ready);
  const spilled = await page.evaluate(() =>
    [...document.querySelectorAll('.box, .words, .now p')]
      .filter((e) => e.scrollHeight > e.clientHeight + 2 || e.scrollWidth > e.clientWidth + 2)
      .map((e) => `${e.id || e.textContent.slice(0, 40)}: ${e.scrollWidth}x${e.scrollHeight} in ${e.clientWidth}x${e.clientHeight}`),
  );
  if (spilled.length) console.warn(`${name}: text doesn't fit in\n  ${spilled.join('\n  ')}`);
  if (folder) {
    mkdirSync(folder, { recursive: true });
    let at = 0;
    for (const [n, step] of diagram.steps.entries()) {
      await page.evaluate((ms) => window.moment(ms), at + 200);
      await page.screenshot({ path: join(folder, `${name}-${n + 1}.png`) });
      at += step.ms;
    }
    console.log(name, `${diagram.steps.length} steps, ${(at / 1000).toFixed(1)} seconds`);
  } else {
    const frames = [];
    let at = 0;
    for (const step of diagram.steps) {
      const shots = [];
      for (let ms = 0; ms < CYCLE; ms += FRAME) {
        await page.evaluate((t) => window.moment(t), at + ms);
        shots.push(await page.screenshot());
      }
      for (let ms = 0; ms < step.ms; ms += FRAME) frames.push({ png: shots[(ms % CYCLE) / FRAME], ms: FRAME });
      at += step.ms;
    }
    const gif = writeGif(frames);
    writeFileSync(join(here, `${name}.gif`), gif);
    console.log(name, `${(at / 1000).toFixed(1)} seconds, ${frames.length} frames, ${Math.round(gif.length / 1024)} KB`);
  }
  await page.close();
}
await browser.close();
