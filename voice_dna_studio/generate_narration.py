"""Beat / timed narration generation with Chatterbox + resume."""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

from .audio_ops import micro_fade, peak_norm, silence


def patch_watermarker() -> None:
    import perth

    if getattr(perth, "PerthImplicitWatermarker", None) is None:
        perth.PerthImplicitWatermarker = perth.DummyWatermarker


def split_beats(text: str) -> list[str]:
    """Blank-line thought blocks -> beats; also split long paragraphs on sentence ends."""
    blocks = re.split(r"\n\s*\n", text.strip())
    beats: list[str] = []
    for b in blocks:
        b = b.strip()
        if not b:
            continue
        # if block is multi-sentence, split
        parts = re.split(r"(?<=[.!?])\s+|(?<=\.\.\.)\s+", b)
        for p in parts:
            p = p.strip()
            if p:
                beats.append(p)
    return beats


def parse_timed_script(path: Path) -> list[tuple[float, str]]:
    rows: list[tuple[float, str]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "|" not in line:
            continue
        t_s, text = line.split("|", 1)
        t = float(t_s.strip())
        text = text.strip()
        if text:
            rows.append((t, text))
    rows.sort(key=lambda x: x[0])
    return rows


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|(?<=\.\.\.)\s+", text.strip())
    out = []
    for p in parts:
        p = p.strip()
        if p:
            out.append(p)
    return out


def load_model(device: str):
    patch_watermarker()
    from chatterbox.tts import ChatterboxTTS

    print("loading ChatterboxTTS...", flush=True)
    return ChatterboxTTS.from_pretrained(device=device)


def generate_unit(model, text: str, ref: Path, e: float, c: float, t: float) -> np.ndarray:
    wav = model.generate(
        text,
        audio_prompt_path=str(ref),
        exaggeration=e,
        cfg_weight=c,
        temperature=t,
    )
    if isinstance(wav, torch.Tensor):
        arr = wav.squeeze().detach().cpu().float().numpy()
    else:
        arr = np.asarray(wav).squeeze().astype(np.float32)
    arr = peak_norm(arr, 0.88)
    thr = 0.007
    idx = np.where(np.abs(arr) > thr)[0]
    sr = model.sr
    if idx.size:
        a0 = max(0, idx[0] - int(0.02 * sr))
        a1 = min(len(arr), idx[-1] + int(0.09 * sr))
        arr = arr[a0:a1]
    arr = micro_fade(arr, sr, ms=8.0)
    return arr.astype(np.float32)


def run_beats(
    script_path: Path,
    ref: Path,
    chunks_dir: Path,
    out_wav: Path,
    out_mp3: Path | None,
    *,
    exaggeration: float,
    cfg_weight: float,
    temperature: float,
    pause_sec: float = 0.35,
    device: str = "cuda",
) -> float:
    text = script_path.read_text(encoding="utf-8")
    beats = split_beats(text)
    chunks_dir.mkdir(parents=True, exist_ok=True)
    print(f"beats={len(beats)} ref={ref}", flush=True)

    model = load_model(device)
    sr = model.sr

    def beat_path(i: int) -> Path:
        return chunks_dir / f"beat_{i:03d}.wav"

    start_i = 0
    while beat_path(start_i).exists() and start_i < len(beats):
        start_i += 1
    for p in sorted(chunks_dir.glob("beat_*.wav")):
        try:
            idx = int(p.stem.split("_")[1])
        except Exception:
            continue
        if idx >= start_i:
            p.unlink()
    if start_i:
        print(f"RESUME from beat {start_i}/{len(beats)}", flush=True)

    parts: list[np.ndarray] = []
    for i, beat in enumerate(beats):
        path = beat_path(i)
        if i < start_i and path.exists():
            arr, file_sr = sf.read(str(path), dtype="float32")
            if file_sr != sr:
                raise SystemExit(f"sr mismatch {path}")
            if arr.ndim > 1:
                arr = arr.mean(axis=1)
            parts.append(arr.astype(np.float32))
            continue
        print(f"\n=== beat {i+1}/{len(beats)} ===\n{beat}", flush=True)
        arr = generate_unit(model, beat, ref, exaggeration, cfg_weight, temperature)
        sf.write(str(path), arr, sr)
        parts.append(arr)
        print(f"saved {path.name} dur={len(arr)/sr:.2f}s", flush=True)
        if device == "cuda":
            torch.cuda.empty_cache()

    timeline: list[np.ndarray] = []
    for j, p in enumerate(parts):
        timeline.append(p)
        if j < len(parts) - 1:
            # slightly longer air after questions / ellipsis
            gap = pause_sec
            if beats[j].endswith("?") or beats[j].endswith("..."):
                gap = pause_sec + 0.20
            timeline.append(silence(sr, gap))
    full = peak_norm(np.concatenate(timeline), 0.92)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_wav), full, sr)
    dur = len(full) / sr
    if out_mp3:
        subprocess.check_call(
            ["ffmpeg", "-y", "-i", str(out_wav), "-codec:a", "libmp3lame", "-qscale:a", "2", str(out_mp3)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    print(f"FINAL dur={dur:.2f}s -> {out_wav}")
    return dur


def run_timed(
    script_path: Path,
    ref: Path,
    chunks_dir: Path,
    out_wav: Path,
    out_mp3: Path | None,
    video_dur: float,
    *,
    exaggeration: float,
    cfg_weight: float,
    temperature: float,
    device: str = "cuda",
    cue_map_path: Path | None = None,
) -> float:
    cues = parse_timed_script(script_path)
    chunks_dir.mkdir(parents=True, exist_ok=True)
    model = load_model(device)
    sr = model.sr

    units: list[tuple[int, float, str]] = []
    for ci, (t0, text) in enumerate(cues):
        for sent in split_sentences(text):
            units.append((ci, t0, sent))
    print(f"cues={len(cues)} units={len(units)} video_dur={video_dur}", flush=True)

    def unit_path(i: int) -> Path:
        return chunks_dir / f"u_{i:03d}.wav"

    start_i = 0
    while unit_path(start_i).exists() and start_i < len(units):
        start_i += 1
    for p in sorted(chunks_dir.glob("u_*.wav")):
        try:
            idx = int(p.stem.split("_")[1])
        except Exception:
            continue
        if idx >= start_i:
            p.unlink()
    if start_i:
        print(f"RESUME from unit {start_i}/{len(units)}", flush=True)

    gen_audio: list[np.ndarray] = []
    for i, (ci, t0, sent) in enumerate(units):
        path = unit_path(i)
        if i < start_i and path.exists():
            arr, file_sr = sf.read(str(path), dtype="float32")
            if arr.ndim > 1:
                arr = arr.mean(axis=1)
            gen_audio.append(arr.astype(np.float32))
            continue
        print(f"\n=== unit {i+1}/{len(units)} @{t0:.1f}s ===\n{sent}", flush=True)
        arr = generate_unit(model, sent, ref, exaggeration, cfg_weight, temperature)
        sf.write(str(path), arr, sr)
        gen_audio.append(arr)
        print(f"saved {path.name} dur={len(arr)/sr:.2f}s", flush=True)
        if device == "cuda":
            torch.cuda.empty_cache()

    by_cue: dict[int, list[np.ndarray]] = {}
    for i, (ci, t0, sent) in enumerate(units):
        by_cue.setdefault(ci, []).append(gen_audio[i])

    cue_wavs: list[tuple[float, np.ndarray]] = []
    for ci, (t0, _text) in enumerate(cues):
        chunks = by_cue[ci]
        parts = []
        for j, c in enumerate(chunks):
            parts.append(c)
            if j < len(chunks) - 1:
                parts.append(silence(sr, 0.22))
        block = peak_norm(np.concatenate(parts), 0.90)
        cue_wavs.append((t0, block))

    total_n = int(round(video_dur * sr))
    timeline = np.zeros(total_n, dtype=np.float32)
    placements = []
    for i, (t0, block) in enumerate(cue_wavs):
        start = int(round(t0 * sr))
        if placements:
            prev_end = placements[-1][1]
            min_start = prev_end + int(0.15 * sr)
            if start < min_start:
                start = min_start
        end = start + len(block)
        if end > len(timeline):
            timeline = np.concatenate(
                [timeline, np.zeros(end - len(timeline) + int(0.5 * sr), dtype=np.float32)]
            )
        timeline[start : start + len(block)] += block
        placements.append((start, start + len(block), t0, len(block) / sr))
        print(
            f"place cue{i:02d} target@{t0:.1f}s actual@{start/sr:.2f}-{(start+len(block))/sr:.2f}s",
            flush=True,
        )

    timeline = peak_norm(timeline, 0.92)
    if len(timeline) < total_n:
        timeline = np.pad(timeline, (0, total_n - len(timeline)))
    final_dur = len(timeline) / sr
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_wav), timeline, sr)
    if out_mp3:
        subprocess.check_call(
            ["ffmpeg", "-y", "-i", str(out_wav), "-codec:a", "libmp3lame", "-qscale:a", "2", str(out_mp3)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    if cue_map_path:
        lines = [
            f"video_target_dur={video_dur:.3f}s final_audio_dur={final_dur:.3f}s",
            f"ref={ref.name} e={exaggeration} cfg={cfg_weight} temp={temperature}",
            "cue_index,target_start,actual_start,actual_end,speech_dur",
        ]
        for i, (st, en, t0, d) in enumerate(placements):
            lines.append(f"{i},{t0:.2f},{st/sr:.2f},{en/sr:.2f},{d:.2f}")
        cue_map_path.parent.mkdir(parents=True, exist_ok=True)
        cue_map_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"FINAL dur={final_dur:.2f}s target={video_dur:.2f}s -> {out_wav}")
    return final_dur


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Generate narration from locked voice DNA")
    p.add_argument("--mode", choices=["beats", "timed"], default="beats")
    p.add_argument("--script", type=Path, required=True)
    p.add_argument("--ref", type=Path, required=True)
    p.add_argument("--chunks", type=Path, required=True)
    p.add_argument("--out-wav", type=Path, required=True)
    p.add_argument("--out-mp3", type=Path, default=None)
    p.add_argument("--video-dur", type=float, default=None, help="Required for timed mode")
    p.add_argument("--cue-map", type=Path, default=None)
    p.add_argument("--exaggeration", type=float, default=0.40)
    p.add_argument("--cfg-weight", type=float, default=0.55)
    p.add_argument("--temperature", type=float, default=0.65)
    p.add_argument("--pause", type=float, default=0.35)
    p.add_argument("--device", default="cuda")
    args = p.parse_args(argv)

    if not args.ref.exists():
        raise SystemExit(f"ref not found: {args.ref}")
    if not args.script.exists():
        raise SystemExit(f"script not found: {args.script}")

    if args.mode == "beats":
        run_beats(
            args.script,
            args.ref,
            args.chunks,
            args.out_wav,
            args.out_mp3,
            exaggeration=args.exaggeration,
            cfg_weight=args.cfg_weight,
            temperature=args.temperature,
            pause_sec=args.pause,
            device=args.device,
        )
    else:
        if args.video_dur is None:
            raise SystemExit("--video-dur is required for timed mode")
        run_timed(
            args.script,
            args.ref,
            args.chunks,
            args.out_wav,
            args.out_mp3,
            args.video_dur,
            exaggeration=args.exaggeration,
            cfg_weight=args.cfg_weight,
            temperature=args.temperature,
            device=args.device,
            cue_map_path=args.cue_map,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
