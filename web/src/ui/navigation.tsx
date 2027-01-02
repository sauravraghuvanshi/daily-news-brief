/**
 * The ways around the app: a bar at the bottom on phones, a quiet list at the side on laptops.
 * Each name says what's there, for someone who has never opened it. Addresses stay as they were at
 * first, because alerts and bookmarks point to them.
 */

import { useMe } from '../lib/me.ts';
import { Link } from '../lib/router.tsx';
import { AskTab, DailyTab, MoreTab, ReadsTab, StatusTab } from './icons.tsx';
import { Sunrise } from './sunrise.tsx';

const TABS = [
  { to: '/', name: 'Daily brief', Icon: DailyTab },
  { to: '/reads', name: 'Weekly reads', Icon: ReadsTab },
  { to: '/status', name: 'Outages', Icon: StatusTab },
  { to: '/ask', name: 'Ask', Icon: AskTab, owner: true },
];

/** Phones reach these through More. */
export const MORE = [
  { to: '/taste', name: 'Interests', about: 'Your topics and sources, and what your votes have taught the app' },
  { to: '/saved', name: 'Saved links', about: 'Stories you kept to share with a team' },
  {
    to: '/settings',
    name: 'Settings',
    about: 'When it arrives, voices, alerts, the podcast link and limits',
    owner: true,
  },
  { to: '/about', name: 'About this app', about: 'What it costs, what failed and what it missed' },
];

export function Navigation({ path }: { path: string }) {
  const { owner } = useMe();
  const inMore = path === '/more' || path === '/voices' || MORE.some((item) => item.to === path);
  const here = (to: string) => (path === to || (to === '/' && path.startsWith('/archive/')) ? 'page' : undefined);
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
