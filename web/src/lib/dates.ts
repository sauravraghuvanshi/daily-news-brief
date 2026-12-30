/** Dates and times in plain words, always in the reader's own time zone. */

type Parts = Partial<Record<Intl.DateTimeFormatPartTypes, string>>;

const formats = new Map<string, Intl.DateTimeFormat>();

function parts(when: Date, zone: string, options: Intl.DateTimeFormatOptions): Parts {
  const key = zone + JSON.stringify(options);
  let format = formats.get(key);
  if (!format) {
    try {
      format = new Intl.DateTimeFormat('en-GB', { ...options, timeZone: zone || undefined });
    } catch {
      format = new Intl.DateTimeFormat('en-GB', options); // An unknown zone: use the device's own.
    }
    formats.set(key, format);
  }
  return Object.fromEntries(format.formatToParts(when).map((part) => [part.type, part.value]));
}

/** The moment in some text, or null when it isn't a full date, such as "2026-12" or "not stated". */
function read(text: string): Date | null {
  if (!/^\d{4}-\d\d-\d\d/.test(text)) return null;
  const when = new Date(dayOnly(text) ? `${text}T12:00:00Z` : text);
  return Number.isNaN(when.getTime()) ? null : when;
}

const dayOnly = (text: string): boolean => text.length === 10;

/** The calendar day of a moment, as 2027-01-06. */
export function dayOf(moment: string | Date, zone: string): string {
  if (typeof moment === 'string' && dayOnly(moment)) return moment;
  const when = typeof moment === 'string' ? read(moment) : moment;
  if (!when) return '';
  const p = parts(when, zone, { year: 'numeric', month: '2-digit', day: '2-digit' });
  return `${p.year}-${p.month}-${p.day}`;
}

/** "6 January". */
export function shortDay(day: string): string {
  const when = read(day.slice(0, 10));
  if (!when) return day;
  const p = parts(when, 'UTC', { day: 'numeric', month: 'long' });
  return `${p.day} ${p.month}`;
}

/** "6 January", with the year only when it isn't this year. */
export function dayMonth(day: string, now = new Date()): string {
  const short = shortDay(day);
  return short === day || day.startsWith(String(now.getFullYear())) ? short : `${short} ${day.slice(0, 4)}`;
}

/** "6 January", or "January 2027" when only the month is known. */
export function dayOrMonth(day: string, now = new Date()): string {
  const when = /^\d{4}-\d\d$/.test(day) ? read(`${day}-15`) : null;
  if (!when) return dayMonth(day, now);
  const p = parts(when, 'UTC', { month: 'long', year: 'numeric' });
  return `${p.month} ${p.year}`;
}

/** "Wednesday". */
export function weekday(day: string): string {
  const when = read(day.slice(0, 10));
  return (when && parts(when, 'UTC', { weekday: 'long' }).weekday) ?? '';
}

/** "Wednesday 6 January". */
export const longDay = (day: string, now = new Date()): string => `${weekday(day)} ${dayMonth(day, now)}`.trim();

/** "7:12 am". */
export function clock(stamp: string, zone: string): string {
  const when = read(stamp);
  if (!when) return stamp;
  const p = parts(when, zone, { hour: 'numeric', minute: '2-digit', hourCycle: 'h12' });
  return `${p.hour}:${p.minute} ${(p.dayPeriod ?? '').toLowerCase()}`;
}

/** "today", "yesterday" or "4 January". */
export function dayWord(stamp: string, zone: string, now = new Date()): string {
  const day = dayOf(stamp, zone);
  if (!day) return stamp;
  if (day === dayOf(now, zone)) return 'today';
  if (day === dayOf(new Date(now.getTime() - 86_400_000), zone)) return 'yesterday';
  return dayMonth(day, now);
}

/** To follow "since": "7:12 am", "yesterday at 7:12 am" or "4 January at 7:12 am". */
export function when(stamp: string, zone: string, now = new Date()): string {
  const day = dayWord(stamp, zone, now);
  if (day === stamp || dayOnly(stamp)) return day;
  return day === 'today' ? clock(stamp, zone) : `${day} at ${clock(stamp, zone)}`;
}

/** To follow a verb: "at 7:12 am", "yesterday at 7:12 am" or "on 4 January at 7:12 am". */
export function atTime(stamp: string, zone: string, now = new Date()): string {
  const day = dayWord(stamp, zone, now);
  if (day === stamp || dayOnly(stamp)) return onDay(stamp, zone, now);
  const lead = { today: '', yesterday: 'yesterday ' }[day] ?? `on ${day} `;
  return `${lead}at ${clock(stamp, zone)}`;
}

/** To follow a verb: "today", "yesterday" or "on 4 January". */
export function onDay(stamp: string, zone: string, now = new Date()): string {
  const day = dayWord(stamp, zone, now);
  return day === stamp || !/^\d/.test(day) ? day : `on ${day}`;
}

/** "5 January, 2:10 pm to 5:20 pm", or both days when it ran past midnight. */
export function stretch(from: string, to: string, zone: string, now = new Date()): string {
  const [first, last] = [dayOf(from, zone), dayOf(to, zone)];
  if (first === last) return `${dayMonth(first, now)}, ${clock(from, zone)} to ${clock(to, zone)}`;
  return `${dayMonth(first, now)} at ${clock(from, zone)} to ${dayMonth(last, now)} at ${clock(to, zone)}`;
}
/** A length of time to read at a glance: "5 min", "45 sec". */
export function duration(seconds: number): string {
  if (seconds < 60) return `${Math.round(seconds)} sec`;
  return `${Math.round(seconds / 60)} min`;
}

/** A place in the episode: "5:07". */
export function counter(seconds: number): string {
  const whole = Math.max(0, Math.floor(seconds));
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`;
}

/** The same place in words, for screen readers: "5 minutes 7 seconds". */
export function spoken(seconds: number): string {
  const whole = Math.max(0, Math.floor(seconds));
  const minutes = Math.floor(whole / 60);
  const rest = whole % 60;
  const said = [];
  if (minutes) said.push(`${minutes} ${minutes === 1 ? 'minute' : 'minutes'}`);
  if (rest || !minutes) said.push(`${rest} ${rest === 1 ? 'second' : 'seconds'}`);
  return said.join(' ');
}
