"""CLI: python3 -m src.cli INPUT.wav --output-dir outputs/example"""
from __future__ import annotations

import argparse
from pathlib import Path

from .export import write_midi, write_musicxml
from .basic_pitch_backend import transcribe_with_basic_pitch
from .transcription import transcribe


def main() -> int:
    parser = argparse.ArgumentParser(description="Транскрипция монофонического PCM WAV в MIDI и MusicXML")
    parser.add_argument("input", type=Path, help="8- или 16-битный PCM WAV")
    parser.add_argument("--output-dir", type=Path, default=Path("outputs"))
    parser.add_argument(
        "--engine", choices=("baseline", "basic-pitch"), default="basic-pitch",
        help="baseline: встроенный метод; basic-pitch: опциональная нейросетевая модель Spotify",
    )
    args = parser.parse_args()
    if not args.input.is_file():
        parser.error(f"Файл не найден: {args.input}")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    stem = args.input.stem
    if args.engine == "basic-pitch":
        try:
            notes = transcribe_with_basic_pitch(args.input)
        except RuntimeError as error:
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
