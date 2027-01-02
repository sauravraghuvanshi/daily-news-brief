import { box, list, words } from '../stage.mjs';

const change = (name, before, after) =>
  `<div class="change"><span>${name}</span><em>${'<i></i>'.repeat(before)}</em><b>→</b><em>${after ? '<i class="new"></i>'.repeat(after) : '<small>none</small>'}</em></div>`;

export default {
  title: 'How it learns what you like',
  sub: 'It learns from your votes. You can read everything it learned, in plain words, and undo any of it.',
  height: 1084,
  style: `
.math{background:var(--sunk);border-radius:8px;padding:9px 10px;margin:5px 0 7px;text-align:center;font-weight:600;font-size:16px;line-height:1.35}
.math u{text-decoration:none;display:block;border-top:1.8px solid var(--ink);margin-top:3px;padding-top:3px}
.change{display:grid;grid-template-columns:118px 48px 26px 1fr;align-items:center;height:32px;border-top:1px solid #e3dccb}
.change em{display:flex;gap:5px;font-style:normal}.change i{width:17px;height:17px;border-radius:4px;background:#93a0aa}.change .new{background:var(--sun)}
.never{display:flex;align-items:center;height:100%;font-size:17px;font-weight:500}`,
  draw: [
    box('vote', [24, 190, 292, 208], {
      n: 1, title: 'You vote', who: 'You',
      text: `<p>Like, or dislike and say why:</p>${list(['Not for me', 'Already knew it', 'Too basic', 'Don’t trust the source'])}<p class="soft">Skips and replays count a little.</p>`,
    }),
    box('teach', [354, 190, 292, 208], {
      n: 2, title: 'What a vote teaches', who: 'Code',
      text: '<p>The topic, the company, the kind of story and the source. “Not for me” leaves the source alone.</p><p>“Already knew it” means look for it earlier. “Too basic” means more detail.</p>',
    }),
    box('taste', [684, 190, 292, 208], {
      n: 3, title: 'Work out your taste', who: 'Code',
      text: '<div class="math">likes + 1<u>likes + dislikes + 2</u></div><p>Nothing changes until three votes are about the same thing. After 30 days, a vote counts for half.</p>',
    }),
    box('score', [684, 456, 292, 168], { n: 4, title: 'Add it to the score', who: 'Code', text: '<p>Taste is 15% of every story’s score. The rest is relevance, importance, how many outlets have it, and how fresh it is.</p>' }),
    box('editor', [354, 456, 292, 168], { n: 5, title: 'Tell the Editor', who: 'gpt-6.2-sol', text: '<p>In the words you see in Interests, such as “You like agents (4 likes).” It takes one story more of that, and one fewer of what you dislike.</p>' }),
    box('next', [24, 456, 292, 168], {
      n: 6, title: 'The next brief changes',
      text: `<p class="soft">The same day’s news in a test, before and after four likes and four dislikes</p>${change('AI agents', 1, 2)}${change('Markets', 1, 0)}`,
    }),
    box('never', [24, 676, 952, 74], { look: 'deep', text: '<div class="never">Votes never hide a major outage, a flagship model, a price change, a security problem or a new law. And one story a day always comes from outside your topics.</div>' }),
    box('sat', [24, 806, 452, 252], {
      n: 7, title: 'Saturday: a few suggestions', who: 'gpt-6.1-terra',
      text: '<p>The Taste analyst agent looks for a pattern in a month of votes, and suggests three changes at most.</p><p style="font:600 17px/1.4 Domine;margin-top:10px">“Show fewer funding stories? You disliked 5 of the last 6.”</p><p style="margin-top:10px">Nothing changes until you say yes. If nothing stands out, it says nothing.</p>',
    }),
    box('sun', [524, 806, 452, 252], {
      n: 8, title: 'Sunday: what it missed', who: ['gpt-6-luna', 'Decision-1.1'],
      text: `<p>It compares the week with six newsletters it never uses for the brief. A story is big when two of them have it, or when a lab you follow releases a model.</p><p style="margin-top:8px">For each one you didn’t get, it finds out why:</p>${list(['no source had it, so add one', 'others scored higher, so follow that name', 'it failed its checks'])}<p style="margin-top:6px">Your next brief tells you what you missed.</p>`,
    }),
  ].join(''),
  arrows: {
    a: { points: [[316, 294], [354, 294]] },
    b: { points: [[646, 294], [684, 294]] },
    c: { points: [[830, 398], [830, 456]] },
    d: { points: [[684, 540], [646, 540]] },
    e: { points: [[354, 540], [316, 540]] },
    f: { points: [[170, 456], [170, 398]], label: { at: [184, 414, 150], text: 'and you vote again' } },
  },
  steps: [
    { say: 'One tap under each story. A dislike can say why, because the reasons teach different things.', on: ['vote'], flow: ['a'] },
    { say: 'Each vote is about more than one story. It says something about its topic, its company and its kind.', on: ['teach'], flow: ['a'] },
    { say: 'A simple formula turns votes into a number from 0 to 1. One vote alone changes nothing.', on: ['taste'], flow: ['b'] },
    { say: 'That number is one of the five parts of every story’s score.', on: ['score'], flow: ['c'] },
    { say: 'The Editor agent is told too, in the same sentences you can read in the app.', on: ['editor'], flow: ['d'] },
    { say: 'In a test, liked topics got one story more, and disliked ones got none.', on: ['next', 'never'], flow: ['e', 'f'] },
    { say: 'On Saturday, an agent looks for a pattern. It can only suggest.', on: ['sat'] },
    { say: 'On Sunday, it marks its own work, against newsletters it never reads for the brief.', on: ['sun'] },
  ],
};
