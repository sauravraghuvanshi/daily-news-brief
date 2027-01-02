/** One past day. The same page as Today, clearly dated. */

import { EditionView } from '../edition/edition.tsx';
import { dayOf, longDay } from '../lib/dates.ts';
import { useLoad } from '../lib/load.ts';
import { useMe } from '../lib/me.ts';
import type { PastEdition } from '../types.ts';
import { Loaded, Problem } from '../ui/parts.tsx';
import { Daily } from './daily.tsx';
import '../styles/pages.css';

export default function PastPage({ id }: { id: string }) {
  const { timezone } = useMe();
  const from = useLoad<PastEdition>(`/api/editions/${id}`);
  // The weekly review comes on the same day as a brief, so this can be one of today's.
  const fresh = id.slice(0, 10) === dayOf(new Date(), timezone);
  return (
    <Daily view={fresh ? 'today' : 'past'} inside title={from.data && longDay(from.data.edition.date)}>
      {from.problem?.status === 404 ? (
        <Problem>{from.problem.message}</Problem>
      ) : (
        <Loaded from={from} wait="Getting that day">
          {(data) => (
            <EditionView
              edition={data.edition}
              marks={data}
              fresh={fresh}
              onAudio={fresh ? from.again : undefined}
            />
          )}
        </Loaded>
      )}
    </Daily>
  );
}
