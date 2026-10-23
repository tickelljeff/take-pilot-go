"""Windows platform services (stub)."""

from __future__ import annotations

from pathlib import Path


class WindowsPlatformServices:
    def config_dir(self) -> Path:
        raise NotImplementedError("Windows support is not implemented yet.")

    def default_recordings_dir(self) -> Path:
        raise NotImplementedError("Windows support is not implemented yet.")

    def open_path(self, path: Path) -> None:
        raise NotImplementedError("Windows support is not implemented yet.")

    def autostart_entry_path(self, app_name: str) -> Path:
        raise NotImplementedError("Windows support is not implemented yet.")

    def install_autostart(
        self,
        app_name: str,
        command: list[str],
        working_dir: Path,
    ) -> None:
        raise NotImplementedError("Windows support is not implemented yet.")

    def remove_autostart(self, app_name: str) -> None:
        raise NotImplementedError("Windows support is not implemented yet.")

    def prefer_native_title_bar(self) -> bool:
        return True

    def default_capture_interface_name(self) -> str | None:
        return None

    def prepare_playback_output(self, device_index: int | None) -> None:
        return None
