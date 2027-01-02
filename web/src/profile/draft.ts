import { call } from '../lib/api.ts';
import { load, set, useLoad, type Result } from '../lib/load.ts';
import { say } from '../lib/say.ts';
import { store, useStore } from '../lib/store.ts';
import type { Profile } from '../types.ts';

/** Changes that aren't saved yet. They stay here if the reader looks at another screen. */
const edits = store<Profile | null>(null);

export interface ProfileDraft {
  from: Result<Profile>;
  draft: Profile | undefined;
  changed: boolean;
  edit: (change: Partial<Profile>) => void;
  save: () => Promise<void>;
  undo: () => void;
}

/** Saves one change at once, and leaves any edits that aren't saved yet alone. */
export async function saveNow(change: Partial<Profile>): Promise<void> {
  const latest = await call<Profile>('GET', '/api/profile');
  set('/api/profile', await call<Profile>('PUT', '/api/profile', { body: { ...latest, ...change } }));
  edits.set((old) => old && { ...old, ...change });
}

/** The profile is one document. Settings and Interests edit the same copy and save all of it. */
export function useProfileDraft(): ProfileDraft {
  const from = useLoad<Profile>('/api/profile');
  const edited = useStore(edits);
  const draft = edited ?? from.data;

  async function save() {
    if (!edited) return;
    // Sources are added and removed on their own, so take the server's list and not this copy's.
    const { sources } = await call<Profile>('GET', '/api/profile');
    const saved = await call<Profile>('PUT', '/api/profile', { body: { ...edited, sources } });
    set('/api/profile', saved);
    edits.set(null);
    void load('/api/me');
    void load('/api/taste');
    say('Saved');
  }

  return {
    from,
    draft,
    changed: edited !== null,
    edit: (change) => draft && edits.set({ ...draft, ...change }),
    save,
    undo: () => edits.set(null),
  };
}
