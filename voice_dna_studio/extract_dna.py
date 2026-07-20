"""Extract voice DNA (clone prompt) from video/audio sources."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from .audio_ops import (
    densest_speech_window,
    load_mono,
    micro_fade,
    peak_norm,
    soft_highpass,
    trim_edges,
    write_wav,
)


def which(cmd: str) -> str | None:
    return shutil.which(cmd)


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.check_call(cmd)


def to_mono_wav(src: Path, dst: Path, sr: int = 24000) -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not which("ffmpeg"):
        raise SystemExit("ffmpeg not found on PATH")
    run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(src),
            "-ac",
            "1",
            "-ar",
            str(sr),
            "-c:a",
            "pcm_s16le",
            str(dst),
        ]
    )
    return dst


def download_youtube(url: str, out_dir: Path) -> Path:
    if not which("yt-dlp"):
        raise SystemExit("yt-dlp not found on PATH (pip install yt-dlp)")
    out_dir.mkdir(parents=True, exist_ok=True)
    # extension decided by yt-dlp
    template = str(out_dir / "source.%(ext)s")
    run(
        [
            "yt-dlp",
            "--no-playlist",
            "-f",
            "bestaudio/best",
            "-o",
            template,
            "--write-info-json",
            url,
        ]
    )
    candidates = sorted(out_dir.glob("source.*"))
    media = [p for p in candidates if p.suffix.lower() not in {".json", ".vtt", ".srt"}]
    if not media:
        raise SystemExit(f"no media downloaded in {out_dir}")
    return media[0]


def extract_dna(
    source: Path,
    out_dir: Path,
    *,
    window_sec: float = 12.0,
    highpass_hz: float = 75.0,
    peak: float = 0.88,
    sr: int = 24000,
    also_windows: list[float] | None = None,
) -> dict:
    """Build primary DNA ref + optional alternate windows under out_dir."""
    out_dir = Path(out_dir)
    raw_dir = out_dir / "src"
    ref_dir = out_dir / "ref"
    raw_dir.mkdir(parents=True, exist_ok=True)
    ref_dir.mkdir(parents=True, exist_ok=True)

    full_wav = raw_dir / f"full_{sr // 1000}k.wav"
    to_mono_wav(source, full_wav, sr=sr)

    arr, file_sr = load_mono(full_wav, target_sr=None)
    assert file_sr == sr

    start, end, dens = densest_speech_window(arr, sr, window_sec=window_sec)
    clip = arr[start:end].copy()
    clip = soft_highpass(clip, sr, cutoff_hz=highpass_hz)
    clip = trim_edges(clip, sr)
    clip = peak_norm(clip, peak)
    clip = micro_fade(clip, sr)

    primary = ref_dir / "ref_dna_primary.wav"
    write_wav(primary, clip, sr)

    alts = []
    for w in also_windows or [6.0, 8.0, 10.0, 14.0]:
        if abs(w - window_sec) < 0.01:
            continue
        s, e, d = densest_speech_window(arr, sr, window_sec=w)
        c = arr[s:e].copy()
        c = soft_highpass(c, sr, cutoff_hz=highpass_hz)
        c = trim_edges(c, sr)
        c = peak_norm(c, peak)
        c = micro_fade(c, sr)
        p = ref_dir / f"ref_dna_{int(w)}s.wav"
        write_wav(p, c, sr)
        alts.append({"path": str(p), "window_sec": w, "start_sec": s / sr, "density": d})

    meta = {
        "source": str(source.resolve()),
        "full_wav": str(full_wav.resolve()),
        "primary_ref": str(primary.resolve()),
        "primary_start_sec": start / sr,
        "primary_dur_sec": len(clip) / sr,
        "primary_density": dens,
        "sr": sr,
        "highpass_hz": highpass_hz,
        "peak_target": peak,
        "alternates": alts,
        "notes": [
            "Prefer pure single-speaker teaching speech; avoid music stingers.",
            "Heavy loudnorm can flatten accent - peak norm only by default.",
            "Primary clone prompts of ~10-16s often beat long dumps for identity.",
        ],
    }
    (out_dir / "DNA_META.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    (out_dir / "SOURCE.txt").write_text(
        f"source={source}\nprimary={primary}\nstart_sec={start/sr:.3f}\n",
        encoding="utf-8",
    )
    return meta


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Extract voice DNA (clone reference) from video/audio or YouTube URL"
    )
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--input", type=Path, help="Local video/audio file")
    src.add_argument("--youtube", type=str, help="YouTube URL")
    p.add_argument("--out", type=Path, required=True, help="Output kit/work directory")
    p.add_argument("--window", type=float, default=12.0, help="Primary DNA window seconds")
    p.add_argument("--sr", type=int, default=24000)
    p.add_argument("--highpass", type=float, default=75.0)
    p.add_argument("--peak", type=float, default=0.88)
    args = p.parse_args(argv)

    out = args.out
    out.mkdir(parents=True, exist_ok=True)

    if args.youtube:
        media = download_youtube(args.youtube, out / "raw")
    else:
        media = args.input
        if not media.exists():
            raise SystemExit(f"input not found: {media}")

    meta = extract_dna(
        media,
        out,
        window_sec=args.window,
        highpass_hz=args.highpass,
        peak=args.peak,
        sr=args.sr,
    )
    print(json.dumps(meta, indent=2))
    print(f"\nPrimary DNA ref: {meta['primary_ref']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
