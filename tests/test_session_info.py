"""Tests for session identity and date handling."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vo_takes.config import Settings
from vo_takes.session.info import (
    SessionInfo,
    active_session_info,
    pin_loaded_session,
    reset_session_identity,
    target_session_date,
)
from vo_takes.session.layout import ensure_session_dir, session_date_str
from vo_takes.session.manager import SessionManager


class SessionInfoTests(unittest.TestCase):
    def test_session_info_from_settings_uses_today_when_unset(self) -> None:
        with patch("vo_takes.session.info.session_date_str", return_value="2026-08-14"):
            settings = Settings(client_name="Acme Insurance", project_name="Winter Campaign")
            info = active_session_info(settings)
            self.assertEqual(info.client, "Acme Insurance")
            self.assertEqual(info.project, "Winter Campaign")
            self.assertEqual(info.session_date, "2026-08-14")

    def test_pinned_session_keeps_historical_date(self) -> None:
        settings = Settings(session_date="2026-08-10", session_pinned=True)
        self.assertEqual(target_session_date(settings), "2026-08-10")

    def test_new_day_clears_unpinned_session_date(self) -> None:
        with (
            patch("vo_takes.session.manager.session_date_str", return_value="2026-08-15"),
            patch("vo_takes.session.info.session_date_str", return_value="2026-08-15"),
        ):
            settings = Settings(
                output_root=tempfile.mkdtemp(),
                client_name="Acme Insurance",
                project_name="Winter Campaign",
                session_date="2026-08-14",
                session_pinned=False,
                remember_last_project=True,
                last_session_dir=None,
            )
            session = SessionManager(settings)
            self.assertEqual(settings.session_date, "2026-08-15")
            self.assertFalse(settings.session_pinned)
            self.assertEqual(session.session_info.session_date, "2026-08-15")
            self.assertEqual(session.session_path.name, "2026-08-15")

    def test_load_session_pins_historical_date(self) -> None:
        with tempfile.TemporaryDirectory() as output_root:
            session_dir = (
                Path(output_root)
                / "Acme Insurance"
                / "Winter Campaign"
                / "2026-08-10"
            )
            session_dir.mkdir(parents=True)
            (session_dir / "Winter_Campaign_001.wav").write_bytes(b"RIFF")

            settings = Settings(output_root=output_root)
            session = SessionManager(settings)
            session.load_session(session_dir)

            self.assertTrue(settings.session_pinned)
            self.assertEqual(settings.session_date, "2026-08-10")
            self.assertEqual(session.session_path, session_dir)

    def test_reset_session_identity_clears_pinned_state(self) -> None:
        settings = Settings(
            session_date="2026-08-10",
            session_pinned=True,
            last_session_dir="/tmp/example",
        )
        reset_session_identity(settings)
        self.assertIsNone(settings.session_date)
        self.assertFalse(settings.session_pinned)
        self.assertIsNone(settings.last_session_dir)

    def test_session_info_to_context_builds_expected_path(self) -> None:
        with tempfile.TemporaryDirectory() as output_root:
            info = SessionInfo(
                client="Acme Insurance",
                project="Winter Campaign",
                session_date="2026-08-14",
            )
            session_dir = ensure_session_dir(info.to_context(Path(output_root)))
            self.assertEqual(
                session_dir,
                Path(output_root) / "Acme Insurance" / "Winter Campaign" / "2026-08-14",
            )


if __name__ == "__main__":
    unittest.main()
