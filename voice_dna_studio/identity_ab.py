"""Identity A/B: same line across refs × param grid; rank by spectral + F0 proxies."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from itertools import product
from pathlib import Path

import numpy as np

from .audio_ops import load_mono, peak_norm, write_wav


def logmel_cosine(a: np.ndarray, b: np.ndarray, sr: int, seconds: float = 3.0) -> float:
    """Cheap log-mel cosine on first N seconds (no librosa dependency)."""
    n = int(seconds * sr)
    a = a[:n]
    b = b[:n]
    if a.size < 256 or b.size < 256:
        return 0.0
    # STFT-ish via overlapping frames + mel-ish bands via FFT bin groups
    def feats(x: np.ndarray) -> np.ndarray:
        frame = 512
        hop = 256
        mels = []
        for i in range(0, len(x) - frame, hop):
            w = x[i : i + frame] * np.hanning(frame)
            spec = np.abs(np.fft.rfft(w)) + 1e-8
            # group into 40 bands
            edges = np.linspace(0, len(spec), 41, dtype=int)
            bands = [float(np.log(spec[edges[j] : edges[j + 1]].mean() + 1e-8)) for j in range(40)]
            mels.append(bands)
        return np.mean(np.asarray(mels, dtype=np.float32), axis=0)

    fa, fb = feats(a), feats(b)
    na = np.linalg.norm(fa) + 1e-8
    nb = np.linalg.norm(fb) + 1e-8
    return float(np.dot(fa, fb) / (na * nb))


def rough_f0_median(arr: np.ndarray, sr: int) -> float:
    """Very rough F0 via autocorrelation peak (identity sanity, not singing pitch)."""
    # focus voiced-ish middle
    if len(arr) < sr // 2:
        x = arr
    else:
        mid = len(arr) // 2
        x = arr[mid - sr // 4 : mid + sr // 4]
    x = x - float(np.mean(x))
    if float(np.max(np.abs(x))) < 1e-5:
        return 0.0
    # downsample for speed
    step = max(1, sr // 8000)
    x = x[::step]
    rsr = sr // step
    min_lag = int(rsr / 400)  # 400 Hz
    max_lag = int(rsr / 60)  # 60 Hz
    if max_lag <= min_lag + 2 or len(x) < max_lag * 2:
        return 0.0
    corr = np.correlate(x, x, mode="full")
    mid = len(corr) // 2
    seg = corr[mid + min_lag : mid + max_lag]
    if seg.size == 0:
        return 0.0
    lag = int(np.argmax(seg)) + min_lag
    return float(rsr / lag)


def score_pair(ref: np.ndarray, cand: np.ndarray, sr: int) -> dict:
    mel = logmel_cosine(ref, cand, sr)
    f0_r = rough_f0_median(ref, sr)
    f0_c = rough_f0_median(cand, sr)
    f0_pen = 0.0
    if f0_r > 0 and f0_c > 0:
        # relative F0 distance penalty
        f0_pen = min(1.0, abs(f0_r - f0_c) / max(f0_r, 1.0))
    score = mel * (1.0 - 0.35 * f0_pen)
    return {
        "mel_cosine": round(mel, 4),
        "f0_ref": round(f0_r, 1),
        "f0_cand": round(f0_c, 1),
        "f0_penalty": round(f0_pen, 4),
        "score": round(score, 4),
    }


def default_grid() -> list[tuple[float, float, float]]:
    exags = [0.30, 0.36, 0.40, 0.45, 0.50]
    cfgs = [0.45, 0.55, 0.62, 0.65]
    temps = [0.55, 0.58, 0.65, 0.75]
    # keep grid manageable
    out = []
    for e, c, t in product(exags, cfgs, temps):
        # prefer coherent regions
        if e <= 0.40 and c >= 0.55 and t <= 0.65:
            out.append((e, c, t))
        elif e >= 0.45 and c <= 0.55 and t >= 0.65:
            out.append((e, c, t))
    # unique
    return sorted(set(out))


def generate_with_chatterbox(
    text: str,
    ref_path: Path,
    *,
    exaggeration: float,
    cfg_weight: float,
    temperature: float,
    device: str = "cuda",
) -> tuple[np.ndarray, int]:
    import perth
    import torch

    if getattr(perth, "PerthImplicitWatermarker", None) is None:
        perth.PerthImplicitWatermarker = perth.DummyWatermarker
    from chatterbox.tts import ChatterboxTTS

    model = generate_with_chatterbox._model  # type: ignore[attr-defined]
    if model is None:
        model = ChatterboxTTS.from_pretrained(device=device)
        generate_with_chatterbox._model = model  # type: ignore[attr-defined]
    wav = model.generate(
        text,
        audio_prompt_path=str(ref_path),
        exaggeration=exaggeration,
        cfg_weight=cfg_weight,
        temperature=temperature,
    )
    if isinstance(wav, torch.Tensor):
        arr = wav.squeeze().detach().cpu().float().numpy()
    else:
        arr = np.asarray(wav).squeeze().astype(np.float32)
    return peak_norm(arr, 0.88), int(model.sr)


generate_with_chatterbox._model = None  # type: ignore[attr-defined]


def run_ab(
    ref_paths: list[Path],
    line: str,
    out_dir: Path,
    grid: list[tuple[float, float, float]] | None = None,
    device: str = "cuda",
) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    grid = grid or default_grid()

    rows = []
    idx = 0
    for ref in ref_paths:
        ref_arr, sr = load_mono(ref, target_sr=None)
        for e, c, t in grid:
            idx += 1
            tag = f"t{idx:02d}_{ref.stem}_e{e:.2f}_c{c:.2f}_t{t:.2f}"
            print(f"=== {tag} ===", flush=True)
            try:
                cand, gsr = generate_with_chatterbox(
                    line, ref, exaggeration=e, cfg_weight=c, temperature=t, device=device
                )
            except Exception as ex:
                print(f"FAIL {tag}: {ex}", flush=True)
                continue
            if gsr != sr:
                # score on cand sr; reload ref at cand sr if needed
                ref_s, _ = load_mono(ref, target_sr=gsr)
            else:
                ref_s = ref_arr
            sc = score_pair(ref_s, cand, gsr)
            wav_path = out_dir / f"{tag}.wav"
            write_wav(wav_path, cand, gsr)
            row = {
                "tag": tag,
                "ref": str(ref),
                "exaggeration": e,
                "cfg_weight": c,
                "temperature": t,
                "wav": str(wav_path),
                **sc,
            }
            rows.append(row)
            print(row, flush=True)

    rows.sort(key=lambda r: r["score"], reverse=True)
    ranking = out_dir / "ranking.csv"
    if rows:
        with ranking.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    (out_dir / "ranking.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    (out_dir / "LINE.txt").write_text(line + "\n", encoding="utf-8")
    print(f"Wrote {ranking} ({len(rows)} takes)")
    return ranking


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="A/B identity lock grid for voice DNA refs")
    p.add_argument("--ref", type=Path, action="append", required=True, help="Ref WAV (repeatable)")
    p.add_argument(
        "--line",
        default="Hi everyone. Today I will show a soft, natural look that still feels like you.",
    )
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--device", default="cuda")
    args = p.parse_args(argv)
    run_ab(args.ref, args.line, args.out, device=args.device)
    return 0


if __name__ == "__main__":
    sys.exit(main())
