"""Постобработка нот для задачи извлечения ведущей мелодии."""
from __future__ import annotations

from typing import Iterable, List

from .transcription import Note


def filter_and_merge(notes: Iterable[Note], min_duration: float = 0.06, max_gap: float = 0.04) -> List[Note]:
    """Удаляет очень короткие ноты и объединяет соседние ноты одной высоты."""
    kept = sorted((note for note in notes if note.end - note.start >= min_duration), key=lambda item: (item.start, item.end, item.pitch))
    result: List[Note] = []
    for note in kept:
        if result and result[-1].pitch == note.pitch and note.start - result[-1].end <= max_gap:
            previous = result[-1]
            result[-1] = Note(previous.pitch, previous.start, max(previous.end, note.end))
        else:
            result.append(note)
    return result


def select_melody(notes: Iterable[Note]) -> List[Note]:
    """Убирает пересечения, оставляя верхний голос как приближение мелодии.

    Правило является инженерным допущением для ВКР и должно быть сохранено в
    отчёте: при одновременных нотах выбирается нота с большей MIDI-высотой.
    """
    result: List[Note] = []
    for note in sorted(notes, key=lambda item: (item.start, -item.pitch, item.end)):
        if not result or note.start >= result[-1].end:
            result.append(note)
            continue
        previous = result[-1]
        if note.pitch > previous.pitch:
            if note.start > previous.start:
                result[-1] = Note(previous.pitch, previous.start, note.start)
                result.append(note)
            else:
                result[-1] = note
    return [note for note in result if note.end > note.start]
