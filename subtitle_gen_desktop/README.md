# Subtle — AI Subtitle Generator

A fully offline desktop application that converts video/audio files into subtitle files (`.srt`) using AI speech recognition powered by [faster-whisper](https://github.com/SYSTRAN/faster-whisper).

## Features

- 🎬 **Transcribe** — generate subtitles in the original spoken language
- 🌐 **Translate** — translate non-English speech to English subtitles
- ⚡ **Fast** — CTranslate2-based Whisper runs significantly faster than OpenAI's reference implementation
- 🔒 **Fully offline** — after the first model download, no internet connection required
- 🧹 **Clean** — no database, no persistent storage; temp files are automatically cleaned up

## Prerequisites

| Dependency | How to install |
|---|---|
| **Python 3.10+** | [python.org](https://www.python.org/downloads/) |
| **ffmpeg** | See below |

### Installing ffmpeg

<details>
<summary><strong>Windows</strong></summary>

Option A — **winget** (Windows 10+):
```
winget install Gyan.FFmpeg
```

Option B — **Chocolatey**:
```
choco install ffmpeg
```

Option C — **Manual**: Download from [ffmpeg.org/download.html](https://ffmpeg.org/download.html), extract, and add the `bin/` folder to your system PATH.

After installing, verify:
```
ffmpeg -version
```
</details>

<details>
<summary><strong>macOS</strong></summary>

```bash
brew install ffmpeg
```
</details>

<details>
<summary><strong>Linux (Debian / Ubuntu)</strong></summary>

```bash
sudo apt update && sudo apt install ffmpeg
```
</details>

## Setup

1. **Clone or download** this project:
   ```bash
   cd subtitle_gen_desktop
   ```

2. **Create a virtual environment** (recommended):
   ```bash
   python -m venv .venv

   # Windows
   .venv\Scripts\activate

   # macOS / Linux
   source .venv/bin/activate
   ```

3. **Install Python dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

## Running

```bash
python main.py
```

The first time you select a model size and click **Generate**, faster-whisper will download the corresponding Whisper model (~39 MB for tiny, up to ~769 MB for medium). This is cached locally at `~/.cache/huggingface/` and reused on subsequent runs.

## Usage

1. Click **Browse** and select a video file (`.mp4`, `.mkv`, `.mov`)
2. Choose a **Task**:
   - *Transcribe (original language)* — subtitles match the spoken language
   - *Translate to English* — non-English speech is translated to English
3. Choose a **Model size**:
   - `tiny` — fastest, least accurate (~39 MB)
   - `base` — good balance (~74 MB) ← default
   - `small` — higher accuracy (~244 MB)
   - `medium` — best accuracy, slowest (~769 MB)
4. Click **Generate Subtitles**
5. Wait for processing (progress bar shows current position)
6. Save the resulting `.srt` file using the Save As dialog

## Project Structure

```
subtitle_gen_desktop/
├── main.py                  # entry point
├── requirements.txt         # Python dependencies
├── ui/
│   └── main_window.py       # PySide6 GUI layout + event wiring
├── core/
│   ├── audio_extractor.py   # ffmpeg subprocess wrapper
│   ├── transcriber.py       # faster-whisper wrapper, yields segments
│   ├── srt_writer.py        # segments → .srt formatted string
│   └── worker_thread.py     # QThread pipeline with progress signals
└── README.md
```

## Troubleshooting

| Problem | Solution |
|---|---|
| **"ffmpeg not found"** dialog on startup | Install ffmpeg and ensure it's on your PATH (see above) |
| **Model download fails** | Check internet connection for the first run; models are cached after that |
| **Out of memory** | Use a smaller model size (tiny or base) |
| **No speech detected** | The video may be silent or the audio track may be in an unsupported codec |

## License

MIT
