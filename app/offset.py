"""Finds the time offset between whenjumpscare.com timestamps and the local video file.

Jumpscares almost always come with a sudden jump in loudness. We decode the audio
track once (mono, 8 kHz), compute a loudness curve in 100 ms steps and turn it into an
"onset" curve: how much louder each moment is than the second before it. Then we try
every offset in a range and pick the one where the known jumpscare times line up best
with strong onsets. Nobody has to watch (or be scared by) the movie for this.
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .subtitles import Jumpscare

RATE = 8000
HOP = 0.1  # seconds per loudness frame
FRAME = int(RATE * HOP)


@dataclass
class OffsetResult:
    offset: float  # seconds to add to the whenjumpscare times
    confidence: str  # "high" | "medium" | "low"
    score: float  # how far the best offset stands out (robust z-score)
    matched: int  # scares that line up with a clear loudness jump
    total: int


def loudness_curve(video: Path, timeout: int = 1800) -> np.ndarray:
    """RMS loudness in dB per 100 ms frame of the first audio track."""
    proc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-nostdin", "-i", str(video), "-map", "0:a:0", "-vn", "-sn",
         "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    frames: list[np.ndarray] = []
    rest = np.zeros(0, dtype=np.float32)
    assert proc.stdout is not None
    while True:
        chunk = proc.stdout.read(FRAME * 2 * 600)  # one minute of audio
        if not chunk:
            break
        data = np.frombuffer(chunk[: len(chunk) // 2 * 2], dtype="<i2").astype(np.float32)
        data = np.concatenate([rest, data])
        n = len(data) // FRAME
        if n:
            blk = data[: n * FRAME].reshape(n, FRAME)
            frames.append(np.sqrt(np.mean(blk * blk, axis=1)))
        rest = data[n * FRAME:]
    proc.wait(timeout=timeout)
    if proc.returncode != 0 and not frames:
        err = (proc.stderr.read() if proc.stderr else b"").decode(errors="ignore").strip()
        raise RuntimeError(err.splitlines()[-1] if err else "ffmpeg could not read the audio track")
    rms = np.concatenate(frames) if frames else np.zeros(0, dtype=np.float32)
    return 20 * np.log10(rms + 1.0)


def onset_curve(db: np.ndarray) -> np.ndarray:
    """Loudness of each frame minus the average of the preceding second."""
    if len(db) < 20:
        return np.zeros_like(db)
    w = int(1.0 / HOP)
    csum = np.concatenate([[0.0], np.cumsum(db)])
    prev_mean = np.empty_like(db)
    idx = np.arange(len(db))
    lo = np.maximum(0, idx - w)
    cnt = np.maximum(1, idx - lo)
    prev_mean[:] = (csum[idx] - csum[lo]) / cnt
    prev_mean[0] = db[0]
    return np.clip(db - prev_mean, 0, None)


def estimate_offset(onset: np.ndarray, scares: list[Jumpscare], max_shift: float = 180.0) -> OffsetResult:
    if len(onset) == 0 or not scares:
        return OffsetResult(0.0, "low", 0.0, 0, len(scares))
    n = len(onset)
    # strongest onset in a small window around each moment (timestamps are only
    # accurate to about a second on whenjumpscare.com)
    before, after = int(0.6 / HOP), int(1.2 / HOP)
    padded = np.concatenate([np.zeros(before), onset, np.zeros(after)])
    win = np.lib.stride_tricks.sliding_window_view(padded, before + after + 1)
    peak = win.max(axis=1)[:n]
    # compress so one extremely loud moment can't dominate
    peak = np.log1p(peak)

    pos = np.array([s.at / 1000 / HOP for s in scares])
    weight = np.array([2.0 if s.severity == "major" else 1.0 for s in scares])
    shifts = np.arange(-int(max_shift / HOP), int(max_shift / HOP) + 1)
    scores = np.zeros(len(shifts))
    for i, k in enumerate(shifts):
        p = np.round(pos + k).astype(int)
        ok = (p >= 0) & (p < n)
        if ok.any():
            scores[i] = np.sum(peak[p[ok]] * weight[ok]) / np.sum(weight)
    best = int(np.argmax(scores))
    med = float(np.median(scores))
    mad = float(np.median(np.abs(scores - med))) or 1e-6
    z = (scores[best] - med) / (1.4826 * mad)

    p = np.round(pos + shifts[best]).astype(int)
    ok = (p >= 0) & (p < n)
    threshold = np.log1p(6.0)  # a jump of at least ~6 dB
    matched = int(np.sum(peak[p[ok]] >= threshold))

    # Refine: the window above is asymmetric, so take the median distance between
    # each scare and the strongest loudness jump right next to it.
    deltas = []
    r = int(1.5 / HOP)
    for q, good in zip(p, ok):
        if not good or peak[q] < threshold:
            continue
        lo, hi = max(0, q - r), min(n, q + r + 1)
        deltas.append(lo + int(np.argmax(onset[lo:hi])) - q)
    refined = shifts[best] + (float(np.median(deltas)) if deltas else 0.0)

    ratio = matched / len(scares)
    if z >= 6 and ratio >= 0.5:
        conf = "high"
    elif z >= 4 and ratio >= 0.35:
        conf = "medium"
    else:
        conf = "low"
    return OffsetResult(round(float(refined * HOP), 1), conf, round(float(z), 1), matched, len(scares))


def detect(video: Path, scares: list[Jumpscare], max_shift: float = 180.0) -> OffsetResult:
    return estimate_offset(onset_curve(loudness_curve(video)), scares, max_shift)
