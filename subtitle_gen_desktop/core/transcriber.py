"""
transcriber.py — Wrapper around faster-whisper for speech-to-text.

Yields timestamped segments from an audio file without manual chunking —
faster-whisper's ``model.transcribe()`` handles internal streaming.
Designed to be reusable outside the Qt GUI.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generator, Literal

from faster_whisper import WhisperModel


# ---------------------------------------------------------------------------
# Data class for a single subtitle segment
# ---------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class SubtitleSegment:
    """One subtitle entry with start/end timestamps and text."""
    index: int
    start: float   # seconds
    end: float     # seconds
    text: str


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

ModelSize = Literal["tiny", "base", "small", "medium", "large-v3"]
Task = Literal["transcribe", "translate"]

# Map user-friendly model names to faster-whisper model identifiers.
MODEL_NAMES: dict[str, str] = {
    "tiny": "tiny",
    "base": "base",
    "small": "small",
    "medium": "medium",
    "large-v3": "large-v3",
}


def load_model(
    model_size: ModelSize,
    *,
    device: str = "cpu",
    compute_type: str = "int8",
) -> WhisperModel:
    """Load and return a *WhisperModel*.

    On first call for a given size, faster-whisper downloads the model and
    caches it locally (~/.cache/huggingface).  Subsequent calls load from
    cache, so the app works fully offline after the initial download.

    Parameters
    ----------
    model_size:
        One of ``tiny``, ``base``, ``small``, ``medium``.
    device:
        ``"cpu"`` (default) works everywhere.  Set to ``"cuda"`` if you
        have an NVIDIA GPU with CUDA toolkit installed.
    compute_type:
        ``"int8"`` (default) is fast on CPU; ``"float16"`` can be used
        on CUDA for a speed boost.
    """
    model_id = MODEL_NAMES[model_size]
    return WhisperModel(model_id, device=device, compute_type=compute_type)


def transcribe_audio(
    model: WhisperModel,
    audio_path: str,
    *,
    task: Task = "transcribe",
    language: str | None = None,
) -> Generator[SubtitleSegment, None, None]:
    """Yield :class:`SubtitleSegment` objects from *audio_path*.

    Parameters
    ----------
    model:
        A loaded *WhisperModel* instance.
    audio_path:
        Path to a 16 kHz mono WAV (or any format faster-whisper supports).
    task:
        ``"transcribe"`` for subtitles in the original language, or
        ``"translate"`` for English-translated subtitles.
    language:
        ISO-639-1 language code (e.g. ``"en"``, ``"hi"``, ``"es"``).
        If *None*, Whisper auto-detects (less reliable, may skip segments).

    Yields
    ------
    SubtitleSegment
        Each segment produced by faster-whisper, with its original
        timestamps preserved.
    """
    segments_gen, _info = model.transcribe(
        audio_path,
        task=task,
        language=language,
        beam_size=5,
        best_of=5,                 # sample multiple candidates per segment
        word_timestamps=True,      # finer timing → precise segment boundaries
        condition_on_previous_text=True,  # use context for coherent output
        no_speech_threshold=0.4,   # lower = less likely to skip quiet speech
        log_prob_threshold=-1.0,   # accept lower-confidence segments
        temperature=[0.0, 0.2, 0.4, 0.6, 0.8, 1.0],  # fallback temperatures
        vad_filter=False,          # disabled: prevents VAD from dropping speech/lyrics over BGM
    )

    for idx, seg in enumerate(segments_gen, start=1):
        text = seg.text.strip()
        if not text:
            continue  # skip empty segments
        yield SubtitleSegment(
            index=idx,
            start=seg.start,
            end=seg.end,
            text=text,
        )
