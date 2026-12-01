"""Structured result types returned by core command handlers."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Button:
    """An inline button with either callback_data or an external url."""

    text: str
    callback_data: str | None = None
    url: str | None = None


@dataclass(frozen=True)
class Text:
    """Plain or Markdown text message."""

    text: str
    parse_mode: str = "Markdown"


@dataclass(frozen=True)
class Buttons:
    """Text message with an inline button grid."""

    text: str
    rows: list[list[Button]] = field(default_factory=list)
    parse_mode: str = "Markdown"


@dataclass(frozen=True)
class Image:
    """Image file to send."""

    path: str
    caption: str | None = None
    cleanup: bool = False


@dataclass(frozen=True)
class Video:
    """Video file to send."""

    path: str
    caption: str | None = None
    cleanup: bool = False


@dataclass(frozen=True)
class Audio:
    """Voice/audio file to send."""

    path: str
    caption: str | None = None
    cleanup: bool = False


@dataclass(frozen=True)
class File:
    """Document file to send."""

    path: str
    caption: str | None = None
    cleanup: bool = False


@dataclass(frozen=True)
class Location:
    """Geographic coordinates to send."""

    latitude: float
    longitude: float


@dataclass(frozen=True)
class DeleteMessage:
    """Instruction to delete a previous message by ID."""

    message_id: int


Result = Text | Buttons | Image | Video | Audio | File | Location | DeleteMessage
CommandOutput = Result | list[Result] | None
