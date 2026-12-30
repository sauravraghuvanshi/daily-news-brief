/** The small player at the bottom, once the full one is out of sight. */

import { counter, duration } from '../lib/dates.ts';
import { Link } from '../lib/router.tsx';
import { useStore } from '../lib/store.ts';
import { Back15, Forward15, Next, Pause, Play } from '../ui/icons.tsx';
import { chaptersOf } from './chapters.ts';
import * as control from './player.ts';
import { fullPlayerInView, player, storyNow } from './player.ts';

/** `home` is the edition that Today is showing, so its stories open there and not in the archive. */
export function Dock({ home }: { home: string }) {
  const state = useStore(player);
  const inView = useStore(fullPlayerInView);
  const { edition, started, time, playing, waiting, problem } = state;
  const audio = edition?.audio;
  if (!edition || !audio || inView === edition.id) return null;

  const story = started ? storyNow(state) : null;
  const { read } = edition;
  const page = read?.page ?? (edition.id === home ? '/' : `/archive/${edition.id}`);
  const told = started ? (story?.headline ?? chaptersOf(audio)[state.chapter]?.title) : 'Listen to this brief';
  const title = read?.title ?? told;
  const soFar = started || time ? `${counter(time)} of ${counter(audio.seconds)}` : duration(audio.seconds);
  const sounding = playing || waiting;
  return (
    <section className="dock" aria-label="Podcast">
      <div className="dock-line" aria-hidden="true">
        {chaptersOf(audio).map((chapter) => {
          const length = Math.max(0.1, chapter.end - chapter.start);
          const part = Math.min(1, Math.max(0, (time - chapter.start) / length));
          return (
            <span key={chapter.story} style={{ flexGrow: length }}>
              <i style={{ transform: `scaleX(${part})` }} />
            </span>
          );
        })}
      </div>
      <div className="dock-row">
        <button
          type="button"
          className={`round sunny ${waiting ? 'waiting' : ''}`}
          aria-label={sounding ? 'Pause' : 'Play'}
          onClick={control.toggle}
        >
          {sounding ? <Pause /> : <Play />}
        </button>
        <Link className="dock-title" to={story ? `${page}#${story.id}` : page}>
          <span className="dock-story">
            {story && <b>{story.position}</b>} {title}
          </span>
          <span className="dock-time">{problem || soFar}</span>
        </Link>
        <button
          type="button"
          className="round wide-only"
          aria-label="Back 15 seconds"
          onClick={() => control.jump(-15)}
        >
          <Back15 width="28" height="28" />
        </button>
        <button
          type="button"
          className="round wide-only"
          aria-label="Forward 15 seconds"
          onClick={() => control.jump(15)}
        >
          <Forward15 width="28" height="28" />
        </button>
        <button
          type="button"
          className="round"
          aria-label={read ? 'Next part' : 'Next story'}
          onClick={control.nextStory}
        >
          <Next />
        </button>
      </div>
    </section>
  );
}
