import unittest

from campaign import stage_units, upgrade_accuracy, upgrade_evasion
from rules import hit_percent, resolve_attack
from test_ui import fake_display, fake_thumby, game


class HitTests(unittest.TestCase):
    def setUp(self):
        self.saved_roll = game.roll_attack
        for _, _, _, levels, _, _ in game.UPGRADE_OPTIONS:
            levels.clear()
        game.route_index = 0
        game.start_mission(0)

    def tearDown(self):
        game.roll_attack = self.saved_roll
        for _, _, _, levels, _, _ in game.UPGRADE_OPTIONS:
            levels.clear()
        game.route_index = 0
        game.start_mission(0)

    def press(self, key):
        button = getattr(fake_thumby, "button" + key)
        button.edge = True
        try:
            game.update()
        finally:
            button.edge = False

    def test_roll_boundary_and_real_evasion(self):
        real, super_, *_, enemy = stage_units(3, {})
        self.assertEqual((hit_percent(enemy, real), hit_percent(enemy, super_)), (77, 85))
        self.assertEqual(resolve_attack(enemy, real, roll=77), 0)
        self.assertEqual(real["hp"], 500)
        self.assertGreater(resolve_attack(enemy, real, roll=76), 0)
        self.assertEqual(hit_percent({"accuracy": 500}, super_), 100)
        self.assertEqual(hit_percent(enemy, {"evasion": 500}), 5)

    def test_accuracy_and_evasion_level_caps_are_independent(self):
        hit, evade = {}, {}
        real, super_, *_ = stage_units(3, {})
        for _ in range(10):
            self.assertTrue(upgrade_accuracy(hit, real))
            self.assertTrue(upgrade_evasion(evade, real))
            self.assertTrue(upgrade_evasion(evade, super_))
        self.assertFalse(upgrade_accuracy(hit, real))
        self.assertFalse(upgrade_evasion(evade, real))
        real, super_, *_, enemy = stage_units(
            3, {}, accuracy_levels=hit, evasion_levels=evade)
        self.assertEqual((hit_percent(real, enemy), hit_percent(enemy, real)), (95, 67))
        self.assertEqual((super_["accuracy"], super_["evasion"]), (0, 10))

    def test_hit_and_evasion_upgrade_in_ui_and_apply_to_next_stage(self):
        game.state = game.STATE_VICTORY
        self.press("A")
        self.press("L")  # wrap to EVA
        self.press("A")
        game.draw_intermission()
        self.assertIn("EVA9 L1/10", [text for text, _, _ in fake_display.text])
        self.press("L")
        self.press("A")
        game.draw_intermission()
        self.assertIn("HIT1 L1/10", [text for text, _, _ in fake_display.text])
        self.press("B")
        self.assertEqual((game.units[0]["accuracy"], game.units[0]["evasion"]), (1, 9))
        self.assertEqual((game.units[1]["accuracy"], game.units[1]["evasion"]), (0, 8))

    def test_miss_charges_en_once_before_and_after_impact_skip(self):
        for frames in (0, 30):
            with self.subTest(frames=frames):
                game.start_mission(0)
                calls = []
                def always_miss():
                    calls.append(99)
                    return 99
                game.roll_attack = always_miss
                unit = game.units[0]
                unit["charge"] = 2
                enemy = game.units[-1]
                hp = enemy["hp"]
                enemy["x"], enemy["y"] = unit["x"] + 1, unit["y"]
                game.selected_unit = unit
                game.weapon_index = len(unit["weapons"]) - 1
                game.state = game.STATE_WEAPONS
                self.press("A")
                game.draw_map()
                self.assertIn("85%", [text for text, _, _ in fake_display.text])
                self.press("A")
                for _ in range(frames):
                    game.update()
                self.press("B")
                game.draw_attack()
                self.assertIn("MISS", [text for text, _, _ in fake_display.text])
                self.press("B")
                self.assertEqual((unit["en"], enemy["hp"], calls), (18, hp, [99]))
                self.assertTrue(unit["acted"])
