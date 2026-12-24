/** The app's mark: nine sound bars rising like the sun over two ink lines. */

const TOPS = [255, 180, 143, 124, 118, 124, 143, 180, 255];
const FOOT = 343;
const WIDTH = 29;
const STEP = 42.4;

interface Props {
  /** How many bars are lit. A run has nine steps, so each finished step lights one. */
  lit?: number;
  /** Lets the next bar breathe while work is going on. */
  busy?: boolean;
}

export function Sunrise({ lit = 9, busy = false }: Props) {
  const r = WIDTH / 2;
  return (
    <svg className="sunrise" viewBox="66 108 380 338" aria-hidden="true" focusable="false">
      {TOPS.map((top, i) => (
        <path
          key={i}
          className={i < lit ? 'lit' : busy && i === lit ? 'next' : ''}
          d={`M${72 + i * STEP} ${FOOT}V${top + r}a${r} ${r} 0 0 1 ${WIDTH} 0V${FOOT}z`}
        />
      ))}
      <path className="ink" d="M79.5 389h353M130.5 433h251" />
    </svg>
  );
}
