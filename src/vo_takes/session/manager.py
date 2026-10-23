"""Session folder management and take persistence."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf

from vo_takes.config import Settings
from vo_takes.session.filenames import (
    next_take_number,
    parse_take_number,
    project_to_filename_prefix,
    take_filename,
)
from vo_takes.session.info import (
    SessionInfo,
    active_session_info,
    begin_today_session,
    context_for_active_session,
    pin_loaded_session,
    reset_session_identity,
    target_session_date,
)
from vo_takes.session.layout import (
    ensure_session_dir,
    infer_recordings_root_from_session,
    is_under_recordings_root,
    parse_session_dir,
    session_date_str,
)


@dataclass(frozen=True)
class Take:
    path: Path
    name: str
    number: int | None = None

    @property
    def duration_seconds(self) -> float:
        try:
            info = sf.info(self.path)
            return info.duration
        except RuntimeError:
            return 0.0


class SessionManager:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.recordings_root = Path(settings.output_root).expanduser()
        self.recordings_root.mkdir(parents=True, exist_ok=True)
        self._prepare_active_session_date()
        self.session_dir = self._resolve_session_dir()
        self._next_number = self._scan_next_number()

    @property
    def session_path(self) -> Path:
        return self.session_dir

    @property
    def client_path(self) -> Path:
        """Recordings root / Client (parent of project folder)."""
        return self.session_dir.parent.parent

    @property
    def output_root(self) -> Path:
        """Alias for the recordings root folder (backward compatibility)."""
        return self.recordings_root

    @property
    def session_info(self) -> SessionInfo:
        return active_session_info(self.settings)

    @property
    def filename_prefix(self) -> str:
        return project_to_filename_prefix(self.settings.project_name)

    def _prepare_active_session_date(self) -> None:
        today = session_date_str()
        if self.settings.session_pinned:
            if not self.settings.session_date:
                self.settings.session_date = today
            return

        if self.settings.session_date != today:
            begin_today_session(self.settings)

    def _resolve_session_dir(self) -> Path:
        context = context_for_active_session(self.settings)
        expected_dir = context.session_dir

        if self.settings.remember_last_project and self.settings.last_session_dir:
            existing = Path(self.settings.last_session_dir).expanduser()
            if (
                existing.is_dir()
                and is_under_recordings_root(existing, self.recordings_root)
                and existing.resolve() == expected_dir.resolve()
            ):
                self._sync_context_from_session_dir(existing)
                return existing

        session_dir = ensure_session_dir(context)
        self.settings.session_date = target_session_date(self.settings)
        self.settings.last_session_dir = str(session_dir)
        self.settings.save()
        return session_dir

    def _sync_context_from_session_dir(self, session_dir: Path) -> None:
        info = SessionInfo.from_session_dir(session_dir, self.recordings_root)
        if info is None:
            return
        self.settings.client_name = info.client
        self.settings.project_name = info.project
        pin_loaded_session(self.settings, info.session_date)

    def load_session(self, session_dir: Path) -> int:
        folder = session_dir.expanduser().resolve()
        if not folder.is_dir():
            raise ValueError("Session folder does not exist.")

        wav_count = len(list(folder.glob("*.wav")))
        if wav_count == 0:
            raise ValueError("No takes found in this folder.")

        if is_under_recordings_root(folder, self.recordings_root):
            pass
        else:
            inferred_root = infer_recordings_root_from_session(folder)
            self.recordings_root = inferred_root.resolve()
            self.settings.output_root = str(self.recordings_root)

        info = SessionInfo.from_session_dir(folder, self.recordings_root)
        if info is not None:
            self.settings.client_name = info.client
            self.settings.project_name = info.project
            pin_loaded_session(self.settings, info.session_date)
        elif session_date_str() == folder.name:
            pin_loaded_session(self.settings, folder.name)

        self.session_dir = folder
        self._next_number = self._scan_next_number()
        self.settings.last_session_dir = str(folder)
        self.settings.save()
        return wav_count

    def reset_session(self) -> None:
        reset_session_identity(self.settings)
        begin_today_session(self.settings)
        self.session_dir = self._resolve_session_dir()
        self._next_number = self._scan_next_number()

    def resume_or_create(self) -> None:
        self.recordings_root = Path(self.settings.output_root).expanduser()
        self.recordings_root.mkdir(parents=True, exist_ok=True)
        self._prepare_active_session_date()
        self.session_dir = self._resolve_session_dir()
        self._next_number = self._scan_next_number()
        self.settings.last_session_dir = str(self.session_dir)
        self.settings.save()

    def _scan_next_number(self) -> int:
        return next_take_number(
            self.session_dir,
            self.settings.project_name,
            auto_increment=self.settings.auto_increment_filenames,
        )

    def next_save_path(self) -> Path:
        filename = take_filename(
            self.settings.project_name,
            self._next_number,
            auto_increment=self.settings.auto_increment_filenames,
        )
        return self.session_dir / filename

    def save_take(
        self,
        audio: np.ndarray,
        sample_rate: int,
        bit_depth: int,
        overwrite: bool = False,
    ) -> Take:
        if audio.size == 0:
            raise ValueError("Cannot save an empty recording.")

        path = self.next_save_path()
        if path.exists() and not overwrite:
            raise FileExistsError(str(path))

        subtype = "PCM_24" if bit_depth == 24 else "PCM_16"
        if audio.ndim == 1:
            audio = audio.reshape(-1, 1)

        sf.write(path, audio, sample_rate, subtype=subtype)

        number = self._take_number(path.name)
        take = Take(path=path, name=path.name, number=number)
        if self.settings.auto_increment_filenames:
            self._next_number += 1
        self.settings.last_session_dir = str(self.session_dir)
        self.settings.save()
        return take

    def list_takes(self) -> list[Take]:
        takes: list[Take] = []
        for path in sorted(self.session_dir.glob("*.wav")):
            number = self._number_from_filename(path.name)
            takes.append(Take(path=path, name=path.name, number=number))
        return sorted(
            takes,
            key=lambda take: (take.number if take.number is not None else 0, take.name),
            reverse=True,
        )

    @staticmethod
    def _number_from_filename(name: str) -> int | None:
        match = re.search(r"_(\d{3})\.wav$", name, re.IGNORECASE)
        if match:
            return int(match.group(1))
        return None

    def _take_number(self, filename: str) -> int | None:
        return parse_take_number(
            filename,
            self.settings.project_name,
            auto_increment=self.settings.auto_increment_filenames,
        )

    def delete_take(self, take: Take) -> None:
        if take.path.exists():
            take.path.unlink()

    def rename_take(self, take: Take, new_name: str) -> Take:
        from vo_takes.session.filenames import sanitize_take_rename

        filename = sanitize_take_rename(new_name)
        if filename == take.name:
            return take

        destination = self.session_dir / filename
        if destination.exists():
            raise FileExistsError(f"A take named {filename} already exists.")

        if not take.path.exists():
            raise FileNotFoundError("Take file no longer exists.")

        take.path.rename(destination)
        number = self._take_number(filename)
        return Take(path=destination, name=filename, number=number)
