import { createContext, use } from 'react';
import type { Me } from '../types.ts';
import { deviceZone } from './zones.ts';

export const nobody: Me = { name: '', owner: false, set_up: true, timezone: deviceZone(), learn_from_skips: false };

export const MeContext = createContext<Me>(nobody);

/** Who is reading, and in which time zone. */
export const useMe = (): Me => use(MeContext);
