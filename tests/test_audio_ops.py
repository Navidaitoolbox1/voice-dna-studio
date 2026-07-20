"""Unit tests that need no GPU and no personal media."""
from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np

from voice_dna_studio.audio_ops import densest_speech_window, peak_norm, silence
from voice_dna_studio.generate_narration import parse_timed_script, split_beats


def test_peak_norm_scales():
    x = np.array([0.0, 0.5, -1.0], dtype=np.float32)
    y = peak_norm(x, 0.5)
    assert abs(float(np.max(np.abs(y))) - 0.5) < 1e-5


def test_silence_length():
    s = silence(24000, 0.5)
    assert len(s) == 12000


def test_densest_window_finds_burst():
    sr = 8000
    x = np.zeros(sr * 5, dtype=np.float32)
    t = np.arange(int(0.8 * sr)) / sr
    burst = 0.4 * np.sin(2 * np.pi * 180 * t).astype(np.float32)
    x[sr * 2 : sr * 2 + len(burst)] = burst
    start, end, dens = densest_speech_window(x, sr, window_sec=1.0, hop_sec=0.1)
    mid = 0.5 * (start + end) / sr
    assert 1.5 < mid < 3.5
    assert dens > 0.1


def test_split_beats_blank_lines():
    text = "Hello there.\n\nSecond thought?\n\nOkay..."
    beats = split_beats(text)
    assert len(beats) >= 3


def test_parse_timed():
    raw = "# c\n0.0 | Hi\n10.5 | Next step.\n"
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "t.txt"
        p.write_text(raw, encoding="utf-8")
        rows = parse_timed_script(p)
        assert rows == [(0.0, "Hi"), (10.5, "Next step.")]
