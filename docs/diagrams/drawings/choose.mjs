import { box, by, list, words } from '../stage.mjs';

// config/sources.yaml: [topic, companies' own pages, news outlets, discussion]
const TOPICS = [
  ['Markets', 2, 33, 0], ['AI labs', 19, 8, 0], ['China’s AI', 18, 6, 0], ['Indian startups', 0, 15, 0], ['Cloud', 9, 2, 0],
  ['Indian politics', 1, 6, 0], ['Being discussed', 0, 0, 6], ['Developer tools', 2, 3, 0], ['Science, culture', 0, 5, 0], ['Security', 0, 3, 0],
];
const dots = (own, news, talk) => `<div class="dots">${'<i class="own"></i>'.repeat(own)}${'<i></i>'.repeat(news)}${'<i class="talk"></i>'.repeat(talk)}</div>`;

/** One stage of the funnel. Its bar is as long as its share of all the new items. */
const stage = (id, y, n, count, unit, title, who, text, share) =>
  box(id, [24, y, 588, 104], {
    n,
    text: `<div class="count"><b class="big">${count}</b><small>${unit}</small></div><div class="what"><div class="top"><h3>${title}</h3>${[who].flat().map(by).join('')}</div>${text}</div>${share ? `<i class="share" style="width:${share}%"></i>` : ''}`,
  });

const part = (name, weight, what, example) =>
  `<div class="part"><div><b>${name}</b><small>${what}</small></div><i style="width:${weight * 4.1}px"></i><span>${weight}%</span><em>${example}</em></div>`;

export default {
  title: 'How it picks the day’s stories',
  sub: 'From about 975 new items to ten at most. These are averages of six real mornings, 25 to 30 December 2026.',
  height: 1216,
  style: `
.topics{display:grid;grid-template-columns:repeat(5,1fr);gap:8px 16px;margin-top:8px}
.topics p{font:600 15px/1.2 'Radio Canada';margin-bottom:5px}.topics p small{margin-left:5px}
.dots{display:flex;flex-wrap:wrap;gap:3px;width:166px}.dots i{width:9px;height:9px;border-radius:50%;background:#93a0aa}.dots .own{background:var(--ink)}.dots .talk{background:var(--sun)}
.key{display:flex;gap:16px;font-size:15px;color:var(--soft)}.key span{display:flex;align-items:center;gap:6px}.key i{width:10px;height:10px;border-radius:50%;background:#93a0aa}.key .own{background:var(--ink)}.key .talk{background:var(--sun)}
.box{overflow:visible}
.count{position:absolute;left:16px;top:17px;width:96px}.count small{display:block;margin-top:5px;line-height:1.2}
.what{margin-left:104px}
.share{position:absolute;left:14px;bottom:7px;height:4px;border-radius:4px;background:var(--sun);max-width:556px}
.part{position:relative;height:51px;border-top:1px solid #e3dccb;padding-top:5px}.part b{font-weight:650}.part small{margin-left:7px}
.part i{position:absolute;left:0;top:30px;height:12px;border-radius:3px;background:var(--code)}
.part span{position:absolute;left:158px;top:26px;font-weight:600;color:var(--code)}
.part em{position:absolute;right:0;top:26px;font-style:normal;color:var(--soft)}
.sum{border-top:2px solid var(--ink);padding-top:6px;display:flex;justify-content:space-between;font-weight:650}
.facts{display:grid;grid-template-columns:auto auto;gap:2px 12px;margin-top:5px;font-size:15.5px}`,
  draw: [
    box('sources', [24, 188, 952, 182], {
      text: `<div class="top"><h3>About 140 sources in ten topics</h3><div class="key"><span><i class="own"></i>a company’s own page</span><span><i></i>a news outlet</span><span><i class="talk"></i>where people discuss it</span></div></div>
<div class="topics">${TOPICS.map(([name, ...of]) => `<div><p>${name}<small>${of[0] + of[1] + of[2]}</small></p>${dots(...of)}</div>`).join('')}</div>`,
    }),
    stage('collect', 404, 1, '975', 'new items', 'Collect what’s new', 'Code', 'Everything since the last brief, until one hour before this one is due. Analysts’ notes on shares wait for the markets part.', 100),
    stage('sort', 534, 2, '617', 'left to sort', 'Sort each one', 'gpt-6-luna', 'Its topic, its kind and the companies in it. How relevant and how important it is, from 0 to 1. Under 0.35 relevant, it’s out.', 63.3),
    stage('gaps', 664, 3, '+6', 'by search', 'Search for what’s missing', 'gpt-6.1-sol + web search', 'The Scout agent searches three times, a few topics each time. It’s told what the feeds already have.'),
    stage('group', 794, 4, '<span class="join"><i></i><i></i><i></i></span>', 'into one', 'Join reports of one event', ['embedding-3-small', 'Code'], 'They name the same company, and their meaning is 72% alike or their titles share 80% of their words.'),
    stage('short', 924, 6, '42', 'events left', 'Keep the best, drop old news', ['Code', 'Decision-1.1'], 'The top 34, and two or more from each topic. What you had in the last 7 days is out, unless there’s something new.', 4.3),
    stage('choose', 1054, 7, '13', 'chosen', 'The Editor chooses', 'gpt-6.2-sol', 'The most useful first: ten, and three spare in case some fail their checks. It’s told what your votes have taught.', 1.4),

    box('example', [644, 404, 332, 158], {
      title: 'One item, as an example',
      text: '<p>“ExampleLab releases Example-2, a coding model with open weights”</p><div class="facts"><span>AI labs, a release</span><span><b>0.9</b> relevant</span><span class="soft">from ExampleLab’s blog</span><span><b>0.8</b> important</span></div>',
    }),
    box('score', [644, 588, 332, 386], {
      n: 5, title: 'Score every event', who: 'Code',
      text:
        part('Relevance', 35, 'fits your topics and work', '0.9') + part('Importance', 20, 'changes plans', '0.8') +
        part('Pickup', 15, 'independent outlets, up to 5', '0.6') + part('Freshness', 15, 'fades to 0 by the last brief', '0.7') +
        part('Taste', 15, 'your likes and dislikes', '0.5') + '<div class="sum"><span>The example’s score</span><span>0.75</span></div><p class="soft why">Each story keeps its score, so “Why am I seeing this?” has an answer.</p>',
    }),
    box('rules', [644, 998, 332, 160], {
      title: 'Rules that code keeps',
      text: list(['Always in: a major outage, a flagship model, a price change, a security problem or a new law', 'Three at most from one topic', 'One from outside your topics']),
    }),
    words([24, 1176, 952, 28], 'Then each of the 13 is written and checked. About 9 a day pass, and those are your brief.', 'mid exit'),
  ].join('') + '<style>.why{margin-top:9px;font-size:15px}.join{display:flex;gap:4px;height:34px;align-items:center}.join i{width:14px;height:14px;border-radius:50%;background:var(--ink)}.exit{font:650 18px/1.3 Radio Canada}</style>',
  arrows: {
    a1: { points: [[72, 370], [72, 404]] },
    a2: { points: [[72, 508], [72, 534]] },
    a3: { points: [[72, 638], [72, 664]] },
    a4: { points: [[72, 768], [72, 794]] },
    a5: { points: [[612, 846], [644, 846]] },
    a6: { points: [[644, 950], [612, 950]] },
    a7: { points: [[72, 1028], [72, 1054]] },
    show: { points: [[612, 548], [644, 548]] },
    keep: { points: [[644, 1106], [612, 1106]] },
  },
  steps: [
    { say: 'It reads about 140 sources twice: once early, then at the cut-off. A source that doesn’t answer gets another try.', on: ['sources', 'collect'], flow: ['a1'] },
    { say: 'A small, fast model reads every new item. It says what it’s about, how relevant it is to you, and how important.', on: ['sort', 'example'], flow: ['a2', 'show'] },
    { say: 'An agent called Scout then searches the web, for big news that no feed carried.', on: ['gaps'], flow: ['a3'] },
    { say: 'Several reports of one event become one event. The more independent outlets it has, the stronger it is.', on: ['group'], flow: ['a4'] },
    { say: 'Code, not AI, scores every event on five things. The weights are in one file, and you can change them.', on: ['score'], flow: ['a5'] },
    { say: 'The best go on a shortlist. What you were told this week is left out, unless there’s something new.', on: ['short'], flow: ['a6'] },
    { say: 'The Editor agent picks the most useful ones. Code makes sure that the rules are kept.', on: ['choose', 'rules'], flow: ['a7', 'keep'] },
  ],
};
