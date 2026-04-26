"""Offline Spanish wake-word listener for the local Martin API."""

from .config import ListenerConfig
from .service import CommandEvent, ListenerService

__all__ = ["CommandEvent", "ListenerConfig", "ListenerService"]
