"""Parse and write SRT, VTT, and ASS subtitle files."""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Cue:
    start: str
    end: str
    text: str
    # Raw pieces we must keep so the file round-trips.
    index: str = ""
    extra: dict = field(default_factory=dict)


@dataclass
class SubtitleDoc:
    kind: str  # srt, vtt, ass
    cues: list[Cue]
    header: str = ""
    events_format: list[str] = field(default_factory=list)


_SRT_TIME = re.compile(
    r"(\d{2}:\d{2}:\d{2}[,.]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[,.]\d{3})"
)
_TAG = re.compile(r"(<[^>]+>|\{[^}]*\})")


def parse_subtitle(raw: str, filename: str) -> SubtitleDoc:
    name = filename.lower()
    text = raw.lstrip("\ufeff")
    if name.endswith(".ass") or name.endswith(".ssa") or text.lstrip().startswith("[Script Info]"):
        return _parse_ass(text)
    if name.endswith(".vtt") or text.lstrip().upper().startswith("WEBVTT"):
        return _parse_vtt(text)
    return _parse_srt(text)


def render_subtitle(doc: SubtitleDoc) -> str:
    if doc.kind == "ass":
        return _render_ass(doc)
    if doc.kind == "vtt":
        return _render_vtt(doc)
    return _render_srt(doc)


def output_name(filename: str, target_code: str) -> str:
    dot = filename.rfind(".")
    stem = filename[:dot] if dot > 0 else filename
    ext = filename[dot:] if dot > 0 else ".srt"
    return f"{stem}.{target_code}{ext}"


def split_translatable(text: str) -> list[tuple[str, bool]]:
    """Split cue text into (piece, should_translate) so tags stay put."""
    parts = _TAG.split(text)
    out: list[tuple[str, bool]] = []
    for part in parts:
        if part is None or part == "":
            continue
        if part.startswith("<") or part.startswith("{"):
            out.append((part, False))
        else:
            out.append((part, True))
    return out


def _parse_srt(text: str) -> SubtitleDoc:
    blocks = re.split(r"\r?\n\r?\n", text.strip())
    cues: list[Cue] = []
    for block in blocks:
        lines = block.splitlines()
        if not lines:
            continue
        time_at = next((i for i, line in enumerate(lines) if "-->" in line), None)
        if time_at is None:
            continue
        match = _SRT_TIME.search(lines[time_at])
        if not match:
            continue
        index = lines[0].strip() if time_at > 0 else str(len(cues) + 1)
        body = "\n".join(lines[time_at + 1 :]).strip()
        cues.append(Cue(start=match.group(1), end=match.group(2), text=body, index=index))
    if not cues:
        raise ValueError("No subtitle cues found in this SRT file.")
    return SubtitleDoc(kind="srt", cues=cues)


def _render_srt(doc: SubtitleDoc) -> str:
    chunks = []
    for i, cue in enumerate(doc.cues, start=1):
        index = cue.index if cue.index.isdigit() else str(i)
        chunks.append(f"{index}\n{cue.start} --> {cue.end}\n{cue.text}")
    return "\n\n".join(chunks) + "\n"


def _parse_vtt(text: str) -> SubtitleDoc:
    lines = text.splitlines()
    header_lines: list[str] = []
    i = 0
    while i < len(lines) and "-->" not in lines[i]:
        header_lines.append(lines[i])
        i += 1
    header = "\n".join(header_lines).strip() or "WEBVTT"
    body = "\n".join(lines[i:])
    blocks = re.split(r"\r?\n\r?\n", body.strip())
    cues: list[Cue] = []
    for block in blocks:
        cue_lines = block.splitlines()
        if not cue_lines:
            continue
        time_at = next((n for n, line in enumerate(cue_lines) if "-->" in line), None)
        if time_at is None:
            continue
        match = _SRT_TIME.search(cue_lines[time_at])
        if not match:
            continue
        ident = cue_lines[0].strip() if time_at > 0 else ""
        text_body = "\n".join(cue_lines[time_at + 1 :]).strip()
        cues.append(Cue(start=match.group(1), end=match.group(2), text=text_body, index=ident))
    if not cues:
        raise ValueError("No subtitle cues found in this VTT file.")
    return SubtitleDoc(kind="vtt", cues=cues, header=header)


def _render_vtt(doc: SubtitleDoc) -> str:
    chunks = [doc.header.strip() or "WEBVTT", ""]
    for cue in doc.cues:
        if cue.index:
            chunks.append(cue.index)
        chunks.append(f"{cue.start} --> {cue.end}")
        chunks.append(cue.text)
        chunks.append("")
    return "\n".join(chunks).rstrip() + "\n"


def _parse_ass(text: str) -> SubtitleDoc:
    header_parts: list[str] = []
    events_format: list[str] = []
    cues: list[Cue] = []
    in_events = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.lower().startswith("format:") and in_events:
            events_format = [part.strip() for part in stripped.split(":", 1)[1].split(",")]
            header_parts.append(line)
            continue
        if stripped.startswith("[") and stripped.endswith("]"):
            in_events = stripped.lower() == "[events]"
            header_parts.append(line)
            continue
        if in_events and stripped.lower().startswith("dialogue:"):
            if not events_format or "Text" not in events_format:
                raise ValueError("This ASS file has no Text column in [Events].")
            payload = stripped.split(":", 1)[1].lstrip()
            text_index = events_format.index("Text")
            # Text is the last field and may contain commas.
            fields = payload.split(",", text_index)
            if len(fields) <= text_index:
                continue
            mapping = {name: fields[n] for n, name in enumerate(events_format) if n < len(fields)}
            start = mapping.get("Start", "")
            end = mapping.get("End", "")
            cues.append(
                Cue(
                    start=start,
                    end=end,
                    text=fields[text_index],
                    extra={"fields": fields[:text_index]},
                )
            )
            continue
        header_parts.append(line)
    if not cues:
        raise ValueError("No dialogue lines found in this ASS file.")
    return SubtitleDoc(
        kind="ass",
        cues=cues,
        header="\n".join(header_parts).rstrip() + "\n",
        events_format=events_format,
    )


def _render_ass(doc: SubtitleDoc) -> str:
    lines = [doc.header.rstrip(), ""]
    # Dialogue lines were not kept in the header; write them after it.
    # Header already includes the Format line and [Events].
    # Drop a trailing blank that we added and append cues.
    lines = [doc.header.rstrip()]
    for cue in doc.cues:
        fields = list(cue.extra.get("fields", []))
        lines.append("Dialogue: " + ",".join(fields + [cue.text]))
    return "\n".join(lines) + "\n"
