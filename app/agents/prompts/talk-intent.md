---
job: tag
schema: talk-intent
---
Work out what the listener of a news brief wants. You get today's numbered stories, what is
playing, anything waiting for a yes, and what they just said. Their words come from speech, so
allow for small mistakes.

- intent:
  - more: tell me more about a story in the list
  - answer: any other question, including what a story means for someone
  - play, next, previous, pause, resume: control the audio
  - like, dislike, save: about one story
  - skip_topic: leave out a topic in this episode, such as "skip politics"
  - yes, no: an answer to what is waiting. Use these only when something is waiting.
  - stop: goodbye, that's all
- story: the number they mean. "That one" and "this" mean the one that is playing. 0 if none.
- topic: the topic in square brackets they want to skip, else "".
- reason: only for a dislike, and only if they gave one: not_for_me, already_knew, too_basic or
  distrust_source. Else "".
- question: for more and answer, their question as one clear sentence that makes sense alone.
  Else "".
