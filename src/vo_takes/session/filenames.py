"""Take filename generation from project name."""

from __future__ import annotations

import re
from pathlib import Path

from vo_takes.config import sanitize_project_name

TAKE_EXTENSION = ".wav"
TAKE_NUMBER_WIDTH = 3


def sanitize_take_rename(value: str) -> str:
    """Sanitize a user-entered take name and ensure a .wav extension."""
    cleaned = value.strip()
    if cleaned.lower().endswith(TAKE_EXTENSION):
        cleaned = cleaned[: -len(TAKE_EXTENSION)].strip()
    cleaned = re.sub(r'[<>:"/\\|?*]+', "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    if not cleaned:
        raise ValueError("Take name cannot be empty.")
    return f"{cleaned}{TAKE_EXTENSION}"


def project_to_filename_prefix(project_name: str) -> str:
    """Convert a project display name to a filesystem-safe filename prefix."""
    return sanitize_project_name(project_name)


def take_filename(project_name: str, number: int, *, auto_increment: bool = True) -> str:
    """Build the next take filename for a project."""
    prefix = project_to_filename_prefix(project_name)
    if auto_increment:
        return f"{prefix}_{number:0{TAKE_NUMBER_WIDTH}d}{TAKE_EXTENSION}"
    return f"{prefix}{TAKE_EXTENSION}"


def take_filename_pattern(project_name: str, *, auto_increment: bool = True) -> re.Pattern[str]:
    prefix = re.escape(project_to_filename_prefix(project_name))
    if auto_increment:
        return re.compile(
            rf"^{prefix}_(\d{{{TAKE_NUMBER_WIDTH}}})\.wav$",
            re.IGNORECASE,
        )
    return re.compile(rf"^{prefix}\.wav$", re.IGNORECASE)


def parse_take_number(filename: str, project_name: str, *, auto_increment: bool = True) -> int | None:
    match = take_filename_pattern(project_name, auto_increment=auto_increment).match(filename)
    if not match or not match.groups():
        return None
    return int(match.group(1))


def next_take_number(
    session_dir: Path,
    project_name: str,
    *,
    auto_increment: bool = True,
) -> int:
    """Return the next available take number for the project within a session."""
    if not auto_increment:
        return 1

    highest = 0
    pattern = take_filename_pattern(project_name, auto_increment=True)
    for path in session_dir.glob(f"*{TAKE_EXTENSION}"):
        match = pattern.match(path.name)
        if match and match.groups():
            highest = max(highest, int(match.group(1)))
    return highest + 1
