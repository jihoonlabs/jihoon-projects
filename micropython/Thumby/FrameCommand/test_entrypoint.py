import runpy
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


class FirstFrame(Exception):
    pass


class EntryPointTest(unittest.TestCase):
    def test_first_frame_for_menu_and_editor(self):
        thumby = types.ModuleType("thumby")
        thumby.display = Mock()
        thumby.display.update.side_effect = FirstFrame
        for key in "LRUDAB":
            button = Mock()
            button.justPressed.return_value = False
            setattr(thumby, "button" + key, button)
        path = str(Path(__file__).with_name("FrameCommandDemo.py"))
        for name in ("__main__", "/Games/FrameCommandDemo/FrameCommandDemo",
                     "/Games/FrameCommandDemo/FrameCommandDemo.py"):
            with patch.dict(sys.modules, {"thumby": thumby}), patch.object(sys, "path", list(sys.path)):
                with self.assertRaises(FirstFrame):
                    runpy.run_path(path, run_name=name)
                thumby.display.drawText.assert_called_with("P5 E4 P", 0, 33, 1)

    def test_normal_import_no_game_loop(self):
        runpy.run_path(str(Path(__file__).with_name("FrameCommandDemo.py")), run_name="FrameCommandDemo")
