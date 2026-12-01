"""Button layout definitions returning Result Button grids."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from lapctl.results import Button

if TYPE_CHECKING:
    from lapctl.registry import CommandRegistry


def get_start_buttons() -> list[list[Button]]:
    """Return inline button rows for /start and /help."""
    return [
        [Button(text="🤖 Buka Menu Kontrol", callback_data="/menu")],
    ]


def get_status_buttons() -> list[list[Button]]:
    """Return balanced inline button rows attached to /status output."""
    return [
        [
            Button(text="📸 Screenshot", callback_data="/ss"),
            Button(text="📷 Camera", callback_data="/cam"),
        ],
        [
            Button(text="🔇 Mute", callback_data="/mute"),
            Button(text="🔒 Lock", callback_data="/lock"),
        ],
        [
            Button(text="🔄 Refresh", callback_data="/status"),
            Button(text="🏠 Menu", callback_data="/menu"),
        ],
    ]


def _filter_rows(
    rows: list[list[Button]],
    registry: CommandRegistry | None,
    config: dict[str, Any] | None,
) -> list[list[Button]]:
    if registry is None or config is None:
        return rows
    filtered: list[list[Button]] = []
    for row in rows:
        kept: list[Button] = []
        for btn in row:
            if btn.callback_data is None or btn.callback_data.startswith("/menu"):
                kept.append(btn)
                continue
            cmd = registry.resolve(btn.callback_data.split(maxsplit=1)[0])
            if cmd is not None and registry.is_allowed(cmd, config):
                kept.append(btn)
        if kept:
            filtered.append(kept)
    return filtered


_MENU_SECTIONS: dict[str, tuple[str, list[list[Button]]]] = {
    "sistem": (
        "🖥 *Sistem & Jaringan*",
        [
            [
                Button(text="📊 Status", callback_data="/status"),
                Button(text="🩺 Health", callback_data="/health"),
            ],
            [
                Button(text="⚙️ Proses", callback_data="/ps"),
                Button(text="📜 Logs", callback_data="/logs"),
            ],
            [
                Button(text="📡 Network", callback_data="/network"),
                Button(text="🌍 Public IP", callback_data="/ip"),
            ],
            [Button(text="📍 Lokasi", callback_data="/location")],
        ],
    ),
    "media": (
        "🔊 *Audio & Media*",
        [
            [
                Button(text="🔊 Volume", callback_data="/volume"),
                Button(text="🔇 Mute", callback_data="/mute"),
            ],
            [
                Button(text="⏮️ Prev", callback_data="/prev"),
                Button(text="▶️ Play", callback_data="/play"),
                Button(text="⏭️ Next", callback_data="/next"),
            ],
            [
                Button(text="⏸️ Pause", callback_data="/pause"),
                Button(text="🔔 Beep", callback_data="/beep"),
            ],
            [
                Button(text="📺 YouTube", callback_data="/youtube"),
                Button(text="🗣️ Say TTS", callback_data="/say"),
            ],
        ],
    ),
    "capture": (
        "📷 *Kamera & Layar*",
        [
            [
                Button(text="📸 Screenshot", callback_data="/ss"),
                Button(text="📷 Webcam", callback_data="/cam"),
            ],
            [
                Button(text="🎥 Video Cam", callback_data="/vid"),
                Button(text="🎙️ Rekam Mic", callback_data="/record"),
            ],
            [
                Button(text="🖥 Screen Record", callback_data="/screenrecord"),
                Button(text="💡 Kecerahan", callback_data="/brightness"),
            ],
            [
                Button(text="💬 Notifikasi", callback_data="/notify"),
                Button(text="🖼️ Wallpaper", callback_data="/wallpaper"),
            ],
        ],
    ),
    "files": (
        "📁 *File & Clipboard*",
        [
            [
                Button(text="📂 Browse", callback_data="/ls"),
                Button(text="🔎 Cari File", callback_data="/find"),
            ],
            [
                Button(text="⬇️ Download", callback_data="/download"),
                Button(text="📋 Clipboard", callback_data="/getclip"),
            ],
            [Button(text="⬆️ Upload", callback_data="/upload")],
        ],
    ),
    "power": (
        "⚡ *Daya & Kunci*",
        [
            [
                Button(text="🔒 Lock", callback_data="/lock"),
                Button(text="💤 Suspend", callback_data="/suspend"),
            ],
            [
                Button(text="🔄 Reboot", callback_data="/reboot"),
                Button(text="⏻ Shutdown", callback_data="/shutdown"),
            ],
            [Button(text="📱 Cari HP", callback_data="/carihp")],
        ],
    ),
    "input": (
        "🐚 *Input & Shell*",
        [
            [
                Button(text="🖱 Mouse", callback_data="/mouse"),
                Button(text="⌨️ Keyboard", callback_data="/keyboard"),
            ],
            [Button(text="🐚 Terminal (/cmd)", callback_data="/cmd")],
        ],
    ),
}


def get_menu_content(
    registry: CommandRegistry | None = None,
    config: dict[str, Any] | None = None,
    section: str = "",
) -> tuple[str, list[list[Button]]]:
    """Return (header_text, button_rows) for main menu or a specific category."""
    general = (config or {}).get("general", {})
    device_name = (
        general.get("device_name", "My Laptop") if isinstance(general, dict) else "My Laptop"
    )
    profile = (
        general.get("profile", (config or {}).get("profile", "standar"))
        if isinstance(general, dict)
        else "standar"
    )

    sec = section.strip().lower()
    if sec in _MENU_SECTIONS:
        sec_title, raw_rows = _MENU_SECTIONS[sec]
        rows = _filter_rows(raw_rows, registry, config)
        rows.append([Button(text="⬅️ Kembali ke Menu", callback_data="/menu")])
        return f"🖥 *{device_name}* · {sec_title}", rows

    quick_row = _filter_rows(
        [
            [
                Button(text="📊 Status", callback_data="/status"),
                Button(text="📸 Screenshot", callback_data="/ss"),
                Button(text="🔒 Lock", callback_data="/lock"),
            ]
        ],
        registry,
        config,
    )

    cat_rows: list[list[Button]] = [
        [
            Button(text="🖥 Sistem & Jaringan", callback_data="/menu sistem"),
            Button(text="🔊 Audio & Media", callback_data="/menu media"),
        ],
    ]
    if profile != "aman":
        cat_rows.append(
            [
                Button(text="📷 Kamera & Layar", callback_data="/menu capture"),
                Button(text="📁 File & Clipboard", callback_data="/menu files"),
            ]
        )
    power_row = [Button(text="⚡ Daya & Kunci", callback_data="/menu power")]
    if profile == "lengkap":
        power_row.append(Button(text="🐚 Input & Shell", callback_data="/menu input"))
    cat_rows.append(power_row)

    header = f"🖥 *{device_name}* · Profil: `{profile}`\n\nPilih aksi cepat atau kategori:"
    return header, quick_row + cat_rows


def get_menu_buttons(
    registry: CommandRegistry | None = None,
    config: dict[str, Any] | None = None,
) -> list[list[Button]]:
    """Return main control menu button rows."""
    _, rows = get_menu_content(registry=registry, config=config)
    return rows
