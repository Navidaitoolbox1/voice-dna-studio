"""CLI entry: voice-dna <subcommand>."""
from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in {"-h", "--help"}:
        print(
            """Voice DNA Studio - local voice DNA extract + identity lock + narration

Subcommands:
  extract     Extract DNA ref from local media or YouTube
  lock        Freeze a versioned profile lock (Name-1, Name-2, ...)
  ab          A/B refs x param grid; rank identity scores
  narrate     Generate beat or picture-timed narration

Examples:
  python -m voice_dna_studio.cli extract --input talk.mp4 --out workspace/kit_demo
  python -m voice_dna_studio.cli extract --youtube URL --out workspace/kit_demo
  python -m voice_dna_studio.cli lock --voices-root workspace/voices --slug demo --name Demo-1 \\
      --ref workspace/kit_demo/ref/ref_dna_primary.wav --exaggeration 0.36 --cfg-weight 0.62 --temperature 0.58
  python -m voice_dna_studio.cli ab --ref workspace/kit_demo/ref/ref_dna_primary.wav --out workspace/ab
  python -m voice_dna_studio.cli narrate --mode beats --script script.txt --ref ref.wav \\
      --chunks chunks_job --out-wav out.wav --out-mp3 out.mp3
  python -m voice_dna_studio.cli narrate --mode timed --script timed.txt --ref ref.wav \\
      --chunks chunks_timed --video-dur 120 --out-wav out.wav --out-mp3 out.mp3 --cue-map cues.csv
"""
        )
        return 0

    cmd, rest = argv[0], argv[1:]
    if cmd == "extract":
        from .extract_dna import main as m

        return m(rest)
    if cmd == "lock":
        from .lock_profile import main as m

        return m(rest)
    if cmd == "ab":
        from .identity_ab import main as m

        return m(rest)
    if cmd in {"narrate", "generate"}:
        from .generate_narration import main as m

        return m(rest)

    print(f"Unknown subcommand: {cmd}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
