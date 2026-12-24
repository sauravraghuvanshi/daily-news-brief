"""Join recordings into a podcast file: gaps, loudness, MP3, chapters and a timed transcript.

The target is what podcast apps expect: mono, -16 LUFS within 1, and peaks at or below -1 dB.
Everything here is Python with its own native code, so the server needs no ffmpeg.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Any

import lameenc
import numpy as np
from mutagen.id3 import APIC, CHAP, CTOC, ID3, TALB, TDRC, TIT2, TPE1, CTOCFlags
from numpy.typing import NDArray
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.signal import resample_poly, sosfilt

RATE = 48_000
LOUDNESS = -16.0
CEILING = 10 ** (-1.2 / 20)  # a little under -1 dB, because MP3 can add a touch
BITRATE = 96
TURN_GAP = 0.20
STORY_GAP = 0.50
BREATH = 0.3  # seconds between two subjects in one part
Samples = NDArray[np.int16]

# The two filters from ITU-R BS.1770 that make a meter hear the way people do, for 48 kHz.
_K_WEIGHTING = np.array(
    [
        [1.53512485958697, -2.69169618940638, 1.19839281085285, 1.0, -1.69065929318241, 0.73248077421585],
        [1.0, -2.0, 1.0, 1.0, -1.99004745483398, 0.99007225036621],
    ]
)


@dataclass
class Part:
    """One recorded story."""

    story: str
    title: str
    audio: Samples
    lines: list[dict[str, Any]]


def join(takes: list[Part]) -> Part:
    """One part from several takes, with a breath between them."""
    breath = np.zeros(round(BREATH * RATE), dtype=np.int16)
    sound = [piece for take in takes for piece in (take.audio, breath)][:-1]
    return Part(
        takes[0].story, takes[0].title, np.concatenate(sound), [x for take in takes for x in take.lines]
    )


def read_wav(data: bytes) -> Samples:
    """Read 48 kHz mono 16-bit sound. Streamed WAV files can't be trusted about their length."""
    if data[:4] != b"RIFF":
        raise ValueError("this isn't a WAV file")
    at = data.index(b"fmt ")
    channels = int.from_bytes(data[at + 10 : at + 12], "little")
    rate = int.from_bytes(data[at + 12 : at + 16], "little")
    if (channels, rate) != (1, RATE):
        raise ValueError(f"expected mono at {RATE}, got {channels} channels at {rate}")
    start = data.index(b"data", at) + 8
    return np.frombuffer(data[start : start + (len(data) - start) // 2 * 2], dtype=np.int16).copy()


def _loud_frames(audio: Samples, frame: int) -> NDArray[np.bool_]:
    usable = audio[: len(audio) // frame * frame].reshape(-1, frame).astype(np.float32)
    return np.sqrt((usable**2).mean(axis=1)) > 110  # about -50 dB


def tighten(audio: Samples, longest: float = 0.32) -> Samples:
    """Trim silence at the ends, and shorten long pauses between turns to a natural gap."""
    frame = RATE // 100
    loud = _loud_frames(audio, frame)
    if not loud.any():
        return audio
    first, last = int(np.argmax(loud)), len(loud) - int(np.argmax(loud[::-1]))
    keep = np.zeros(len(loud), dtype=bool)
    keep[max(0, first - 3) : last + 6] = True
    quiet_start = None
    most, wanted = round(longest * 100), round((TURN_GAP + 0.06) * 100)
    for number in range(first, last + 1):
        if number < len(loud) and not loud[number]:
            quiet_start = number if quiet_start is None else quiet_start
        elif quiet_start is not None:
            if number - quiet_start > most:
                keep[quiet_start + wanted // 2 : number - (wanted - wanted // 2)] = False
            quiet_start = None
    return audio[: len(loud) * frame].reshape(-1, frame)[keep].reshape(-1)


def pauses(audio: Samples) -> list[float]:
    """The middle of each pause, in seconds."""
    frame = RATE // 100
    quiet = ~_loud_frames(audio, frame)
    found, start = [], None
    for number, silent in enumerate(quiet):
        if silent and start is None:
            start = number
        elif not silent and start is not None:
            if number - start >= 10:
                found.append((start + number) / 200)
            start = None
    return found


def time_lines(part: Part) -> list[tuple[float, float]]:
    """When each line starts and ends: in step with its length, moved to the nearest pause."""
    seconds = len(part.audio) / RATE
    letters = np.cumsum([0, *(len(line["text"]) + 12 for line in part.lines)])
    edges = [float(x) for x in letters / letters[-1] * seconds]
    gaps = pauses(part.audio)
    for number in range(1, len(edges) - 1):
        near = min(gaps, key=lambda g: abs(g - edges[number]), default=None)
        if near is not None and abs(near - edges[number]) < 2.0 and near > edges[number - 1]:
            edges[number] = near
    return list(zip(edges[:-1], edges[1:], strict=True))


def loudness(audio: NDArray[Any]) -> float:
    """Loudness in LUFS, measured in pieces so that long episodes fit in memory."""
    state = np.zeros((2, 2))
    hop = RATE // 10
    energy: list[NDArray[Any]] = []
    for start in range(0, len(audio) // hop * hop, hop * 100):
        piece = audio[start : start + hop * 100].astype(np.float64) / 32768
        heard, state = sosfilt(_K_WEIGHTING, piece, zi=state)
        whole = len(heard) // hop
        energy.append((heard[: whole * hop].reshape(whole, hop) ** 2).mean(axis=1))
    tenths = np.concatenate(energy) if energy else np.zeros(1)
    if len(tenths) < 4:
        return -70.0
    blocks = np.convolve(tenths, np.ones(4) / 4, mode="valid")
    levels = -0.691 + 10 * np.log10(np.maximum(blocks, 1e-12))
    heard_blocks = blocks[levels > -70]
    if not len(heard_blocks):
        return -70.0
    floor = -0.691 + 10 * np.log10(heard_blocks.mean()) - 10
    counted = blocks[(levels > -70) & (levels > floor)]
    return float(-0.691 + 10 * np.log10(counted.mean()))


def true_peak(audio: NDArray[Any]) -> float:
    """The highest peak between samples as well as on them, from 0 to 1."""
    highest = 0.0
    for start in range(0, len(audio), RATE * 10):
        piece = audio[start : start + RATE * 10 + 64].astype(np.float32) / 32768
        highest = max(highest, float(np.abs(resample_poly(piece, 4, 1)).max(initial=0)))
    return highest


def level(audio: Samples) -> Samples:
    """Bring speech to the target loudness, and hold back the peaks that would go over."""
    sound = audio
    for _ in range(3):
        gain = 10 ** ((LOUDNESS - loudness(sound)) / 20)
        block = RATE // 1000
        padded = np.concatenate([sound, np.zeros(-len(sound) % block, dtype=sound.dtype)])
        peaks = np.abs(padded.reshape(-1, block).astype(np.int32)).max(axis=1) / 32768 * gain
        curve = np.minimum(1.0, CEILING * 0.97 / np.maximum(peaks, 1e-9))
        # Look a few milliseconds each way, so the gain moves smoothly before a peak arrives.
        curve = uniform_filter1d(minimum_filter1d(curve, 11), 7)
        steps = np.arange(len(padded), dtype=np.float32) / block
        smooth = np.interp(steps, np.arange(len(curve)) + 0.5, curve).astype(np.float32)
        louder = padded.astype(np.float32) * gain * smooth
        sound = np.clip(louder, -32767, 32767).astype(np.int16)[: len(audio)]
        if abs(loudness(sound) - LOUDNESS) < 0.4:
            break
    over = true_peak(sound)
    if over > CEILING:
        sound = (sound.astype(np.float32) * (CEILING / over)).astype(np.int16)
    return sound


def encode(audio: Samples) -> bytes:
    encoder = lameenc.Encoder()
    encoder.set_bit_rate(BITRATE)
    encoder.set_in_sample_rate(RATE)
    encoder.set_channels(1)
    encoder.set_quality(2)
    data = bytearray()
    for start in range(0, len(audio), RATE * 20):
        data += encoder.encode(audio[start : start + RATE * 20].tobytes())
    return bytes(data + encoder.flush())


def waveform(audio: Samples, points: int = 360) -> list[int]:
    """Bar heights from 0 to 100 for the player."""
    size = max(1, len(audio) // points)
    usable = audio[: size * points].reshape(-1, size).astype(np.float32)
    bars = np.sqrt((usable**2).mean(axis=1))
    top = float(np.percentile(bars, 98)) or 1.0
    return [int(min(100, round(100 * float(b) / top))) for b in bars]


def tag(mp3: bytes, title: str, day: str, chapters: list[dict[str, Any]], cover: bytes) -> bytes:
    """Write the title, the cover and the chapters into the file itself."""
    tags = ID3()
    tags.add(TIT2(encoding=3, text=title))
    tags.add(TPE1(encoding=3, text="Daily News Brief"))
    tags.add(TALB(encoding=3, text="Daily News Brief"))
    tags.add(TDRC(encoding=3, text=day))
    tags.add(APIC(encoding=0, mime="image/png", type=3, desc="Cover", data=cover))
    names = [f"chp{n}" for n in range(len(chapters))]
    tags.add(
        CTOC(
            element_id="toc",
            flags=CTOCFlags.TOP_LEVEL | CTOCFlags.ORDERED,
            child_element_ids=names,
            sub_frames=[TIT2(encoding=3, text="Stories")],
        )
    )
    for name, chapter in zip(names, chapters, strict=True):
        tags.add(
            CHAP(
                element_id=name,
                start_time=round(chapter["start"] * 1000),
                end_time=round(chapter["end"] * 1000),
                start_offset=0xFFFFFFFF,
                end_offset=0xFFFFFFFF,
                sub_frames=[TIT2(encoding=3, text=chapter["title"])],
            )
        )
    file = io.BytesIO()
    tags.save(file, v2_version=3)
    return file.getvalue() + mp3


@dataclass
class Episode:
    mp3: bytes
    seconds: float
    chapters: list[dict[str, Any]]
    lines: list[dict[str, Any]]
    bars: list[int]
    lufs: float
    peak_db: float


def build(parts: list[Part], title: str, day: str, cover: bytes) -> Episode:
    """Join the recorded stories and work out where everything falls."""
    gap = np.zeros(round(STORY_GAP * RATE), dtype=np.int16)
    chapters: list[dict[str, Any]] = []
    lines: list[dict[str, Any]] = []
    sound: list[Samples] = []
    at = 0
    for number, part in enumerate(parts):
        if number:
            sound.append(gap)
            at += len(gap)
        begin = at / RATE
        for line, (start, end) in zip(part.lines, time_lines(part), strict=True):
            lines.append({"story": line["story"], "speaker": line["speaker"], "text": line["text"],
                          "start": round(begin + start, 2), "end": round(begin + end, 2)})  # fmt: skip
        sound.append(part.audio)
        at += len(part.audio)
        chapters.append(
            {"story": part.story, "title": part.title, "start": round(begin, 2), "end": round(at / RATE, 2)}
        )
    whole = level(np.concatenate(sound))
    peak = max(true_peak(whole), 1e-6)
    return Episode(
        mp3=tag(encode(whole), title, day, chapters, cover),
        seconds=round(len(whole) / RATE, 2),
        chapters=chapters,
        lines=lines,
        bars=waveform(whole),
        lufs=round(loudness(whole), 2),
        peak_db=round(20 * float(np.log10(peak)), 2),
    )


def webvtt(lines: list[dict[str, Any]], names: dict[str, str]) -> str:
    def stamp(seconds: float) -> str:
        whole = int(seconds)
        return f"{whole // 3600:02d}:{whole // 60 % 60:02d}:{whole % 60:02d}.{round((seconds - whole) * 1000):03d}"

    cues = [f"{stamp(i['start'])} --> {stamp(i['end'])}\n<v {names[i['speaker']]}>{i['text']}" for i in lines]
    return "WEBVTT\n\n" + "\n\n".join(cues) + "\n"
