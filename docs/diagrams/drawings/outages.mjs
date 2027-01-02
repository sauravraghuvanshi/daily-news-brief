import { box, words } from '../stage.mjs';

const SERVICES = ['Azure', 'Microsoft 365', 'AWS', 'Google Cloud', 'OpenAI', 'Claude', 'GitHub', 'Gemini API', 'Cloudflare', 'Hugging Face', 'DeepSeek'];

export default {
  title: 'How it answers “Is anything down?”',
  sub: 'Eleven services, checked every three minutes, day and night.',
  height: 1052,
  style: `
.svc{display:flex;align-items:center;gap:11px;height:35px;font-size:17px;border-top:1px solid #e3dccb}
.svc i{width:13px;height:13px;border-radius:50%;background:var(--code)}.svc.down i{background:var(--sun)}
.svc.down{font-weight:650;color:var(--sun-text)}.svc small{margin-left:auto}
.phone{position:absolute;left:0;top:0;width:290px;height:272px;border-radius:30px;background:var(--ink);padding:20px 16px;color:#fffdf8}
.phone h4{font:600 34px/1 Domine;text-align:center;margin:0 0 14px}
.push{background:#33414d;border-radius:14px;padding:11px 13px;font-size:15.5px;line-height:1.3}.push+.push{margin-top:10px}
.push b{display:block;font-weight:650}.push small{color:#b7bfc6}`,
  draw: [
    box('all', [24, 190, 290, 446], {
      title: 'Their own status pages',
      text: SERVICES.map((s) => `<div class="svc ${s === 'OpenAI' ? 'down' : ''}"><i></i>${s}${s === 'OpenAI' ? '<small>major</small>' : ''}</div>`).join(''),
    }),
    box('read', [356, 190, 292, 172], { n: 1, title: 'Read all 11', who: 'Code', text: '<p>Each company writes its page in its own way, so the app has eight different readers.</p><p class="soft">If one doesn’t answer, you see the last answer, with its time.</p>' }),
    box('same', [686, 190, 290, 172], { n: 2, title: 'Put them in one shape', who: 'Code', text: '<p>How bad is it: none, minor, major or critical? Since when, and which parts are down?</p>' }),
    box('bad', [686, 414, 290, 172], { n: 3, title: 'Is it serious?', who: 'Code', text: '<p>Major or critical, or a part you chose is down. Then it waits a minute and looks again, so a blip isn’t an alert.</p>' }),
    box('when', [356, 414, 292, 172], { n: 4, title: 'Is this a good time?', who: 'Code', text: '<p>In your quiet hours, the alert waits until they end. After three in a day, the rest share one.</p><p class="soft">Both are yours to set.</p>' }),
    box('send', [356, 638, 292, 154], { n: 5, title: 'Send it', who: 'Code', text: '<p>As a web push, signed with a key from Key Vault. Phones and browsers accept alerts from your app alone.</p>' }),
    words([24, 676, 290, 272], `<div class="phone"><h4>1:14</h4><div class="push"><b>OpenAI: Elevated errors and latency across several APIs</b>Since 1:12 PM. We’re investigating…</div><div class="push"><b>OpenAI: fixed</b>Elevated errors and latency across several APIs is over.</div></div>`),
    words([24, 960, 290, 70], 'A real outage, from 20 December 2026, replayed as a test. The alert took under three minutes.', 'soft'),
    box('people', [686, 638, 290, 154], { n: 6, title: 'Listen to people too', who: 'Code', text: '<p>If two posts on Hacker News, or a busy one, say it’s down and its page doesn’t, you’ll see that in Outages. No alert.</p>' }),
    box('day', [356, 844, 620, 172], {
      n: 7, title: 'Answer it every morning', who: 'Code',
      text: '<p>The first line of each brief, and the first thing you hear in the podcast:</p><p style="font:600 18px/1.4 Domine;margin-top:9px">“Nothing is down. All 11 services we checked are working.”</p><p class="soft">Or what’s broken, where, and since when.</p>',
    }),
  ].join(''),
  arrows: {
    a: { points: [[314, 276], [356, 276]] },
    b: { points: [[648, 276], [686, 276]] },
    c: { points: [[830, 362], [830, 414]] },
    d: { points: [[686, 500], [648, 500]] },
    e: { points: [[500, 586], [500, 638]] },
    f: { points: [[356, 716], [314, 716]] },
    g: { points: [[976, 276], [989, 276], [989, 930], [976, 930]] },
  },
  steps: [
    { say: 'Every three minutes, the app reads the official status page of each service.', on: ['all', 'read'], flow: ['a'] },
    { say: 'Eight formats become one, so every service can be compared.', on: ['same'], flow: ['b'] },
    { say: 'A small problem stays in the app, under Outages. Only a serious one becomes an alert.', on: ['bad'], flow: ['c'] },
    { say: 'It respects your quiet hours, and it never floods your phone.', on: ['when'], flow: ['d'] },
    { say: 'Your phone gets one alert when the trouble starts, and one when it’s fixed.', on: ['send'], flow: ['e', 'f'] },
    { say: 'Status pages can be slow to admit a problem, so every 15 minutes it looks at what people report.', on: ['people'] },
    { say: 'And each morning, your brief opens with the answer.', on: ['day'], flow: ['g'] },
  ],
};
