"""Извлечение приблизительной ведущей высоты из монофонического WAV.

Алгоритм намеренно простой и воспроизводимый: частота оценивается по расстоянию
между восходящими переходами через ноль. Он пригоден как baseline для чистого
одноголосного сигнала, но не как замена ML-модели для полифонической музыки.
"""
from __future__ import annotations

import math
import struct
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional


@dataclass(frozen=True)
class Note:
    pitch: int
    start: float
    end: float


def frequency_to_midi(frequency: float) -> Optional[int]:
    """Возвращает ближайшую MIDI-высоту либо None для некорректной частоты."""
    if frequency <= 0 or not math.isfinite(frequency):
        return None
    return max(0, min(127, round(69 + 12 * math.log2(frequency / 440.0))))


def read_pcm_wav(path: Path) -> tuple[list[float], int]:
    """Читает 8- или 16-битный PCM WAV и сводит каналы в mono."""
    with wave.open(str(path), "rb") as source:
        channels = source.getnchannels()
        width = source.getsampwidth()
        rate = source.getframerate()
        frames = source.readframes(source.getnframes())
    if channels < 1 or width not in (1, 2):
        raise ValueError("Поддерживается только 8- или 16-битный PCM WAV")
    if width == 1:
        values = [(value - 128) / 128.0 for value in frames]
    else:
        values = [value / 32768.0 for value in struct.unpack("<" + "h" * (len(frames) // 2), frames)]
    mono = [sum(values[index:index + channels]) / channels for index in range(0, len(values), channels)]
    return mono, rate


def estimate_frequency(samples: list[float], sample_rate: int) -> Optional[float]:
    """Оценивает фундаментальную частоту по положительным zero crossing."""
    if not samples:
        return None
    peak = max(abs(value) for value in samples)
    if peak < 0.01:
        return None
    crossings = [index for index in range(1, len(samples)) if samples[index - 1] <= 0 < samples[index]]
    if len(crossings) < 2:
        return None
    periods = [right - left for left, right in zip(crossings, crossings[1:]) if right > left]
    if not periods:
        return None
    period = sum(periods) / len(periods)
    frequency = sample_rate / period
    return frequency if 40 <= frequency <= 2000 else None


def frames_to_notes(frames: Iterable[tuple[float, Optional[int]]], frame_seconds: float) -> List[Note]:
    """Объединяет последовательные равные высоты в ноты, игнорируя тишину."""
    notes: List[Note] = []
    pitch: Optional[int] = None
    started = 0.0
    previous_time = 0.0
    for time, current in frames:
        if current != pitch:
            if pitch is not None:
                notes.append(Note(pitch, started, max(started + frame_seconds, time)))
            pitch = current
            started = time
        previous_time = time
    if pitch is not None:
        notes.append(Note(pitch, started, previous_time + frame_seconds))
    return [note for note in notes if note.end > note.start]


def transcribe(path: Path, frame_seconds: float = 0.05) -> List[Note]:
    samples, rate = read_pcm_wav(path)
    frame_size = max(2, int(rate * frame_seconds))
    frames = []
    for offset in range(0, len(samples), frame_size):
        window = samples[offset:offset + frame_size]
        frequency = estimate_frequency(window, rate)
        frames.append((offset / rate, frequency_to_midi(frequency) if frequency else None))
    return frames_to_notes(frames, frame_size / rate)
