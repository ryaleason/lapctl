"""Inline keyboard definitions (Fase 1 pure refactor)."""

from __future__ import annotations

from typing import Any


def get_main_keyboard() -> dict[str, Any]:
    """Remove custom reply keyboard so only inline keyboards are used."""
    return {"remove_keyboard": True}


def get_status_inline_keyboard() -> dict[str, Any]:
    """Return inline keyboard attached to /status output."""
    return {
        "inline_keyboard": [
            [
                {"text": "📸 Screenshot", "callback_data": "/ss"},
                {"text": "📷 Camera", "callback_data": "/cam"},
                {"text": "📹 Video Cam", "callback_data": "/vid"},
            ],
            [
                {"text": "📍 Lokasi", "callback_data": "/location"},
                {"text": "📱 Cari HP", "callback_data": "/carihp"},
                {"text": "🔇 Mute", "callback_data": "/mute"},
                {"text": "🔒 Lock", "callback_data": "/lock"},
                {"text": "🔓 Unlock", "callback_data": "/unlock"},
            ],
            [
                {"text": "🔄 Refresh Status", "callback_data": "/status"},
            ],
        ]
    }


def get_menu_inline_keyboard() -> dict[str, Any]:
    """Return full control menu inline keyboard."""
    return {
        "inline_keyboard": [
            [{"text": "🖥 SYSTEM", "callback_data": "/none"}],
            [{"text": "📊 Status", "callback_data": "/status"}, {"text": "🩺 Health", "callback_data": "/health"}],
            [{"text": "⚙️ Processes", "callback_data": "/ps"}, {"text": "📜 Logs", "callback_data": "/logs"}],
            [{"text": "💡 Brightness", "callback_data": "/brightness"}, {"text": "📍 Location", "callback_data": "/location"}],
            [{"text": "🎮 CONTROL & AUDIO", "callback_data": "/none"}],
            [{"text": "🖱 Mouse", "callback_data": "/mouse"}, {"text": "⌨️ Keyboard", "callback_data": "/keyboard"}],
            [{"text": "📋 Clipboard", "callback_data": "/getclip"}, {"text": "🔊 Volume", "callback_data": "/volume"}],
            [{"text": "🔇 Mute", "callback_data": "/mute"}, {"text": "🗣️ Say TTS", "callback_data": "/say"}],
            [{"text": "🎵 MEDIA CONTROLS", "callback_data": "/none"}],
            [
                {"text": "⏮️ Prev", "callback_data": "/prev"},
                {"text": "▶️ Play/Pause", "callback_data": "/play"},
                {"text": "⏭️ Next", "callback_data": "/next"},
            ],
            [
                {"text": "📺 YouTube", "callback_data": "/youtube"},
                {"text": "🔔 Beep", "callback_data": "/beep"},
                {"text": "📱 Cari HP", "callback_data": "/carihp"},
            ],
            [{"text": "📁 FILES & UTILS", "callback_data": "/none"}],
            [{"text": "📂 Browse", "callback_data": "/ls"}, {"text": "🔎 Find", "callback_data": "/find"}],
            [{"text": "⬇️ Download", "callback_data": "/download"}, {"text": "⬆️ Upload", "callback_data": "/upload"}],
            [{"text": "🖼️ Wallpaper", "callback_data": "/wallpaper"}, {"text": "🐚 Terminal", "callback_data": "/cmd"}],
            [{"text": "📷 MEDIA CAPTURE", "callback_data": "/none"}],
            [{"text": "📸 Screenshot", "callback_data": "/ss"}, {"text": "📹 Camera (Foto)", "callback_data": "/cam"}],
            [{"text": "🎥 Cam Video", "callback_data": "/vid"}, {"text": "🎙️ Rec Mic", "callback_data": "/record"}],
            [{"text": "🖥 Screen Record", "callback_data": "/screenrecord"}],
            [{"text": "🌐 NETWORK", "callback_data": "/none"}],
            [{"text": "📡 Network", "callback_data": "/network"}, {"text": "🌍 Public IP", "callback_data": "/ip"}],
            [{"text": "⚡ POWER", "callback_data": "/none"}],
            [
                {"text": "🔒 Lock", "callback_data": "/lock"},
                {"text": "🔓 Unlock", "callback_data": "/unlock"},
                {"text": "💤 Suspend", "callback_data": "/suspend"},
            ],
            [{"text": "🔄 Reboot", "callback_data": "/reboot"}, {"text": "⏻ Shutdown", "callback_data": "/shutdown"}],
        ]
    }


def get_start_inline_keyboard() -> dict[str, Any]:
    """Return inline keyboard attached to /start and /help."""
    return {
        "inline_keyboard": [
            [{"text": "🤖 Menu Kontrol", "callback_data": "/menu"}],
        ]
    }
