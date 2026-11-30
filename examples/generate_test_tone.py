"""Создаёт короткий разрешённый синтетический пример A4 → C5 для Quick Start."""
from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

path = Path(__file__).with_name("test_tone.wav")
rate = 44100
sections = [(440.0, 0.5), (0.0, 0.1), (523.251, 0.5)]
samples = []
for frequency, duration in sections:
    for index in range(round(rate * duration)):
        value = 0.0 if frequency == 0 else 0.45 * math.sin(2 * math.pi * frequency * index / rate)
        samples.append(round(value * 32767))
with wave.open(str(path), "wb") as target:
    target.setnchannels(1)
    target.setsampwidth(2)
    target.setframerate(rate)
    target.writeframes(struct.pack("<" + "h" * len(samples), *samples))
print(path)
