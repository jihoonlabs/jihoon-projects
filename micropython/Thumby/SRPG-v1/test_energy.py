import unittest

from campaign import stage_units, upgrade_en
from rules import can_use_weapon, create_units, resolve_attack
from test_ui import fake_display, fake_thumby, game


class EnergyTests(unittest.TestCase):
    def setUp(self):
        game.hp_levels.clear()
        game.en_levels.clear()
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

    def test_finisher_cost_and_basic_weapon_after_en_runs_low(self):
        for unit, cost in ((create_units()[0], 12), (create_units()[1], 15)):
            target = stage_units(0, {})[-1]
            special = unit["weapons"][-1]
            unit["charge"] = 2
            unit["en"] = cost - 1
            original_hp = target["hp"]
            self.assertFalse(can_use_weapon(unit, special))
            self.assertEqual(resolve_attack(unit, target, weapon=special), 0)
            self.assertEqual((unit["en"], target["hp"], unit["acted"]),
                             (cost - 1, original_hp, False))
            self.assertGreater(resolve_attack(unit, target, weapon=unit["weapons"][0]), 0)
            self.assertEqual(unit["en"], cost - 1)
            unit["en"] = cost
            self.assertTrue(can_use_weapon(unit, special))
            self.assertGreater(resolve_attack(unit, target, weapon=special), 0)
            self.assertEqual(unit["en"], 0)

    def test_intermission_en_is_independent_and_refills_on_retry(self):
        game.state = game.STATE_VICTORY
        self.press("A")
        self.press("A")
        self.press("R")
        self.press("A")
        self.press("A")
        game.draw_intermission()
        self.assertIn("EN36 2/10", [row[0] for row in fake_display.text])
        self.press("B")
        self.assertEqual((game.units[0]["en"], game.units[0]["max_en"],
                          game.units[0]["hp"]), (36, 36, 550))
        self.assertEqual((game.units[1]["en"], game.units[1]["hp"]), (30, 500))
        game.units[0]["en"] = 0
        game.state = game.STATE_DEFEAT
        self.press("A")
        self.assertEqual((game.units[0]["en"], game.units[0]["hp"]), (36, 550))
        game.start_mission(7)
        game.state = game.STATE_VICTORY
        self.press("A")
        self.assertEqual((game.state, game.en_levels), (game.STATE_TITLE, {}))

    def test_en_cap_is_per_mech_and_ship_support_uses_en(self):
        levels = {}
        units = stage_units(0, {})
        first, second = units[:2]
        ship = next(unit for unit in units if unit["kind"] == "SHIP")
        for _ in range(10):
            self.assertTrue(upgrade_en(levels, first))
            self.assertTrue(upgrade_en(levels, second))
        self.assertFalse(upgrade_en(levels, first))
        self.assertFalse(upgrade_en(levels, second))
        self.assertTrue(upgrade_en(levels, ship))
        self.assertEqual(next(u for u in stage_units(0,{},energy_levels=levels)
                              if u["kind"]=="SHIP")["en"],63)

    def prep_weapon(self):
        unit = game.units[0]
        unit["charge"] = 2
        target = game.units[-1]
        target["x"], target["y"] = unit["x"] + 1, unit["y"]
        game.selected_unit = unit
        game.weapon_index = len(unit["weapons"]) - 1
        game.state = game.STATE_WEAPONS
        return unit, target

    def test_weapon_menu_explains_shortage_without_starting_attack(self):
        unit, target = self.prep_weapon()
        unit["en"] = 11
        game.draw_weapon_menu()
        rows = fake_display.text
        self.assertIn("EN LOW", [text for text, _, _ in rows])
        self.assertTrue(all(x + 6 * len(text) <= 72 for text, x, _ in rows))
        self.press("A")
        self.assertEqual(game.state, game.STATE_WEAPONS)
        self.assertEqual((unit["en"], unit["acted"]), (11, False))
        self.assertIsNone(game.selected_weapon)
        self.assertEqual(target["hp"], target["max_hp"])

    def test_attack_charges_once_when_skipped_before_or_after_impact(self):
        for frames in (0, 30):
            with self.subTest(frames=frames):
                game.start_mission(0)
                unit, target = self.prep_weapon()
                hp = target["hp"]
                self.press("A")  # enter target mode without paying
                self.assertEqual(unit["en"], 30)
                self.press("A")  # confirm in-range target
                self.assertEqual(game.state, game.STATE_ATTACK)
                self.assertEqual(unit["en"], 30)
                for _ in range(frames):
                    game.update()
                self.press("B")
                self.assertEqual(game.attack_phase, 4)
                self.assertEqual((unit["en"], target["hp"]), (18, hp - 261))
                self.press("B")
                self.assertEqual(unit["en"], 18)
