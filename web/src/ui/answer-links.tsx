import { dayMonth } from '../lib/dates.ts';
import type { AnswerLink } from '../types.ts';
import { Away } from './parts.tsx';

/** Where an answer came from. */
export function AnswerLinks({ links }: { links: AnswerLink[] }) {
  if (!links.length) return null;
  return (
    <ul className="sources" aria-label="Where this comes from">
      {links.map((link) => (
        <li key={link.url}>
          <Away href={link.url}>
            <b>{link.title}</b>
            <span className="source-title">{[host(link.url), day(link.reported)].filter(Boolean).join(', ')}</span>
          </Away>
        </li>
      ))}
    </ul>
  );
}

const day = (reported: string): string => (/^\d{4}-\d\d-\d\d/.test(reported) ? dayMonth(reported) : reported);

function host(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, '');
  } catch {
    return url;
  }
}
