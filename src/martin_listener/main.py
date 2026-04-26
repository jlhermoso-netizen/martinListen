from __future__ import annotations

import logging

from .audio import MicrophoneInputStream
from .config import ListenerConfig
from .service import ListenerService
from .speech import build_speech_detector
from .transcription import FasterWhisperTranscriber
from .transport import HttpCommandTransport


def configure_logging(level: str) -> logging.Logger:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    return logging.getLogger("martin_listener")


def main() -> int:
    config = ListenerConfig.from_env()
    logger = configure_logging(config.log_level)
    logger.info("starting martin listener api_url=%s", config.api_url)
    logger.info(
        "loading transcription model source=%s local_only=%s",
        config.model_path or config.model_size,
        config.local_files_only,
    )
    try:
        service = ListenerService(
            config=config,
            transcriber=FasterWhisperTranscriber(
                model_size=config.model_size,
                model_path=config.model_path,
                language=config.language,
                compute_type=config.compute_type,
                local_files_only=config.local_files_only,
            ),
            transport=HttpCommandTransport(
                api_url=config.api_url,
                timeout_seconds=config.http_timeout_seconds,
                logger=logger,
            ),
            speech_detector=build_speech_detector(
                aggressiveness=config.vad_aggressiveness,
                logger=logger,
                energy_threshold=config.energy_threshold,
            ),
            logger=logger,
        )

        with MicrophoneInputStream(
            sample_rate=config.sample_rate,
            channels=config.channels,
            frame_bytes=config.frame_bytes,
            queue_frames=config.microphone_queue_frames,
            logger=logger,
        ) as microphone:
            logger.info("listener ready; waiting for audio")
            for frame in microphone.frames():
                service.process_frame(frame)
    except Exception:
        logger.exception("listener startup failed")
        return 1
    finally:
        if "service" in locals():
            service.close()
    return 0
