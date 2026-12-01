"""Button layout definitions returning Result Button grids."""

from __future__ import annotations

from lapctl.results import Button


def get_start_buttons() -> list[list[Button]]:
    """Return inline button rows for /start and /help."""
    return [
        [Button(text="🤖 Menu Kontrol", callback_data="/menu")],
    ]


def get_status_buttons() -> list[list[Button]]:
    """Return inline button rows attached to /status output."""
    return [
        [
            Button(text="📸 Screenshot", callback_data="/ss"),
            Button(text="📷 Camera", callback_data="/cam"),
            Button(text="📹 Video Cam", callback_data="/vid"),
        ],
        [
            Button(text="📍 Lokasi", callback_data="/location"),
            Button(text="📱 Cari HP", callback_data="/carihp"),
            Button(text="🔇 Mute", callback_data="/mute"),
            Button(text="🔒 Lock", callback_data="/lock"),
            Button(text="🔓 Unlock", callback_data="/unlock"),
        ],
        [
            Button(text="🔄 Refresh Status", callback_data="/status"),
        ],
    ]


def get_menu_buttons() -> list[list[Button]]:
    """Return full control menu button rows."""
    return [
        [Button(text="🖥 SYSTEM", callback_data="/none")],
        [Button(text="📊 Status", callback_data="/status"), Button(text="🩺 Health", callback_data="/health")],
        [Button(text="⚙️ Processes", callback_data="/ps"), Button(text="📜 Logs", callback_data="/logs")],
        [Button(text="💡 Brightness", callback_data="/brightness"), Button(text="📍 Location", callback_data="/location")],
        [Button(text="🎮 CONTROL & AUDIO", callback_data="/none")],
        [Button(text="🖱 Mouse", callback_data="/mouse"), Button(text="⌨️ Keyboard", callback_data="/keyboard")],
        [Button(text="📋 Clipboard", callback_data="/getclip"), Button(text="🔊 Volume", callback_data="/volume")],
        [Button(text="🔇 Mute", callback_data="/mute"), Button(text="🗣️ Say TTS", callback_data="/say")],
        [Button(text="🎵 MEDIA CONTROLS", callback_data="/none")],
        [
            Button(text="⏮️ Prev", callback_data="/prev"),
            Button(text="▶️ Play/Pause", callback_data="/play"),
            Button(text="⏭️ Next", callback_data="/next"),
        ],
        [
            Button(text="📺 YouTube", callback_data="/youtube"),
            Button(text="🔔 Beep", callback_data="/beep"),
            Button(text="📱 Cari HP", callback_data="/carihp"),
        ],
        [Button(text="📁 FILES & UTILS", callback_data="/none")],
        [Button(text="📂 Browse", callback_data="/ls"), Button(text="🔎 Find", callback_data="/find")],
        [Button(text="⬇️ Download", callback_data="/download"), Button(text="⬆️ Upload", callback_data="/upload")],
        [Button(text="🖼️ Wallpaper", callback_data="/wallpaper"), Button(text="🐚 Terminal", callback_data="/cmd")],
        [Button(text="📷 MEDIA CAPTURE", callback_data="/none")],
        [Button(text="📸 Screenshot", callback_data="/ss"), Button(text="📹 Camera (Foto)", callback_data="/cam")],
        [Button(text="🎥 Cam Video", callback_data="/vid"), Button(text="🎙️ Rec Mic", callback_data="/record")],
        [Button(text="🖥 Screen Record", callback_data="/screenrecord")],
        [Button(text="🌐 NETWORK", callback_data="/none")],
        [Button(text="📡 Network", callback_data="/network"), Button(text="🌍 Public IP", callback_data="/ip")],
        [Button(text="⚡ POWER", callback_data="/none")],
        [
            Button(text="🔒 Lock", callback_data="/lock"),
            Button(text="🔓 Unlock", callback_data="/unlock"),
            Button(text="💤 Suspend", callback_data="/suspend"),
        ],
        [Button(text="🔄 Reboot", callback_data="/reboot"), Button(text="⏻ Shutdown", callback_data="/shutdown")],
    ]
