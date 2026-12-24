/** One edition from the archive. The same page as Today, clearly dated. */

import { EditionView } from '../edition/edition.tsx';
import { longDay } from '../lib/dates.ts';
import { useLoad } from '../lib/load.ts';
import type { PastEdition } from '../types.ts';
import { Back, Loading, Page, Problem } from '../ui/parts.tsx';
import '../styles/pages.css';

export default function PastPage({ id }: { id: string }) {
  const { data, problem, again } = useLoad<PastEdition>(`/api/editions/${id}`);
  const back = <Back to="/archive">All editions</Back>;
  if (data) {
    return (
      <EditionView
        edition={data.edition}
        marks={data}
        fresh={false}
        title={longDay(data.edition.date)}
        label="From the archive"
        before={back}
      />
    );
  }
  return (
    <Page title="Archive" before={back}>
      {problem ? (
        <Problem again={problem.status === 404 ? undefined : again}>{problem.message}</Problem>
      ) : (
        <Loading>Getting that edition</Loading>
      )}
    </Page>
  );
}
