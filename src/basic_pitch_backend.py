"""Адаптер Basic Pitch: ML-инференс, постобработка и единый тип результата."""
from __future__ import annotations

from pathlib import Path
from typing import List

from .postprocess import filter_and_merge, select_melody
from .transcription import Note

DEFAULT_ONSET_THRESHOLD = 0.55
DEFAULT_FRAME_THRESHOLD = 0.30
DEFAULT_MINIMUM_NOTE_LENGTH = 60.0
DEFAULT_MELODIA_TRICK = False


def transcribe_with_basic_pitch(
    path: Path,
    min_duration: float = 0.06,
    max_gap: float = 0.04,
    onset_threshold: float = DEFAULT_ONSET_THRESHOLD,
    frame_threshold: float = DEFAULT_FRAME_THRESHOLD,
    minimum_note_length: float = DEFAULT_MINIMUM_NOTE_LENGTH,
    melodia_trick: bool = DEFAULT_MELODIA_TRICK,
) -> List[Note]:
    """Извлекает ведущую мелодию с подобранными на validation параметрами.

    Значения по умолчанию выбраны отдельной validation-выборке MAESTRO;
    test split при их подборе не использовался. Аргументы оставлены
    настраиваемыми для воспроизводимых экспериментов.
    """
    if not 0 < onset_threshold <= 1 or not 0 < frame_threshold <= 1:
        raise ValueError("Пороги onset и frame должны быть в диапазоне (0, 1]")
    if minimum_note_length <= 0:
        raise ValueError("Минимальная длина ноты должна быть больше нуля")
    if min_duration < 0 or max_gap < 0:
        raise ValueError("Длительность и зазор не могут быть отрицательными")
    try:
        from basic_pitch.inference import predict
    except ImportError as error:
        raise RuntimeError(
            "Не найден basic-pitch. Установите зависимости из requirements.txt в совместимом окружении."
        ) from error
    _, _, events = predict(
        path,
        onset_threshold=onset_threshold,
        frame_threshold=frame_threshold,
        minimum_note_length=minimum_note_length,
        melodia_trick=melodia_trick,
    )
    notes = [Note(int(pitch), float(start), float(end)) for start, end, pitch, *_ in events]
    return select_melody(filter_and_merge(notes, min_duration=min_duration, max_gap=max_gap))
