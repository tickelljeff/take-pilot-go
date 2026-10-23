"""Tests for client folder helpers."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from vo_takes.session.clients import (
    ClientPathConflictError,
    create_client_dir,
    find_client_dir,
    is_client_folder_under_root,
)


class SessionClientsTests(unittest.TestCase):
    def test_find_client_dir_case_insensitive(self) -> None:
        with tempfile.TemporaryDirectory() as output_root:
            root = Path(output_root)
            (root / "Acme Insurance").mkdir()
            found = find_client_dir(root, "acme insurance")
            self.assertIsNotNone(found)
            assert found is not None
            self.assertEqual(found.name, "Acme Insurance")

    def test_create_client_dir_does_not_overwrite_file(self) -> None:
        with tempfile.TemporaryDirectory() as output_root:
            root = Path(output_root)
            blocker = root / "Blocked Client"
            blocker.write_text("not a folder", encoding="utf-8")
            with self.assertRaises(ClientPathConflictError):
                create_client_dir(root, "Blocked Client")

    def test_is_client_folder_under_root(self) -> None:
        with tempfile.TemporaryDirectory() as output_root:
            root = Path(output_root)
            client = root / "Client A"
            client.mkdir()
            project = client / "Project"
            project.mkdir()
            self.assertTrue(is_client_folder_under_root(root, client))
            self.assertFalse(is_client_folder_under_root(root, project))
            self.assertFalse(is_client_folder_under_root(root, root))


if __name__ == "__main__":
    unittest.main()
