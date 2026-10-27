"""Tests for project-based take filename generation."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import numpy as np

from vo_takes.config import Settings, filename_preview
from vo_takes.session.filenames import (
    next_take_number,
    parse_take_number,
    project_to_filename_prefix,
    take_filename,
)
from vo_takes.session.layout import session_date_str
from vo_takes.session.manager import SessionManager


class TakeFilenameTests(unittest.TestCase):
    def test_project_name_becomes_underscore_prefix(self) -> None:
        self.assertEqual(project_to_filename_prefix("Winter Campaign"), "Winter_Campaign")

    def test_take_filename_increments_with_three_digits(self) -> None:
        self.assertEqual(take_filename("Winter Campaign", 1), "Winter_Campaign_001.wav")
        self.assertEqual(take_filename("Winter Campaign", 2), "Winter_Campaign_002.wav")
        self.assertEqual(take_filename("Winter Campaign", 12), "Winter_Campaign_012.wav")

    def test_filename_preview_matches_generated_name(self) -> None:
        self.assertEqual(
            filename_preview("Winter Campaign", auto_increment=True, number=3),
            "Winter_Campaign_003.wav",
        )

    def test_next_take_number_ignores_unrelated_files(self) -> None:
        with tempfile.TemporaryDirectory() as session_dir:
            folder = Path(session_dir)
            (folder / "Winter_Campaign_001.wav").write_bytes(b"")
            (folder / "Winter_Campaign_002.wav").write_bytes(b"")
            (folder / "Other_Project_001.wav").write_bytes(b"")

            self.assertEqual(next_take_number(folder, "Winter Campaign"), 3)

    def test_parse_take_number_round_trip(self) -> None:
        name = take_filename("Winter Campaign", 7)
        self.assertEqual(parse_take_number(name, "Winter Campaign"), 7)

    def test_session_manager_increments_filenames_for_project(self) -> None:
        with tempfile.TemporaryDirectory() as output_root:
            settings = Settings(
                output_root=output_root,
                client_name="Acme Insurance",
                project_name="Winter Campaign",
                remember_last_project=False,
                last_session_dir=None,
            )
            session = SessionManager(settings)
            audio = np.zeros((4800, 1), dtype=np.float32)

            first = session.save_take(audio, 48000, 24)
            second = session.save_take(audio, 48000, 24)
            third = session.save_take(audio, 48000, 24)

            self.assertEqual(first.name, "Winter_Campaign_001.wav")
            self.assertEqual(second.name, "Winter_Campaign_002.wav")
            self.assertEqual(third.name, "Winter_Campaign_003.wav")
            self.assertTrue(all(path.exists() for path in (first.path, second.path, third.path)))

    def test_reopened_session_continues_numbering(self) -> None:
        with tempfile.TemporaryDirectory() as output_root:
            today = session_date_str()
            session_dir = (
                Path(output_root)
                / "Acme Insurance"
                / "Winter Campaign"
                / today
            )
            session_dir.mkdir(parents=True)

            settings = Settings(
                output_root=output_root,
                client_name="Acme Insurance",
                project_name="Winter Campaign",
                session_date=today,
                remember_last_project=True,
                last_session_dir=str(session_dir),
            )
            first_manager = SessionManager(settings)
            audio = np.zeros((4800, 1), dtype=np.float32)
            first_manager.save_take(audio, 48000, 24)
            first_manager.save_take(audio, 48000, 24)

            reloaded = SessionManager(settings)
            next_take = reloaded.save_take(audio, 48000, 24)

            self.assertEqual(next_take.name, "Winter_Campaign_003.wav")

    def test_rename_take_on_disk(self) -> None:
        with tempfile.TemporaryDirectory() as output_root:
            settings = Settings(
                output_root=output_root,
                project_name="Winter Campaign",
                remember_last_project=False,
                last_session_dir=None,
            )
            session = SessionManager(settings)
            audio = np.zeros((4800, 1), dtype=np.float32)
            take = session.save_take(audio, 48000, 24)

            renamed = session.rename_take(take, "Final take for editing")

            self.assertEqual(renamed.name, "Final take for editing.wav")
            self.assertFalse(take.path.exists())
            self.assertTrue(renamed.path.exists())

    def test_sanitize_take_rename_appends_wav(self) -> None:
        from vo_takes.session.filenames import sanitize_take_rename

        self.assertEqual(
            sanitize_take_rename("Final take for editing"),
            "Final take for editing.wav",
        )


if __name__ == "__main__":
    unittest.main()
