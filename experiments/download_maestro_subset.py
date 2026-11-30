"""Загрузка небольшой выборки MAESTRO v3 без скачивания архива целиком.

Скрипт получает центральный каталог ZIP по HTTP Range, затем скачивает только
выбранные WAV и MIDI. По умолчанию выбираются пять наиболее коротких треков из
официального test split. Это удобно для повторяемого демонстрационного запуска.
"""
from __future__ import annotations

import argparse
import csv
import io
import struct
import urllib.request
import zlib
from pathlib import Path


BASE_URL = "https://storage.googleapis.com/magentadata/datasets/maestro/v3.0.0"
ARCHIVE_URL = f"{BASE_URL}/maestro-v3.0.0.zip"
METADATA_URL = f"{BASE_URL}/maestro-v3.0.0.csv"


def fetch(url: str, start: int | None = None, end: int | None = None) -> bytes:
    request = urllib.request.Request(url)
    if start is not None:
        request.add_header("Range", f"bytes={start}-{end}")
    with urllib.request.urlopen(request) as response:
        if start is not None and response.status != 206:
            raise RuntimeError("Сервер не поддержал частичную загрузку ZIP")
        return response.read()


def content_length(url: str) -> int:
    request = urllib.request.Request(url, method="HEAD")
    with urllib.request.urlopen(request) as response:
        return int(response.headers["Content-Length"])


def zip64_directory(url: str) -> tuple[int, int]:
    size = content_length(url)
    tail_start = max(0, size - 131072)
    tail = fetch(url, tail_start, size - 1)
    locator = tail.rfind(b"PK\x06\x07")
    if locator < 0:
        raise RuntimeError("Не найден Zip64 locator")
    zip64_eocd_offset = struct.unpack_from("<Q", tail, locator + 8)[0]
    record = fetch(url, zip64_eocd_offset, zip64_eocd_offset + 55)
    signature, _, _, _, _, _, _, _, directory_size, directory_offset = struct.unpack("<4sQHHIIQQQQ", record)
    if signature != b"PK\x06\x06":
        raise RuntimeError("Некорректная Zip64 EOCD запись")
    return directory_offset, directory_size


def parse_directory(data: bytes) -> dict[str, tuple[int, int, int]]:
    entries: dict[str, tuple[int, int, int]] = {}
    position = 0
    while position < len(data):
        if data[position:position + 4] != b"PK\x01\x02":
            break
        header = struct.unpack_from("<4sHHHHHHIIIHHHHHII", data, position)
        compression, compressed_size, filename_size, extra_size, comment_size, local_offset = header[4], header[8], header[10], header[11], header[12], header[16]
        filename = data[position + 46:position + 46 + filename_size].decode("utf-8")
        extra = data[position + 46 + filename_size:position + 46 + filename_size + extra_size]
        values: list[int] = []
        extra_pos = 0
        while extra_pos + 4 <= len(extra):
            tag, length = struct.unpack_from("<HH", extra, extra_pos)
            if tag == 0x0001:
                values = list(struct.unpack("<" + "Q" * (length // 8), extra[extra_pos + 4:extra_pos + 4 + length]))
                break
            extra_pos += 4 + length
        value_index = 0
        if header[9] == 0xFFFFFFFF:
            value_index += 1  # uncompressed size is not needed here
        if compressed_size == 0xFFFFFFFF:
            compressed_size = values[value_index]
            value_index += 1
        if local_offset == 0xFFFFFFFF:
            local_offset = values[value_index]
        entries[filename] = (local_offset, compressed_size, compression)
        position += 46 + filename_size + extra_size + comment_size
    return entries


def extract_entry(url: str, entry: tuple[int, int, int]) -> bytes:
    local_offset, compressed_size, compression = entry
    header = fetch(url, local_offset, local_offset + 29)
    if header[:4] != b"PK\x03\x04":
        raise RuntimeError("Некорректный local header")
    filename_size, extra_size = struct.unpack_from("<HH", header, 26)
    start = local_offset + 30 + filename_size + extra_size
    data = fetch(url, start, start + compressed_size - 1)
    if compression == 0:
        return data
    if compression == 8:
        return zlib.decompress(data, -zlib.MAX_WBITS)
    raise RuntimeError(f"Неподдерживаемый метод сжатия: {compression}")


def find_entry(entries: dict[str, tuple[int, int, int]], name: str) -> tuple[int, int, int]:
    """Находит файл и при наличии общего каталога в ZIP."""
    if name in entries:
        return entries[name]
    matches = [entry for path, entry in entries.items() if path.endswith("/" + name)]
    if len(matches) == 1:
        return matches[0]
    raise RuntimeError(f"Файл не найден в архиве: {name}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Загрузка пяти треков MAESTRO v3")
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw/maestro-v3"))
    parser.add_argument("--manifest", type=Path, default=Path("experiments/maestro_5.csv"))
    parser.add_argument("--split", choices=("train", "validation", "test"), default="test")
    parser.add_argument("--count", type=int, default=5)
    args = parser.parse_args()
    if args.count < 1:
        parser.error("Количество треков должно быть положительным")
    metadata = list(csv.DictReader(io.StringIO(fetch(METADATA_URL).decode("utf-8"))))
    selected = sorted((row for row in metadata if row["split"] == args.split), key=lambda row: float(row["duration"]))[:args.count]
    if len(selected) != args.count:
        raise RuntimeError("В выбранном split недостаточно треков")
    print("Получение списка файлов из архива MAESTRO...")
    directory_offset, directory_size = zip64_directory(ARCHIVE_URL)
    entries = parse_directory(fetch(ARCHIVE_URL, directory_offset, directory_offset + directory_size - 1))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for index, row in enumerate(selected, 1):
        audio_name, midi_name = row["audio_filename"], row["midi_filename"]
        audio_path = args.output_dir / Path(audio_name).name
        midi_path = args.output_dir / Path(midi_name).name
        if not audio_path.exists():
            print(f"[{index}/{len(selected)}] WAV: {audio_name}")
            audio_path.write_bytes(extract_entry(ARCHIVE_URL, find_entry(entries, audio_name)))
        if not midi_path.exists():
            print(f"[{index}/{len(selected)}] MIDI: {midi_name}")
            midi_path.write_bytes(extract_entry(ARCHIVE_URL, find_entry(entries, midi_name)))
        rows.append({"track_id": f"{args.split}_{index:02d}", "audio_path": str(audio_path.resolve()), "midi_path": str(midi_path.resolve()), "duration_seconds": row["duration"]})
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    with args.manifest.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"Готово: {args.manifest}")


if __name__ == "__main__":
    main()
