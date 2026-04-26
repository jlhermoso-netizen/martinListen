from __future__ import annotations

import os
from dataclasses import dataclass, field


def _get_env_float(name: str, default: float) -> float:
    value = os.getenv(name)
    return float(value) if value is not None else default


def _get_env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    return int(value) if value is not None else default


def _get_env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class ListenerConfig:
    sample_rate: int = 16_000
    channels: int = 1
    sample_width_bytes: int = 2
    frame_duration_ms: int = 20
    pre_buffer_seconds: float = 10.0
    post_wake_seconds: float = 10.0
    silence_timeout_ms: int = 1_200
    partial_transcription_interval_ms: int = 1_000
    min_partial_transcription_ms: int = 1_000
    max_segment_seconds: float = 20.0
    microphone_queue_frames: int = 1024
    vad_aggressiveness: int = 2
    energy_threshold: int = 450
    model_size: str = "tiny"
    model_path: str | None = None
    language: str = "es"
    compute_type: str = "int8"
    local_files_only: bool = True
    api_url: str = "http://localhost:8080/api/home/commands"
    http_timeout_seconds: float = 5.0
    wake_words: tuple[str, ...] = field(default_factory=lambda: ("martin", "martín"))
    log_level: str = "INFO"

    def __post_init__(self) -> None:
        if self.sample_rate <= 0:
            raise ValueError("sample_rate must be positive")
        if self.channels != 1:
            raise ValueError("only mono audio is supported")
        if self.frame_duration_ms not in (10, 20, 30):
            raise ValueError("frame_duration_ms must be 10, 20, or 30 for WebRTC VAD")
        if self.pre_buffer_seconds <= 0 or self.post_wake_seconds <= 0:
            raise ValueError("buffer durations must be positive")
        if self.silence_timeout_ms <= 0:
            raise ValueError("silence_timeout_ms must be positive")
        if self.partial_transcription_interval_ms <= 0:
            raise ValueError("partial_transcription_interval_ms must be positive")
        if self.max_segment_seconds < self.pre_buffer_seconds:
            raise ValueError("max_segment_seconds must be at least pre_buffer_seconds")
        if self.microphone_queue_frames <= 0:
            raise ValueError("microphone_queue_frames must be positive")

    @property
    def frame_bytes(self) -> int:
        samples_per_frame = int(self.sample_rate * (self.frame_duration_ms / 1000.0))
        return samples_per_frame * self.sample_width_bytes * self.channels

    @property
    def bytes_per_second(self) -> int:
        return self.sample_rate * self.sample_width_bytes * self.channels

    @property
    def silence_timeout_seconds(self) -> float:
        return self.silence_timeout_ms / 1000.0

    @property
    def partial_transcription_interval_seconds(self) -> float:
        return self.partial_transcription_interval_ms / 1000.0

    @property
    def min_partial_transcription_seconds(self) -> float:
        return self.min_partial_transcription_ms / 1000.0

    @classmethod
    def from_env(cls) -> "ListenerConfig":
        wake_words = tuple(
            item.strip()
            for item in os.getenv("MARTIN_WAKE_WORDS", "martin,martín").split(",")
            if item.strip()
        )
        return cls(
            sample_rate=_get_env_int("MARTIN_SAMPLE_RATE", 16_000),
            frame_duration_ms=_get_env_int("MARTIN_FRAME_DURATION_MS", 20),
            pre_buffer_seconds=_get_env_float("MARTIN_PRE_BUFFER_SECONDS", 10.0),
            post_wake_seconds=_get_env_float("MARTIN_POST_WAKE_SECONDS", 10.0),
            silence_timeout_ms=_get_env_int("MARTIN_SILENCE_TIMEOUT_MS", 1_200),
            partial_transcription_interval_ms=_get_env_int(
                "MARTIN_PARTIAL_TRANSCRIPTION_INTERVAL_MS", 1_000
            ),
            min_partial_transcription_ms=_get_env_int(
                "MARTIN_MIN_PARTIAL_TRANSCRIPTION_MS", 1_000
            ),
            max_segment_seconds=_get_env_float("MARTIN_MAX_SEGMENT_SECONDS", 20.0),
            microphone_queue_frames=_get_env_int("MARTIN_MICROPHONE_QUEUE_FRAMES", 1024),
            vad_aggressiveness=_get_env_int("MARTIN_VAD_AGGRESSIVENESS", 2),
            energy_threshold=_get_env_int("MARTIN_ENERGY_THRESHOLD", 450),
            model_size=os.getenv("MARTIN_MODEL_SIZE", "tiny"),
            model_path=os.getenv("MARTIN_MODEL_PATH"),
            language=os.getenv("MARTIN_LANGUAGE", "es"),
            compute_type=os.getenv("MARTIN_COMPUTE_TYPE", "int8"),
            local_files_only=_get_env_bool("MARTIN_LOCAL_FILES_ONLY", True),
            api_url=os.getenv(
                "MARTIN_API_URL", "http://localhost:8080/api/home/commands"
            ),
            http_timeout_seconds=_get_env_float("MARTIN_HTTP_TIMEOUT_SECONDS", 5.0),
            wake_words=wake_words or ("martin", "martín"),
            log_level=os.getenv("MARTIN_LOG_LEVEL", "INFO").upper(),
        )
