"""Recordings folder layout: Root / Client / Project / Session (YYYY-MM-DD)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from vo_takes.config import DEFAULT_CLIENT_NAME, DEFAULT_PROJECT_NAME, Settings, sanitize_folder_name
SESSION_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def session_date_str(when: datetime | None = None) -> str:
    return (when or datetime.now()).strftime("%Y-%m-%d")


@dataclass(frozen=True)
class SessionContext:
    recordings_root: Path
    client: str
    project: str
    session_date: str

    @property
    def session_dir(self) -> Path:
        return (
            self.recordings_root
            / sanitize_folder_name(self.client, DEFAULT_CLIENT_NAME)
            / sanitize_folder_name(self.project, DEFAULT_PROJECT_NAME)
            / self.session_date
        )


def context_from_settings(
    settings: Settings,
    *,
    session_date: str | None = None,
) -> SessionContext:
    return SessionContext(
        recordings_root=Path(settings.output_root).expanduser(),
        client=settings.client_name,
        project=settings.project_name,
        session_date=session_date or session_date_str(),
    )


def ensure_session_dir(context: SessionContext) -> Path:
    session_dir = context.session_dir
    session_dir.mkdir(parents=True, exist_ok=True)
    return session_dir


def is_under_recordings_root(path: Path, recordings_root: Path) -> bool:
    try:
        path.resolve().relative_to(recordings_root.resolve())
        return True
    except ValueError:
        return False


def parse_session_dir(session_dir: Path, recordings_root: Path) -> SessionContext | None:
    """Return context when session_dir is Root/Client/Project/YYYY-MM-DD."""
    try:
        relative = session_dir.resolve().relative_to(recordings_root.resolve())
    except ValueError:
        return None

    parts = relative.parts
    if len(parts) != 3:
        return None
    if not SESSION_DATE_PATTERN.match(parts[2]):
        return None

    return SessionContext(
        recordings_root=recordings_root.resolve(),
        client=parts[0],
        project=parts[1],
        session_date=parts[2],
    )


def infer_recordings_root_from_session(session_dir: Path) -> Path | None:
    """Infer recordings root when loading a session outside the current root."""
    if SESSION_DATE_PATTERN.match(session_dir.name):
        # .../Client/Project/YYYY-MM-DD
        if session_dir.parent.parent.parent.exists():
            return session_dir.parent.parent.parent
    return session_dir.parent
