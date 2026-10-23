"""Platform service interface."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol


class PlatformServices(Protocol):
    def config_dir(self) -> Path: ...

    def default_recordings_dir(self) -> Path: ...

    def open_path(self, path: Path) -> None: ...

    def autostart_entry_path(self, app_name: str) -> Path: ...

    def install_autostart(
        self,
        app_name: str,
        command: list[str],
        working_dir: Path,
    ) -> None: ...

    def remove_autostart(self, app_name: str) -> None: ...

    def prefer_native_title_bar(self) -> bool: ...

    def default_capture_interface_name(self) -> str | None: ...

    def prepare_playback_output(self, device_index: int | None) -> None: ...
