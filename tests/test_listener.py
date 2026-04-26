from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from martin_listener.audio import RollingAudioBuffer
from martin_listener.config import ListenerConfig
from martin_listener.service import ListenerService
from martin_listener.speech import EnergySpeechDetector
from martin_listener.transcription import AsyncTranscriptionWorker, extract_command, normalize_text
from martin_listener.transport import HttpCommandTransport


class FakeSpeechDetector:
    def is_speech(self, frame: bytes, sample_rate: int) -> bool:  # pragma: no cover
        return True


class FakeTranscriber:
    def __init__(self, transcripts: list[str]) -> None:
        self._transcripts = list(transcripts)

    def transcribe(self, audio_bytes: bytes, sample_rate: int) -> str:
        if len(self._transcripts) > 1:
            return self._transcripts.pop(0)
        return self._transcripts[0]


class RecordingTransport:
    def __init__(self) -> None:
        self.commands: list[str] = []

    def send(self, command: str) -> None:
        self.commands.append(command)


class FakeResponse:
    def __init__(self, status: int = 202) -> None:
        self.status = status

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:  # type: ignore[no-untyped-def]
        return None


class ListenerTests(unittest.TestCase):
    def test_rolling_buffer_keeps_latest_audio(self) -> None:
        buffer = RollingAudioBuffer(max_seconds=1.0, bytes_per_second=4)
        buffer.append(b"ab")
        buffer.append(b"cd")
        buffer.append(b"ef")
        self.assertEqual(buffer.snapshot(), b"cdef")

    def test_extract_command_removes_wake_word_before_and_after(self) -> None:
        self.assertEqual(extract_command("martin enciende la luz", ("martin",)), "enciende la luz")
        self.assertEqual(extract_command("enciende la luz martín", ("martin", "martín")), "enciende la luz")
        self.assertEqual(normalize_text("MARTÍN!!!"), "martin")

    def test_service_finalizes_command_after_silence(self) -> None:
        config = ListenerConfig(
            sample_rate=16000,
            frame_duration_ms=20,
            pre_buffer_seconds=1.0,
            post_wake_seconds=1.0,
            silence_timeout_ms=200,
            partial_transcription_interval_ms=100,
            min_partial_transcription_ms=100,
            max_segment_seconds=5.0,
        )
        transport = RecordingTransport()
        service = ListenerService(
            config=config,
            transcriber=FakeTranscriber(["enciende la luz martin", "enciende la luz martin"]),
            transport=transport,
            speech_detector=FakeSpeechDetector(),
        )

        speech_frame = b"\x01\x00" * (config.frame_bytes // 2)
        silence_frame = b"\x00\x00" * (config.frame_bytes // 2)

        service.process_frame(speech_frame, timestamp=0.0, is_speech_override=True)
        service.process_frame(speech_frame, timestamp=0.12, is_speech_override=True)
        event = service.process_frame(silence_frame, timestamp=0.35, is_speech_override=False)

        self.assertIsNotNone(event)
        assert event is not None
        self.assertEqual(event.command, "enciende la luz")
        self.assertEqual(transport.commands, ["enciende la luz"])

    def test_http_transport_builds_expected_payload(self) -> None:
        transport = HttpCommandTransport("http://localhost:8080/api/home/commands")
        request = transport.build_request("enciende la luz")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.full_url, "http://localhost:8080/api/home/commands")
        self.assertEqual(request.data, b'{"command": "enciende la luz"}')

    def test_config_defaults_to_local_only_model_loading(self) -> None:
        with patch.dict("os.environ", {}, clear=True):
            config = ListenerConfig.from_env()
        self.assertTrue(config.local_files_only)
        self.assertIsNone(config.model_path)
        self.assertEqual(config.model_size, "tiny")

    def test_async_transcription_worker_returns_completed_results(self) -> None:
        worker = AsyncTranscriptionWorker(FakeTranscriber(["martin"]))
        self.assertTrue(worker.submit("capture-1", b"abc", 16000))
        for _ in range(100):
            result = worker.pop_result("capture-1")
            if result is not None:
                break
        else:
            self.fail("async transcription worker did not return a result")
        self.assertEqual(result, "martin")
        worker.shutdown()

    def test_energy_speech_detector_uses_rms_threshold(self) -> None:
        detector = EnergySpeechDetector(energy_threshold=100)
        self.assertFalse(detector.is_speech(b"\x00\x00" * 10, 16000))
        self.assertTrue(detector.is_speech((b"\xff\x7f") * 10, 16000))


if __name__ == "__main__":
    unittest.main()
