"""Command registry declaring risk levels, minimum profiles, and capabilities."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from lapctl.core.confirm import ConfirmationManager
from lapctl.drivers.base import BaseDriver
from lapctl.results import CommandOutput

RiskLevel = Literal["R", "C", "S", "P", "X"]
ProfileLevel = Literal["aman", "standar", "lengkap"]

PROFILE_ORDER: dict[ProfileLevel, int] = {
    "aman": 0,
    "standar": 1,
    "lengkap": 2,
}


def get_active_profile(config: dict[str, Any] | None) -> ProfileLevel:
    """Extract the active permission profile from config (default: standar)."""
    if not config:
        return "standar"
    general = config.get("general")
    raw = general.get("profile") if isinstance(general, dict) else None
    if raw is None:
        raw = config.get("profile", "standar")
    if raw in PROFILE_ORDER:
        return raw  # type: ignore[return-value]
    return "standar"


@dataclass
class CommandContext:
    """Structured context passed to a command handler."""

    chat_id: int | str
    command: str
    args: str
    config: dict[str, Any]
    driver: BaseDriver
    owner_id: int = 0
    registry: CommandRegistry | None = None
    confirmations: ConfirmationManager | None = None


CommandHandler = Callable[[CommandContext], CommandOutput]


@dataclass(frozen=True)
class Command:
    """Declaration of a single bot command."""

    name: str
    handler: CommandHandler
    risk: RiskLevel
    min_profile: ProfileLevel
    capabilities: tuple[str, ...] = ()
    aliases: tuple[str, ...] = ()
    description: str = ""
    show_in_commands: bool = True


@dataclass
class CommandRegistry:
    """Stores all registered commands and resolves names/aliases."""

    _commands: list[Command] = field(default_factory=list)
    _by_name: dict[str, Command] = field(default_factory=dict)

    def register(self, command: Command) -> None:
        """Register a command and all of its aliases."""
        self._commands.append(command)
        self._by_name[command.name.lower()] = command
        for alias in command.aliases:
            self._by_name[alias.lower()] = command

    def resolve(self, name: str) -> Command | None:
        """Look up a command by primary name or alias."""
        return self._by_name.get(name.lower())

    def all_commands(self) -> list[Command]:
        """Return all registered commands in registration order."""
        return list(self._commands)

    def is_allowed(self, command: Command, config: dict[str, Any] | None) -> bool:
        """Return True if command is permitted under the active profile."""
        active = get_active_profile(config)
        if command.name == "/cmd" and active != "lengkap":
            return False
        return PROFILE_ORDER[active] >= PROFILE_ORDER[command.min_profile]

    def list_telegram_commands(
        self,
        config: dict[str, Any] | None = None,
    ) -> list[dict[str, str]]:
        """Return command entries formatted for Telegram setMyCommands, filtered by profile."""
        items: list[dict[str, str]] = []
        for cmd in self._commands:
            if not cmd.show_in_commands or not cmd.name.startswith("/"):
                continue
            if config is not None and not self.is_allowed(cmd, config):
                continue
            tg_name = cmd.name.lstrip("/")
            desc = cmd.description or tg_name
            items.append({"command": tg_name, "description": desc[:256]})
        return items
