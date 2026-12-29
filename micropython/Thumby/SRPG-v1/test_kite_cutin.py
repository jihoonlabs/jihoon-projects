import unittest

from assets import REAL_CUTIN
from cutins import APPROVED_CUTINS
from campaign import stage_units
from test_ui import fake_display, game


class KiteCutInTests(unittest.TestCase):
    def test_snipe_selects_kite_frame_at_native_size(self):
        kite = next(u for u in stage_units(0, {}) if u["id"] == "RK")
        previous_weapon = game.attack_weapon
        previous_timer = game.attack_timer
        previous_phase = game.attack_phase
        previous_special = game.attack_is_special
        previous_attacker = game.selected_unit
        frames = []
        fake_display.blit = lambda *args: frames.append(args)
        try:
            game.attack_weapon = kite["weapons"][-1]
            game.selected_unit = kite
            game.attack_is_special = True
            game.attack_phase = 0
            game.attack_timer = 0
            for _ in range(10):
                game.update_attack()
            self.assertEqual(game.attack_phase, 5)
            for _ in range(6):
                game.update_attack()
            self.assertEqual(game.attack_phase, 1)
            game.draw_attack()
            frame, x, y, width, height, *_ = frames[0]
            self.assertIs(frame, APPROVED_CUTINS["RK"])
            self.assertEqual((x, y, width, height, len(frame)), (0, 0, 72, 40, 360))
            self.assertEqual(frames[0][6],1)  # ally faces left
            self.assertNotEqual(frame, REAL_CUTIN)
            self.assertIn(("SNIPE", 3, 33), fake_display.text)
        finally:
            del fake_display.blit
            game.attack_weapon = previous_weapon
            game.selected_unit = previous_attacker
            game.attack_phase = previous_phase
            game.attack_timer = previous_timer
            game.attack_is_special = previous_special
