/** A drop-down where the reader can tick more than one. It stays open while they choose. */

import { useEffect, useId, useRef, useState } from 'react';
import { Tick } from './parts.tsx';

interface Props {
  label: string;
  help: string;
  options: { id: string; name: string }[];
  chosen: string[];
  onChange: (chosen: string[]) => void;
}

export function PickMany({ label, help, options, chosen, onChange }: Props) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const id = useId();
  useEffect(() => {
    if (!open) return;
    const away = (event: Event) => {
      if (event.target instanceof Node && !box.current?.contains(event.target)) setOpen(false);
    };
    document.addEventListener('pointerdown', away);
    document.addEventListener('focusin', away);
    return () => {
      document.removeEventListener('pointerdown', away);
      document.removeEventListener('focusin', away);
    };
  }, [open]);

  const names = options.filter((o) => chosen.includes(o.id)).map((o) => o.name);
  const tick = (one: string, on: boolean) =>
    onChange(options.map((o) => o.id).filter((o) => (o === one ? on : chosen.includes(o))));
  return (
    <div
      className="field"
      ref={box}
      onKeyDown={(event) => {
        if (event.key !== 'Escape' || !open) return;
        setOpen(false);
        button.current?.focus();
      }}
    >
      <span className="label" id={`${id}-label`}>
        {label}
      </span>
      <p className="help" id={`${id}-help`}>
        {help}
      </p>
      <button
        type="button"
        ref={button}
        className="picker"
        aria-expanded={open}
        aria-controls={open ? `${id}-list` : undefined}
        aria-labelledby={`${id}-label ${id}-now`}
        aria-describedby={`${id}-help`}
        onClick={() => setOpen(!open)}
      >
        <span id={`${id}-now`}>{names.join(', ') || 'None yet'}</span>
      </button>
      {open && (
        <div className="picks" id={`${id}-list`} role="group" aria-labelledby={`${id}-label`}>
          {options.map((o) => (
            <Tick key={o.id} checked={chosen.includes(o.id)} onChange={(on) => tick(o.id, on)}>
              {o.name}
            </Tick>
          ))}
        </div>
      )}
    </div>
  );
}
