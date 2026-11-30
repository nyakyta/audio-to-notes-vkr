"""Локальный web-интерфейс ВКР без внешнего web-фреймворка.

Запуск: python3 -m src.web --port 8000
В браузере открыть http://127.0.0.1:8000. Сервер намеренно слушает только localhost.
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import shutil
import tempfile
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .basic_pitch_backend import transcribe_with_basic_pitch
from .export import write_midi, write_musicxml
from .transcription import transcribe

ROOT = Path(__file__).resolve().parents[1]
WEB_ROOT = ROOT / "web"
OUTPUT_ROOT = ROOT / "outputs" / "web"
MAX_UPLOAD_BYTES = 50 * 1024 * 1024


def safe_filename(value: str) -> str:
    name = Path(value).name
    if not name.lower().endswith(".wav") or name in {"", ".wav"}:
        raise ValueError("Допускается только WAV-файл с именем *.wav")
    return name


class Handler(BaseHTTPRequestHandler):
    server_version = "AudioToNotes/1.0"

    def _json(self, status: int, payload: dict) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            return self._json(HTTPStatus.OK, {"status": "ok"})
        if parsed.path == "/":
            data = (WEB_ROOT / "index.html").read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if parsed.path.startswith("/outputs/"):
            relative = Path(parsed.path.removeprefix("/outputs/"))
            candidate = (OUTPUT_ROOT / relative).resolve()
            if OUTPUT_ROOT.resolve() not in candidate.parents or not candidate.is_file():
                return self.send_error(HTTPStatus.NOT_FOUND)
            data = candidate.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mimetypes.guess_type(str(candidate))[0] or "application/octet-stream")
            self.send_header("Content-Disposition", f'attachment; filename="{candidate.name}"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/transcribe":
            return self.send_error(HTTPStatus.NOT_FOUND)
        length = int(self.headers.get("Content-Length", "0"))
        if not 0 < length <= MAX_UPLOAD_BYTES:
            return self._json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "Размер WAV должен быть от 1 байта до 50 МБ"})
        try:
            name = safe_filename(self.headers.get("X-Filename", "audio.wav"))
            engine = parse_qs(urlparse(self.path).query).get("engine", ["basic-pitch"])[0]
            if engine not in {"basic-pitch", "baseline"}:
                raise ValueError("Неизвестный режим обработки")
            payload = self.rfile.read(length)
            job = uuid.uuid4().hex
            OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="audio-to-notes-") as directory:
                input_path = Path(directory) / name
                input_path.write_bytes(payload)
                notes = transcribe_with_basic_pitch(input_path) if engine == "basic-pitch" else transcribe(input_path)
            midi_name, xml_name = f"{job}.mid", f"{job}.musicxml"
            write_midi(notes, OUTPUT_ROOT / midi_name)
            write_musicxml(notes, OUTPUT_ROOT / xml_name)
            return self._json(HTTPStatus.OK, {"notes": len(notes), "midi": f"/outputs/{midi_name}", "musicxml": f"/outputs/{xml_name}"})
        except (ValueError, RuntimeError) as error:
            return self._json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
        except Exception:
            self.log_exception("Ошибка транскрипции")
            return self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Не удалось обработать аудио. Проверьте формат WAV и журнал сервера."})

    def log_exception(self, message: str) -> None:
        self.log_error("%s", message)


def main() -> None:
    parser = argparse.ArgumentParser(description="Локальный web-интерфейс Audio-to-Notes")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Откройте http://127.0.0.1:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
