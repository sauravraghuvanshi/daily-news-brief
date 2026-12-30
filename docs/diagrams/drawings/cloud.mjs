import { area, box, icon, words } from '../stage.mjs';

const model = (name, job) => `<div class="model"><b>${name}</b><span>${job}</span></div>`;

export default {
  title: 'Cloud architecture',
  sub: 'One reader, one Azure subscription. One Python app does the work, and Microsoft Foundry does the thinking.',
  height: 1166,
  style: `
.cell{padding:8px 11px;border-radius:9px;background:var(--sunk);border-color:#d9d0bd;font-size:15px;line-height:1.27}
.cell h3{font-size:16px}.cell .top{margin-bottom:1px}
.model{display:flex;gap:8px;font-size:15px;line-height:25.5px;white-space:nowrap}
.model b{flex:none;width:141px;font-weight:600}.model span{color:var(--soft)}
.pass{display:flex;align-items:center;gap:7px}`,
  draw: [
    box('web', [24, 188, 290, 108], { title: 'The public web', text: '<p>About 140 news sources, 144 blogs and pages, and 11 status pages</p>' }),
    box('you', [342, 188, 330, 108], { title: 'You', text: '<p>The app on your phone or laptop, its alerts, and any podcast app</p>' }),
    box('github', [700, 188, 276, 108], { title: 'GitHub Actions', text: '<p>Every push is tested, released and checked on the live app</p>' }),
    box('entra', [342, 332, 224, 58], { look: 'cell', picture: 'identity', title: 'Microsoft Entra ID<br><small>signs you in</small>' }),
    box('trust', [700, 332, 276, 58], { look: 'cell', picture: 'identity', title: 'Microsoft Entra ID<br><small>a token that lasts minutes</small>' }),

    area([12, 424, 976, 682], 'Your own resource group', { picture: 'resource-group', from: 162 }),
    area([28, 458, 520, 468], 'Private network, optional', { picture: 'network', from: 146 }),

    box('app', [44, 488, 488, 222], { picture: 'app-service', title: 'App Service, Basic B1, Linux<br><small>In Central India. Python 3.14, FastAPI and Uvicorn</small>' }),
    box('pages', [58, 545, 206, 73], { look: 'cell', title: 'Pages', text: 'React 19 and TypeScript. They work offline' }),
    box('api', [312, 545, 206, 73], { look: 'cell', title: 'API', text: 'Briefs, votes, Ask, Talk and the podcast feed' }),
    box('clock', [58, 627, 206, 73], { look: 'cell', title: 'Clock', text: 'Every 30 seconds: is anything due?' }),
    box('runs', [312, 627, 206, 73], { look: 'cell', title: 'Runs', text: 'Each brief is a process of its own' }),
    words([212, 727, 200, 26], `<div class="pass">${icon('private-endpoint', 22)}private endpoints</div>`, 'label'),
    box('storage', [84, 768, 286, 146], { picture: 'storage', title: 'Storage', text: '<p><b>Files:</b> briefs, sound, weekly reads and your profile</p><p><b>Tables:</b> stories, votes, costs, outages and source health</p>' }),
    box('vault', [390, 768, 142, 146], { picture: 'key-vault', title: 'Key<br>Vault', text: '<p>Keys for the podcast link and alerts</p>' }),

    box('foundry', [646, 458, 326, 468], { picture: 'foundry', title: 'Microsoft Foundry<br><small>Sweden Central has every model</small>' }),
    box('models', [660, 518, 298, 224], {
      look: 'cell',
      text:
        model('gpt-6.2-sol', 'writes') + model('gpt-6.1-sol', 'searches, answers') + model('gpt-6.1-terra', 'reads it again') +
        model('gpt-6-luna', 'sorts') + model('Decision-1.1', 'checks claims') + model('embedding-3-small', 'compares') +
        model('gpt-live-1.2', 'talks with you') + model('gpt-transcribe', 'listens back'),
    }),
    box('agents', [660, 752, 298, 56], { look: 'cell', text: '<b>7 agents</b> with fixed instructions, such as Scout, Editor and Checker' }),
    box('voices', [660, 818, 298, 50], { look: 'cell', picture: 'speech', title: 'Azure HD and MAI voices' }),
    words([660, 876, 298, 46], 'A content filter stops any web page that hides instructions for the AI.', 'soft guard'),

    box('insights', [28, 956, 300, 134], { picture: 'app-insights', title: 'Application Insights<br><small>and Log Analytics</small>', text: '<p>Each step’s time and cost, but never what you ask</p>' }),
    box('alerts', [390, 956, 262, 134], { picture: 'alerts', title: 'Alerts by email', text: '<p>The site is down, a brief is late, status checks stopped, or the day’s money is spent</p>' }),
    box('budget', [682, 956, 290, 134], { picture: 'budget', title: 'Budget', text: '<p>An email at 50, 80 and 100% of the monthly amount you choose. The app has its own limit too</p>' }),

    words([24, 1122, 952, 26], '<b>Also built with</b> Vite, Bicep, the Azure Developer CLI, OpenTelemetry, pytest and Playwright. No agent framework.', 'soft'),
  ].join(''),
  arrows: {
    read: { points: [[160, 296], [160, 488]], label: { at: [172, 322, 130], text: 'over HTTPS,<br>ten at a time' } },
    sign: { points: [[454, 296], [454, 332]] },
    enter: { points: [[454, 390], [454, 488]] },
    out: { points: [[532, 516], [590, 516], [590, 296]], label: { at: [600, 330, 92], text: 'podcast and alerts' } },
    tick: { points: [[264, 663], [312, 663]] },
    ask: { points: [[532, 592], [646, 592]], label: { at: [555, 638, 84], text: 'no key: it signs in as itself', look: 'mid' } },
    reply: { points: [[646, 622], [532, 622]] },
    save: { points: [[200, 710], [200, 768]] },
    key: { points: [[460, 710], [460, 768]] },
    trace: { points: [[62, 710], [62, 956]] },
    raise: { points: [[328, 1023], [390, 1023]] },
    push: { points: [[838, 296], [838, 332]] },
    agents: { points: [[880, 390], [880, 458]] },
    release: { points: [[760, 390], [760, 410], [616, 410], [616, 546], [532, 546]] },
  },
  steps: [
    { say: 'A clock inside the app starts your brief 90 minutes before you want it, as a process of its own.', on: ['clock', 'runs'], flow: ['tick'] },
    { say: 'It reads about 140 news sources. The blogs and the status pages have rounds of their own.', on: ['web', 'runs'], flow: ['read'] },
    { say: 'Microsoft Foundry’s models sort, choose, write and check. The app signs in as itself, so there’s no key to lose.', on: ['models', 'agents', 'runs'], flow: ['ask', 'reply'] },
    { say: 'Foundry’s voices record the podcast, and another model listens back for mistakes.', on: ['voices', 'runs'], flow: ['ask', 'reply'] },
    { say: 'The text, the sound and your votes stay in your own storage account.', on: ['storage'], flow: ['save'] },
    { say: 'You sign in with your Microsoft account. Only the owner gets in, and people the owner adds.', on: ['you', 'entra', 'pages'], flow: ['sign', 'enter'] },
    { say: 'Podcast apps can’t sign in, so they get a secret link. Its key never leaves Key Vault and the app.', on: ['you', 'vault', 'api'], flow: ['key', 'out'] },
    { say: 'Every three minutes the app reads 11 status pages. If a service breaks, your phone hears about it.', on: ['web', 'clock', 'you'], flow: ['read', 'out'] },
    { say: 'Each step leaves a trace, and an email tells you when something needs you.', on: ['insights', 'alerts'], flow: ['trace', 'raise'] },
    { say: 'A push to GitHub is tested, released and checked live. If that check fails, the last good version comes back.', on: ['github', 'trust', 'app', 'foundry'], flow: ['push', 'release', 'agents'] },
  ],
};
