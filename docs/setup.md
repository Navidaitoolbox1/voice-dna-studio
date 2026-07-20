# Setup

## System packages

- **ffmpeg** - decode/encode, mono 24 kHz prep  
- **yt-dlp** - optional YouTube audio pull  
- **NVIDIA driver + CUDA** - recommended for Chatterbox

### Windows (example)

```text
winget install Gyan.FFmpeg
pip install yt-dlp
```

### macOS

```text
brew install ffmpeg
pip install yt-dlp
```

### Linux (Debian/Ubuntu)

```text
sudo apt update && sudo apt install -y ffmpeg
pip install yt-dlp
```

## Python env

```bash
python -m venv .venv
source .venv/bin/activate   # or .venv/Scripts/activate on Windows git-bash
pip install -U pip
pip install -r requirements.txt
pip install -e .
```

## PyTorch CUDA

Install the wheel that matches your CUDA toolkit. Example CUDA 12.4:

```bash
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu124
python -c "import torch; print(torch.cuda.is_available())"
```

## Chatterbox

```bash
pip install chatterbox-tts --no-build-isolation
```

### Windows watermarker pitfall

Some environments ship `perth.PerthImplicitWatermarker = None`, which crashes model init.

All generators in this repo apply:

```python
import perth
if getattr(perth, "PerthImplicitWatermarker", None) is None:
    perth.PerthImplicitWatermarker = perth.DummyWatermarker
```

## Disk / VRAM

- Model download is multi‑GB the first time.
- Laptop GPUs (~8 GB) should run **one** heavy CUDA job at a time. Free leftover Whisper/TTS processes before long generates.

## Workspace

Create a local `workspace/` next to the repo (gitignored) for kits, voices, chunks, and outputs. Never commit real DNA audio.
