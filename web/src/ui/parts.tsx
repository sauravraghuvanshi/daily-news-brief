/** Small pieces that every screen shares. */

import { useEffect, useId, useRef, useState, type ButtonHTMLAttributes, type ReactNode } from 'react';
import { safeUrl, words } from '../lib/api.ts';
import type { Result } from '../lib/load.ts';
import { Link, place } from '../lib/router.tsx';
import { say } from '../lib/say.ts';
import { Left, LevelShape, Outside } from './icons.tsx';

interface PageProps {
  /** The name of the screen, for the browser tab. Also the heading, unless `heading` is given. */
  title: string;
  heading?: ReactNode;
  /** A sentence under the heading. */
  lead?: ReactNode;
  /** Goes above the heading. */
  before?: ReactNode;
  className?: string;
  children?: ReactNode;
}

/** One screen: the main landmark and its heading. The heading takes focus after a move. */
export function Page({ title, heading, lead, before, className = '', children }: PageProps) {
  const top = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    document.title = title === 'Daily News Brief' ? title : `${title} - Daily News Brief`;
  }, [title]);
  useEffect(() => {
    const { visit, hash } = place.get();
    if (visit && !hash) top.current?.focus({ preventScroll: true });
  }, []);
  return (
    <main id="main" tabIndex={-1} className={`page ${className}`}>
      {before}
      <h1 ref={top} tabIndex={-1}>
        {heading ?? title}
      </h1>
      {lead ? <p className="lead">{lead}</p> : null}
      {children}
    </main>
  );
}

/** The views of one section: what's new, what's past, and what the reader liked. */
export const Views = ({ views }: { views: [name: string, to: string, current: 'page' | 'true' | false][] }) => (
  <nav className="views" aria-label="What to show">
    {views.map(([name, to, current]) => (
      <Link key={name} to={to} aria-current={current || undefined}>
        {name}
      </Link>
    ))}
  </nav>
);

/** The way back to the screen above this one. */
export const Back = ({ to, children }: { to: string; children: ReactNode }) => (
  <Link className="back" to={to}>
    <Left width="20" height="20" />
    {children}
  </Link>
);

/** Says what is being fetched, but only once it has taken long enough to notice. */
export function Loading({ children }: { children: ReactNode }) {
  return (
    <p className="loading" role="status">
      <Bars />
      {children}
    </p>
  );
}

/** Three small bars that move while something is going on. */
export const Bars = () => (
  <span className="bars" aria-hidden="true">
    <i />
    <i />
    <i />
  </span>
);

export function Problem({ children, again }: { children: ReactNode; again?: () => void }) {
  return (
    <div className="problem" role="alert">
      <LevelShape level="minor" />
      <p>{children}</p>
      {again && (
        <button type="button" className="button quiet" onClick={again}>
          Try again
        </button>
      )}
    </div>
  );
}

/** Shows one of three things: the data, that it's on its way, or why it isn't. */
export function Loaded<T>({
  from,
  wait,
  children,
}: {
  from: Result<T>;
  wait: string;
  children: (data: T) => ReactNode;
}) {
  if (from.data !== undefined) return children(from.data);
  if (from.problem) return <Problem again={from.again}>{from.problem.message}</Problem>;
  return <Loading>{wait}</Loading>;
}

/** The way through a list that takes several pages. */
export function Pages({ page, pages, address }: { page: number; pages: number; address: (page: number) => string }) {
  if (pages < 2) return null;
  return (
    <nav className="pages" aria-label="Pages">
      {page > 1 ? (
        <Link className="button quiet" to={address(page - 1)}>
          Previous page
        </Link>
      ) : (
        <span />
      )}
      <span className="small">
        Page {page} of {pages}
      </span>
      {page < pages ? (
        <Link className="button quiet" to={address(page + 1)}>
          Next page
        </Link>
      ) : (
        <span />
      )}
    </nav>
  );
}

/** A link to another site. It opens in a new tab and tells the site nothing about this one. */
export function Away({ href, children, className }: { href: string; children: ReactNode; className?: string }) {
  const address = safeUrl(href);
  if (!address) return <span className={className}>{children}</span>;
  return (
    <a href={address} target="_blank" rel="noopener noreferrer" className={className}>
      {children}
      <Outside className="outside" width="16" height="16" />
      <span className="unseen"> (opens in a new tab)</span>
    </a>
  );
}

type ActionProps = Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'onClick'> & {
  /** What to do. While it runs the button waits, and if it fails the reason shows beside it. */
  act: () => Promise<unknown>;
  /** Shown and read out when it has worked. */
  done?: string;
};

/** A button for something that takes a moment and can fail. */
export function Action({ act, done, children, className = 'button', disabled, ...rest }: ActionProps) {
  const [state, setState] = useState<{ busy: boolean; told: string; bad: boolean }>({
    busy: false,
    told: '',
    bad: false,
  });
  const here = useRef(true);
  useEffect(() => {
    here.current = true;
    return () => {
      here.current = false;
    };
  }, []);

  async function run() {
    setState({ busy: true, told: '', bad: false });
    try {
      await act();
      if (done) say(done);
      if (here.current) setState({ busy: false, told: done ?? '', bad: false });
    } catch (problem) {
      if (here.current) setState({ busy: false, told: words(problem), bad: true });
    }
  }

  return (
    <span className="action">
      <button
        type="button"
        {...rest}
        className={className}
        disabled={disabled === true || state.busy}
        onClick={() => void run()}
      >
        {children}
        {state.busy && <Bars />}
      </button>
      {state.told && (
        <span className={state.bad ? 'told bad' : 'told'} role={state.bad ? 'alert' : undefined}>
          {state.told}
        </span>
      )}
    </span>
  );
}

interface FieldProps {
  label: ReactNode;
  help?: ReactNode;
  /** Gets the IDs that tie the control to its label and help. */
  children: (ids: { id: string; 'aria-describedby'?: string }) => ReactNode;
  className?: string;
}

export function Field({ label, help, children, className = '' }: FieldProps) {
  const id = useId();
  return (
    <div className={`field ${className}`}>
      <label htmlFor={id}>{label}</label>
      {help && (
        <p className="help" id={`${id}-help`}>
          {help}
        </p>
      )}
      {children(help ? { id, 'aria-describedby': `${id}-help` } : { id })}
    </div>
  );
}

interface TickProps {
  checked: boolean;
  onChange: (checked: boolean) => void;
  children: ReactNode;
  help?: ReactNode;
}

export function Tick({ checked, onChange, children, help }: TickProps) {
  const id = useId();
  return (
    <div className="tick">
      <input
        type="checkbox"
        id={id}
        checked={checked}
        aria-describedby={help ? `${id}-help` : undefined}
        onChange={(event) => onChange(event.target.checked)}
      />
      <label htmlFor={id}>{children}</label>
      {help && (
        <p className="help" id={`${id}-help`}>
          {help}
        </p>
      )}
    </div>
  );
}

/** A button that shows more. The answer comes right after it, so screen readers find it at once. */
export function Reveal({
  label,
  children,
  className = '',
}: {
  label: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const id = useId();
  return (
    <>
      <button
        type="button"
        className={`reveal ${className}`}
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        onClick={() => setOpen(!open)}
      >
        {label}
      </button>
      {open && (
        <div id={id} className="revealed">
          {children}
        </div>
      )}
    </>
  );
}

/** Copies text. Some browsers refuse, and then the text is shown so it can be copied by hand. */
export function Copy({
  text,
  children,
  className = 'button quiet',
}: {
  text: string;
  children: ReactNode;
  className?: string;
}) {
  const [state, setState] = useState<'' | 'copied' | 'refused'>('');
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setState('copied');
      say('Copied');
    } catch {
      setState('refused');
    }
  }
  return (
    <span className="action">
      <button type="button" className={className} onClick={() => void copy()}>
        {state === 'copied' ? 'Copied' : children}
      </button>
      {state === 'refused' && (
        <span className="told bad" role="alert">
          This browser won't let the app copy. Select the text and copy it yourself.
          <textarea readOnly rows={3} value={text} aria-label="Text to copy" onFocus={(e) => e.target.select()} />
        </span>
      )}
    </span>
  );
}
