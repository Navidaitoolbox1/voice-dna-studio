# Voice DNA Studio

**Local voice DNA extraction, identity lock, and zero-shot narration.**

Built by **Navid Taheri** for **[Navid AI ToolBox](https://github.com/Navidaitoolbox1)** — free for anyone to use and extend.

> This repository contains **no personal voice samples**, no client media, and no machine-specific absolute paths. You bring your own reference audio.

---

## Short description / توضیح کوتاه

### English

**Voice DNA Studio** is a free, local toolkit for turning a short clip of real speech (from a video, recording, or YouTube link) into a reusable “voice DNA” reference, locking that identity under versioned profiles (`Speaker-1`, `Speaker-2`, …), and generating natural narration with the same voice — either as spoken beats or as picture-timed cues with silence gaps for your own music.

It is built for creators and teams who want **identity-safe** cloning on their own GPU: no cloud API key required for the core path, no bundled private samples, and no pitch/tempo tricks that make each sentence sound like a different person. Built by Navid Taheri for Navid AI ToolBox; open for everyone under MIT.

### فارسی

**Voice DNA Studio** یک جعبه‌ابزار رایگان و محلی است برای اینکه از یک تکه گفتار واقعی (ویدیو، فایل ضبط‌شده، یا لینک یوتیوب) یک «DNA صدا» تمیز بسازی، همان هویت را در پروفایل‌های نسخه‌دار قفل کنی (`Speaker-1`، `Speaker-2`، …) و بعد با همان صدا نریشن طبیعی بگیری — یا به‌صورت بیت‌های گفتاری، یا تایم‌شده روی تصویر با سکوت بین کارها تا خودت موزیک بگذاری.

برای سازنده‌ها و تیم‌هایی است که می‌خواهند کلون صدا **هویت‌محور** و روی GPU خودشان باشد: مسیر اصلی بدون کلید API ابری، بدون سمپل شخصی داخل ریپو، و بدون بازی pitch/tempo که هر جمله را شبیه آدم دیگری کند. ساختهٔ نوید طاهری برای Navid AI ToolBox؛ با لایسنس MIT برای استفادهٔ همه.

---

## What it does

| Stage | Goal |
|-------|------|
| **1. Extract DNA** | From a local video/audio file or YouTube URL → clean mono 24 kHz clone prompt (~10–16 s pure speech) |
| **2. Identity A/B** | Same test line × ref windows × `(exaggeration, cfg_weight, temperature)` grid; rank spectral + F0 proxies |
| **3. Version lock** | Freeze `Speaker-1`, `Speaker-2`, … — **never overwrite** a lock |
| **4. Narrate** | Beat-based natural VO **or** picture-timed cues with intentional silence (user adds music) |

Engine target: **[Chatterbox TTS](https://github.com/resemble-ai/chatterbox)** (local CUDA). Design rules stay valid if you swap engines.

---

## Identity rules (non-negotiable)

1. **Voice identity first.** Same speaker throughout a job.
2. **No pitch / tempo / “proximity” stacks** that make each beat sound like a different person.
3. **Dynamics = volume only** when emphasis is needed.
4. **Version locks.** New experiment → new folder (`Name-2`), never mutate `Name-1`.
5. Prefer **soft high-pass + peak norm** on refs. Heavy loudnorm can flatten accent/timbre.

---

## Quick start

### Requirements

- Python 3.10+
- `ffmpeg` on PATH
- Optional: `yt-dlp` (YouTube extract)
- NVIDIA GPU + CUDA recommended for Chatterbox

### Install

```bash
git clone <THIS_REPO_URL>
cd voice-dna-studio

python -m venv .venv
# Windows (git-bash): source .venv/Scripts/activate
# macOS/Linux:        source .venv/bin/activate

pip install -U pip
pip install -r requirements.txt
pip install -e .

# CUDA torch (pick the index matching your platform)
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu124

# TTS engine
pip install chatterbox-tts --no-build-isolation

# Optional YouTube
pip install yt-dlp
```

Windows note: if Chatterbox fails with `PerthImplicitWatermarker` is `None`, the generators already patch it to `DummyWatermarker`.

### Extract DNA from a file

```bash
python -m voice_dna_studio extract \
  --input path/to/interview_or_talk.mp4 \
  --out workspace/kits/demo_source
```

Primary ref:

`workspace/kits/demo_source/ref/ref_dna_primary.wav`

### Extract DNA from YouTube

```bash
python -m voice_dna_studio extract \
  --youtube "https://www.youtube.com/watch?v=VIDEO_ID" \
  --out workspace/kits/demo_yt
```

Respect source copyright and platform terms. Only process media you have rights to use.

### Freeze a version lock

```bash
python -m voice_dna_studio lock \
  --voices-root workspace/voices \
  --slug demo \
  --name Demo-1 \
  --ref workspace/kits/demo_source/ref/ref_dna_primary.wav \
  --exaggeration 0.36 \
  --cfg-weight 0.62 \
  --temperature 0.58
```

### Identity A/B (recommended before long jobs)

```bash
python -m voice_dna_studio ab \
  --ref workspace/kits/demo_source/ref/ref_dna_primary.wav \
  --ref workspace/kits/demo_source/ref/ref_dna_10s.wav \
  --out workspace/ab/demo \
  --line "Hi everyone. Today I will keep this natural and clear."
```

Open `workspace/ab/demo/ranking.csv` and listen to the top takes.

### Narrate (beats)

```bash
python -m voice_dna_studio narrate \
  --mode beats \
  --script examples/sample_script_beats.txt \
  --ref workspace/voices/demo/Demo-1/ref/ref_Demo-1.wav \
  --chunks workspace/chunks/demo_job \
  --out-wav workspace/out/demo_natural.wav \
  --out-mp3 workspace/out/demo_natural.mp3 \
  --exaggeration 0.36 --cfg-weight 0.62 --temperature 0.58
```

Interrupted? Re-run the same command — contiguous chunks resume automatically.

### Narrate (picture-timed + silence)

Script format (`START_SEC | cue text`):

```text
0.0 | Welcome back. Today is a simple routine.
12.0 | Start with primer. Press, do not rub.
45.0 | Foundation next. Thin layers only.
```

```bash
python -m voice_dna_studio narrate \
  --mode timed \
  --script examples/sample_script_timed.txt \
  --ref workspace/voices/demo/Demo-1/ref/ref_Demo-1.wav \
  --chunks workspace/chunks/demo_timed \
  --video-dur 120.0 \
  --out-wav workspace/out/demo_timed.wav \
  --out-mp3 workspace/out/demo_timed.mp3 \
  --cue-map workspace/out/demo_timed_CUE_MAP.csv \
  --exaggeration 0.36 --cfg-weight 0.62 --temperature 0.58
```

Gaps between cues stay silent so you can lay your own music.

---

## Layout

```text
voice-dna-studio/
  voice_dna_studio/          # Python package (extract, lock, ab, narrate)
  scripts/                   # Thin CLI wrappers
  skills/                    # Hermes / agent skill packs (portable)
  docs/                      # Setup, identity, timed VO
  examples/                  # Sample scripts only (no audio)
  configs/                   # Example param presets
  LICENSE                    # MIT
  NOTICE                     # Attribution
```

Suggested **local** workspace (gitignored):

```text
workspace/
  kits/<source_id>/          # DNA extract jobs
  voices/<slug>/<Name-N>/    # immutable locks
  chunks/<job>/              # resume-friendly partial WAVs
  out/                       # deliveries
  ab/<job>/                  # A/B ranking
```

---

## Hermes / agent skills

Portable skill markdown lives under `skills/`:

| Skill | Use when |
|-------|----------|
| `voice-dna-extract` | Extract DNA, A/B, lock profiles |
| `voice-dna-narrate` | Beat or timed VO with locked ref |

Copy into your agent skills directory, or point the agent at this repo.

---

## Design notes

- **Short clean DNA (10–16 s)** often locks identity better than a 40 s noisy dump.
- Higher `cfg_weight` + lower `temperature` + moderate-low `exaggeration` usually sticks closer to the prompt for careful teaching voices.
- Male YouTube punch vs soft instructional tone need **different oralized scripts**, not just different gain.
- Long CUDA jobs: free VRAM before load; use resume chunks; do not delete chunks until the job is fully stitched.

More detail: `docs/identity-lock.md`, `docs/timed-picturelock.md`, `docs/setup.md`.

---

## Attribution

```text
Voice DNA Studio
Built by Navid Taheri for Navid AI ToolBox
MIT License — see LICENSE and NOTICE
```

Third parties may use this software freely under MIT. Please keep the license and NOTICE when redistributing.

---

## Disclaimer

- Voice cloning can be misused. Only clone voices you own or have explicit permission to use.
- You are responsible for compliance with local law, platform ToS, and personality/publicity rights.
- Zero-shot clones are approximate. This toolkit optimizes identity stickiness; it does not claim biometric verification or “99% DNA match” guarantees.

---

## Roadmap ideas

- [ ] Optional content-aware volume-peaks remix (gain only)
- [ ] Faster-Whisper re-dub helper (source A/V → oralized script)
- [ ] Multilingual engine adapters behind the same lock format
- [ ] Simple web UI for non-terminal users

PRs welcome.
