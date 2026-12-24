"""Keep all battle and outcome text inside the native 5x7 display."""
import unittest
from unittest.mock import patch

from rules import create_units
from test_ui import game, fake_display


class ScreenBoundsTests(unittest.TestCase):
    def setUp(self):
        game.route_index = 0
        game.start_mission(7)
        self.addCleanup(game.start_mission, 0)

    def assert_text_visible(self):
        for text, x, y in fake_display.text:
            # Stock Thumby font is 5x7 with 1px spacing; final gap is not ink.
            self.assertLessEqual(x + 6 * len(text) - 1, 72, text)
            self.assertLessEqual(y + 7, 40, text)

    def test_all_battle_footer_text_fits(self):
        roster = create_units()
        enemy = roster[-1]
        for ally in (u for u in roster if u["team"] == "ally"):
            for weapon in ally["weapons"]:
                game.queue_attack(ally, enemy, weapon)
                game.reaction_choice = 0
                for phase in ((0, 5, 2, 3, 4) if weapon.get("finisher") else (0, 2, 3, 4)):
                    game.attack_phase = phase
                    game.attack_damage = 195
                    game.draw_attack()
                    self.assert_text_visible()
                if weapon.get("finisher"):
                    fake_display.text = []
                    game.draw_cut_in(ally)
                    self.assert_text_visible()

    def test_defeat_label_and_retry_fit(self):
        game.state = game.STATE_DEFEAT
        fake_display.text = []
        with patch.object(fake_display, "update", lambda: None, create=True):
            game.render()
        self.assert_text_visible()
        self.assertIn("MAP 8 FAILED", [t for t, _, _ in fake_display.text])
        self.assertIn("A:RETRY", [t for t, _, _ in fake_display.text])
