from __future__ import annotations

import logging
import re
import unicodedata
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from typing import Protocol, Sequence


WORD_PATTERN = re.compile(r"[^\W_]+", re.UNICODE)


def strip_accents(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    return "".join(char for char in normalized if not unicodedata.combining(char))


def normalize_text(value: str) -> str:
    lowered = strip_accents(value.lower())
    cleaned = re.sub(r"[^\w\s]", " ", lowered, flags=re.UNICODE)
    return " ".join(cleaned.split())


def tokenize_words(value: str) -> list[str]:
    return WORD_PATTERN.findall(value)


def has_wake_word(transcript: str, wake_words: Sequence[str]) -> bool:
    normalized_transcript = normalize_text(transcript)
    normalized_wakes = {normalize_text(word) for word in wake_words}
    return any(token in normalized_wakes for token in normalized_transcript.split())


def extract_command(transcript: str, wake_words: Sequence[str]) -> str | None:
    normalized_wakes = {normalize_text(word) for word in wake_words}
    original_words = tokenize_words(transcript)
    filtered_words = [
        word for word in original_words if normalize_text(word) not in normalized_wakes
    ]
    command = " ".join(filtered_words).strip()
    return command or None


class Transcriber(Protocol):
    def transcribe(self, audio_bytes: bytes, sample_rate: int) -> str:
        ...


class AsyncTranscriptionWorker:
    def __init__(self, transcriber: Transcriber, logger: logging.Logger | None = None) -> None:
        self._transcriber = transcriber
        self._logger = logger or logging.getLogger(__name__)
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="martin-asr")
        self._jobs: dict[str, Future[str]] = {}

    def submit(self, job_id: str, audio_bytes: bytes, sample_rate: int) -> bool:
        if job_id in self._jobs:
            return False
        self._jobs[job_id] = self._executor.submit(
            self._transcriber.transcribe, audio_bytes, sample_rate
        )
        return True

    def pop_result(self, job_id: str) -> str | None:
        future = self._jobs.get(job_id)
        if future is None or not future.done():
            return None
        del self._jobs[job_id]
        return future.result()

    def cancel(self, job_id: str) -> None:
        future = self._jobs.pop(job_id, None)
        if future is not None:
            future.cancel()

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)


@dataclass
class FasterWhisperTranscriber:
    model_size: str
    model_path: str | None = None
    language: str = "es"
    compute_type: str = "int8"
    local_files_only: bool = True

    def __post_init__(self) -> None:
        try:
            import numpy as np  # type: ignore
            from faster_whisper import WhisperModel  # type: ignore
        except ImportError as exc:  # pragma: no cover - exercised in runtime only
            raise RuntimeError(
                "faster-whisper and numpy are required for transcription"
            ) from exc

        self._np = np
        model_ref = self.model_path or self.model_size
        try:
            self._model = WhisperModel(
                model_ref,
                compute_type=self.compute_type,
                local_files_only=self.local_files_only,
            )
        except Exception as exc:  # pragma: no cover - exercised in runtime only
            if self.local_files_only:
                raise RuntimeError(
                    "No local Whisper model is available. Set MARTIN_MODEL_PATH to a local "
                    "model directory or run once with MARTIN_LOCAL_FILES_ONLY=false to "
                    "download the selected model into the cache."
                ) from exc
            raise

    def transcribe(self, audio_bytes: bytes, sample_rate: int) -> str:
        pcm = self._np.frombuffer(audio_bytes, dtype=self._np.int16).astype(
            self._np.float32
        )
        audio = pcm / 32768.0
        segments, _ = self._model.transcribe(
            audio,
            language=self.language,
            beam_size=1,
            vad_filter=False,
            condition_on_previous_text=False,
        )
        return " ".join(segment.text.strip() for segment in segments).strip()
