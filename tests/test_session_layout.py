"""Tests for session folder layout."""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from vo_takes.config import Settings
from vo_takes.session.layout import (
    context_from_settings,
    ensure_session_dir,
    parse_session_dir,
    session_date_str,
)


class SessionLayoutTests(unittest.TestCase):
    def test_session_dir_follows_root_client_project_date(self) -> None:
        with tempfile.TemporaryDirectory() as output_root:
            settings = Settings(
                output_root=output_root,
                client_name="Acme Insurance",
                project_name="Winter Campaign",
            )
            context = context_from_settings(settings, session_date="2026-08-14")
            session_dir = ensure_session_dir(context)

            self.assertEqual(
                session_dir,
                Path(output_root) / "Acme Insurance" / "Winter Campaign" / "2026-08-14",
            )
            self.assertTrue(session_dir.is_dir())

    def test_parse_session_dir_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as output_root:
            root = Path(output_root)
            session_dir = root / "Acme Insurance" / "Winter Campaign" / "2026-08-14"
            session_dir.mkdir(parents=True)

            parsed = parse_session_dir(session_dir, root)
            self.assertIsNotNone(parsed)
            assert parsed is not None
            self.assertEqual(parsed.client, "Acme Insurance")
            self.assertEqual(parsed.project, "Winter Campaign")
            self.assertEqual(parsed.session_date, "2026-08-14")

    def test_session_date_str_uses_yyyy_mm_dd(self) -> None:
        value = session_date_str(datetime(2026, 8, 14, 15, 30))
        self.assertEqual(value, "2026-08-14")


if __name__ == "__main__":
    unittest.main()
