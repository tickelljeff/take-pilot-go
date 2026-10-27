"""Tests for session folder resolution."""

from __future__ import annotations

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np
import soundfile as sf

from vo_takes.config import Settings
from vo_takes.session.layout import session_date_str
from vo_takes.session.manager import SessionManager


class SessionManagerTests(unittest.TestCase):
    def test_ignores_last_session_outside_output_root(self) -> None:
        with tempfile.TemporaryDirectory() as temp_root:
            stale_session = Path(temp_root) / "2026-08-09_1200"
            stale_session.mkdir()

            output_root = Path(tempfile.mkdtemp(prefix="qtgo-save-"))
            try:
                settings = Settings(
                    output_root=str(output_root),
                    remember_last_project=True,
                    last_session_dir=str(stale_session),
                )
                session = SessionManager(settings)

                self.assertTrue(session.session_path.is_dir())
                self.assertTrue(session.session_path.resolve().is_relative_to(output_root.resolve()))
                self.assertNotEqual(session.session_path, stale_session)
            finally:
                import shutil

                shutil.rmtree(output_root, ignore_errors=True)

    def test_reuses_last_session_under_output_root(self) -> None:
        with tempfile.TemporaryDirectory() as output_root:
            today = session_date_str()
            existing_session = (
                Path(output_root)
                / "Acme Insurance"
                / "Winter Campaign"
                / today
            )
            existing_session.mkdir(parents=True)

            settings = Settings(
                output_root=output_root,
                client_name="Acme Insurance",
                project_name="Winter Campaign",
                session_date=today,
                remember_last_project=True,
                last_session_dir=str(existing_session),
            )
            session = SessionManager(settings)
            self.assertEqual(session.session_path, existing_session)

    def test_creates_client_project_session_structure(self) -> None:
        with tempfile.TemporaryDirectory() as output_root:
            settings = Settings(
                output_root=output_root,
                client_name="Acme Insurance",
                project_name="Winter Campaign",
                remember_last_project=False,
                last_session_dir=None,
            )
            session = SessionManager(settings)
            expected = (
                Path(output_root)
                / "Acme Insurance"
                / "Winter Campaign"
                / session.session_path.name
            )
            self.assertEqual(session.session_path, expected)
            self.assertTrue(session.session_path.is_dir())

    def test_load_session_syncs_client_and_project(self) -> None:
        with tempfile.TemporaryDirectory() as output_root:
            session_dir = (
                Path(output_root)
                / "Acme Insurance"
                / "Winter Campaign"
                / "2026-08-09"
            )
            session_dir.mkdir(parents=True)
            sf.write(
                session_dir / "Winter_Campaign_001.wav",
                np.zeros((4800, 1), dtype=np.float32),
                48000,
            )

            settings = Settings(output_root=output_root)
            session = SessionManager(settings)
            session.load_session(session_dir)

            self.assertEqual(settings.client_name, "Acme Insurance")
            self.assertEqual(settings.project_name, "Winter Campaign")
            self.assertEqual(session.session_path, session_dir)

    def test_load_session_lists_all_wav_files(self) -> None:
        with tempfile.TemporaryDirectory() as output_root:
            session_dir = (
                Path(output_root)
                / "Default Client"
                / "Recording"
                / "2026-08-09"
            )
            session_dir.mkdir(parents=True)
            sf.write(
                session_dir / "Recording_001.wav",
                np.zeros((4800, 1), dtype=np.float32),
                48000,
            )
            sf.write(
                session_dir / "Other_Take.wav",
                np.zeros((4800, 1), dtype=np.float32),
                48000,
            )

            settings = Settings(output_root=output_root)
            session = SessionManager(settings)
            session.load_session(session_dir)

            names = {take.name for take in session.list_takes()}
            self.assertEqual(names, {"Other_Take.wav", "Recording_001.wav"})


if __name__ == "__main__":
    unittest.main()
