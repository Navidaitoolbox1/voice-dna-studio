"""Versioned voice kit lock (Name-1, Name-2, ...) - no overwrite of prior locks."""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def lock_profile(
    voices_root: Path,
    speaker_slug: str,
    version_name: str,
    ref_wav: Path,
    *,
    exaggeration: float,
    cfg_weight: float,
    temperature: float,
    role: str = "narration_reference",
    set_active: bool = True,
    notes: str = "",
) -> Path:
    """
    Create voices/<slug>/<version_name>/ with frozen ref + params.
    Never overwrites an existing version folder.
    """
    voices_root = Path(voices_root)
    ref_wav = Path(ref_wav)
    if not ref_wav.exists():
        raise SystemExit(f"ref not found: {ref_wav}")

    kit = voices_root / speaker_slug
    ver = kit / version_name
    if ver.exists():
        raise SystemExit(
            f"Refusing to overwrite existing lock: {ver}\n"
            f"Bump version (e.g. {version_name}-next) or choose a new name."
        )

    (ver / "ref").mkdir(parents=True)
    (ver / "narration").mkdir(parents=True)
    (ver / "takes").mkdir(parents=True)
    (ver / "meta").mkdir(parents=True)

    dest_ref = ver / "ref" / f"ref_{version_name}.wav"
    shutil.copy2(ref_wav, dest_ref)
    shutil.copy2(ref_wav, ver / "narration" / f"ref_{version_name}_NARRATION.wav")

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    params = {
        "profile": version_name,
        "speaker_slug": speaker_slug,
        "role": role,
        "ref": str(dest_ref.as_posix()),
        "engine": "ChatterboxTTS",
        "exaggeration": exaggeration,
        "cfg_weight": cfg_weight,
        "temperature": temperature,
        "identity_rules": [
            "no pitch/tempo/EQ character stacks",
            "dynamics = volume rides only when requested",
            "never overwrite this version folder",
        ],
        "locked_utc": stamp,
        "notes": notes,
    }
    write_text(ver / "meta" / "params.json", json.dumps(params, indent=2) + "\n")
    write_text(
        ver / "meta" / "params.txt",
        "\n".join(
            [
                f"profile={version_name}",
                f"speaker_slug={speaker_slug}",
                f"role={role}",
                f"ref=ref/ref_{version_name}.wav",
                f"exaggeration={exaggeration}",
                f"cfg_weight={cfg_weight}",
                f"temperature={temperature}",
                f"locked_utc={stamp}",
                f"notes={notes}",
                "",
            ]
        ),
    )
    write_text(
        ver / "README.md",
        f"# {version_name}\n\n"
        f"Frozen narration lock for speaker `{speaker_slug}`.\n\n"
        f"| Field | Value |\n|-------|--------|\n"
        f"| Ref | `ref/ref_{version_name}.wav` |\n"
        f"| exaggeration | {exaggeration} |\n"
        f"| cfg_weight | {cfg_weight} |\n"
        f"| temperature | {temperature} |\n"
        f"| locked_utc | {stamp} |\n\n"
        f"Do not overwrite. Create a new version folder for experiments.\n",
    )

    if set_active:
        active = {
            "active_profile": version_name,
            "speaker_slug": speaker_slug,
            "role": role,
            "ref": str(dest_ref.as_posix()),
            "exaggeration": exaggeration,
            "cfg_weight": cfg_weight,
            "temperature": temperature,
            "locked_utc": stamp,
        }
        write_text(kit / "ACTIVE.txt", "\n".join(f"{k}={v}" for k, v in active.items()) + "\n")
        write_text(kit / "ACTIVE.json", json.dumps(active, indent=2) + "\n")
        write_text(
            kit / "README.md",
            f"# Speaker kit: {speaker_slug}\n\n"
            f"Active lock: **{version_name}**\n\n"
            f"Version folders are immutable locks. Bump the name for a new DNA/param set.\n",
        )

    print(f"Locked {ver}")
    return ver


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Freeze a versioned voice DNA lock")
    p.add_argument("--voices-root", type=Path, required=True, help="Root voices/ directory")
    p.add_argument("--slug", required=True, help="Speaker folder slug, e.g. alex")
    p.add_argument("--name", required=True, help="Version lock name, e.g. Alex-1")
    p.add_argument("--ref", type=Path, required=True, help="Path to DNA ref WAV")
    p.add_argument("--exaggeration", type=float, default=0.40)
    p.add_argument("--cfg-weight", type=float, default=0.55)
    p.add_argument("--temperature", type=float, default=0.65)
    p.add_argument("--role", default="narration_reference")
    p.add_argument("--notes", default="")
    p.add_argument("--no-active", action="store_true", help="Do not update ACTIVE pointer")
    args = p.parse_args(argv)

    lock_profile(
        args.voices_root,
        args.slug,
        args.name,
        args.ref,
        exaggeration=args.exaggeration,
        cfg_weight=args.cfg_weight,
        temperature=args.temperature,
        role=args.role,
        set_active=not args.no_active,
        notes=args.notes,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
