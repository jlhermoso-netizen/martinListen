from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class CommandTransport(Protocol):
    def send(self, command: str) -> None:
        ...


@dataclass
class HttpCommandTransport:
    api_url: str
    timeout_seconds: float = 5.0
    logger: logging.Logger | None = None

    def __post_init__(self) -> None:
        self._logger = self.logger or logging.getLogger(__name__)

    def build_request(self, command: str) -> Request:
        payload = json.dumps({"command": command}).encode("utf-8")
        return Request(
            self.api_url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

    def send(self, command: str) -> None:
        request = self.build_request(command)
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                self._logger.info(
                    "http delivery status=%s command=%r",
                    getattr(response, "status", "unknown"),
                    command,
                )
        except HTTPError as exc:
            self._logger.error(
                "http delivery failed status=%s command=%r reason=%s",
                exc.code,
                command,
                exc.reason,
            )
            raise
        except URLError as exc:
            self._logger.error("http delivery failed command=%r reason=%s", command, exc)
            raise
