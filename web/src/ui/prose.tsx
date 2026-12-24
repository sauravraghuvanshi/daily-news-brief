import { Fragment } from 'react';

const MONTHS = 'January|February|March|April|May|June|July|August|September|October|November|December';
const UNITS = 'am|pm|million|billion|trillion|crore|lakh|GB|TB|MB';
/** A number with its month or unit, or a name that ends in a number, such as Example-1. */
const together = new RegExp(`(\\S*\\d (?:${MONTHS}|${UNITS})\\b|\\S*[A-Za-z]-\\d\\S*)`);

/** Text that never breaks a line inside "5 January", "US$2 million" or a model's name. */
export function Prose({ children }: { children: string }) {
  return children.split(together).map((part, i) =>
    i % 2 ? (
      <span key={i} className="whole">
        {part}
      </span>
    ) : (
      <Fragment key={i}>{part}</Fragment>
    ),
  );
}
