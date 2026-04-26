from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field

from .audio import RollingAudioBuffer
from .config import ListenerConfig
from .speech import SpeechDetector
from .transcription import (
    AsyncTranscriptionWorker,
    Transcriber,
    extract_command,
    has_wake_word,
    normalize_text,
)
from .transport import CommandTransport


@dataclass
class ActiveCapture:
    capture_id: str
    started_at: float
    audio_parts: list[bytes] = field(default_factory=list)
    last_speech_at: float = 0.0
    last_partial_transcription_at: float = 0.0
    wake_word_detected_at: float | None = None
    last_partial_transcript: str = ""

    @property
    def audio_bytes(self) -> bytes:
        return b"".join(self.audio_parts)

    @property
    def duration_seconds(self) -> float:
        return len(self.audio_bytes)


@dataclass
class CommandEvent:
    transcript: str
    command: str
    detected_at: float
    completed_at: float


class ListenerService:
    def __init__(
        self,
        *,
        config: ListenerConfig,
        transcriber: Transcriber,
        transport: CommandTransport,
        speech_detector: SpeechDetector,
        logger: logging.Logger | None = None,
        clock=time.monotonic,
    ) -> None:
        self.config = config
        self.transcriber = transcriber
        self.transport = transport
        self.speech_detector = speech_detector
        self.logger = logger or logging.getLogger(__name__)
        self._clock = clock
        self._rolling_buffer = RollingAudioBuffer(
            max_seconds=config.pre_buffer_seconds,
            bytes_per_second=config.bytes_per_second,
        )
        self._capture: ActiveCapture | None = None
        self._buffer_full_logged = False
        self._capture_index = 0
        self._async_transcriber = AsyncTranscriptionWorker(
            transcriber=transcriber,
            logger=self.logger,
        )

    def process_frame(
        self,
        frame: bytes,
        *,
        timestamp: float | None = None,
        is_speech_override: bool | None = None,
    ) -> CommandEvent | None:
        now = self._clock() if timestamp is None else timestamp
        is_speech = (
            is_speech_override
            if is_speech_override is not None
            else self.speech_detector.is_speech(frame, self.config.sample_rate)
        )
        self._rolling_buffer.append(frame)
        self._log_buffer_state()
        self._consume_partial_result(now)

        if self._capture is None and is_speech:
            self._capture_index += 1
            self._capture = ActiveCapture(
                capture_id=f"capture-{self._capture_index}",
                started_at=now,
                audio_parts=[self._rolling_buffer.snapshot()],
                last_speech_at=now,
            )
            self.logger.info(
                "speech started capture_started_at=%.3f pre_buffer_bytes=%s",
                now,
                len(self._capture.audio_parts[0]),
            )
            return None

        if self._capture is None:
            return None

        self._capture.audio_parts.append(frame)
        if is_speech:
            self._capture.last_speech_at = now

        self._maybe_check_partial_transcript(now)

        silence_elapsed = now - self._capture.last_speech_at
        if self._capture.wake_word_detected_at is not None:
            wake_elapsed = now - self._capture.wake_word_detected_at
            if silence_elapsed >= self.config.silence_timeout_seconds:
                return self._finalize_capture(now, reason="silence-after-wake")
            if wake_elapsed >= self.config.post_wake_seconds:
                return self._finalize_capture(now, reason="post-wake-timeout")
        elif silence_elapsed >= self.config.silence_timeout_seconds:
            return self._finalize_capture(now, reason="speech-ended")

        if now - self._capture.started_at >= self.config.max_segment_seconds:
            return self._finalize_capture(now, reason="max-segment-timeout")
        return None

    def _maybe_check_partial_transcript(self, now: float) -> None:
        assert self._capture is not None
        capture_age = now - self._capture.started_at
        last_check_age = now - self._capture.last_partial_transcription_at
        if capture_age < self.config.min_partial_transcription_seconds:
            return
        if last_check_age < self.config.partial_transcription_interval_seconds:
            return

        self._capture.last_partial_transcription_at = now
        submitted = self._async_transcriber.submit(
            self._capture.capture_id,
            self._capture.audio_bytes,
            self.config.sample_rate,
        )
        if submitted:
            self.logger.info(
                "queued partial transcription capture_id=%s audio_bytes=%s",
                self._capture.capture_id,
                len(self._capture.audio_bytes),
            )

    def _consume_partial_result(self, now: float) -> None:
        if self._capture is None:
            return
        transcript = self._async_transcriber.pop_result(self._capture.capture_id)
        if transcript is None:
            return
        self._capture.last_partial_transcript = transcript
        normalized = normalize_text(transcript)
        self.logger.info(
            "partial transcript normalized=%r raw=%r",
            normalized,
            transcript,
        )
        if (
            transcript
            and self._capture.wake_word_detected_at is None
            and has_wake_word(transcript, self.config.wake_words)
        ):
            self._capture.wake_word_detected_at = now
            self.logger.info("wake word detected at=%.3f transcript=%r", now, transcript)

    def _finalize_capture(self, now: float, *, reason: str) -> CommandEvent | None:
        assert self._capture is not None
        self._async_transcriber.cancel(self._capture.capture_id)
        transcript = self.transcriber.transcribe(
            self._capture.audio_bytes, self.config.sample_rate
        )
        normalized = normalize_text(transcript)
        self.logger.info(
            "finalizing capture reason=%s transcript=%r normalized=%r",
            reason,
            transcript,
            normalized,
        )
        if not has_wake_word(transcript, self.config.wake_words):
            self.logger.info("discarding capture without wake word")
            self._capture = None
            return None

        command = extract_command(transcript, self.config.wake_words)
        if not command:
            self.logger.info("discarding capture because no command remained after wake removal")
            self._capture = None
            return None

        self.logger.info("command extracted command=%r", command)
        self.transport.send(command)
        event = CommandEvent(
            transcript=transcript,
            command=command,
            detected_at=self._capture.wake_word_detected_at or self._capture.started_at,
            completed_at=now,
        )
        self._capture = None
        return event

    def close(self) -> None:
        self._async_transcriber.shutdown()

    def _log_buffer_state(self) -> None:
        if self._rolling_buffer.is_full() and not self._buffer_full_logged:
            self.logger.info(
                "rolling buffer filled bytes=%s",
                self._rolling_buffer.total_bytes,
            )
            self._buffer_full_logged = True
