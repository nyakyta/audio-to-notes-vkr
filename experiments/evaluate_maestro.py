"""Повторная оценка Basic Pitch на списке пар WAV и MIDI."""
from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path

import pretty_midi

from experiments.evaluate import score
from src.basic_pitch_backend import (
    DEFAULT_FRAME_THRESHOLD,
    DEFAULT_MELODIA_TRICK,
    DEFAULT_MINIMUM_NOTE_LENGTH,
    DEFAULT_ONSET_THRESHOLD,
    transcribe_with_basic_pitch,
)
from src.postprocess import select_melody
from src.transcription import Note


def resolve(base: Path, value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else (base / path).resolve()


def reference_notes(path: Path, mode: str):
    midi = pretty_midi.PrettyMIDI(str(path))
    notes = [
        Note(note.pitch, note.start, note.end)
        for instrument in midi.instruments
        for note in instrument.notes
    ]
    if mode == "upper-voice":
        notes = select_melody(notes)
    return [(note.start, note.pitch) for note in notes]


def load_manifest(path: Path):
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    required = {"track_id", "audio_path", "midi_path"}
    if not rows or not required.issubset(rows[0]):
        raise ValueError("В manifest нужны колонки track_id,audio_path,midi_path")
    return rows


def write_csv(path: Path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Оценка Basic Pitch на WAV/MIDI парах")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--tolerance", type=float, default=0.05, help="Допуск onset в секундах")
    parser.add_argument(
        "--reference-mode", choices=("all", "upper-voice"), default="all",
        help="all: все ноты MIDI; upper-voice: верхний голос как proxy-эталон мелодии",
    )
    parser.add_argument("--onset-threshold", type=float, default=DEFAULT_ONSET_THRESHOLD)
    parser.add_argument("--frame-threshold", type=float, default=DEFAULT_FRAME_THRESHOLD)
    parser.add_argument("--minimum-note-length", type=float, default=DEFAULT_MINIMUM_NOTE_LENGTH)
    parser.add_argument(
        "--melodia-trick", action=argparse.BooleanOptionalAction, default=DEFAULT_MELODIA_TRICK,
        help="Включить дополнительный этап Basic Pitch melodia_trick",
    )
    args = parser.parse_args()
    if args.tolerance <= 0:
        parser.error("Допуск должен быть больше нуля")
    rows = load_manifest(args.manifest)
    base = args.manifest.parent
    results = []
    all_predicted, all_reference = [], []
    for row in rows:
        audio = resolve(base, row["audio_path"])
        midi = resolve(base, row["midi_path"])
        if not audio.is_file() or not midi.is_file():
            raise FileNotFoundError(f"Не найдена пара для {row['track_id']}: {audio}, {midi}")
        started = time.perf_counter()
        notes = transcribe_with_basic_pitch(
            audio,
            onset_threshold=args.onset_threshold,
            frame_threshold=args.frame_threshold,
            minimum_note_length=args.minimum_note_length,
            melodia_trick=args.melodia_trick,
        )
        elapsed = time.perf_counter() - started
        predicted = [(note.start, note.pitch) for note in notes]
        reference = reference_notes(midi, args.reference_mode)
        tp, fp, fn, precision, recall, f1 = score(predicted, reference, args.tolerance)
        results.append({"track_id": row["track_id"], "predicted_notes": len(predicted), "reference_notes": len(reference), "tp": tp, "fp": fp, "fn": fn, "precision": f"{precision:.6f}", "recall": f"{recall:.6f}", "f1_onset_only": f"{f1:.6f}", "inference_seconds": f"{elapsed:.3f}"})
        all_predicted.extend(predicted)
        all_reference.extend(reference)
        print(f"{row['track_id']}: F1={f1:.3f}, время={elapsed:.2f} с")
    tp, fp, fn, precision, recall, f1 = score(all_predicted, all_reference, args.tolerance)
    mean_time = sum(float(item["inference_seconds"]) for item in results) / len(results)
    summary = [{"tracks": len(results), "reference_mode": args.reference_mode, "tolerance_seconds": args.tolerance, "onset_threshold": args.onset_threshold, "frame_threshold": args.frame_threshold, "minimum_note_length_ms": args.minimum_note_length, "melodia_trick": args.melodia_trick, "tp": tp, "fp": fp, "fn": fn, "precision": f"{precision:.6f}", "recall": f"{recall:.6f}", "f1_onset_only": f"{f1:.6f}", "mean_inference_seconds": f"{mean_time:.3f}"}]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(args.output_dir / "per_track.csv", results, results[0].keys())
    write_csv(args.output_dir / "summary.csv", summary, summary[0].keys())
    print(f"Сводка сохранена: {args.output_dir / 'summary.csv'}")


if __name__ == "__main__":
    main()
