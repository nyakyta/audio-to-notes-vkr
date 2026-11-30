import tempfile
import unittest
from pathlib import Path

from src.basic_pitch_backend import transcribe_with_basic_pitch
from src.export import write_midi
from src.postprocess import filter_and_merge, select_melody
from src.web import safe_filename
from src.transcription import Note, frames_to_notes, frequency_to_midi


class TranscriptionTests(unittest.TestCase):
    def test_frequency_to_midi(self):
        self.assertEqual(frequency_to_midi(440.0), 69)
        self.assertEqual(frequency_to_midi(523.251), 72)
        self.assertIsNone(frequency_to_midi(0))

    def test_frames_are_merged(self):
        notes = frames_to_notes([(0.0, 69), (0.05, 69), (0.10, None), (0.15, 72)], 0.05)
        self.assertEqual([(note.pitch, note.start, note.end) for note in notes], [(69, 0.0, 0.1), (72, 0.15, 0.2)])

    def test_midi_has_standard_header(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "result.mid"
            write_midi([Note(69, 0.0, 0.5)], path)
            self.assertTrue(path.read_bytes().startswith(b"MThd"))

    def test_postprocessing_merges_and_selects_top_voice(self):
        merged = filter_and_merge([Note(60, 0.0, 0.10), Note(60, 0.12, 0.25), Note(67, 0.12, 0.30)])
        melody = select_melody(merged)
        self.assertEqual(melody[-1].pitch, 67)

    def test_basic_pitch_rejects_invalid_threshold(self):
        with self.assertRaises(ValueError):
            transcribe_with_basic_pitch(Path("unused.wav"), onset_threshold=0)

    def test_upload_name_is_limited_to_wav(self):
        self.assertEqual(safe_filename("../../melody.wav"), "melody.wav")
        with self.assertRaises(ValueError):
            safe_filename("malware.exe")
