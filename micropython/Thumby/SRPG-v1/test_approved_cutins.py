"""사용자가 승인한 11종의 원본 바이트와 왼쪽/오른쪽 표시 회귀 검사."""
import builtins
import hashlib
import unittest
from unittest.mock import patch

import assets
import cutins
from test_ui import game
from rules import create_units

APPROVED_SHA256 = {
    "RK": "4faf495536d43b70194da387b7d16b4c4a94983ff711af6de6ec85824029eadd",
    "RV": "0b7652462306afd660fa2c4d141144f47eb8b33ee81b8df2f9c6eb6ba26dec66",
    "RL": "ad2611199e0884aa41061eef25b7d0a6692d8eaa4c3ba0bc928f94f56dd851ae",
    "SG": "44d93dc5fa58630d26e23e2e3a10065b815541a469d58280070723f2b22c97e9",
    "SM": "db6daa25d0fd9a1ab6d29b1cd9ac0b515ef89701494e026903845d350a45d387",
    "ST": "3480d14d23d0b8db6f595f4bebd09c83078022b8323649f1cc0999265621a210",
    "SB": "dcfe6df52b6d90d0ef06e45052edc7c768017f9273ecc8b7c12f888ea9a875a9",
    "SX": "39331f61c9a266720410a39849455dedfbc5fa0c11a35700ae2dab0eff503f37",
    "RZ": "4a1dd02fbf6d66ca430c3f5de3e67e8e8b1a8f5b04fc0f65b59bbb910d476a6f",
    "RF": "a13de3647c30573e307f37eb083192c2f91e9b31eff96a2ff8169aa6fa3300e6",
    "SH": "2e756471963f33668b1c6b0c84480007a4118771d27e77414c80d0e0ca47093a",
}


class ApprovedCutinTests(unittest.TestCase):
    def test_all_eleven_have_individual_native_frames(self):
        roster = {u["id"]: u for u in create_units() if u["team"] == "ally"}
        self.assertEqual(set(cutins.APPROVED_CUTINS), set(APPROVED_SHA256))
        frames = []
        for uid, unit in roster.items():
            art = cutins.frame_for(unit)
            self.assertEqual(len(art),360)
            frames.append(bytes(art))
            self.assertEqual(hashlib.sha256(art).hexdigest(),APPROVED_SHA256[uid])
            self.assertEqual(art[288:],bytes(72))
            if uid == "SH":
                self.assertFalse(any(w.get("finisher") for w in unit["weapons"]))
        self.assertEqual(len(set(frames)),11)

    def test_all_directions_mirror_only_the_bitmap(self):
        for unit in (u for u in create_units() if u["team"] == "ally"):
            art = cutins.frame_for(unit)
            for team, mirror in (("ally",1),("enemy",0)):
                with patch.object(game.thumby.display,"blit") as blit:
                    game.draw_cut_in(dict(unit, team=team),"TEST")
                    self.assertIs(blit.call_args.args[0],art)
                    self.assertEqual(blit.call_args.args[6],mirror)

    def test_unregistered_unit_falls_back_to_default(self):
        self.assertIs(cutins.frame_for({"id":"UNKNOWN","kind":"REAL"}),assets.REAL_CUTIN)
        self.assertIs(cutins.frame_for({"id":"UNKNOWN","kind":"SUPER"}),assets.SUPER_CUTIN)

    def test_cut_in_module_failure_preserves_fallback_picture_and_direction(self):
        unit = next(u for u in create_units() if u["id"] == "RF")
        original_import = builtins.__import__
        for failure in (ImportError, MemoryError):
            def fail_import(name, *args, **kwargs):
                if name == "cutins":
                    raise failure("simulated missing module or memory exhaustion")
                return original_import(name, *args, **kwargs)
            with patch("builtins.__import__", side_effect=fail_import):
                with patch.object(game.thumby.display,"blit") as blit:
                    game.draw_cut_in(unit,"TEST")
                    self.assertIs(blit.call_args.args[0],assets.REAL_FINISHER_CUTINS["RF"])
                    self.assertEqual(blit.call_args.args[6],1)
