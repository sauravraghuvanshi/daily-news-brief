import { box, words } from '../stage.mjs';

const mark = (ok) =>
  `<svg class="mark" viewBox="0 0 20 20" width="20" height="20"><circle cx="10" cy="10" r="10" style="fill:${ok ? 'var(--code)' : 'var(--sun)'}"/><path d="${ok ? 'M5.5 10.4l3 3 6-6.6' : 'M6.4 6.4l7.2 7.2M13.6 6.4l-7.2 7.2'}" style="fill:none;stroke:#fff;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round"/></svg>`;
const yes = (text) => `<span>${mark(true)}${text}</span>`;
const no = (text) => `<span class="bad">${mark(false)}${text}</span>`;
const claim = (text, ...gates) => `<div class="claim"><q>${text}</q>${gates.map((g) => g || '<span></span>').join('')}</div>`;

export default {
  title: 'How each story is written and checked',
  sub: 'It reports only what its sources say. A story that can’t be confirmed is left out.',
  height: 1124,
  style: `
.claims{padding:4px 0 4px 14px}
.claim{display:grid;grid-template-columns:272px 236px 236px 1fr;height:45px;align-items:center;font-size:15.5px;line-height:1.2}
.claim+.claim{border-top:1px solid #e3dccb}
.claim q{padding-right:16px;font-weight:500}
.claim span{display:flex;align-items:center;gap:8px;padding-right:12px;color:var(--soft)}
.claim .bad{color:var(--sun-text);font-weight:600}
.mark{position:static;flex:none}
.gate .top{flex-wrap:wrap}.gate h3{flex:none;width:100%}
.split{display:flex;height:38px;margin-top:9px;gap:3px}
.split div{border-radius:6px;display:flex;align-items:center;padding:0 12px;color:#fffdf8;font-weight:600;white-space:nowrap;overflow:hidden}
.keys{display:flex;justify-content:space-between;margin-top:8px;font-size:15.5px;color:var(--soft)}`,
  draw: [
    box('open', [24, 190, 452, 158], {
      n: 1, title: 'Read the sources', who: ['Code', 'gpt-6.1-sol'],
      text: '<p>The original, such as a company’s own post, and an independent report. The Scout agent searches for one that’s missing.</p><p class="soft">No social networks, no paywalls, and robots.txt is respected.</p>',
    }),
    box('write', [524, 190, 452, 158], {
      n: 2, title: 'Write from them alone', who: 'gpt-6.2-sol',
      text: '<p>The Editor agent writes a headline, a summary of 35 to 60 words, and why it matters to you. It lists every claim with the source it came from.</p>',
    }),
    box('draft', [24, 400, 252, 170], { title: 'The draft', text: '<p>Each check catches a different kind of mistake. These four claims are made up, to show how.</p>' }),
    box('g1', [310, 400, 202, 170], { n: 3, look: 'gate', title: 'Is it there?', who: 'Code', text: '<p>Every number, date, name, version and quote must be in a source.</p>' }),
    box('g2', [546, 400, 202, 170], { n: 4, look: 'gate', title: 'Is it supported?', who: 'Decision-1.1', text: '<p>How sure is it that the source supports this? Under 0.65, it stops.</p>' }),
    box('g3', [782, 400, 194, 170], { n: 5, look: 'gate', title: 'Is it fair?', who: 'gpt-6.1-terra', text: '<p>A second reader looks for old news, and boasts told as facts.</p>' }),
    box('claims', [24, 586, 952, 192], {
      look: 'claims',
      text:
        claim('It costs $2 per million tokens', yes('$2 is in the source'), yes('0.94'), yes('nothing wrong')) +
        claim('It was released on Monday', no('the source says Tuesday')) +
        claim('It runs on a phone', yes('nothing to look up'), no('0.31. It says “will run”')) +
        claim('It’s the best coding model', yes('nothing to look up'), yes('0.88'), no('the company says so')),
    }),
    box('again', [24, 830, 292, 142], { n: 6, title: 'Write it once more', who: 'gpt-6.2-sol', text: '<p>The Editor gets the list of problems. Then all three checks run again.</p>' }),
    box('drop', [354, 830, 292, 142], { n: 7, title: 'Or leave it out', who: 'Code', text: '<p>The brief says how many stories couldn’t be confirmed. Politics always needs two outlets with different owners.</p>' }),
    box('live', [684, 830, 292, 142], { n: 8, title: 'Publish', who: 'Code', text: '<p>All in one go, about four minutes after the cut-off. “Reported” marks a story with a single source.</p>' }),
    words([24, 996, 952, 116], `<h3>What became of 78 stories, on six real mornings</h3>
<div class="split"><div style="flex:52;background:var(--code)">52 passed</div><div style="flex:13;background:#7b8791">13</div><div style="flex:10;background:var(--sun)">10</div><div style="flex:3;background:var(--ink);padding:0 9px">3</div></div>
<div class="keys"><span></span><span>13 changed nothing for the reader, or were old news. 10 failed the checks twice. 3 on politics had one outlet.</span></div>`),
  ].join(''),
  arrows: {
    read: { points: [[476, 269], [524, 269]] },
    hand: { points: [[750, 348], [750, 374], [150, 374], [150, 400]] },
    a: { points: [[276, 500], [310, 500]] },
    b: { points: [[512, 500], [546, 500]] },
    c: { points: [[748, 500], [782, 500]] },
    fail: { points: [[410, 778], [410, 804], [230, 804], [230, 830]], label: { at: [424, 782, 180], text: 'a claim fails' } },
    retry: { points: [[90, 830], [90, 778]], label: { at: [104, 786, 110], text: 'checked again' } },
    twice: { points: [[316, 901], [354, 901]] },
    pass: { points: [[830, 778], [830, 830]], label: { at: [844, 786, 130], text: 'all pass' } },
  },
  steps: [
    { say: 'It opens the original page and an independent report, and reads them in full.', on: ['open'], flow: ['read'] },
    { say: 'The Editor agent writes from those pages only, and says which source each claim came from.', on: ['write', 'draft'], flow: ['hand'] },
    { say: 'First, code looks for every number, date, name and quote. It costs nothing, and it never guesses.', on: ['g1'], flow: ['a'] },
    { say: 'Then a model made for decisions scores each claim against its source, from 0 to 1.', on: ['g2'], flow: ['b'] },
    { say: 'Last, a different model reads the story beside its sources, like a second editor.', on: ['g3'], flow: ['c'] },
    { say: 'If a claim fails, the Editor sees the list of problems and writes the story once more.', on: ['again'], flow: ['fail', 'retry'] },
    { say: 'If it fails again, it’s left out, and the brief tells you. No story is better than a wrong one.', on: ['drop'], flow: ['twice'] },
    { say: 'What passes goes live, with links to its sources. Then the podcast begins.', on: ['live'], flow: ['pass'] },
  ],
};
