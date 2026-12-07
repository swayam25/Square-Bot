"""
Decorative bars, not the song's real loudness.

A line-for-line port of the website's `#lib/music/bars.ts`: keep both identical, down to the 32-bit integer math.
"""

import math

_SAMPLES = 96
_FADE = 0.04
_MASK = 0xFFFFFFFF


def _hash(text: str) -> int:
    h = 0x811C9DC5
    units = text.encode("utf-16-le")
    for i in range(0, len(units), 2):
        h ^= units[i] | (units[i + 1] << 8)
        h = (h * 0x01000193) & _MASK
    return h


def _random(seed: int):
    a = seed & _MASK

    def next_value() -> float:
        nonlocal a
        a = (a + 0x6D2B79F5) & _MASK
        t = ((a ^ (a >> 15)) * (1 | a)) & _MASK
        t = ((t + (((t ^ (t >> 7)) * (61 | t)) & _MASK)) & _MASK) ^ t
        return ((t ^ (t >> 14)) & _MASK) / 4294967296

    return next_value


def _shape(seed: str) -> list[float]:
    rand = _random(_hash(seed))
    waves = [(1 + rand() * 5, rand() * 2 * math.pi, 0.3 + rand() * 0.7) for _ in range(3)]
    total = sum(weight for _, _, weight in waves)
    samples = []
    for i in range(_SAMPLES):
        t = i / (_SAMPLES - 1)
        body = sum(weight * math.sin(2 * math.pi * freq * t + phase) for freq, phase, weight in waves) / total
        fade = min(1, t / _FADE, (1 - t) / _FADE)
        samples.append(fade * (0.15 + 0.45 * ((body + 1) / 2) + 0.4 * rand()))
    return samples


def bars_at(seed: str, count: int) -> list[float]:
    samples = _shape(seed)
    heights = []
    for i in range(count):
        at = (i / (count - 1) if count > 1 else 0) * (_SAMPLES - 1)
        low = math.floor(at)
        high = min(low + 1, _SAMPLES - 1)
        heights.append(samples[low] + (samples[high] - samples[low]) * (at - low))
    return heights
