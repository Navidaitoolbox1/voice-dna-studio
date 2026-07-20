# Identity lock

Goal: the clone must sound like **the extracted speaker**, not a generic stock voice.

## Ref prep

1. Pull best audio (file or `yt-dlp`).
2. Convert to mono 24 kHz WAV.
3. Cut pure continuous speech (teaching / talking-head). Avoid BGM hits and multi-speaker crosstalk.
4. Soft high-pass ~70-80 Hz + peak to ~0.85-0.90. Micro fades on edges.
5. Primary clone prompt **~10-16 s**. Keep alternate 6/8/10/14 s windows for A/B.
6. Optional long archive clip for human listening - generation often still prefers the short clean DNA.

Heavy `loudnorm` can flatten accent. Prefer peak norm; keep a raw sibling if you experiment.

## Param A/B

Generate the **same short line** across:

- multiple DNA windows
- grid of `exaggeration`, `cfg_weight`, `temperature`

Score:

1. Log-mel spectral cosine (first ~3 s)
2. Rough F0 median distance (large drop/rise -> "wrong person" feel)
3. Combined score + **listen** top 2-3 before any full-length job

### Starting ranges

| Voice feel | exaggeration | cfg_weight | temperature |
|------------|--------------|------------|-------------|
| Careful stick to prompt | 0.30-0.40 | 0.55-0.65 | 0.55-0.65 |
| More expressive / ad-lib | 0.45-0.55 | 0.40-0.50 | 0.70-0.80 |
| Male punchy YouTube (engine default-ish) | 0.55-0.65 | 0.30-0.40 | 0.80-0.85 |

These are starting points, not guarantees. Always A/B on *your* DNA.

## Version locks

```text
voices/<slug>/<Name-N>/
  README.md
  ref/ref_<Name-N>.wav
  narration/ref_<Name-N>_NARRATION.wav
  takes/
  meta/params.txt
  meta/params.json
ACTIVE.txt   # pointer only
```

- Freezing a lock is **append-only**.
- New experiment -> `Name-2`, never mutate `Name-1`.
- Production jobs always load the locked absolute/relative ref path + frozen params.

## Identity anti-patterns

- Per-beat pitch/tempo/proximity "humanizer"
- One flat multi-minute `generate(full_script)` with zero pauses when the user wanted human pacing
- Overwriting locks mid-project
- Mixing two speakers into the same chunk directory
- Claiming biometric "99% DNA match" from zero-shot TTS
