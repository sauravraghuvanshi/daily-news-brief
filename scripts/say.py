"""Hear how the podcast voices say a name, before you add it to config/pronunciation.yaml.

    python scripts/say.py "Qwen and Hunyuan"
    python scripts/say.py "Qwen" --voices mai-us

It saves one MP3 for each pair of voices in the `voices` folder. Both hosts say the words.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import re
import sys
from xml.sax.saxutils import escape

from common import ROOT, azd_values, stop

sys.path.insert(0, str(ROOT))


async def record(words: str, pairs: list[str]) -> None:
    from app.agents.client import Foundry, ModelFailed
    from app.audio import mix, voice
    from app.audio.script import say
    from app.profile import example
    from app.store import tables
    from app.usage import Usage

    folder = ROOT / "voices"
    folder.mkdir(exist_ok=True)
    ai = Foundry(Usage(tables(), example(), "say"))
    try:
        for name in pairs:
            chosen = voice.pair(name)
            turns = [(chosen[who], escape(say(f"{words}."))) for who in ("host", "guest")]
            try:
                sound = mix.read_wav(await ai.speak(turns, chosen["family"]))
            except ModelFailed as problem:
                print(f"{chosen['label']}: no recording. {problem}")
                continue
            file = folder / f"{re.sub(r'[^a-z0-9]+', '-', words.lower())[:40].strip('-')}-{chosen['id']}.mp3"
            file.write_bytes(mix.encode(sound))
            print(f"{chosen['label']}: {file.relative_to(ROOT)}")
    finally:
        await ai.close()


def main() -> None:
    options = argparse.ArgumentParser(description="Hear how the podcast voices say something.")
    options.add_argument("words")
    options.add_argument("--voices", help="one pair from config/models.yaml, such as hd-us")
    chosen = options.parse_args()
    if not os.environ.get("FOUNDRY_ENDPOINT"):
        os.environ["FOUNDRY_ENDPOINT"] = azd_values().get("FOUNDRY_ENDPOINT", "")
    from app.settings import config

    known = list(config("models")["voices"]["pairs"])
    if chosen.voices and chosen.voices not in known:
        stop(f"Choose one of: {', '.join(known)}.")
    asyncio.run(record(chosen.words.strip().rstrip("."), [chosen.voices] if chosen.voices else known))


if __name__ == "__main__":
    main()
