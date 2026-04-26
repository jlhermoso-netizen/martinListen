from __future__ import annotations

import logging
import queue
from collections import deque
from typing import Deque, Iterator, Optional


class RollingAudioBuffer:
    def __init__(self, *, max_seconds: float, bytes_per_second: int) -> None:
        self._max_bytes = max(1, int(max_seconds * bytes_per_second))
        self._chunks: Deque[bytes] = deque()
        self._total_bytes = 0

    def append(self, chunk: bytes) -> None:
        if not chunk:
            return
        self._chunks.append(chunk)
        self._total_bytes += len(chunk)
        while self._total_bytes > self._max_bytes and self._chunks:
            removed = self._chunks.popleft()
            self._total_bytes -= len(removed)

    def snapshot(self) -> bytes:
        return b"".join(self._chunks)

    @property
    def total_bytes(self) -> int:
        return self._total_bytes

    def is_full(self) -> bool:
        return self._total_bytes >= self._max_bytes


class MicrophoneInputStream:
    def __init__(
        self,
        *,
        sample_rate: int,
        channels: int,
        frame_bytes: int,
        queue_frames: int = 1024,
        logger: Optional[logging.Logger] = None,
        device: Optional[int] = None,
    ) -> None:
        self._sample_rate = sample_rate
        self._channels = channels
        self._frame_bytes = frame_bytes
        self._device = device
        self._logger = logger or logging.getLogger(__name__)
        self._queue: "queue.Queue[bytes]" = queue.Queue(maxsize=queue_frames)
        self._stream = None
        self._drop_count = 0

    def __enter__(self) -> "MicrophoneInputStream":
        try:
            import sounddevice  # type: ignore
        except ImportError as exc:  # pragma: no cover - exercised in runtime only
            raise RuntimeError(
                "sounddevice is required to capture microphone audio"
            ) from exc

        def callback(indata, frames, time_info, status) -> None:  # type: ignore[no-untyped-def]
            if status:
                self._logger.warning("microphone status=%s", status)
            payload = bytes(indata)
            if not payload:
                return
            try:
                self._queue.put_nowait(payload)
            except queue.Full:
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    pass
                else:
                    self._drop_count += 1
                try:
                    self._queue.put_nowait(payload)
                except queue.Full:
                    self._drop_count += 1
                if self._drop_count == 1 or self._drop_count % 25 == 0:
                    self._logger.warning(
                        "microphone queue saturated; dropped_frames=%s",
                        self._drop_count,
                    )

        self._stream = sounddevice.RawInputStream(
            samplerate=self._sample_rate,
            blocksize=self._frame_bytes // 2,
            channels=self._channels,
            dtype="int16",
            callback=callback,
            device=self._device,
        )
        self._stream.start()
        self._logger.info(
            "microphone stream started sample_rate=%s channels=%s frame_bytes=%s",
            self._sample_rate,
            self._channels,
            self._frame_bytes,
        )
        return self

    def __exit__(self, exc_type, exc, tb) -> None:  # type: ignore[no-untyped-def]
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._logger.info("microphone stream stopped")

    def frames(self) -> Iterator[bytes]:
        while True:
            yield self._queue.get()
