"""Recording session identity: client, project, and session date."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from vo_takes.config import Settings
from vo_takes.session.layout import (
    SessionContext,
    context_from_settings,
    parse_session_dir,
    session_date_str,
)


@dataclass(frozen=True)
class SessionInfo:
    """Identity of a recording session within the recordings library."""

    client: str
    project: str
    session_date: str

    @classmethod
    def from_settings(cls, settings: Settings) -> SessionInfo:
        session_date = settings.session_date or session_date_str()
        return cls(
            client=settings.client_name,
            project=settings.project_name,
            session_date=session_date,
        )

    @classmethod
    def from_context(cls, context: SessionContext) -> SessionInfo:
        return cls(
            client=context.client,
            project=context.project,
            session_date=context.session_date,
        )

    @classmethod
    def from_session_dir(cls, session_dir: Path, recordings_root: Path) -> SessionInfo | None:
        context = parse_session_dir(session_dir, recordings_root)
        if context is None:
            return None
        return cls.from_context(context)

    def to_context(self, recordings_root: Path) -> SessionContext:
        return SessionContext(
            recordings_root=recordings_root,
            client=self.client,
            project=self.project,
            session_date=self.session_date,
        )


def active_session_info(settings: Settings) -> SessionInfo:
    return SessionInfo.from_settings(settings)


def target_session_date(settings: Settings) -> str:
    """Return the session date folder name for the active session."""
    if settings.session_pinned and settings.session_date:
        return settings.session_date
    return session_date_str()


def begin_today_session(settings: Settings) -> None:
    """Use today's date for a new automatic session."""
    settings.session_date = session_date_str()
    settings.session_pinned = False


def pin_loaded_session(settings: Settings, session_date: str) -> None:
    """Keep a loaded historical session active across restarts."""
    settings.session_date = session_date
    settings.session_pinned = True


def reset_session_identity(settings: Settings) -> None:
    """Clear pinned/historical session state after client or project changes."""
    settings.session_date = None
    settings.session_pinned = False
    settings.last_session_dir = None


def context_for_active_session(settings: Settings) -> SessionContext:
    return context_from_settings(settings, session_date=target_session_date(settings))
