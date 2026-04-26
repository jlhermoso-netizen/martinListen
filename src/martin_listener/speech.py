from __future__ import annotations

import audioop
import logging
from typing import Protocol


class SpeechDetector(Protocol):
    def is_speech(self, frame: bytes, sample_rate: int) -> bool:
        ...


class WebRTCSpeechDetector:
    def __init__(self, aggressiveness: int = 2) -> None:
        try:
            import webrtcvad  # type: ignore
        except ImportError as exc:  # pragma: no cover - exercised in runtime only
            raise RuntimeError(
                "webrtcvad is required for speech detection. Install runtime dependencies "
                "in the active environment with 'pip install -e .' so pkg_resources/setuptools "
                "is available."
            ) from exc
        self._vad = webrtcvad.Vad(aggressiveness)

    def is_speech(self, frame: bytes, sample_rate: int) -> bool:
        return self._vad.is_speech(frame, sample_rate)


class EnergySpeechDetector:
    def __init__(self, energy_threshold: int = 450) -> None:
        self._energy_threshold = energy_threshold

    def is_speech(self, frame: bytes, sample_rate: int) -> bool:
        return audioop.rms(frame, 2) >= self._energy_threshold


def build_speech_detector(
    *,
    aggressiveness: int,
    logger: logging.Logger,
    energy_threshold: int = 450,
) -> SpeechDetector:
    try:
        detector = WebRTCSpeechDetector(aggressiveness)
        logger.info("speech detector=webrtcvad aggressiveness=%s", aggressiveness)
        return detector
    except RuntimeError as exc:
        logger.warning(
            "speech detector fallback=energy threshold=%s reason=%s",
            energy_threshold,
            exc,
        )
        return EnergySpeechDetector(energy_threshold=energy_threshold)
