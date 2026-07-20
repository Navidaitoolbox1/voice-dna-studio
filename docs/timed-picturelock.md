# Picture-timed narration

For videos that already have action (tutorials, silent demos, makeup, craft):

## User intent patterns

- Match on-screen actions and **full video duration**
- **Silence while work happens**; editor adds music later
- "Audio only" delivery is common - do not force video remux unless asked

## Script format

```text
# comments allowed
0.0 | Short hook at the open.
15.0 | Name the next action as it starts.
90.0 | Next section cue.
```

Rules:

- Cues are **short** and land at action starts
- Do not write a wall of prose that must be time-stretched
- Gaps between cues become silence on the timeline

## Placement rules

1. Generate each cue's sentences as units (`u_000.wav`, ...) with resume.
2. Concatenate sentences inside a cue with ~0.2 s internal gaps.
3. Place each cue block at `target_start` on a zeroed timeline of length `video_dur`.
4. If speech overruns into the next cue, **push** the next start (min gap ~0.15 s).
5. **Never** pitch/tempo stretch speech to fill space - use silence.

## Outputs

- MP3/WAV with duration ≈ video duration
- `CUE_MAP.csv`: target vs actual starts, speech durations
- Speech often occupies a minority of long tutorial runtimes; silence is expected

## Anti-patterns

- Back-to-back VO that ignores picture time
- Stretching speech to cover application time
- Baking stock music into the narration stem when the editor wants to score separately
