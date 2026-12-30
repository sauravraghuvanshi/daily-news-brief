import { box, list, words } from '../stage.mjs';

export default {
  title: 'How it covers the markets',
  sub: 'How India and the US closed, and what named analysts said about shares. It never gives a view of its own.',
  height: 1080,
  style: `
.head{font:650 20px/1.2 'Radio Canada'}
.sample{display:grid;grid-template-columns:1fr 1fr 250px;gap:0 26px;margin-top:4px}
.sample>div+div{border-left:1px solid #e3dccb;padding-left:24px}
.sample h4{font:650 16.5px/1.3 'Radio Canada';margin-bottom:3px}
.side{display:inline-block;background:var(--code);color:#fffdf8;border-radius:5px;padding:1px 9px;font-weight:600;margin-right:7px}`,
  draw: [
    box('src', [24, 190, 952, 92], {
      title: '35 market sources, read with the rest of the news',
      text: '<p>Economic Times, Mint, Moneycontrol, CNBC, MarketWatch, Yahoo Finance, DIGITIMES, TrendForce, SEBI, the RBI and others. TradingView’s list of ratings scrolls away fast, so it’s read every half hour.</p>',
    }),
    words([24, 312, 270, 28], 'How the markets closed', 'head'),
    words([524, 312, 320, 28], 'What analysts said about shares', 'head'),
    box('find', [24, 352, 452, 122], { n: 1, title: 'Find reports on the close', who: 'Code', text: '<p>India closes at 3:30 pm and New York at 4 pm. Words such as “closed”, “ended” and “Sensex” in a title say which reports to open: four at most.</p>' }),
    box('figures', [24, 512, 452, 122], { n: 2, title: 'Take out the figures', who: 'gpt-6-luna', text: '<p>Sensex, Nifty 50 and Nifty IT. S&P 500, Nasdaq, Dow Jones and the PHLX chip index. The level, the change, and why.</p>' }),
    box('sure', [24, 672, 452, 122], { n: 3, title: 'Make sure it’s the close', who: ['Code', 'Decision-1.1'], text: '<p>Both figures must be in the article. The model then asks if they’re that day’s close, not the middle of the day.</p>' }),
    box('pick', [524, 352, 452, 122], { n: 4, title: 'Pick the articles', who: ['Code', 'gpt-6-luna'], text: '<p>Titles with words such as “upgrade” or “target”. Never day trades, options, penny shares or crypto. The best 14 are opened.</p>' }),
    box('views', [524, 512, 452, 122], { n: 5, title: 'Take out each view', who: 'gpt-6.1-terra', text: '<p>Who said it. Buy, sell, hold or watch. Their reason, their target price, and the day they said it.</p>' }),
    box('strict', [524, 672, 452, 122], { n: 6, title: 'Keep the solid ones', who: ['Code', 'Decision-1.1'], text: '<p>Somebody is named, with a reason or a target. It’s at most four days old, and new to your brief this week. Small companies count only if you follow them.</p>' }),
    box('out', [24, 852, 952, 204], {
      n: 7, title: 'In your brief, and in the podcast',
      text: `<div class="sample"><div><h4>Example 50, close on Tuesday</h4><p>12,345, up 0.4%.</p><p>Banks led, after the central bank kept its rate.</p><p class="soft">From two articles, both linked.</p></div>
<div><h4><span class="side">Buy</span>Example Motors</h4><p>Asha Rao of Example Securities says orders grew 18%. Her target is 1,250.</p><p class="soft">Her own view, not advice.</p></div>
<div>${list(['Shares you follow come first', 'Then up to three from each market', 'Six to read, four to hear'])}</div></div><p class="soft" style="margin-top:14px">The names and figures here are made up.</p>`,
    }),
  ].join(''),
  arrows: {
    a: { points: [[330, 282], [330, 352]] },
    b: { points: [[250, 474], [250, 512]] },
    c: { points: [[250, 634], [250, 672]] },
    d: { points: [[880, 282], [880, 352]] },
    e: { points: [[750, 474], [750, 512]] },
    f: { points: [[750, 634], [750, 672]] },
    g: { points: [[250, 794], [250, 852]] },
    h: { points: [[750, 794], [750, 852]] },
  },
  steps: [
    { say: 'Which session ended last? Code finds the articles written about that close.', on: ['src', 'find'], flow: ['a'] },
    { say: 'A small model takes the figures out of them, and the reason they give.', on: ['figures'], flow: ['b'] },
    { say: 'A figure from the middle of the day is easy to mistake for the close, so each one is checked twice.', on: ['sure'], flow: ['c'] },
    { say: 'Meanwhile, other articles say what brokers, banks and analysts think about a share.', on: ['src', 'pick'], flow: ['d'] },
    { say: 'Another model takes out each view: whose it is, which way it points, and why.', on: ['views'], flow: ['e'] },
    { say: '“Analysts say” isn’t enough. Without a name and a reason or target, a view is dropped.', on: ['strict'], flow: ['f'] },
    { say: 'You get both, with links. It’s always their view, and the brief says so.', on: ['out'], flow: ['g', 'h'] },
  ],
};
