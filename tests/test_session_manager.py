"""Tests for session folder resolution."""

from __future__ import annotations

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from vo_takes.config import Settings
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
            existing_session = Path(output_root) / "2026-08-09_1300"
            existing_session.mkdir()

            settings = Settings(
                output_root=output_root,
                remember_last_project=True,
                last_session_dir=str(existing_session),
            )
            session = SessionManager(settings)
            self.assertEqual(session.session_path, existing_session)


if __name__ == "__main__":
    unittest.main()
