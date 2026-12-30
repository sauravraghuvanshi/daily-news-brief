import { box, words } from '../stage.mjs';

// Nine stories of different lengths, as sound. The heights only need to look like speech.
const LONG = [9, 15, 14, 13, 12, 13, 14, 12, 13, 11, 8];
const NAMES = ['Hello', '1', '2', '3', '4', '5', '6', '7', '8', '9', 'Bye'];
const wave = LONG.map((long, n) => {
  const bars = Array.from({ length: long }, (_, i) => {
    const high = 12 + 42 * Math.abs(Math.sin(i * 1.9 + n * 2.7) * Math.cos(i * 0.83 + n));
    return `<i style="height:${high.toFixed(0)}px"></i>`;
  }).join('');
  return `<div class="part"><div class="sound">${bars}</div><small>${NAMES[n]}</small></div>`;
}).join('');

export default {
  title: 'How the podcast is made',
  sub: 'Two voices, six to eight minutes, ready about ten minutes after the news stops for the day.',
  height: 1130,
  style: `
.says{display:grid;grid-template-columns:58px 1fr;gap:6px 10px;margin-top:4px;line-height:1.3}
.says b{color:var(--sun-text)}.says b+span+b{color:var(--ai)}
.wave{display:flex;justify-content:space-between;align-items:flex-end;margin-top:4px}
.part small{display:block;text-align:center;font-weight:600;margin-top:4px}
.sound{display:flex;gap:2px;align-items:center;height:56px}.sound i{width:4px;border-radius:3px;background:var(--ink)}
.on .sound i{background:var(--sun)}
.pair{display:grid;grid-template-columns:62px 1fr;gap:3px 8px;margin-top:7px;font-size:15.5px}
.pair b{font-weight:600;color:var(--soft)}
.facts{display:grid;grid-template-columns:repeat(4,1fr);gap:0 22px;margin-top:12px;border-top:1px solid #e3dccb;padding-top:9px;font-size:15.5px;line-height:1.3}
.facts b{display:block}`,
  draw: [
    box('script', [24, 190, 452, 196], {
      n: 1, title: 'Write a conversation', who: 'gpt-6.2-sol',
      text: `<p>The Scriptwriter agent gets the approved stories and nothing else.</p><div class="says"><b>Host</b><span>“So what does the new model cost?”</span><b>Guest</b><span>“Two dollars per million tokens, says ExampleLab. That’s half the price of the last one.”</span></div>`,
    }),
    box('lines', [524, 190, 452, 196], {
      n: 2, title: 'Check every line', who: ['Code', 'Decision-1.1'],
      text: '<p>Is each number in the approved story? Does the story support the line? A part with a bad line is written again, up to three tries in all.</p><p>If it still isn’t right, the voices read out the story’s own text instead.</p>',
    }),

    box('record', [24, 446, 292, 212], {
      n: 3, title: 'Record it', who: 'Azure HD voices',
      text: '<p>Each story is a recording of its own, with both voices. A list says how to pronounce hard names.</p><p class="soft">If these voices fail, a pair from MAI-Voice takes over.</p>',
    }),
    box('listen', [354, 446, 292, 212], {
      n: 4, title: 'Listen back', who: 'gpt-transcribe',
      text: '<p>Another model writes down what it hears, without seeing the script.</p><div class="pair"><b>Script</b><span>“two dollars per million”</span><b>Heard</b><span>“two dollars per million”</span></div>',
    }),
    box('compare', [684, 446, 292, 212], {
      n: 5, title: 'Compare the two', who: 'Code',
      text: '<p>Is every number there? Are at least 95% of the words the same? If not, it’s recorded once more.</p><p class="soft">Still wrong? That story stays in the text only.</p>',
    }),

    box('mix', [24, 718, 952, 220], {
      n: 6, title: 'Mix the episode', who: 'Code',
      text: `<div class="wave">${wave}</div><div class="facts"><span><b>Even loudness</b>−16 LUFS, as podcast apps expect</span><span><b>Chapters</b>skip to any story</span><span><b>Transcript</b>timed to each line</span><span><b>MP3, 48 kHz</b>made in Python, no ffmpeg</span></div>`,
    }),

    box('feed', [24, 996, 452, 112], {
      n: 7, title: 'A private feed', who: 'Code',
      text: '<p>Its address holds a secret made with a key from Key Vault, so nobody can guess it. It carries the last 30 episodes.</p>',
    }),
    box('hear', [524, 996, 452, 112], {
      n: 8, title: 'Listen anywhere', who: 'You',
      text: '<p>Apple Podcasts, Pocket Casts, AntennaPod or YouTube Music. Or in the app, with the story you’re hearing on screen.</p>',
    }),
  ].join(''),
  arrows: {
    a: { points: [[476, 270], [524, 270]] },
    b: { points: [[524, 330], [476, 330]], label: { at: [482, 340, 40], text: 'fix', look: 'mid' } },
    c: { points: [[750, 386], [750, 416], [170, 416], [170, 446]] },
    d: { points: [[316, 560], [354, 560]] },
    e: { points: [[646, 560], [684, 560]] },
    f: { points: [[760, 658], [760, 688], [100, 688], [100, 658]], label: { at: [380, 692, 230], text: 'something’s wrong: once more', look: 'mid' } },
    g: { points: [[900, 658], [900, 718]] },
    h: { points: [[250, 938], [250, 996]] },
    i: { points: [[476, 1052], [524, 1052]] },
  },
  steps: [
    { say: 'The Scriptwriter agent turns the approved stories into a talk between a host and a guest.', on: ['script'], flow: ['a'] },
    { say: 'Rewriting can change a fact, so every line is checked against its story again.', on: ['lines'], flow: ['a', 'b'] },
    { say: 'Two Microsoft voices record each story on its own, so one mistake never spoils the rest.', on: ['record'], flow: ['c'] },
    { say: 'Then another model listens to the recording and writes down what it hears.', on: ['listen'], flow: ['d'] },
    { say: 'Code compares that with the script. A wrong number means the story is recorded again.', on: ['compare'], flow: ['e', 'f'] },
    { say: 'The stories are joined, evened out in loudness, and given chapters and a transcript.', on: ['mix'], flow: ['g'] },
    { say: 'The episode goes into a feed of your own, at an address nobody can guess.', on: ['feed'], flow: ['h'] },
    { say: 'Your podcast app downloads it by itself, ready for the drive.', on: ['hear'], flow: ['i'] },
  ],
};
