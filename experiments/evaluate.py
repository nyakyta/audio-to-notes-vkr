"""Оценка onset-only для CSV с колонками start,end,pitch.

Пример: python3 experiments/evaluate.py predicted.csv reference.csv --tolerance 0.05
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path


def load(path: Path):
    with path.open(newline="", encoding="utf-8") as stream:
        return [(float(row["start"]), int(row["pitch"])) for row in csv.DictReader(stream)]


def score(predicted, reference, tolerance: float):
    used = set()
    true_positive = 0
    for start, pitch in predicted:
        options = [(abs(start - target_start), index) for index, (target_start, target_pitch) in enumerate(reference)
                   if index not in used and pitch == target_pitch and abs(start - target_start) <= tolerance]
        if options:
            _, index = min(options)
            used.add(index)
            true_positive += 1
    false_positive = len(predicted) - true_positive
    false_negative = len(reference) - true_positive
    precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 0.0
    recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return true_positive, false_positive, false_negative, precision, recall, f1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("predicted", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("--tolerance", type=float, default=0.05)
    args = parser.parse_args()
    tp, fp, fn, precision, recall, f1 = score(load(args.predicted), load(args.reference), args.tolerance)
    print(f"TP={tp} FP={fp} FN={fn} Precision={precision:.3f} Recall={recall:.3f} F1={f1:.3f}")


if __name__ == "__main__":
    main()
