# Subtle Mobile

A portable, offline AI subtitle generation and synchronization mobile app built with Flutter and native Android binaries.

---

## Key Features

1. **Mode 1: Generate with AI (`generate_screen.dart`)**
   - Extracts 16kHz mono audio from video files using bundled `libffmpeg.so`.
   - Runs offline Whisper speech-to-text inference in background isolates via `sherpa_onnx`.
   - VAD tuned for background music resistance (`no_speech_threshold = 0.3`, `min_silence = 300ms`).
   - Supports transcription (original language) and translation (to English).
   - Generates standard `.srt` format with Save and Share actions.

2. **Mode 2: Import & Sync Subtitles (`sync_screen.dart`)**
   - Imports `.srt`, `.ass`, `.vtt` subtitles or extracts embedded text subtitle streams from video files using `libffprobe.so` + `libffmpeg.so`.
   - Automatically re-aligns subtitle timing to a target video's audio using bundled `libalass.so`.
   - Rejects bitmap/image subtitles (PGS/VobSub) with clear error reporting.

---

## Native Binary Architecture

Executables are packaged as `.so` native libraries inside `android/app/src/main/jniLibs/<abi>/`:

```text
android/app/src/main/jniLibs/
├── arm64-v8a/
│   ├── libalass.so         (alass-cli compiled with cargo-ndk)
│   ├── libffmpeg.so        (standalone static FFmpeg 8.1 CLI)
│   ├── libffprobe.so       (standalone static FFprobe 8.1 CLI)
│   └── libc++_shared.so    (Android NDK C++ runtime)
└── armeabi-v7a/
    ├── libalass.so
    ├── libffmpeg.so
    ├── libffprobe.so
    └── libc++_shared.so
```

### How Android Invokes Native Binaries
1. When installed, Android unpacks all `.so` files from `jniLibs` into `context.applicationInfo.nativeLibraryDir` with executable permissions (`rwxr-xr-x`).
2. `MainActivity.kt` exposes `getNativeLibraryDir()` via a Flutter `MethodChannel`.
3. `NativeEnvHelper` builds the base environment:
   ```dart
   {
     'LD_LIBRARY_PATH': nativeLibDir,
     'ALASS_FFMPEG_PATH': '$nativeLibDir/libffmpeg.so',
     'ALASS_FFPROBE_PATH': '$nativeLibDir/libffprobe.so',
   }
   ```
4. `AlassSyncService` and `FFmpegService` spawn the binaries directly via Dart `Process.run`.

---

## Getting Sherpa-ONNX Whisper Models

Sherpa-ONNX uses quantized INT8 ONNX models:
- **Repository**: [k2-fsa/sherpa-onnx-whisper-models on Hugging Face](https://huggingface.co/csukuangfj/sherpa-onnx-whisper-base/tree/main)
- Available variants:
  - `sherpa-onnx-whisper-tiny` (~75 MB)
  - `sherpa-onnx-whisper-base` (~140 MB)
  - `sherpa-onnx-whisper-small` (~460 MB)

Place the extracted files (`encoder.int8.onnx`, `decoder.int8.onnx`, `tokens.txt`) in your device's model directory (e.g. `/sdcard/Download/subtle_models/base/`) or bundle them in assets.

---

## Building and Running

### Target Environment Requirements
- **Physical Device**: Any ARM64 physical Android device with USB debugging enabled.
- **Emulator**: Use an **x86_64** Android 11+ (API 30+) system image with native ARM translation (`libndk_translation`).
  > **Note**: Pure `arm64-v8a` guest AVDs are not supported by the Google Android Emulator (v35+) on Windows x86_64 hosts.

### Commands

```bash
cd subtle_mobile

# Verify connected device
flutter devices

# Run in debug mode
flutter run

# Build release APK
flutter build apk --release
```

---

## Minimal Layered Test Plan

To verify each subsystem step-by-step:

### Test 1: Audio Extraction (FFmpeg Layer)
- **Input**: A short test video clip (e.g., `test.mp4`, 30–60s).
- **Action**: Open "Generate with AI", pick the video, click Generate.
- **Verification**: Check that progress moves past "Extracting 16kHz mono audio..." to ~15%.

### Test 2: AI Speech Transcription (Whisper Layer)
- **Input**: The extracted WAV from Test 1.
- **Action**: Monitor the progress bar during "Transcribing...".
- **Verification**: Confirm that subtitle cues appear in the Preview list with timestamps and dialogue.

### Test 3: Subtitle Alignment (Alass Layer)
- **Input**: `test.mp4` and an intentionally desynced subtitle file (`test_incorrect.srt`).
- **Action**: Open "Import & Sync Subtitles", select `test.mp4` as Target Video, select `test_incorrect.srt` as Subtitle Source, keep "Auto-sync timing" checked, click Start.
- **Verification**: Confirm that `libalass.so` finishes with exit code 0 and the output timestamps shift to align with dialogue.
