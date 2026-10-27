"""Linux platform services."""

from __future__ import annotations

import subprocess
from pathlib import Path

from vo_takes.core.constants import APP_NAME


class LinuxPlatformServices:
    def config_dir(self) -> Path:
        return Path.home() / ".config" / "quick-takes-go"

    def default_recordings_dir(self) -> Path:
        return Path.home() / "Documents" / "OneClick Recordings"

    def open_path(self, path: Path) -> None:
        subprocess.Popen(["xdg-open", str(path)])

    def autostart_entry_path(self, app_name: str) -> Path:
        return Path.home() / ".config" / "autostart" / f"{app_name}.desktop"

    def install_autostart(
        self,
        app_name: str,
        command: list[str],
        working_dir: Path,
    ) -> None:
        entry_path = self.autostart_entry_path(app_name)
        entry_path.parent.mkdir(parents=True, exist_ok=True)
        exec_line = " ".join(_shell_quote(part) for part in command)
        desktop = (
            "[Desktop Entry]\n"
            "Type=Application\n"
            f"Name={APP_NAME}\n"
            "Comment=Minimal recorder for voice-over quick takes\n"
            f"Exec={exec_line}\n"
            f"Path={working_dir}\n"
            "Icon=audio-input-microphone\n"
            "Terminal=false\n"
            "X-GNOME-Autostart-enabled=true\n"
        )
        entry_path.write_text(desktop, encoding="utf-8")

    def remove_autostart(self, app_name: str) -> None:
        entry_path = self.autostart_entry_path(app_name)
        if entry_path.exists():
            entry_path.unlink()

    def prefer_native_title_bar(self) -> bool:
        return False

    def default_capture_interface_name(self) -> str | None:
        try:
            result = subprocess.run(
                ["pactl", "get-default-source"],
                check=False,
                capture_output=True,
                text=True,
            )
        except OSError:
            return None
        if result.returncode != 0:
            return None
        return result.stdout.strip() or None

    def prepare_playback_output(self, device_index: int | None) -> None:
        device_name = _device_name(device_index)
        if device_name is None:
            return

        lowered = device_name.lower()
        if not any(token in lowered for token in ("scarlett", "focusrite", "usb audio")):
            capture_name = self.default_capture_interface_name() or ""
            if not any(token in capture_name.lower() for token in ("scarlett", "focusrite")):
                return

        card_name = _find_focusrite_card_name()
        if card_name is None:
            return

        _set_card_profile(card_name, "output:analog-stereo+input:analog-surround-40")
        sink_name = _find_analog_sink_name(card_name)
        if sink_name is not None:
            subprocess.run(
                ["pactl", "set-default-sink", sink_name],
                check=False,
                capture_output=True,
                text=True,
            )


def _device_name(device_index: int | None) -> str | None:
    if device_index is None:
        return None
    try:
        import sounddevice as sd

        return str(sd.query_devices(device_index)["name"])
    except Exception:
        return None


def _find_focusrite_card_name() -> str | None:
    try:
        result = subprocess.run(
            ["pactl", "list", "cards"],
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError:
        return None
    if result.returncode != 0:
        return None

    for line in result.stdout.splitlines():
        stripped = line.strip()
        if stripped.startswith("Name:"):
            name = stripped.split(":", 1)[1].strip()
            if "focusrite" in name.lower() or "scarlett" in name.lower():
                return name
    return None


def _set_card_profile(card_name: str, profile: str) -> None:
    subprocess.run(
        ["pactl", "set-card-profile", card_name, profile],
        check=False,
        capture_output=True,
        text=True,
    )


def _find_analog_sink_name(card_name: str) -> str | None:
    try:
        result = subprocess.run(
            ["pactl", "list", "sinks"],
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError:
        return None
    if result.returncode != 0:
        return None

    current_name: str | None = None
    for line in result.stdout.splitlines():
        stripped = line.strip()
        if stripped.startswith("Name:"):
            current_name = stripped.split(":", 1)[1].strip()
            continue
        if (
            current_name
            and "focusrite" in current_name.lower()
            and "analog-stereo" in current_name
            and "iec958" not in current_name
            and stripped.startswith("Description:")
        ):
            return current_name
    return None


def _shell_quote(value: str) -> str:
    if not value:
        return "''"
    if all(ch not in " \t\n'\"\\$&|;<>(){}[]*?#" for ch in value):
        return value
    return "'" + value.replace("'", "'\"'\"'") + "'"
