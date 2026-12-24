/** Browsers still use old names for a few places. People there use the new ones. */
const RENAMED: Record<string, string> = {
  'Asia/Calcutta': 'Asia/Kolkata',
  'Asia/Katmandu': 'Asia/Kathmandu',
  'Asia/Rangoon': 'Asia/Yangon',
  'Asia/Saigon': 'Asia/Ho_Chi_Minh',
  'Europe/Kiev': 'Europe/Kyiv',
};

const modern = (zone: string): string => RENAMED[zone] ?? zone;

/** The time zone this device is set to. */
export const deviceZone = (): string => modern(Intl.DateTimeFormat().resolvedOptions().timeZone);

/** Every time zone, to choose from. */
export const allZones = (): string[] => Intl.supportedValuesOf('timeZone').map(modern).sort();
