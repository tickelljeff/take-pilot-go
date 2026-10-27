"""Client folder helpers under the recordings root."""

from __future__ import annotations

from pathlib import Path

from vo_takes.config import sanitize_client_name


class ClientPathConflictError(Exception):
    """A non-directory file blocks the client folder path."""


def find_client_dir(recordings_root: Path, client_name: str) -> Path | None:
    """Return an existing client directory matching name (case-insensitive on disk)."""
    root = recordings_root.expanduser()
    if not root.is_dir():
        return None

    sanitized = sanitize_client_name(client_name)
    direct = root / sanitized
    if direct.is_dir():
        return direct

    folded = sanitized.casefold()
    for child in root.iterdir():
        if child.is_dir() and child.name.casefold() == folded:
            return child
    return None


def client_path_is_file(recordings_root: Path, client_name: str) -> bool:
    root = recordings_root.expanduser()
    sanitized = sanitize_client_name(client_name)
    path = root / sanitized
    return path.exists() and not path.is_dir()


def create_client_dir(recordings_root: Path, client_name: str) -> Path:
    """Create a new client folder; never overwrites an existing path."""
    root = recordings_root.expanduser()
    sanitized = sanitize_client_name(client_name)

    path = root / sanitized
    if path.exists():
        if path.is_dir():
            return path
        raise ClientPathConflictError(f'"{sanitized}" exists and is not a folder.')

    root.mkdir(parents=True, exist_ok=True)
    path.mkdir(exist_ok=False)
    return path


def is_client_folder_under_root(recordings_root: Path, selected: Path) -> bool:
    """True when selected is a direct child directory of recordings_root."""
    root = recordings_root.expanduser().resolve()
    try:
        relative = selected.resolve().relative_to(root)
    except ValueError:
        return False
    return len(relative.parts) == 1 and selected.is_dir()
