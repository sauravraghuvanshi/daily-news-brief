/** Every icon in the app, drawn on a 24-unit grid with the rounded ends of the app icon's bars. */

import type { ReactNode, SVGProps } from 'react';

type Props = SVGProps<SVGSVGElement>;

/** `turned` draws it upside down. */
function Icon({ children, turned, ...rest }: Props & { children: ReactNode; turned?: boolean }) {
  return (
    <svg
      viewBox="0 0 24 24"
      width="24"
      height="24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.9"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
      {...rest}
    >
      {turned ? <g transform="rotate(180 12 12)">{children}</g> : children}
    </svg>
  );
}

export const Play = (p: Props) => (
  <Icon {...p}>
    <path d="M8.2 5.4v13.2L18.6 12z" fill="currentColor" />
  </Icon>
);

export const Pause = (p: Props) => (
  <Icon {...p} stroke="none">
    <rect x="6.6" y="4.8" width="3.9" height="14.4" rx="1.6" fill="currentColor" />
    <rect x="13.5" y="4.8" width="3.9" height="14.4" rx="1.6" fill="currentColor" />
  </Icon>
);

const seconds = (
  <text x="12" y="15.9" textAnchor="middle" fontSize="7.6" fontWeight="700" fill="currentColor" stroke="none">
    15
  </text>
);

export const Back15 = (p: Props) => (
  <Icon {...p}>
    <path d="M7.2 5.9A8.6 8.6 0 1 1 3.6 11.4" />
    <path d="M7.9 2.4 6.8 6.2l3.8 1" />
    {seconds}
  </Icon>
);

export const Forward15 = (p: Props) => (
  <Icon {...p}>
    <path d="M16.8 5.9a8.6 8.6 0 1 0 3.6 5.5" />
    <path d="m16.1 2.4 1.1 3.8-3.8 1" />
    {seconds}
  </Icon>
);

export const Previous = (p: Props) => (
  <Icon {...p}>
    <path d="M18 6.4v11.2L9.4 12z" fill="currentColor" />
    <path d="M6 6v12" strokeWidth="2.4" />
  </Icon>
);

export const Next = (p: Props) => (
  <Icon {...p}>
    <path d="M6 6.4v11.2l8.6-5.6z" fill="currentColor" />
    <path d="M18 6v12" strokeWidth="2.4" />
  </Icon>
);

const thumb = 'M7.6 10.8 11 3.6c1.5 0 2.6 1.1 2.6 2.6v3.4h4.7c1.2 0 2.1 1.1 1.9 2.3l-1 6.2c-.2 1-1 1.7-2 1.7H7.6';

interface Filled extends Props {
  filled?: boolean;
  turned?: boolean;
}

export const ThumbUp = ({ filled, ...p }: Filled) => (
  <Icon {...p}>
    <path d={thumb} fill={filled ? 'currentColor' : 'none'} />
    <path d="M4 11.2v8.4" strokeWidth="2.4" />
  </Icon>
);

export const ThumbDown = (p: Filled) => <ThumbUp {...p} turned />;

export const Bookmark = ({ filled, ...p }: Filled) => (
  <Icon {...p}>
    <path d="M6.5 4.2h11v15.6L12 15.9l-5.5 3.9z" fill={filled ? 'currentColor' : 'none'} />
  </Icon>
);

export const Outside = (p: Props) => (
  <Icon {...p}>
    <path d="M8 16 16.4 7.6M9.4 7.2h7.4v7.4" />
  </Icon>
);

export const Down = (p: Props) => (
  <Icon {...p}>
    <path d="m6.5 9.5 5.5 5.5 5.5-5.5" />
  </Icon>
);

export const Left = (p: Props) => (
  <Icon {...p}>
    <path d="M14.5 6.5 9 12l5.5 5.5" />
  </Icon>
);

export const Microphone = (p: Props) => (
  <Icon {...p}>
    <rect x="9" y="3" width="6" height="11.4" rx="3" />
    <path d="M5.6 11.4a6.4 6.4 0 0 0 12.8 0M12 17.8V21" />
  </Icon>
);

export const Stop = (p: Props) => (
  <Icon {...p} stroke="none">
    <rect x="6" y="6" width="12" height="12" rx="2.4" fill="currentColor" />
  </Icon>
);

export const Up = (p: Filled) => (
  <Icon {...p}>
    <path d="M12 19V5.6M6.4 11 12 5.4l5.6 5.6" />
  </Icon>
);

export const DownArrow = (p: Props) => <Up {...p} turned />;

// --- The bottom bar ------------------------------------------------------------------------------

export const DailyTab = (p: Props) => (
  <Icon {...p} strokeWidth="2.4">
    <path d="M4 14.2v-1.6M8 14.2V8.6M12 14.2V6.4M16 14.2V8.6M20 14.2v-1.6" />
    <path d="M3.6 18.9h16.8" strokeWidth="2.1" />
  </Icon>
);

export const ReadsTab = (p: Props) => (
  <Icon {...p} strokeWidth="2.1">
    <path d="M12 6.9C9.8 5.3 7 4.7 3.6 4.9v13.3c3.4-.2 6.2.4 8.4 2 2.2-1.6 5-2.2 8.4-2V4.9c-3.4-.2-6.2.4-8.4 2z" />
    <path d="M12 6.9v13.3" />
  </Icon>
);

export const StatusTab = (p: Props) => (
  <Icon {...p} strokeWidth="2.1">
    <path d="M2.8 12.6h4.1L9.6 5.8l4.6 13 2.6-6.2h4.4" />
  </Icon>
);

export const AskTab = (p: Props) => (
  <Icon {...p} strokeWidth="2.1">
    <path d="M4 5h16v11.4h-8.6L7 20.2v-3.8H4z" />
    <path d="M8.4 9.3h7.2M8.4 12.3h4.4" />
  </Icon>
);

export const MoreTab = (p: Props) => (
  <Icon {...p} strokeWidth="2.1">
    <path d="M4.4 7h15.2M4.4 12h15.2M4.4 17h9" />
  </Icon>
);

// --- How sure, and how bad. The shape and the word say the same thing, so colour is never alone --

export function Sureness({ status }: { status: 'confirmed' | 'reported' | 'unconfirmed' }) {
  return (
    <Icon viewBox="0 0 12 12" width="12" height="12" strokeWidth="1.5">
      <circle cx="6" cy="6" r="4.7" fill={status === 'confirmed' ? 'currentColor' : 'none'} />
      {status === 'reported' && <path d="M6 1.3a4.7 4.7 0 0 0 0 9.4z" fill="currentColor" stroke="none" />}
    </Icon>
  );
}

export function LevelShape({ level }: { level: 'none' | 'minor' | 'major' | 'critical' | 'stale' }) {
  return (
    <Icon className={`level level-${level}`} strokeWidth="2.2">
      {level === 'none' && <path d="m5.4 12.8 4.3 4.3 9-10" />}
      {level === 'minor' && <path d="M12 4.6 20.4 19H3.6z" />}
      {level === 'major' && (
        <>
          <path d="M12 4.6 20.4 19H3.6z" fill="currentColor" />
          <path d="M12 10v4M12 16.6v.1" className="level-mark" />
        </>
      )}
      {level === 'critical' && (
        <>
          <path d="M8.4 3.6h7.2l4.8 4.8v7.2l-4.8 4.8H8.4l-4.8-4.8V8.4z" fill="currentColor" />
          <path d="M12 7.8v5M12 16.2v.1" className="level-mark" />
        </>
      )}
      {level === 'stale' && <circle cx="12" cy="12" r="7.8" strokeDasharray="1.5 4.6" />}
    </Icon>
  );
}
