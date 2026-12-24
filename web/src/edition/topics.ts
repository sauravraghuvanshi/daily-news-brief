import { useEffect } from 'react';
import { recall, remember } from '../lib/local.ts';
import { useLoad } from '../lib/load.ts';
import type { Profile } from '../types.ts';

/** Turns a topic's short ID into its name. The names are kept, so they're there at once next time. */
export function useTopicNames(): (id: string) => string {
  const { data } = useLoad<Profile>('/api/profile');
  const kept = recall<Record<string, string>>('topics', {});
  const names = data ? Object.fromEntries(data.topics.map((t) => [t.id, t.name])) : kept;
  useEffect(() => {
    if (data) remember('topics', Object.fromEntries(data.topics.map((t) => [t.id, t.name])));
  }, [data]);
  return (id) => names[id] ?? id.charAt(0).toUpperCase() + id.slice(1).replaceAll('-', ' ');
}
