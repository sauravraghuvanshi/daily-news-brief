/** The weekly lists that are kept, newest first. Weekly reads and Archive both show them. */

import { longDay } from '../lib/dates.ts';
import { useLoad } from '../lib/load.ts';
import { Link } from '../lib/router.tsx';
import type { Page as PageOf, ReadsWeek } from '../types.ts';
import { Loaded, Pages } from '../ui/parts.tsx';
import { Prose } from '../ui/prose.tsx';

interface WeeksProps {
  page: number;
  address: (page: number) => string;
  /** Leave out the newest list, which has a tab of its own. */
  past?: boolean;
}

export function Weeks({ page, address, past = false }: WeeksProps) {
  const from = useLoad<PageOf<ReadsWeek>>(`/api/reads/weeks?page=${page}`);
  return (
    <Loaded from={from} wait="Getting the lists">
      {(found) => {
        const shown = past && found.page === 1 ? found.items.slice(1) : found.items;
        if (!shown.length)
          return <p className="empty">Nothing here yet. Each week's list stays here for a year.</p>;
        return (
          <>
            <ul className="editions">
              {shown.map((list) => (
                <li key={list.week}>
                  <Link to={`/reads?week=${list.week}`}>
                    <h2>{longDay(list.week)}</h2>
                    <ul>
                      {list.titles.map((title) => (
                        <li key={title}>
                          <Prose>{title}</Prose>
                        </li>
                      ))}
                    </ul>
                    <p className="small">{holds(list)}</p>
                  </Link>
                </li>
              ))}
            </ul>
            <Pages page={found.page} pages={found.pages} address={address} />
          </>
        );
      }}
    </Loaded>
  );
}

/** "27 reads, 3 podcasts, 4 liked" */
function holds({ reads, podcasts, liked }: ReadsWeek): string {
  const parts = [reads === 1 ? 'One read' : `${reads} reads`];
  if (podcasts) parts.push(podcasts === 1 ? 'one podcast' : `${podcasts} podcasts`);
  if (liked) parts.push(`${liked} liked`);
  return parts.join(', ');
}
