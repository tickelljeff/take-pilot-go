"""Session folder management and take persistence."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np
import soundfile as sf

from vo_takes.config import Settings, sanitize_project_name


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
        self.output_root = Path(settings.output_root).expanduser()
        self.output_root.mkdir(parents=True, exist_ok=True)
        self.session_dir = self._resolve_session_dir()
        self._next_number = self._scan_next_number()

    @property
    def session_path(self) -> Path:
        return self.session_dir

    @property
    def filename_prefix(self) -> str:
        return sanitize_project_name(self.settings.project_name)

    def _take_pattern(self) -> re.Pattern[str]:
        prefix = re.escape(self.filename_prefix)
        if self.settings.auto_increment_filenames:
            return re.compile(rf"^{prefix}_(\d{{3}})\.wav$", re.IGNORECASE)
        return re.compile(rf"^{prefix}\.wav$", re.IGNORECASE)

    def _is_under_output_root(self, session_dir: Path) -> bool:
        try:
            session_dir.resolve().relative_to(self.output_root.resolve())
            return True
        except ValueError:
            return False

    def _resolve_session_dir(self) -> Path:
        if self.settings.remember_last_project and self.settings.last_session_dir:
            existing = Path(self.settings.last_session_dir).expanduser()
            if existing.is_dir() and self._is_under_output_root(existing):
                return existing
        return self._create_session_dir()

    def _create_session_dir(self) -> Path:
        stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
        session_dir = self.output_root / stamp
        session_dir.mkdir(parents=True, exist_ok=True)
        self.settings.last_session_dir = str(session_dir)
        self.settings.save()
        return session_dir

    def load_session(self, session_dir: Path) -> int:
        folder = session_dir.expanduser().resolve()
        if not folder.is_dir():
            raise ValueError("Session folder does not exist.")

        wav_count = len(list(folder.glob("*.wav")))
        if wav_count == 0:
            raise ValueError("No takes found in this folder.")

        self.session_dir = folder
        if not self._is_under_output_root(folder):
            self.output_root = folder.parent
            self.settings.output_root = str(self.output_root)

        self._next_number = self._scan_next_number()
        self.settings.last_session_dir = str(folder)
        self.settings.save()
        return wav_count

    def reset_session(self) -> None:
        self.session_dir = self._create_session_dir()
        self._next_number = self._scan_next_number()

    def resume_or_create(self) -> None:
        self.output_root = Path(self.settings.output_root).expanduser()
        self.output_root.mkdir(parents=True, exist_ok=True)
        self.session_dir = self._resolve_session_dir()
        self._next_number = self._scan_next_number()
        self.settings.last_session_dir = str(self.session_dir)
        self.settings.save()

    def _scan_next_number(self) -> int:
        if not self.settings.auto_increment_filenames:
            return 1

        highest = 0
        pattern = self._take_pattern()
        for path in self.session_dir.glob("*.wav"):
            match = pattern.match(path.name)
            if match and match.groups():
                highest = max(highest, int(match.group(1)))
        return highest + 1

    def next_save_path(self) -> Path:
        if self.settings.auto_increment_filenames:
            filename = f"{self.filename_prefix}_{self._next_number:03d}.wav"
        else:
            filename = f"{self.filename_prefix}.wav"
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

        number = None
        match = self._take_pattern().match(path.name)
        if match and match.groups():
            number = int(match.group(1))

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

    def delete_take(self, take: Take) -> None:
        if take.path.exists():
            take.path.unlink()
