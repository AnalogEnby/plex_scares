"""Finds the time offset between the jumpscare timestamps and the local video file.

Jumpscares almost always come with a sudden loud sting. We decode the audio track once
and compute, in 100 ms steps, how much each moment stands out from the seconds before
it. Speech does that too (every line after a pause is a jump in loudness), so three
things keep dialogue from fooling us:

* the comparison looks at several frequency bands, because a sting hits all of them;
* the baseline is the energy of the last few seconds, so a short pause doesn't count;
* surround films are also analysed without the centre speaker, which carries the dialogue
  (stereo films: the difference between left and right).

Every moment is then ranked against the whole film: "only 1 in 200 moments is this
striking". For each possible offset we add up that evidence over all known jumpscares and
turn it into a probability. Small offsets are a bit more likely than big ones to begin
with, which is what decides between otherwise equal candidates.
Nobody has to watch (or be scared by) the movie for this.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np

from .subtitles import Jumpscare

RATE = 8000
HOP = 0.1  # seconds per frame
FRAME = int(RATE * HOP)
BANDS = ((30, 250), (250, 1200), (1200, 4000))  # Hz
FLOOR = 30.0  # about -60 dBFS; anything quieter counts as silence

BASELINE = 3.0  # seconds before a moment it is compared with
BEFORE, AFTER = 1.0, 1.5  # timestamps are only accurate to about a second
MISS = 0.3  # share of listed scares we expect to be silent or badly timed
SHAPE = {"major": 0.25, "minor": 0.4}  # smaller = we expect a more striking moment
PRIOR_SCALE = 30.0  # seconds; typical size of an offset
HINT_SCALE = 4.0  # seconds; how far off a manually entered offset may be


@dataclass
class Candidate:
    offset: float
    probability: float
    matched: int


@dataclass
class OffsetResult:
    offset: float  # seconds to add to the listed times
    confidence: str  # "high" | "medium" | "low"
    probability: float  # 0..1
    matched: int  # scares that line up with a striking moment
    total: int
    candidates: list[Candidate] = field(default_factory=list)  # best first, includes the winner


# --------------------------------------------------------------------------- audio


def _channels(video: Path) -> int:
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=channels",
             "-of", "json", str(video)], capture_output=True, text=True, timeout=120)
        return int(json.loads(out.stdout or "{}")["streams"][0]["channels"])
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, IndexError):
        return 1


def _pan(channels: int) -> str:
    """Two output channels: the full mix, and the mix without dialogue."""
    if channels >= 6:  # FL FR FC LFE + surrounds (5.1, 6.1, 7.1)
        rest = "+".join(f"c{i}" for i in range(4, channels))
        return f"pan=stereo|c0<c0+c1+c2+{rest}|c1<c0+c1+{rest}"
    if channels == 2:
        return "pan=stereo|c0=0.5*c0+0.5*c1|c1=0.5*c0-0.5*c1"
    return "aformat=channel_layouts=mono,pan=stereo|c0=c0|c1=c0"


def band_levels(pcm: np.ndarray) -> np.ndarray:
    """(samples, 2) PCM -> (frames, 2, bands) levels in dB."""
    n = len(pcm) // FRAME
    blk = pcm[: n * FRAME].reshape(n, FRAME, 2).astype(np.float32)
    spec = np.abs(np.fft.rfft(blk * np.hanning(FRAME)[None, :, None], axis=1)) ** 2
    freq = np.fft.rfftfreq(FRAME, 1 / RATE)
    out = np.empty((n, 2, len(BANDS)), dtype=np.float32)
    for b, (lo, hi) in enumerate(BANDS):
        power = spec[:, (freq >= lo) & (freq < hi)].sum(axis=1)
        out[:, :, b] = 10 * np.log10(power * (2 / FRAME) ** 2 + FLOOR ** 2)
    return out


def read_levels(video: Path) -> np.ndarray:
    """Band levels of the first audio track for the whole film."""
    size = FRAME * 4 * 600  # one minute: 16 bit, two channels
    parts: list[np.ndarray] = []
    # stderr goes to a file: a pipe nobody reads could fill up and stall ffmpeg
    with tempfile.TemporaryFile() as errors:
        proc = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-nostdin", "-i", str(video), "-map", "0:a:0", "-vn", "-sn",
             "-af", _pan(_channels(video)), "-ar", str(RATE), "-f", "s16le", "-"],
            stdout=subprocess.PIPE, stderr=errors)
        assert proc.stdout is not None
        with proc.stdout:
            while chunk := proc.stdout.read(size):  # blocks until full, short only at the end
                usable = len(chunk) // (FRAME * 4) * (FRAME * 4)
                if usable:
                    parts.append(band_levels(np.frombuffer(chunk[:usable], dtype="<i2").reshape(-1, 2)))
        code = proc.wait()
        if code != 0 and not parts:
            errors.seek(0)
            err = errors.read().decode(errors="ignore").strip()
            raise RuntimeError(err.splitlines()[-1] if err else "ffmpeg could not read the audio track")
    return np.concatenate(parts) if parts else np.zeros((0, 2, len(BANDS)), dtype=np.float32)


# --------------------------------------------------------------------------- evidence


def _rarity(x: np.ndarray) -> np.ndarray:
    """Share of the film that is at least as striking as each moment (0..1, small = rare)."""
    s = np.sort(x)
    return (len(x) - np.searchsorted(s, x, side="left")) / len(x)


def striking(levels: np.ndarray) -> np.ndarray:
    """How suddenly and how loudly something starts, per frame."""
    n = len(levels)
    if n == 0:
        return np.zeros(0)
    w = int(BASELINE / HOP)
    power = 10 ** (levels.astype(np.float64) / 10)
    csum = np.concatenate([np.zeros((1,) + power.shape[1:]), np.cumsum(power, axis=0)])
    idx = np.arange(n)
    lo = np.maximum(0, idx - w)
    base = (csum[idx] - csum[lo]) / np.maximum(1, idx - lo)[:, None, None]
    base[0] = power[0]
    # a sting lasts: average over 300 ms so clicks and single consonants count less
    end = np.minimum(n, idx + 3)
    now = (csum[end] - csum[idx]) / (end - idx)[:, None, None]
    jump = np.clip(10 * np.log10(now / base), 0, 30).mean(axis=2)
    loud = 10 * np.log10(now.sum(axis=2))
    total = np.zeros(n)
    for c in range(levels.shape[1]):
        if np.ptp(loud[:, c]) < 1:  # silent channel, e.g. a mono film stored as stereo
            continue
        value = jump[:, c] * np.clip(_loudness_rank(loud[:, c]), 0.2, 1)
        total -= np.log(_rarity(value))
    return total


def _loudness_rank(loud: np.ndarray) -> np.ndarray:
    return 1 - _rarity(loud)


def _log_prior(offsets: np.ndarray, hint: float | None) -> np.ndarray:
    prior = np.exp(-np.abs(offsets) / PRIOR_SCALE)
    prior /= prior.sum()
    if hint is not None:
        near = np.exp(-np.abs(offsets - hint) / HINT_SCALE)
        prior = 0.2 * prior + 0.8 * near / near.sum()
    return np.log(prior)


def estimate_offset(curve: np.ndarray, scares: list[Jumpscare], max_shift: float = 180.0,
                    hint: float | None = None) -> OffsetResult:
    n = len(curve)
    if n == 0 or not scares or np.ptp(curve) == 0:
        return OffsetResult(0.0, "low", 0.0, 0, len(scares))
    before, after = int(BEFORE / HOP), int(AFTER / HOP)
    padded = np.concatenate([np.zeros(before), curve, np.zeros(after)])
    peak = np.lib.stride_tricks.sliding_window_view(padded, before + after + 1).max(axis=1)
    rare = np.maximum(_rarity(peak), 1e-3)

    reach = max_shift if hint is None else max(max_shift, abs(hint) + 30)
    shifts = np.arange(-round(reach / HOP), round(reach / HOP) + 1)
    pos = np.array([round(s.at / 1000 / HOP) for s in scares])
    evidence = np.zeros((len(scares), len(shifts)))
    for i, s in enumerate(scares):
        a = SHAPE.get(s.severity, SHAPE["minor"])
        p = pos[i] + shifts
        ok = (p >= 0) & (p < n)
        r = np.ones(len(shifts))  # outside the film: nothing striking there
        r[ok] = rare[p[ok]]
        evidence[i] = np.log(MISS + (1 - MISS) * a * r ** (a - 1))

    logp = evidence.sum(axis=0) + _log_prior(shifts * HOP, hint)
    prob = np.exp(logp - logp.max())
    prob /= prob.sum()

    candidates: list[Candidate] = []
    left = prob.copy()
    near = int(2.0 / HOP)
    for _ in range(3):
        # The time window makes neighbouring offsets equally good, so look for the
        # best cluster of offsets and take its centre instead of the single best one.
        if left.sum() <= 1e-9:
            break
        k = int(np.argmax(np.convolve(left, np.ones(2 * near + 1), mode="same")))
        a, b = max(0, k - near), min(len(shifts), k + near + 1)
        mass = float(left[a:b].sum())
        k = int(round(np.average(np.arange(a, b), weights=left[a:b])))
        left[a:b] = 0
        if candidates and mass < 0.02:
            break
        p = pos + shifts[k]
        ok = (p >= 0) & (p < n)
        hits = p[ok][rare[p[ok]] <= 0.15]
        candidates.append(Candidate(round(float((shifts[k] + _refine(curve, hits)) * HOP), 1),
                                    round(mass, 3), len(hits)))
    best = candidates[0]
    if best.probability >= 0.9 and best.matched >= 3:
        conf = "high"
    elif best.probability >= 0.6 and best.matched >= 2:
        conf = "medium"
    else:
        conf = "low"
    return OffsetResult(best.offset, conf, best.probability, best.matched, len(scares), candidates)


def _refine(curve: np.ndarray, hits: np.ndarray) -> float:
    """Typical distance (in frames) from the listed times to the actual stings."""
    r = int(2.0 / HOP)
    deltas = []
    for q in hits:
        lo = max(0, q - r)
        deltas.append(lo + int(np.argmax(curve[lo:q + r + 1])) - q)
    return float(np.median(deltas)) if deltas else 0.0


@lru_cache(maxsize=8)
def _curve(video: Path, size: int, mtime_ns: int) -> np.ndarray:
    return striking(read_levels(video))


def detect(video: Path, scares: list[Jumpscare], max_shift: float = 180.0,
           hint: float | None = None) -> OffsetResult:
    """``hint`` is a rough offset from the user; the search then favours its surroundings."""
    st = video.stat()  # part of the cache key, so a replaced file is analysed again
    return estimate_offset(_curve(video, st.st_size, st.st_mtime_ns), scares, max_shift, hint)
