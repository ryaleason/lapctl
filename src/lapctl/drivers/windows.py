"""Windows 10/11 driver implementation using built-in OS tools and PowerShell."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path
from typing import Literal

from lapctl.drivers.base import BaseDriver, NotSupported


def _ps(script: str, timeout: int = 10) -> subprocess.CompletedProcess[str]:
    """Run a PowerShell command without a visible window."""
    return subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True,
        text=True,
        timeout=timeout,
    )


class WindowsDriver(BaseDriver):
    """Driver for Windows 10/11."""

    name = "windows"
    capabilities = frozenset(
        {
            "system_status",
            "system_health",
            "processes",
            "network",
            "network_ip",
            "lock",
            "power",
            "audio_volume",
            "audio_mute",
            "audio_beep",
            "media",
            "brightness",
            "notify",
            "screenshot",
            "files_read",
            "files_write",
            "clipboard_read",
            "clipboard_write",
            "browser",
            "wallpaper",
            "geoip",
            "ntfy",
            "mouse",
            "keyboard",
            "shell",
        }
    )

    @classmethod
    def detect(cls) -> bool:
        """Return True when running on Windows."""
        return sys.platform == "win32" or os.name == "nt"

    def get_battery_state(self) -> tuple[int, bool, bool] | None:
        res = _ps(
            "$b = Get-CimInstance Win32_Battery | Select-Object -First 1; "
            'if ($b) { "$($b.EstimatedChargeRemaining)|$($b.BatteryStatus)" }'
        )
        out = res.stdout.strip()
        if not out or "|" not in out:
            return None
        try:
            cap_str, status_str = out.split("|", 1)
            cap = int(cap_str)
            status = int(status_str)
            # BatteryStatus 1 = Discharging; 2,3,6,7,8,9 = AC / Charging / Full
            is_discharging = status == 1
            is_charging_or_full = status in {2, 3, 6, 7, 8, 9}
            return cap, is_discharging, is_charging_or_full
        except ValueError:
            return None

    def get_system_status(self) -> str:
        lines: list[str] = []
        bat = self.get_battery_state()
        if bat is not None:
            cap, is_discharging, _ = bat
            state = "Discharging" if is_discharging else "Charging/AC"
            lines.append(f"🔋 *Baterai:* {cap}% ({state})")

        res = _ps(
            "$os = Get-CimInstance Win32_OperatingSystem; "
            "$cpu = (Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average; "
            "$tot = [math]::Round($os.TotalVisibleMemorySize / 1MB, 2); "
            "$free = [math]::Round($os.FreePhysicalMemory / 1MB, 2); "
            "$used = [math]::Round($tot - $free, 2); "
            "$pct = if ($tot -gt 0) { [math]::Round(($used / $tot) * 100, 1) } else { 0 }; "
            '"$pct|$used|$tot|$cpu"'
        )
        out = res.stdout.strip()
        if "|" in out:
            parts = out.split("|")
            if len(parts) >= 4:
                lines.append(f"🧠 *RAM Terpakai:* {parts[0]}% ({parts[1]} GB / {parts[2]} GB)")
                lines.append(f"💻 *CPU Load:* {parts[3]}%")
        return "\n".join(lines)

    def get_system_health(self) -> tuple[str, str, float, float, float]:
        res = _ps(
            "$os = Get-CimInstance Win32_OperatingSystem; "
            "$up = (Get-Date) - $os.LastBootUpTime; "
            '"$([int]$up.TotalHours)j $($up.Minutes)m"'
        )
        uptime_str = res.stdout.strip() or "N/A"
        drive = Path.home().anchor or "C:\\"
        total, used, free = shutil.disk_usage(drive)
        disk_used_pct = round((used / total) * 100, 1)
        disk_free_gb = round(free / (1024**3), 1)
        disk_total_gb = round(total / (1024**3), 1)
        return uptime_str, "N/A", disk_used_pct, disk_free_gb, disk_total_gb

    def list_processes(self) -> str:
        res = _ps(
            "Get-Process | Sort-Object CPU -Descending | Select-Object -First 10 Name, Id, CPU, WorkingSet64 | Format-Table -AutoSize | Out-String",
            timeout=10,
        )
        return res.stdout.strip()

    def get_logs(self) -> str:
        raise NotSupported("logs", "Log systemd hanya tersedia di Linux.")

    def get_network_info(self) -> tuple[str, str]:
        ping_out = "RTO / Tidak terhubung internet"
        try:
            res = subprocess.run(
                ["ping", "-n", "1", "8.8.8.8"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            for line in res.stdout.splitlines():
                if "time=" in line.lower() or "time<" in line.lower():
                    ping_out = line.strip()
                    break
        except Exception:
            pass

        iface_res = _ps(
            "Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -ne '127.0.0.1' } | Select-Object InterfaceAlias, IPAddress | Format-Table -AutoSize | Out-String"
        )
        return ping_out, iface_res.stdout.strip()

    def screenshot(self, output_path: str) -> None:
        safe_out = output_path.replace("'", "''")
        script = (
            "Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
            "$b = [System.Windows.Forms.SystemInformation]::VirtualScreen; "
            "$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height; "
            "$g = [System.Drawing.Graphics]::FromImage($bmp); "
            "$g.CopyFromScreen($b.Left, $b.Top, 0, 0, $bmp.Size); "
            f"$bmp.Save('{safe_out}', [System.Drawing.Imaging.ImageFormat]::Png); "
            "$g.Dispose(); $bmp.Dispose()"
        )
        res = _ps(script, timeout=15)
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip() or "Screenshot gagal.")

    def webcam_photo(self, output_path: str) -> None:
        if shutil.which("ffmpeg") is None:
            raise NotSupported(
                "webcam_photo",
                "⚠️ Fitur `/cam` di Windows membutuhkan `ffmpeg` (`winget install Gyan.FFmpeg`).",
            )
        raise NotSupported(
            "webcam_photo",
            "⚠️ Pengambilan webcam otomatis di Windows belum dikonfigurasi (nama device DirectShow bervariasi).",
        )

    def webcam_video(self, output_path: str, duration: int) -> None:
        raise NotSupported(
            "webcam_video",
            "⚠️ Rekam video webcam otomatis belum didukung di driver Windows.",
        )

    def record_audio(self, output_path: str, duration: int) -> None:
        raise NotSupported(
            "mic_record",
            "⚠️ Rekam mikrofon otomatis belum didukung di driver Windows.",
        )

    def screenrecord(self, output_path: str, duration: int) -> None:
        if shutil.which("ffmpeg") is None:
            raise NotSupported(
                "screenrecord",
                "⚠️ Fitur `/screenrecord` di Windows membutuhkan `ffmpeg` (`winget install Gyan.FFmpeg`).",
            )
        subprocess.run(
            [
                "ffmpeg",
                "-f",
                "gdigrab",
                "-framerate",
                "15",
                "-t",
                str(duration),
                "-i",
                "desktop",
                "-vcodec",
                "libx264",
                "-preset",
                "veryfast",
                output_path,
                "-y",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=duration + 15,
        )

    def play_audio_url(self, url: str, loop_count: int = 1) -> None:
        if shutil.which("mpv") is not None:
            args = ["mpv", "--no-video"]
            if loop_count > 1:
                args.append(f"--loop-file={loop_count - 1}")
            args.append(url)
            subprocess.Popen(args)
            return
        raise NotSupported(
            "tts",
            "⚠️ Fitur `/say` di Windows membutuhkan `mpv` (`winget install mpv.net`).",
        )

    def open_url(self, url: str) -> None:
        webbrowser.open(url)

    def lock_screen(self) -> None:
        subprocess.run(["rundll32.exe", "user32.dll,LockWorkStation"], check=True, timeout=5)

    def power_action(self, action: Literal["suspend", "reboot", "shutdown"]) -> None:
        if action == "shutdown":
            subprocess.run(["shutdown", "/s", "/t", "0"], check=True, timeout=10)
        elif action == "reboot":
            subprocess.run(["shutdown", "/r", "/t", "0"], check=True, timeout=10)
        elif action == "suspend":
            subprocess.run(
                ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"],
                check=True,
                timeout=10,
            )

    @staticmethod
    def _send_vk(vk_code: int) -> None:
        script = (
            "Add-Type -TypeDefinition '"
            "using System.Runtime.InteropServices; "
            'public class K { [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, int dwExtraInfo); }\'; '
            f"[K]::keybd_event({vk_code}, 0, 0, 0); [K]::keybd_event({vk_code}, 0, 2, 0)"
        )
        _ps(script, timeout=5)

    def set_volume(self, level: int) -> None:
        raise NotSupported(
            "audio_volume",
            "⚠️ Pengaturan persentase volume langsung belum didukung di Windows; gunakan `/volup`, `/voldown`, atau `/mute`.",
        )

    def set_mute(self, muted: bool) -> None:
        # VK_VOLUME_MUTE = 0xAD (173)
        self._send_vk(0xAD)

    def step_volume(self, delta: str) -> str:
        if "+" in delta:
            self._send_vk(0xAF)  # VK_VOLUME_UP
            return "Naik (+1 step)"
        self._send_vk(0xAE)  # VK_VOLUME_DOWN
        return "Turun (-1 step)"

    def media_control(self, action: Literal["play", "pause", "next", "previous"]) -> None:
        vk_map = {
            "play": 0xB3,
            "pause": 0xB3,
            "next": 0xB0,
            "previous": 0xB1,
        }
        self._send_vk(vk_map[action])

    def play_beep(self, sound_type: str) -> None:
        _ps("[console]::beep(800, 300)", timeout=5)

    def set_brightness(self, level: int) -> None:
        res = _ps(
            f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1, {level})",
            timeout=10,
        )
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip() or "Gagal mengatur kecerahan.")

    def notify(self, title: str, message: str) -> None:
        safe_title = title.replace("'", "''")
        safe_msg = message.replace("'", "''")
        script = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "$n = New-Object System.Windows.Forms.NotifyIcon; "
            "$n.Icon = [System.Drawing.SystemIcons]::Information; "
            "$n.Visible = $true; "
            f"$n.ShowBalloonTip(5000, '{safe_title}', '{safe_msg}', [System.Windows.Forms.ToolTipIcon]::Info)"
        )
        _ps(script, timeout=10)

    def set_wallpaper(self, path: str) -> None:
        safe_path = path.replace("'", "''")
        script = (
            "Add-Type -TypeDefinition '"
            "using System.Runtime.InteropServices; "
            'public class W { [DllImport("user32.dll", CharSet=CharSet.Auto)] public static extern int SystemParametersInfo(int uAction, int uParam, string lpvParam, int fuWinIni); }\'; '
            f"[W]::SystemParametersInfo(20, 0, '{safe_path}', 3)"
        )
        res = _ps(script, timeout=10)
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip() or "Gagal mengganti wallpaper.")

    def get_clipboard(self) -> str:
        res = _ps("Get-Clipboard", timeout=5)
        return res.stdout.rstrip("\r\n")

    def set_clipboard(self, text: str) -> int:
        proc = subprocess.run(["clip"], input=text, text=True, timeout=5)
        return proc.returncode

    def get_cursor_pos(self) -> str:
        res = _ps(
            "Add-Type -AssemblyName System.Windows.Forms; "
            "$p = [System.Windows.Forms.Cursor]::Position; "
            '"$($p.X), $($p.Y)"'
        )
        return res.stdout.strip()

    def move_cursor(self, x: int, y: int) -> None:
        _ps(
            "Add-Type -AssemblyName System.Windows.Forms; "
            f"[System.Windows.Forms.Cursor]::Position = New-Object System.Drawing.Point({x}, {y})"
        )

    def mouse_click(self) -> None:
        script = (
            "Add-Type -TypeDefinition '"
            "using System.Runtime.InteropServices; "
            'public class M { [DllImport("user32.dll")] public static extern void mouse_event(uint dwFlags, uint dx, uint dy, uint dwData, int dwExtraInfo); }\'; '
            "[M]::mouse_event(2, 0, 0, 0, 0); [M]::mouse_event(4, 0, 0, 0, 0)"
        )
        _ps(script, timeout=5)

    def keyboard_type(self, text: str) -> None:
        safe = text.replace("'", "''")
        _ps(
            "Add-Type -AssemblyName System.Windows.Forms; "
            f"[System.Windows.Forms.SendKeys]::SendWait('{safe}')"
        )

    def keyboard_key(self, key: str) -> None:
        safe = key.replace("'", "''")
        _ps(
            "Add-Type -AssemblyName System.Windows.Forms; "
            f"[System.Windows.Forms.SendKeys]::SendWait('{{{safe}}}')"
        )

    def find_files(self, query: str, roots: list[Path]) -> str:
        needle = query.lower()
        matches: list[str] = []
        for root in roots:
            if not root.exists():
                continue
            for dirpath, _, filenames in os.walk(root):
                for name in filenames:
                    if needle in name.lower():
                        matches.append(str(Path(dirpath) / name))
                        if len(matches) >= 15:
                            return "\n".join(matches) + "\n"
        return ("\n".join(matches) + "\n") if matches else ""

    def run_command(self, command: str, timeout: int = 15) -> str:
        argv = shlex.split(command, posix=False)
        if not argv:
            return ""
        try:
            res = subprocess.run(
                argv,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            output = (res.stdout or "") + (res.stderr or "")
            if res.returncode != 0 and not output.strip():
                return f"(exit code {res.returncode})"
            return output
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError(f"Command timed out after {timeout}s") from exc

    def compress_video(self, input_path: str, output_path: str, target_mb: int = 45) -> bool:
        if shutil.which("ffmpeg") is None:
            return False
        try:
            subprocess.run(
                [
                    "ffmpeg",
                    "-i",
                    input_path,
                    "-vcodec",
                    "libx264",
                    "-crf",
                    "28",
                    "-preset",
                    "veryfast",
                    "-acodec",
                    "aac",
                    "-b:a",
                    "96k",
                    "-fs",
                    str(target_mb * 1024 * 1024),
                    output_path,
                    "-y",
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=60,
            )
            return os.path.exists(output_path) and os.path.getsize(output_path) > 0
        except Exception:
            return False
