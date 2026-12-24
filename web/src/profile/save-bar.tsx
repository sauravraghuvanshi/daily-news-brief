import { Action } from '../ui/parts.tsx';
import type { ProfileDraft } from './draft.ts';

/** Stays in view while there are changes to save. */
export function SaveBar({ profile }: { profile: ProfileDraft }) {
  if (!profile.changed) return null;
  return (
    <div className="save-bar" role="region" aria-label="Unsaved changes">
      <Action act={profile.save}>Save changes</Action>
      <button type="button" className="plain" onClick={profile.undo}>
        Undo them
      </button>
    </div>
  );
}
