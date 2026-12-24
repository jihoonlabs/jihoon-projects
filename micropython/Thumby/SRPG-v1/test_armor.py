import unittest

from campaign import stage_units, upgrade_armor
from rules import resolve_attack
from test_ui import fake_display, fake_thumby, game


class ArmorTests(unittest.TestCase):
    def setUp(self):
        game.hp_levels.clear()
        game.en_levels.clear()
        game.armor_levels.clear()
        game.route_index = 0
        game.start_mission(0)

    tearDown = setUp

    def press(self, key):
        button = getattr(fake_thumby, "button" + key)
        button.edge = True
        try:
            game.update()
        finally:
            button.edge = False

    def test_armor_caps_per_unit_and_super_retains_higher_base_armor(self):
        levels = {}
        real, super_ = stage_units(3, {})[:2]
        for _ in range(10):
            self.assertTrue(upgrade_armor(levels, real))
            self.assertTrue(upgrade_armor(levels, super_))
        self.assertFalse(upgrade_armor(levels, real))
        self.assertFalse(upgrade_armor(levels, super_))
        self.assertFalse(upgrade_armor(levels, stage_units(3, {})[-1]))
        first, second, third, *_ = stage_units(3, {}, armor_levels=levels)
        self.assertEqual((first["armor"], second["armor"], third["armor"]),
                         (150, 180, 50))
        self.assertEqual((first["hp"], first["en"]), (500, 30))

    def test_armor_reduces_real_combat_damage_and_has_minimum_damage(self):
        units = stage_units(3, {}, armor_levels={"SG": 10})
        real, super_, *_, scout, grunt, artillery = units
        self.assertEqual(resolve_attack(grunt, real), 150)
        self.assertEqual(resolve_attack(grunt, super_), 18)
        self.assertEqual(resolve_attack(artillery, super_), 1)

    def test_intermission_preview_stays_correct_on_next_map_and_retry(self):
        game.state = game.STATE_VICTORY
        self.press("A")
        self.press("R")
        self.press("R")  # HP → EN → ARM
        self.press("A")
        game.draw_intermission()
        self.assertIn("ARM60 1/10", [text for text, _, _ in fake_display.text])
        self.assertTrue(all(x + 6 * len(text) <= 72 and y + 8 <= 40
                            for text, x, y in fake_display.text))
        self.press("B")
        self.assertEqual((game.units[0]["armor"], game.units[0]["guard"]), (60, 60))
        game.state = game.STATE_DEFEAT
        self.press("A")
        self.assertEqual(game.units[0]["armor"], 60)
        game.state = game.STATE_VICTORY
        self.press("A")
        self.press("R")
        self.press("R")
        game.draw_intermission()
        self.assertIn("ARM60 1/10", [text for text, _, _ in fake_display.text])
        self.press("A")
        self.press("B")
        self.assertEqual(game.units[0]["armor"], 70)
        game.start_mission(7)
        game.state = game.STATE_VICTORY
        self.press("A")
        self.assertEqual((game.state, game.armor_levels), (game.STATE_TITLE, {}))
