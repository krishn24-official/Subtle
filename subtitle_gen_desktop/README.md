# Subtle — AI Subtitle Studio

A modern, fully offline desktop application for subtitle generation, extraction, and timing synchronization.

Powered by [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [ffmpeg](https://ffmpeg.org/), and [alass](https://github.com/kaegi/alass).

---

## 🌟 Modes & Capabilities

### 1. ✨ Generate with AI
Use this mode when you **do not have subtitles** and want AI speech recognition to transcribe or translate spoken dialogue directly from video/audio into time-coded subtitles.
- **Transcribe** in original spoken language (English, Japanese, Spanish, Hindi, etc.)
- **Translate** foreign audio directly into English subtitles
- Fine-grained word-level timestamps and optimized non-VAD decoding for speech with background music / soundtracks
- 100% offline after initial model cache

### 2. 🔄 Import & Sync Subtitles
Use this mode when you **already have subtitles** (from another release, a web download, or embedded in an older video) and need them accurately synchronized with your video.
- **Direct Subtitle Sync**: Pick an existing `.srt`, `.ass`, or `.vtt` file and automatically sync timing against your video's audio.
- **Extract from Video**: Extract text subtitles directly from an MKV/MP4/MOV container.
- **Cross-Resolution / Cross-Cut Re-timing**: Synchronize a 480p/720p subtitle against a 1080p/4K release with different intro lengths or framerates using `alass`.
- **Pass-through Mode**: Uncheck "Auto-sync timing" to convert or copy subtitles as-is without timing alterations.

---

## 🛠️ Prerequisites

| Dependency | Required For | How to Install |
|---|---|---|
| **Python 3.10+** | Running the app | [python.org](https://www.python.org/downloads/) |
| **ffmpeg & ffprobe** | Audio extraction & subtitle stream processing | See below |
| **alass** | Automatic subtitle re-timing (Import & Sync) | See below |

---

### Installing ffmpeg

<details>
<summary><strong>Windows</strong></summary>

Option A — **winget** (Windows 10+):
```powershell
winget install Gyan.FFmpeg
```

Option B — **Chocolatey**:
```powershell
choco install ffmpeg
```

Option C — **Manual**:
1. Download essentials from [gyan.dev/ffmpeg/builds/](https://www.gyan.dev/ffmpeg/builds/)
2. Extract and add the `bin/` directory to your system `PATH`.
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

---

### Installing alass (for Subtitle Synchronization)

[alass](https://github.com/kaegi/alass) aligns subtitle timestamps to match target video audio automatically.

<details>
<summary><strong>Windows</strong></summary>

1. Download the latest `alass-windows.zip` from the [alass GitHub Releases](https://github.com/kaegi/alass/releases).
2. Extract `alass.exe` to a folder (e.g. `C:\Tools\alass\` or `C:\Users\<username>\AppData\Local\Microsoft\WinGet\Links`).
3. Add that directory to your Windows user/system `PATH` environment variable.
4. Verify in PowerShell / Command Prompt:
   ```powershell
   alass --version
   ```
</details>

<details>
<summary><strong>macOS</strong></summary>

```bash
brew install alass
```
*(Or download the binary from [GitHub Releases](https://github.com/kaegi/alass/releases) and move it to `/usr/local/bin/`)*
</details>

<details>
<summary><strong>Linux (Arch / Debian / Ubuntu)</strong></summary>

- **Arch Linux**:
  ```bash
  yay -S alass
  ```
- **Debian / Ubuntu**:
  Download `alass-linux-tar.gz` from [GitHub Releases](https://github.com/kaegi/alass/releases), extract `alass`, and place it in `/usr/local/bin/`:
  ```bash
  sudo mv alass /usr/local/bin/
  sudo chmod +x /usr/local/bin/alass
  ```
</details>

---

## 🚀 Setup & Launch

1. **Clone the repository**:
   ```bash
   git clone https://github.com/krishn24-official/Subtle.git
   cd Subtle/subtitle_gen_desktop
   ```

2. **Create and activate a virtual environment**:
   ```powershell
   # Windows (PowerShell)
   python -m venv .venv
   .venv\Scripts\activate

   # macOS / Linux
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. **Install Python dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Run Subtle**:
   ```bash
   python main.py
   ```

---

## 📂 Project Architecture

```
subtitle_gen_desktop/
├── main.py                     # Application entry point & environment setup
├── requirements.txt            # Python dependencies (PySide6, faster-whisper)
├── ui/
│   ├── __init__.py
│   └── main_window.py          # PySide6 modern dark UI & mode switcher
├── core/
│   ├── __init__.py
│   ├── audio_extractor.py      # ffmpeg audio extraction wrapper
│   ├── transcriber.py          # faster-whisper speech recognition engine
│   ├── subtitle_importer.py    # ffprobe extraction, format conversion & alass sync
│   ├── srt_writer.py           # SRT parsing & serialization
│   ├── worker_thread.py        # Background QThread for AI transcription
│   └── import_worker.py        # Background QThread for Import & Sync flow
└── README.md
```

---

## 📜 License

MIT License
