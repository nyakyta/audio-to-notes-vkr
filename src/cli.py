"""CLI: python3 -m src.cli INPUT.wav --output-dir outputs/example"""
from __future__ import annotations

import argparse
from pathlib import Path

from .export import write_midi, write_musicxml
from .basic_pitch_backend import (
    DEFAULT_FRAME_THRESHOLD,
    DEFAULT_MELODIA_TRICK,
    DEFAULT_MINIMUM_NOTE_LENGTH,
    DEFAULT_ONSET_THRESHOLD,
    transcribe_with_basic_pitch,
)
from .transcription import transcribe


def main() -> int:
    parser = argparse.ArgumentParser(description="Транскрипция WAV в MIDI и MusicXML")
    parser.add_argument("input", type=Path, help="8- или 16-битный PCM WAV")
    parser.add_argument("--output-dir", type=Path, default=Path("outputs"))
    parser.add_argument(
        "--engine", choices=("baseline", "basic-pitch"), default="basic-pitch",
        help="baseline: встроенный метод; basic-pitch: опциональная нейросетевая модель Spotify",
    )
    parser.add_argument(
        "--onset-threshold", type=float, default=DEFAULT_ONSET_THRESHOLD,
        help="Порог начала ноты для Basic Pitch (по умолчанию: %(default)s)",
    )
    parser.add_argument(
        "--frame-threshold", type=float, default=DEFAULT_FRAME_THRESHOLD,
        help="Порог звучания ноты для Basic Pitch (по умолчанию: %(default)s)",
    )
    parser.add_argument(
        "--minimum-note-length", type=float, default=DEFAULT_MINIMUM_NOTE_LENGTH,
        help="Минимальная длина ноты Basic Pitch в мс (по умолчанию: %(default)s)",
    )
    parser.add_argument(
        "--melodia-trick", action=argparse.BooleanOptionalAction, default=DEFAULT_MELODIA_TRICK,
        help="Включить дополнительный этап Basic Pitch melodia_trick",
    )
    args = parser.parse_args()
    if not args.input.is_file():
        parser.error(f"Файл не найден: {args.input}")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    stem = args.input.stem
    if args.engine == "basic-pitch":
        try:
            notes = transcribe_with_basic_pitch(
                args.input,
                onset_threshold=args.onset_threshold,
                frame_threshold=args.frame_threshold,
                minimum_note_length=args.minimum_note_length,
                melodia_trick=args.melodia_trick,
            )
        except (RuntimeError, ValueError) as error:
            parser.error(str(error))
        write_midi(notes, args.output_dir / f"{stem}.mid")
        write_musicxml(notes, args.output_dir / f"{stem}.musicxml")
        print(f"Basic Pitch после постобработки извлекла нот: {len(notes)}")
        return 0
    notes = transcribe(args.input)
    write_midi(notes, args.output_dir / f"{stem}.mid")
    write_musicxml(notes, args.output_dir / f"{stem}.musicxml")
    print(f"Baseline извлёк нот: {len(notes)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
