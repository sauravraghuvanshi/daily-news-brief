import { store } from './store.ts';

/** The last short message for screen readers. The app shell reads it out politely. */
export const spokenMessage = store({ text: '', count: 0 });

export function say(text: string): void {
  spokenMessage.set((old) => ({ text, count: old.count + 1 }));
}
