import type { Settings } from '../types.ts';

interface Props {
  settings: Pick<Settings, 'voices' | 'default_voices'>;
  /** The chosen pair. Empty means the usual one. */
  pair: string;
  onChange: (pair: string) => void;
}

export function VoiceChoice({ settings, pair, onChange }: Props) {
  const chosen = pair || settings.default_voices;
  return (
    <fieldset>
      <legend>Who reads it to you?</legend>
      {settings.voices.map((voice) => (
        <div className="tick" key={voice.id}>
          <input
            type="radio"
            name="voices"
            id={`voice-${voice.id}`}
            checked={voice.id === chosen}
            onChange={() => onChange(voice.id)}
          />
          <label htmlFor={`voice-${voice.id}`}>{voice.label}</label>
        </div>
      ))}
    </fieldset>
  );
}
