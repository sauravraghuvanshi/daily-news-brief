import { useState } from 'react';
import { Field } from '../ui/parts.tsx';

interface Props {
  label: string;
  help?: string;
  /** What the number counts, shown after it. */
  unit?: string;
  value: number;
  min: number;
  max: number;
  step?: number;
  onChange: (value: number) => void;
}

/** A number the reader can clear and type again without it jumping back. */
export function NumberField({ label, help, unit, value, min, max, step = 1, onChange }: Props) {
  const [text, setText] = useState(String(value));
  const [last, setLast] = useState(value);
  if (value !== last) {
    setLast(value);
    if (Number(text) !== value) setText(String(value));
  }
  return (
    <Field label={label} help={help} className="number">
      {(ids) => (
        <span className="with-unit">
          <input
            {...ids}
            type="number"
            inputMode={step < 1 ? 'decimal' : 'numeric'}
            min={min}
            max={max}
            step={step}
            value={text}
            onChange={(event) => {
              setText(event.target.value);
              const number = Number(event.target.value);
              if (event.target.value !== '' && Number.isFinite(number)) onChange(number);
            }}
          />
          {unit && <span>{unit}</span>}
        </span>
      )}
    </Field>
  );
}
