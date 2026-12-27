"""Offline subtitle translation with Argos Translate.

Language packages download on first use and stay on this machine.
A missing direct pair pivots through English when those packages exist.
"""

from __future__ import annotations

import threading
from functools import lru_cache

import argostranslate.package
import argostranslate.translate

_install_lock = threading.Lock()
_index_ready = False
_ready_pairs: set[tuple[str, str]] = set()


def list_languages() -> list[dict[str, str]]:
    _ensure_index()
    names: dict[str, str] = {}
    for package in argostranslate.package.get_available_packages():
        names[package.from_code] = package.from_name
        names[package.to_code] = package.to_name
    return [
        {"code": code, "name": name}
        for code, name in sorted(names.items(), key=lambda item: item[1].lower())
    ]


def ensure_pair(source: str, target: str) -> None:
    if source == target or (source, target) in _ready_pairs:
        return
    _ensure_index()
    with _install_lock:
        if (source, target) in _ready_pairs:
            return
        available = argostranslate.package.get_available_packages()
        installed = {
            (package.from_code, package.to_code)
            for package in argostranslate.package.get_installed_packages()
        }

        def has_available(src: str, tgt: str) -> bool:
            return any(package.from_code == src and package.to_code == tgt for package in available)

        def install(src: str, tgt: str) -> None:
            if src == tgt or (src, tgt) in installed:
                return
            package = next(
                (item for item in available if item.from_code == src and item.to_code == tgt),
                None,
            )
            if package is None:
                raise LookupError(
                    f"No free offline translation package for {src} → {tgt}."
                )
            argostranslate.package.install_from_path(package.download())
            installed.add((src, tgt))

        if has_available(source, target):
            install(source, target)
            _ready_pairs.add((source, target))
            return
        if source != "en" and not has_available(source, "en"):
            raise LookupError(f"No free offline package from {source} to English.")
        if target != "en" and not has_available("en", target):
            raise LookupError(f"No free offline package from English to {target}.")
        install(source, "en")
        install("en", target)
        _ready_pairs.add((source, target))


def translate_text(text: str, source: str, target: str) -> str:
    cleaned = text.strip()
    if not cleaned or source == target:
        return text
    ensure_pair(source, target)
    translated = argostranslate.translate.translate(cleaned, source, target)
    if text[:1].isspace() or text[-1:].isspace():
        lead = text[: len(text) - len(text.lstrip())]
        trail = text[len(text.rstrip()) :]
        return f"{lead}{translated}{trail}"
    return translated


@lru_cache(maxsize=1)
def _detect_sample(sample: str) -> str:
    from langdetect import detect

    code = detect(sample).lower()
    if code.startswith("zh"):
        return "zh"
    if code.startswith("pt"):
        return "pt"
    return code.split("-")[0]


def detect_language(sample: str) -> str:
    _ensure_index()
    code = _detect_sample(sample[:4000])
    known = {item["code"] for item in list_languages()}
    if code in known:
        return code
    raise LookupError(f"Could not match detected language '{code}' to an installed package.")


def _ensure_index() -> None:
    global _index_ready
    if _index_ready:
        return
    with _install_lock:
        if _index_ready:
            return
        argostranslate.package.update_package_index()
        _index_ready = True
