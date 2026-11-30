"""Независимый от внешних библиотек экспорт MIDI и одноголосного MusicXML."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Iterable

from .transcription import Note

TICKS_PER_BEAT = 480
TEMPO_US_PER_BEAT = 500000


def _varlen(value: int) -> bytes:
    result = [value & 0x7F]
    value >>= 7
    while value:
        result.append((value & 0x7F) | 0x80)
        value >>= 7
    return bytes(reversed(result))


def write_midi(notes: Iterable[Note], path: Path) -> None:
    events = []
    for note in notes:
        start = round(note.start * 2 * TICKS_PER_BEAT)
        end = max(start + 1, round(note.end * 2 * TICKS_PER_BEAT))
        events += [(start, 1, bytes([0x90, note.pitch, 96])), (end, 0, bytes([0x80, note.pitch, 0]))]
    events.sort(key=lambda item: (item[0], item[1]))
    track = bytearray(b"\x00\xff\x51\x03" + TEMPO_US_PER_BEAT.to_bytes(3, "big"))
    previous = 0
    for tick, _, message in events:
        track.extend(_varlen(tick - previous))
        track.extend(message)
        previous = tick
    track.extend(b"\x00\xff\x2f\x00")
    header = b"MThd\x00\x00\x00\x06\x00\x00\x00\x01" + TICKS_PER_BEAT.to_bytes(2, "big")
    path.write_bytes(header + b"MTrk" + len(track).to_bytes(4, "big") + track)


def write_musicxml(notes: Iterable[Note], path: Path) -> None:
    score = ET.Element("score-partwise", version="3.1")
    part_list = ET.SubElement(score, "part-list")
    score_part = ET.SubElement(part_list, "score-part", id="P1")
    ET.SubElement(score_part, "part-name").text = "Melody"
    part = ET.SubElement(score, "part", id="P1")
    measure = ET.SubElement(part, "measure", number="1")
    attrs = ET.SubElement(measure, "attributes")
    ET.SubElement(attrs, "divisions").text = "480"
    cursor = 0
    for note in sorted(notes, key=lambda item: item.start):
        start = round(note.start * 2 * TICKS_PER_BEAT)
        if start > cursor:
            rest = ET.SubElement(measure, "note")
            ET.SubElement(rest, "rest")
            ET.SubElement(rest, "duration").text = str(start - cursor)
            ET.SubElement(rest, "type").text = "quarter"
        node = ET.SubElement(measure, "note")
        pitch = ET.SubElement(node, "pitch")
        midi = note.pitch
        names = [("C", 0), ("C", 1), ("D", 0), ("D", 1), ("E", 0), ("F", 0), ("F", 1), ("G", 0), ("G", 1), ("A", 0), ("A", 1), ("B", 0)]
        step, alter = names[midi % 12]
        ET.SubElement(pitch, "step").text = step
        if alter:
            ET.SubElement(pitch, "alter").text = str(alter)
        ET.SubElement(pitch, "octave").text = str(midi // 12 - 1)
        duration = max(1, round((note.end - note.start) * 2 * TICKS_PER_BEAT))
        ET.SubElement(node, "duration").text = str(duration)
        ET.SubElement(node, "type").text = "quarter"
        cursor = max(cursor, start + duration)
    ET.ElementTree(score).write(path, encoding="utf-8", xml_declaration=True)
