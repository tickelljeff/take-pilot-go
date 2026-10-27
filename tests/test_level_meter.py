"""Tests for broadcast level meter helpers."""

from __future__ import annotations

import unittest

from vo_takes.ui.level_meter import (
    MAJOR_TICKS_DB,
    MINOR_TICKS_DB,
    MIN_DB,
    db_to_fraction,
    peak_to_db,
)


class LevelMeterTests(unittest.TestCase):
    def test_peak_to_db_clamps_to_scale(self) -> None:
        self.assertEqual(peak_to_db(0.0), MIN_DB)
        self.assertAlmostEqual(peak_to_db(1.0), 0.0)

    def test_db_to_fraction_endpoints(self) -> None:
        self.assertEqual(db_to_fraction(MIN_DB), 0.0)
        self.assertEqual(db_to_fraction(0.0), 1.0)

    def test_minor_ticks_every_two_db_between_majors(self) -> None:
        self.assertIn(-34.0, MINOR_TICKS_DB)
        self.assertIn(-10.0, MINOR_TICKS_DB)
        self.assertIn(-4.0, MINOR_TICKS_DB)
        self.assertNotIn(-36.0, MINOR_TICKS_DB)
        for major in MAJOR_TICKS_DB:
            self.assertNotIn(major, MINOR_TICKS_DB)

    def test_scale_and_peak_share_linear_db_position(self) -> None:
        for db in (-36.0, -18.0, -12.0, -6.0, -3.0, 0.0):
            self.assertAlmostEqual(db_to_fraction(db), (db - MIN_DB) / (0.0 - MIN_DB))


if __name__ == "__main__":
    unittest.main()
