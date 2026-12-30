// What every diagram is made of: boxes, arrows, and a caption that walks through the steps.
// Everything stays on screen all the time. Only the step being explained is lit, and only its arrows move.
import { readFileSync } from 'node:fs';

const here = new URL('.', import.meta.url);
const base64 = (path) => readFileSync(new URL(path, here)).toString('base64');
const font = (name, family, weights) =>
  `@font-face{font-family:'${family}';font-weight:${weights};src:url(data:font/woff2;base64,${base64(
    `../../web/node_modules/@fontsource-variable/${name}/files/${name}-latin-wght-normal.woff2`,
  )}) format('woff2')}`;

const place = ([x, y, w, h]) => `left:${x}px;top:${y}px;width:${w}px;${h ? `height:${h}px;` : ''}`;
export const icon = (name, size = 34) =>
  `<img class="icon" width="${size}" height="${size}" alt="" src="data:image/svg+xml;base64,${base64(`icons/${name}.svg`)}">`;

/** Who does the work: code, a model, or you. */
export const by = (who) => {
  const kind = who === 'Code' ? 'code' : who === 'You' ? 'you' : 'ai';
  return `<span class="by ${kind}">${who}</span>`;
};

/** A box at [x, y, width, height]. "n" is the step it belongs to, and "who" is who does the work. */
export const box = (id, at, { n, title = '', who, text = '', picture, look = '' } = {}) =>
  `<div class="box ${look}" id="${id}" style="${place(at)}">${n ? `<b class="n">${n}</b>` : ''}${
    title || picture || who
      ? `<div class="top">${picture ? icon(picture) : ''}<h3>${title}</h3>${who ? [who].flat().map(by).join('') : ''}</div>`
      : ''
  }${text}</div>`;

/** An area that holds boxes. "from" moves its label along the top edge, out of an arrow's way. */
export const area = (at, label, { picture, look = '', from = 14 } = {}) =>
  `<div class="area ${look}" style="${place(at)}"><span style="left:${from}px">${picture ? icon(picture, 24) : ''}${label}</span></div>`;

/** Words with no box around them. */
export const words = (at, text, look = '') => `<div class="words ${look}" style="${place(at)}">${text}</div>`;

export const list = (items) => `<ul>${items.map((i) => `<li>${i}</li>`).join('')}</ul>`;

const STYLE = `
:root{--paper:#faf7f0;--sunk:#f1ece0;--card:#fffdf9;--ink:#17212b;--soft:#4f5b66;--sun:#d95f2b;--sun-text:#a8410f;--rule:#d0c8b6;
--code:#0f6660;--code-bg:#dcebe7;--ai:#5b3f9e;--ai-bg:#e9e2f6}
*{box-sizing:border-box;margin:0}
body{width:1000px;background:var(--paper);color:var(--ink);font:400 16px/1.36 'Radio Canada',sans-serif;-webkit-font-smoothing:antialiased}
main{position:relative;width:1000px;overflow:hidden}
h1{position:absolute;left:24px;top:18px;font:700 31px/1.15 Domine;letter-spacing:-.01em}
.sub{position:absolute;left:24px;top:59px;color:var(--soft);font-size:17px}
.now{position:absolute;left:24px;top:92px;width:952px;height:68px;border-radius:12px;background:var(--ink);color:#fffdf8;display:flex;align-items:center;gap:15px;padding:0 20px 5px 14px}
.now b{flex:none;width:40px;height:40px;border-radius:50%;background:var(--sun);display:grid;place-items:center;font:700 20px/1 Domine}
.now p{font-size:19px;line-height:1.28;font-weight:500}
.ticks{position:absolute;left:24px;right:24px;bottom:7px;display:flex;gap:5px}
.ticks i{flex:1;height:3px;border-radius:3px;background:#46535f}
.ticks i.on{background:var(--sun)}
.box{position:absolute;background:var(--card);border:1.6px solid var(--rule);border-radius:12px;padding:11px 14px}
.box.on{border-color:var(--sun);box-shadow:0 0 0 2px var(--sun)}
.box.plain{background:none;border-color:transparent;box-shadow:none}
.box.deep{background:var(--sunk)}
.top{display:flex;align-items:center;gap:9px;margin-bottom:4px}
h3{font:650 18px/1.2 'Radio Canada';flex:1}
.icon{flex:none;display:block}
.n{position:absolute;left:-12px;top:-12px;width:29px;height:29px;border-radius:50%;background:var(--ink);color:#fffdf8;display:grid;place-items:center;font:700 15px/1 Domine;z-index:3}
.on>.n{background:var(--sun)}
.by{flex:none;font:600 14.5px/1 'Radio Canada';padding:5px 8px;border-radius:6px;white-space:nowrap}
.by.code{color:var(--code);background:var(--code-bg)}
.by.ai{color:var(--ai);background:var(--ai-bg)}
.by.you{color:var(--sun-text);background:#fae3d6}
.box p+p{margin-top:5px}
.soft,.box p.soft{color:var(--soft)}
small{font-size:14.5px;font-weight:500;color:var(--soft)}
ul{padding:0;list-style:none}
li{padding-left:13px;position:relative}
li::before{content:'';position:absolute;left:0;top:.6em;width:5px;height:5px;border-radius:50%;background:var(--sun)}
.area{position:absolute;border:1.6px dashed #a99f8a;border-radius:16px}
.area>span{position:absolute;top:-14px;white-space:nowrap;background:var(--paper);padding:0 8px;display:flex;align-items:center;gap:7px;font:600 16px/26px 'Radio Canada';color:var(--soft)}
.area.sunk{background:var(--sunk);border-color:#c9bfa9}
.area.sunk>span{background:none;top:9px}
.words{position:absolute}
.words.end{text-align:right}.words.mid{text-align:center}
.big{font:700 34px/1 Domine;letter-spacing:-.01em}
.label{font:600 15px/1.25 'Radio Canada';color:var(--soft)}
svg{position:absolute;left:0;top:0;pointer-events:none}
svg .line{fill:none;stroke:#8d8778;stroke-width:2}
svg .head{fill:#8d8778}
svg .on .line{stroke:var(--sun);stroke-width:2.6}
svg .on .head{fill:var(--sun)}
svg circle{fill:var(--sun)}
`;

/** In this time every dot reaches the place of the one ahead, so a step's pictures repeat. */
export const CYCLE = 400;

/** Runs inside the page. Draws the arrows, then shows any moment when asked. */
function play({ arrows, steps, cycle }) {
  const svg = document.querySelector('svg.arrows');
  const make = (kind, facts, parent) => {
    const made = document.createElementNS('http://www.w3.org/2000/svg', kind);
    for (const [k, v] of Object.entries(facts)) made.setAttribute(k, v);
    return parent.appendChild(made);
  };
  const drawn = {};
  for (const [id, { points, both }] of Object.entries(arrows)) {
    // Corners are rounded, and the line stops where its head begins.
    const at = points.map((p) => [...p]);
    const toward = ([x1, y1], [x2, y2], by) => {
      const far = Math.hypot(x2 - x1, y2 - y1) || 1;
      return [x1 + ((x2 - x1) * by) / far, y1 + ((y2 - y1) * by) / far];
    };
    const end = at[at.length - 1];
    const before = at[at.length - 2];
    let path = `M${both ? toward(at[0], at[1], 8) : at[0]}`;
    for (let i = 1; i < at.length - 1; i++) {
      const round = Math.min(12, Math.hypot(at[i][0] - at[i - 1][0], at[i][1] - at[i - 1][1]) / 2);
      path += ` L${toward(at[i], at[i - 1], round)} Q${at[i]} ${toward(at[i], at[i + 1], round)}`;
    }
    path += ` L${toward(end, before, 8)}`;
    const group = make('g', { id: `arrow-${id}` }, svg);
    const line = make('path', { d: path, class: 'line' }, group);
    const head = (tip, from) => {
      const [bx, by] = toward(tip, from, 11);
      const [nx, ny] = [(tip[1] - by) * 0.55, (bx - tip[0]) * 0.55];
      make('path', { d: `M${tip} L${bx + nx} ${by + ny} L${bx - nx} ${by - ny}Z`, class: 'head' }, group);
    };
    head(end, before);
    if (both) head(at[0], at[1]);
    drawn[id] = { group, line, long: line.getTotalLength(), dots: [] };
  }
  let shown = -1;
  window.moment = (ms) => {
    let n = 0;
    let left = ms;
    while (n < steps.length - 1 && left >= steps[n].ms) left -= steps[n++].ms;
    const step = steps[n];
    if (n !== shown) {
      shown = n;
      document.querySelectorAll('.on').forEach((e) => e.classList.remove('on'));
      document.querySelector('.now b').textContent = step.n ?? n + 1;
      document.querySelector('.now p').innerHTML = step.say;
      document.querySelectorAll('.ticks i').forEach((t, i) => t.classList.toggle('on', i <= n));
      for (const id of step.on ?? []) document.getElementById(id).classList.add('on');
      document.querySelectorAll('[data-in]').forEach((e) => {
        e.style.visibility = e.dataset.in.split(' ').includes(String(n + 1)) ? 'visible' : 'hidden';
      });
      for (const { dots } of Object.values(drawn)) dots.splice(0).forEach((d) => d.remove());
      for (const flow of step.flow ?? []) {
        const one = drawn[flow.replace('<', '')];
        one.group.classList.add('on');
        const many = Math.max(1, Math.round(one.long / 62)); // pixels between two dots
        one.back = flow.startsWith('<');
        for (let i = 0; i < many; i++) one.dots.push(make('circle', { r: 5.2 }, svg));
      }
    }
    for (const { line, long, dots, back } of Object.values(drawn)) {
      dots.forEach((dot, i) => {
        const along = ((i + left / cycle) / dots.length) % 1;
        const { x, y } = line.getPointAtLength((back ? 1 - along : along) * long);
        dot.setAttribute('cx', x.toFixed(1));
        dot.setAttribute('cy', y.toFixed(1));
      });
    }
  };
  window.moment(0);
}

/** The whole page. */
export function pageOf({ title, sub, height, draw, arrows, steps, style = '' }) {
  const labels = Object.values(arrows)
    .filter((a) => a.label)
    .map((a) => words(a.label.at, a.label.text, `label ${a.label.look ?? ''}`))
    .join('');
  return `<!doctype html><meta charset="utf-8"><style>${font('domine', 'Domine', '400 700')}${font(
    'radio-canada', 'Radio Canada', '300 700')}${STYLE}${style}</style>
<main style="height:${height}px"><h1>${title}</h1><p class="sub">${sub}</p>
<div class="now"><b></b><p></p><div class="ticks">${steps.map(() => '<i></i>').join('')}</div></div>
${draw}<svg class="arrows" width="1000" height="${height}"></svg>${labels}</main>
<script>(${play})(${JSON.stringify({ arrows, steps, cycle: CYCLE })})</script>`;
}
