import type { Day } from '../types.ts';

export const DAYS: [Day, string][] = [
  ['mon', 'Monday'],
  ['tue', 'Tuesday'],
  ['wed', 'Wednesday'],
  ['thu', 'Thursday'],
  ['fri', 'Friday'],
  ['sat', 'Saturday'],
  ['sun', 'Sunday'],
];

/** Seven small switches, always kept in the order of the week. */
export function DayPicker({
  legend,
  days,
  onChange,
}: {
  legend: string;
  days: Day[];
  onChange: (days: Day[]) => void;
}) {
  return (
    <fieldset className="days">
      <legend>{legend}</legend>
      <div>
        {DAYS.map(([day, name]) => (
          <label key={day}>
            <input
              type="checkbox"
              checked={days.includes(day)}
              onChange={(event) => {
                const wanted = event.target.checked ? [...days, day] : days.filter((d) => d !== day);
                onChange(DAYS.map(([d]) => d).filter((d) => wanted.includes(d)));
              }}
            />
            <span aria-hidden="true">{name.slice(0, 3)}</span>
            <span className="unseen">{name}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

export function DaySelect({ label, value, onChange }: { label: string; value: Day; onChange: (day: Day) => void }) {
  return (
    <select aria-label={label} value={value} onChange={(event) => onChange(event.target.value as Day)}>
      {DAYS.map(([day, name]) => (
        <option key={day} value={day}>
          {name}
        </option>
      ))}
    </select>
  );
}
