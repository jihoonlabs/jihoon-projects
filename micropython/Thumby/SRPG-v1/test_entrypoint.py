"""The device menu imports a path rather than using __main__."""
import runpy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from test_ui import fake_display


class EntryPointTests(unittest.TestCase):
    def test_device_menu_and_editor_start_game_loop(self):
        path = Path(__file__).with_name("ThumbySRPG.py")

        class FirstFrame(Exception):
            pass

        for name in ("__main__", "/Games/ThumbySRPG/ThumbySRPG"):
            with self.subTest(name=name), patch.object(sys, "path", list(sys.path)):
                with patch.object(fake_display, "update", create=True,
                                  side_effect=FirstFrame):
                    with self.assertRaises(FirstFrame):
                        runpy.run_path(str(path), run_name=name)
                self.assertEqual(sys.path[0], "/Games/ThumbySRPG")
                self.assertIn("REAL RK", [t for t, _, _ in fake_display.text])

    def test_ordinary_import_does_not_run_loop_or_change_path(self):
        path = Path(__file__).with_name("ThumbySRPG.py")
        before = list(sys.path)
        with patch.object(fake_display, "update", create=True) as render:
            runpy.run_path(str(path), run_name="ThumbySRPG")
            render.assert_not_called()
        self.assertEqual(sys.path, before)
