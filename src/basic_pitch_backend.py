"""Адаптер Basic Pitch: ML-инференс, постобработка и единый тип результата."""
from __future__ import annotations

from pathlib import Path
from typing import List

from .postprocess import filter_and_merge, select_melody
from .transcription import Note


def transcribe_with_basic_pitch(path: Path, min_duration: float = 0.06, max_gap: float = 0.04) -> List[Note]:
    try:
        from basic_pitch.inference import predict
    except ImportError as error:
        raise RuntimeError(
            "Не найден basic-pitch. Установите зависимости из requirements.txt в совместимом окружении."
        ) from error
    _, _, events = predict(path)
    notes = [Note(int(pitch), float(start), float(end)) for start, end, pitch, *_ in events]
    return select_melody(filter_and_merge(notes, min_duration=min_duration, max_gap=max_gap))
