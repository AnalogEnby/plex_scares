import subprocess

import numpy as np
import pytest

from app import offset
from app.subtitles import Jumpscare

TIMES = [160, 290, 335, 470, 560, 640, 730, 815]
SCARES = [Jumpscare(t * 1000, "major" if i % 4 == 0 else "minor", "") for i, t in enumerate(TIMES)]


def soundtrack(shift: float, audible: bool = True, seed: int = 1) -> np.ndarray:
    """15 minutes, (samples, 2): dialogue only in the full mix, stings in both channels."""
    rng = np.random.default_rng(seed)
    n = 900 * offset.RATE
    noise = rng.normal(size=(n, 2)).astype(np.float32)
    dialogue, effects = np.zeros(n, np.float32), np.full(n, 60, np.float32)
    t = 2.0
    while t < 890:  # lines with pauses: each one is a jump in loudness too
        length = rng.uniform(0.5, 4)
        dialogue[int(t * offset.RATE):int((t + length) * offset.RATE)] = rng.uniform(800, 3000)
        t += length + rng.exponential(2.5)
    if audible:
        for s in TIMES:
            a = int((s + shift + rng.normal(0, 0.4)) * offset.RATE)
            effects[a:a + offset.RATE] = 5000
    pcm = np.stack([noise[:, 0] * dialogue + noise[:, 1] * effects, noise[:, 1] * effects], axis=1)
    return pcm.clip(-32768, 32767).astype("<i2")


def curve(*args, **kw) -> np.ndarray:
    return offset.striking(offset.band_levels(soundtrack(*args, **kw)))


@pytest.mark.parametrize("shift", [-24.0, 0.5, 26.0, 95.0])
def test_finds_small_and_large_offsets(shift):
    r = offset.estimate_offset(curve(shift), SCARES)
    assert r.offset == pytest.approx(shift, abs=1.0)
    assert r.confidence == "high"
    assert r.candidates[0].offset == r.offset


def test_not_confident_without_audible_scares():
    r = offset.estimate_offset(curve(0, audible=False), SCARES)
    assert r.confidence != "high"
    assert len(r.candidates) >= 2


def test_hint_favours_nearby_offsets():
    c = curve(0, audible=False)
    r = offset.estimate_offset(c, SCARES, hint=24)
    assert abs(r.offset - 24) < 20


def test_hint_beyond_normal_range():
    r = offset.estimate_offset(curve(-60), [Jumpscare(s.at + 240_000, s.severity, "") for s in SCARES], hint=-295)
    assert r.offset == pytest.approx(-300, abs=1.0)


def test_empty_input():
    assert offset.estimate_offset(np.zeros(0), SCARES).confidence == "low"
    assert offset.estimate_offset(np.zeros(5000), SCARES).confidence == "low"
    assert offset.estimate_offset(np.ones(5000), []).confidence == "low"


@pytest.mark.parametrize("layout,channels", [("mono", 1), ("stereo", 2), ("5.1", 6), ("7.1", 8)])
def test_reads_every_channel_layout(tmp_path, layout, channels):
    f = tmp_path / "a.mka"
    src = "|".join(f"0.1*sin({200 + 50 * i}*2*PI*t)" for i in range(channels))
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"aevalsrc={src}:c={layout}:d=3:s=48000",
                    "-c:a", "flac", str(f)], check=True)
    levels = offset.read_levels(f)
    assert levels.shape == (30, 2, len(offset.BANDS))
    assert levels[:, 0].max() > offset.FLOOR + 5


def test_unreadable_file(tmp_path):
    f = tmp_path / "broken.mkv"
    f.write_bytes(b"nope")
    with pytest.raises(RuntimeError):
        offset.read_levels(f)
