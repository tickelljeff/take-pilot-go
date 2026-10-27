"""Persistent application settings."""

from __future__ import annotations

import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "quick-takes-go"
CONFIG_PATH = CONFIG_DIR / "settings.json"
AUTOSTART_PATH = Path.home() / ".config" / "autostart" / "quick-takes-go.desktop"
DEFAULT_OUTPUT_ROOT = Path.home() / "Recordings" / "vo-quick-takes"
DEFAULT_PROJECT_NAME = "Recording"
DEFAULT_CLIENT_NAME = "Default Client"
SAMPLE_RATE = 48000
BIT_DEPTH = 24
BLOCK_SIZE = 1024
GAIN_OPTIONS_DB = (0, 3, 6, 9, 12)
DEFAULT_INPUT_GAIN_DB = 6
SAMPLE_RATE_OPTIONS = (44100, 48000, 96000)
BIT_DEPTH_OPTIONS = (16, 24)
CHANNEL_OPTIONS = (1, 2)


def normalize_input_gain_db(value: int | float | None) -> int:
    if value is None:
        return DEFAULT_INPUT_GAIN_DB
    try:
        gain_db = int(value)
    except (TypeError, ValueError):
        return DEFAULT_INPUT_GAIN_DB
    if gain_db in GAIN_OPTIONS_DB:
        return gain_db
    return DEFAULT_INPUT_GAIN_DB


def normalize_sample_rate(value: int | float | None) -> int:
    if value is None:
        return SAMPLE_RATE
    try:
        rate = int(value)
    except (TypeError, ValueError):
        return SAMPLE_RATE
    if rate in SAMPLE_RATE_OPTIONS:
        return rate
    return SAMPLE_RATE


def normalize_bit_depth(value: int | float | None) -> int:
    if value is None:
        return BIT_DEPTH
    try:
        depth = int(value)
    except (TypeError, ValueError):
        return BIT_DEPTH
    if depth in BIT_DEPTH_OPTIONS:
        return depth
    return BIT_DEPTH


def normalize_channels(value: int | float | None) -> int:
    if value is None:
        return 1
    try:
        channels = int(value)
    except (TypeError, ValueError):
        return 1
    if channels in CHANNEL_OPTIONS:
        return channels
    return 1


def sanitize_folder_name(value: str | None, default: str) -> str:
    """Sanitize a human-readable folder segment; spaces are preserved."""
    if not value or not value.strip():
        return default
    cleaned = re.sub(r'[<>:"/\\|?*]+', "", value.strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    return cleaned or default


def sanitize_project_name(value: str | None) -> str:
    if not value or not value.strip():
        return DEFAULT_PROJECT_NAME
    cleaned = re.sub(r"[^\w\- ]+", "", value.strip())
    cleaned = re.sub(r"\s+", "_", cleaned).strip("_")
    return cleaned or DEFAULT_PROJECT_NAME


def sanitize_client_name(value: str | None) -> str:
    return sanitize_folder_name(value, DEFAULT_CLIENT_NAME)


def filename_preview(
    project_name: str,
    auto_increment: bool,
    number: int = 1,
) -> str:
    from vo_takes.session.filenames import take_filename

    return take_filename(project_name, number, auto_increment=auto_increment)


@dataclass
class Settings:
    # Audio
    device_index: int | None = None
    recording_channels: int = 1
    sample_rate: int = SAMPLE_RATE
    bit_depth: int = BIT_DEPTH
    input_gain_db: int = DEFAULT_INPUT_GAIN_DB

    # Recording
    output_root: str = str(DEFAULT_OUTPUT_ROOT)
    client_name: str = DEFAULT_CLIENT_NAME
    project_name: str = DEFAULT_PROJECT_NAME
    auto_increment_filenames: bool = True
    max_recording_seconds: int = 0

    # Playback
    playback_device_index: int | None = None

    # General
    launch_on_startup: bool = True
    remember_last_project: bool = True
    open_save_folder_on_exit: bool = True
    confirm_before_overwrite: bool = True
    show_logo_on_startup: bool = True

    # Session state
    session_date: str | None = None
    session_pinned: bool = False
    last_session_dir: str | None = None

    @classmethod
    def load(cls) -> Settings:
        if not CONFIG_PATH.exists():
            return cls()
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            return cls(
                device_index=data.get("device_index"),
                recording_channels=normalize_channels(data.get("recording_channels")),
                sample_rate=normalize_sample_rate(data.get("sample_rate")),
                bit_depth=normalize_bit_depth(data.get("bit_depth")),
                input_gain_db=normalize_input_gain_db(data.get("input_gain_db")),
                output_root=data.get("output_root", str(DEFAULT_OUTPUT_ROOT)),
                client_name=sanitize_client_name(data.get("client_name")),
                project_name=sanitize_folder_name(
                    data.get("project_name"),
                    DEFAULT_PROJECT_NAME,
                ),
                auto_increment_filenames=bool(data.get("auto_increment_filenames", True)),
                max_recording_seconds=max(0, int(data.get("max_recording_seconds", 0) or 0)),
                playback_device_index=data.get("playback_device_index"),
                launch_on_startup=bool(data.get("launch_on_startup", True)),
                remember_last_project=bool(data.get("remember_last_project", True)),
                open_save_folder_on_exit=bool(
                    data.get(
                        "open_save_folder_on_exit",
                        data.get("open_save_folder_on_launch", True),
                    )
                ),
                confirm_before_overwrite=bool(data.get("confirm_before_overwrite", True)),
                show_logo_on_startup=bool(data.get("show_logo_on_startup", True)),
                session_date=data.get("session_date"),
                session_pinned=bool(data.get("session_pinned", False)),
                last_session_dir=data.get("last_session_dir"),
            )
        except (json.JSONDecodeError, OSError, TypeError, ValueError):
            return cls()

    def save(self) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(
            json.dumps(asdict(self), indent=2) + "\n",
            encoding="utf-8",
        )
        self._sync_autostart()

    def preview_filename(self, number: int = 1) -> str:
        return filename_preview(
            self.project_name,
            self.auto_increment_filenames,
            number,
        )

    def _sync_autostart(self) -> None:
        from vo_takes.ui.app_icon import bundled_icon_path

        project_root = Path(__file__).resolve().parents[2]
        python_exec = project_root / ".venv" / "bin" / "python"
        if not python_exec.exists():
            python_exec = Path(sys.executable)

        if self.launch_on_startup:
            AUTOSTART_PATH.parent.mkdir(parents=True, exist_ok=True)
            desktop = (
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=QuickTakes-Go\n"
                "Comment=Minimal record-only VO quick takes recorder\n"
                f"Exec={python_exec} -m vo_takes\n"
                f"Path={project_root}\n"
                f"Icon={bundled_icon_path()}\n"
                "Terminal=false\n"
                "X-GNOME-Autostart-enabled=true\n"
            )
            AUTOSTART_PATH.write_text(desktop, encoding="utf-8")
        elif AUTOSTART_PATH.exists():
            AUTOSTART_PATH.unlink()
