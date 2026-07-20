"""Audio helpers: load, peak-norm, silence, speech-window scoring."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf


def load_mono(path: str | Path, target_sr: int | None = 24000) -> tuple[np.ndarray, int]:
    """Load audio as float32 mono. Optionally resample via simple poly if rates differ.

    For production resample prefer ffmpeg externally; this keeps deps light.
    """
    path = Path(path)
    arr, sr = sf.read(str(path), dtype="float32")
    if arr.ndim > 1:
        arr = arr.mean(axis=1).astype(np.float32)
    if target_sr is not None and sr != target_sr:
        # lightweight linear resample (good enough for window scoring / short refs)
        n_out = int(round(len(arr) * target_sr / sr))
        x_old = np.linspace(0.0, 1.0, num=len(arr), endpoint=False)
        x_new = np.linspace(0.0, 1.0, num=n_out, endpoint=False)
        arr = np.interp(x_new, x_old, arr).astype(np.float32)
        sr = target_sr
    return arr, sr


def peak_norm(arr: np.ndarray, target: float = 0.88) -> np.ndarray:
    peak = float(np.max(np.abs(arr))) if arr.size else 0.0
    if peak > 1e-6:
        arr = arr * min(target / peak, 1.0)
    return arr.astype(np.float32)


def soft_highpass(arr: np.ndarray, sr: int, cutoff_hz: float = 75.0) -> np.ndarray:
    """Very light 1st-order HP to reduce rumble without killing timbre."""
    if arr.size < 8:
        return arr.astype(np.float32)
    rc = 1.0 / (2.0 * np.pi * cutoff_hz)
    dt = 1.0 / sr
    alpha = rc / (rc + dt)
    y = np.zeros_like(arr, dtype=np.float32)
    y[0] = arr[0]
    for i in range(1, len(arr)):
        y[i] = alpha * (y[i - 1] + arr[i] - arr[i - 1])
    return y


def micro_fade(arr: np.ndarray, sr: int, ms: float = 8.0) -> np.ndarray:
    f = int(ms * 0.001 * sr)
    if len(arr) <= 2 * f or f < 1:
        return arr.astype(np.float32)
    out = arr.copy()
    ramp = np.linspace(0.0, 1.0, f, dtype=np.float32)
    out[:f] *= ramp
    out[-f:] *= ramp[::-1]
    return out


def silence(sr: int, sec: float) -> np.ndarray:
    return np.zeros(max(0, int(round(sr * sec))), dtype=np.float32)


def frame_rms(arr: np.ndarray, sr: int, frame_ms: float = 20.0) -> np.ndarray:
    frame = max(1, int(sr * frame_ms / 1000.0))
    n = len(arr) // frame
    if n < 1:
        return np.array([float(np.sqrt(np.mean(arr**2)))], dtype=np.float32)
    clipped = arr[: n * frame].reshape(n, frame)
    return np.sqrt(np.mean(clipped**2, axis=1)).astype(np.float32)


def densest_speech_window(
    arr: np.ndarray,
    sr: int,
    window_sec: float = 12.0,
    hop_sec: float = 0.25,
    percentile: float = 70.0,
) -> tuple[int, int, float]:
    """Return (start_sample, end_sample, density_score) for densest speech window."""
    win = int(window_sec * sr)
    if len(arr) <= win:
        return 0, len(arr), 1.0

    rms = frame_rms(arr, sr)
    frame = max(1, int(sr * 0.02))
    thr = max(0.01, float(np.percentile(rms, percentile)) * 0.55)
    speech = (rms > thr).astype(np.float32)

    w_frames = max(1, win // frame)
    hop_frames = max(1, int(hop_sec * sr) // frame)
    best_score, best_i = -1.0, 0
    for i in range(0, max(1, len(speech) - w_frames), hop_frames):
        dens = float(speech[i : i + w_frames].mean())
        if dens > best_score:
            best_score, best_i = dens, i

    start = best_i * frame
    end = min(len(arr), start + win)
    return start, end, best_score


def trim_edges(arr: np.ndarray, sr: int, thr: float = 0.008, pad_ms: float = 30.0) -> np.ndarray:
    idx = np.where(np.abs(arr) > thr)[0]
    if not idx.size:
        return arr.astype(np.float32)
    pad = int(pad_ms * 0.001 * sr)
    a0 = max(0, int(idx[0]) - pad)
    a1 = min(len(arr), int(idx[-1]) + pad)
    return arr[a0:a1].astype(np.float32)


def write_wav(path: str | Path, arr: np.ndarray, sr: int) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), arr.astype(np.float32), sr)
    return path
