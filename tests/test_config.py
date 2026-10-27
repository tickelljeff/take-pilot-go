"""Tests for settings persistence."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vo_takes.config import Settings


class SettingsPersistenceTests(unittest.TestCase):
    def test_default_input_gain_is_plus_9_db(self) -> None:
        settings = Settings()
        self.assertEqual(settings.input_gain_db, 9)

    def test_input_gain_db_round_trips_through_save_and_load(self) -> None:
        with tempfile.TemporaryDirectory() as config_dir:
            config_path = Path(config_dir) / "settings.json"
            with patch("vo_takes.config.CONFIG_PATH", config_path):
                settings = Settings(input_gain_db=12)
                settings.save()

                reloaded = Settings.load()
                self.assertEqual(reloaded.input_gain_db, 12)

                data = json.loads(config_path.read_text(encoding="utf-8"))
                self.assertEqual(data["input_gain_db"], 12)


if __name__ == "__main__":
    unittest.main()
