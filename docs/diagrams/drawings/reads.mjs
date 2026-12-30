import { box, words } from '../stage.mjs';

const group = (name, places, what) =>
  `<div class="group"><h4>${name}</h4><div class="places">${'<i></i>'.repeat(places)}</div><p>${what}</p></div>`;

export default {
  title: 'How Weekly reads finds your long reads',
  sub: 'About 25 pieces worth your time each Saturday, on a page of their own. They never enter the daily brief.',
  height: 1092,
  style: `
.groups{display:grid;grid-template-columns:200px 212px 1fr 150px;gap:0 22px;margin-top:3px}
.group+.group{border-left:1px solid #e3dccb;padding-left:20px}
.group h4{font:650 17px/1.25 'Radio Canada'}
.places{display:flex;flex-wrap:wrap;gap:5px;margin:7px 0 8px;height:22px}.places i{width:17px;height:22px;border-radius:3px;background:var(--ink)}
.on .places i{background:var(--sun)}
.group p{font-size:15.5px;line-height:1.3;color:var(--soft)}`,
  draw: [
    box('look', [24, 190, 452, 158], {
      n: 1, title: 'Look widely', who: ['Code', 'gpt-6.1-sol'],
      text: '<p>144 blogs and pages by people who run tech companies, AI labs and banks, and by good engineering teams. Three web searches add letters, speeches and outlooks.</p><p class="soft">About 600 pieces, none older than 60 days.</p>',
    }),
    box('choose', [524, 190, 452, 158], {
      n: 2, title: 'Choose the best', who: 'gpt-6.1-sol',
      text: '<p>Will it still matter in a month? Best of all is something a leader wrote themself, or an engineering story with numbers.</p><p class="soft">No launches, adverts or customer stories.</p>',
    }),
    box('fill', [24, 402, 952, 232], {
      n: 3, title: 'Give every group its places', who: 'Code',
      text: `<div class="groups">${group('People in charge', 5, 'What chief executives, founders and researchers think, in their own words')}${group('Engineering', 8, 'How a real system was built, fixed or moved, and what it taught')}${group('Outlooks', 9, 'One each: leaders’ predictions, memory, chips, data centres, AI, the business of AI, India’s shares, US shares, world markets')}${group('Banks', 3, 'What their leaders, and central banks, say')}</div><p style="margin-top:9px">Sites you ask for always get a place. No site gets more than two, and everyone gets one before anyone gets a second.</p>`,
    }),
    box('sum', [24, 690, 292, 168], { n: 4, title: 'Read each one', who: 'gpt-6.1-terra', text: '<p>Each piece is opened in full. You get what it argues, three key points, and why it’s worth reading.</p>' }),
    box('check', [354, 690, 292, 168], { n: 5, title: 'Check it', who: ['Code', 'Decision-1.1'], text: '<p>Every number and name must be in the piece. If it fails, or half of it is behind a paywall, the next best takes its place.</p>' }),
    box('list', [684, 690, 292, 168], { n: 6, title: 'Your Saturday list', text: '<p>Made at 4:30, before you’re up. A second look at 10:00 fills any place that’s still empty.</p><p class="soft">A piece is never listed twice.</p>' }),
    box('like', [24, 916, 452, 150], { n: 7, title: 'Like it, and it’s yours', who: 'You', text: '<p>A read you like stays for good: the summary, the link and any podcast. The rest go after a year.</p>' }),
    box('hear', [524, 916, 452, 150], { n: 8, title: 'Or hear it', who: 'You', text: '<p>One tap turns a read into a podcast of three to five minutes. It’s written, checked and listened to like the daily one, and lands in the same feed.</p><p class="soft">About four minutes to make, and 12 cents.</p>' }),
  ].join(''),
  arrows: {
    a: { points: [[476, 269], [524, 269]] },
    b: { points: [[750, 348], [750, 402]] },
    c: { points: [[170, 634], [170, 690]] },
    d: { points: [[316, 774], [354, 774]] },
    e: { points: [[646, 774], [684, 774]] },
    f: { points: [[500, 690], [500, 634]], label: { at: [514, 652, 150], text: 'the next best' } },
    g: { points: [[770, 858], [770, 888], [250, 888], [250, 916]] },
    h: { points: [[880, 858], [880, 916]] },
  },
  steps: [
    { say: 'Early on Saturday, it reads the blogs of people worth listening to, and searches for what no blog carries.', on: ['look'], flow: ['a'] },
    { say: 'One model looks at all 600 or so, and picks the best for each group.', on: ['choose'], flow: ['a'] },
    { say: 'Code hands out the places, so that no site or subject takes over.', on: ['fill'], flow: ['b'] },
    { say: 'Each chosen piece is opened and read. Half of a paid article doesn’t count.', on: ['sum'], flow: ['c'] },
    { say: 'The summary goes through the same checks as the news. A piece that fails makes way for the next.', on: ['check'], flow: ['d', 'f'] },
    { say: 'The list is waiting when you wake up.', on: ['list'], flow: ['e'] },
    { say: 'Tap Like, and a read stays for good.', on: ['like'], flow: ['g'] },
    { say: 'No time to read? One tap makes a podcast of it.', on: ['hear'], flow: ['h'] },
  ],
};
