/** The ways around the app: a bar at the bottom on phones, a quiet list at the side on laptops. */

import { useMe } from '../lib/me.ts';
import { Link } from '../lib/router.tsx';
import { ArchiveTab, AskTab, MoreTab, StatusTab, TodayTab } from './icons.tsx';
import { Sunrise } from './sunrise.tsx';
const TABS = [
  { to: '/', name: 'Today', Icon: TodayTab },
  { to: '/status', name: 'Status', Icon: StatusTab },
  { to: '/ask', name: 'Ask', Icon: AskTab, owner: true },
  { to: '/archive', name: 'Archive', Icon: ArchiveTab },
];

/** Phones reach these through More. */
export const MORE = [
  { to: '/reads', name: 'Weekly reads', about: 'Essays and letters by leaders in tech and banking, new every week' },
  { to: '/taste', name: 'My taste', about: "What we've learned from your votes, your topics and your sources" },
  { to: '/saved', name: 'Saved links', about: 'Stories you kept to share with a team' },
  {
    to: '/settings',
    name: 'Settings',
    about: 'When it arrives, voices, alerts, the podcast link and limits',
    owner: true,
  },
  { to: '/about', name: 'About this brief', about: 'What it costs, what failed and what it missed' },
];

export function Navigation({ path }: { path: string }) {
  const { owner } = useMe();
  const inMore = path === '/more' || path === '/voices' || MORE.some((item) => item.to === path);
  const here = (to: string) =>
    path === to || (to === '/archive' && path.startsWith('/archive/')) ? 'page' : undefined;
  return (
    <nav className="nav" aria-label="Main">
      <Link to="/" className="nav-name">
        <Sunrise />
        Daily News Brief
      </Link>
      <ul>
        {TABS.filter((tab) => owner || !tab.owner).map(({ to, name, Icon }) => (
          <li key={to}>
            <Link to={to} aria-current={here(to)}>
              <Icon />
              {name}
            </Link>
          </li>
        ))}
        <li className="narrow-only">
          <Link to="/more" aria-current={path === '/more' ? 'page' : inMore ? 'true' : undefined}>
            <MoreTab />
            More
          </Link>
        </li>
        {MORE.filter((item) => owner || !item.owner).map(({ to, name }) => (
          <li key={to} className="wide-only">
            <Link to={to} aria-current={here(to) ?? (to === '/settings' && path === '/voices' ? 'true' : undefined)}>
              {name}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
