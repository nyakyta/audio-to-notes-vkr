"""Подбор параметров Basic Pitch на отдельной validation-выборке.

Скрипт запускает нейросетевую часть один раз для каждого файла, после чего
перебирает параметры преобразования вероятностных карт в ноты. Это позволяет
не подбирать параметры на test split и не тратить время на повторный инференс.
"""
from __future__ import annotations

import argparse
import csv
from itertools import product
from pathlib import Path

from experiments.evaluate import score
from experiments.evaluate_maestro import load_manifest, reference_notes, resolve, write_csv
from src.postprocess import filter_and_merge, select_melody
from src.transcription import Note


def float_values(value: str) -> list[float]:
    try:
        values = [float(item) for item in value.split(",")]
    except ValueError as error:
        raise argparse.ArgumentTypeError("Нужен список чисел через запятую") from error
    if not values:
        raise argparse.ArgumentTypeError("Список параметров не может быть пустым")
    return values


def bool_values(value: str) -> list[bool]:
    mapping = {"true": True, "false": False}
    try:
        values = [mapping[item.strip().lower()] for item in value.split(",")]
    except KeyError as error:
        raise argparse.ArgumentTypeError("Допустимы только true и false") from error
    if not values:
        raise argparse.ArgumentTypeError("Список параметров не может быть пустым")
    return values


def events_to_melody(events, min_duration: float, max_gap: float) -> list[Note]:
    notes = [Note(int(pitch), float(start), float(end)) for start, end, pitch, *_ in events]
    return select_melody(filter_and_merge(notes, min_duration=min_duration, max_gap=max_gap))


def main() -> None:
    parser = argparse.ArgumentParser(description="Подбор параметров Basic Pitch на validation-данных")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tolerance", type=float, default=0.05)
    parser.add_argument("--reference-mode", choices=("all", "upper-voice"), default="upper-voice")
    parser.add_argument("--onset-thresholds", type=float_values, default=[0.45, 0.5, 0.55])
    parser.add_argument("--frame-thresholds", type=float_values, default=[0.2, 0.25, 0.3])
    parser.add_argument("--minimum-note-lengths", type=float_values, default=[30.0, 40.0, 50.0, 60.0])
    parser.add_argument("--melodia-options", type=bool_values, default=[False])
    parser.add_argument("--min-duration", type=float, default=0.06)
    parser.add_argument("--max-gap", type=float, default=0.04)
    args = parser.parse_args()
    if args.tolerance <= 0 or args.min_duration < 0 or args.max_gap < 0:
        parser.error("Допуск должен быть положительным; длительность и зазор неотрицательными")
    if any(not 0 < value <= 1 for value in args.onset_thresholds + args.frame_thresholds):
        parser.error("Пороги onset и frame должны быть в диапазоне (0, 1]")
    if any(value <= 0 for value in args.minimum_note_lengths):
        parser.error("Минимальная длина ноты должна быть больше нуля")

    try:
        from basic_pitch.constants import AUDIO_SAMPLE_RATE, FFT_HOP
        from basic_pitch.inference import ICASSP_2022_MODEL_PATH, Model, run_inference
        from basic_pitch.note_creation import model_output_to_notes
    except ImportError as error:
        raise RuntimeError("Не найден basic-pitch. Установите зависимости из requirements.txt.") from error

    rows = load_manifest(args.manifest)
    base = args.manifest.parent
    model = Model(ICASSP_2022_MODEL_PATH)
    examples = []
    for row in rows:
        audio = resolve(base, row["audio_path"])
        midi = resolve(base, row["midi_path"])
        if not audio.is_file() or not midi.is_file():
            raise FileNotFoundError(f"Не найдена пара для {row['track_id']}: {audio}, {midi}")
        print(f"Инференс: {row['track_id']}")
        examples.append((run_inference(audio, model), reference_notes(midi, args.reference_mode)))

    results = []
    for onset, frame, minimum_length, melodia in product(
        args.onset_thresholds,
        args.frame_thresholds,
        args.minimum_note_lengths,
        args.melodia_options,
    ):
        min_note_len = int(round(minimum_length / 1000 * (AUDIO_SAMPLE_RATE / FFT_HOP)))
        predicted, reference = [], []
        for output, reference_notes_for_track in examples:
            _, events = model_output_to_notes(
                output,
                onset_thresh=onset,
                frame_thresh=frame,
                min_note_len=min_note_len,
                multiple_pitch_bends=False,
                melodia_trick=melodia,
            )
            predicted.extend(
                (note.start, note.pitch)
                for note in events_to_melody(events, args.min_duration, args.max_gap)
            )
            reference.extend(reference_notes_for_track)
        tp, fp, fn, precision, recall, f1 = score(predicted, reference, args.tolerance)
        results.append(
            {
                "onset_threshold": f"{onset:.3f}",
                "frame_threshold": f"{frame:.3f}",
                "minimum_note_length_ms": f"{minimum_length:.1f}",
                "melodia_trick": str(melodia).lower(),
                "predicted_notes": len(predicted),
                "reference_notes": len(reference),
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "precision": f"{precision:.6f}",
                "recall": f"{recall:.6f}",
                "f1_onset_only": f"{f1:.6f}",
            }
        )

    results.sort(key=lambda item: float(item["f1_onset_only"]), reverse=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_csv(args.output, results, results[0].keys())
    print("Лучшие варианты:")
    for item in results[:10]:
        print(
            "F1={f1_onset_only}; onset={onset_threshold}; frame={frame_threshold}; "
            "min_len={minimum_note_length_ms} ms; melodia={melodia_trick}".format(**item)
        )


if __name__ == "__main__":
    main()
