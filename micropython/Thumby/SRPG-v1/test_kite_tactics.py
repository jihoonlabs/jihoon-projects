import unittest
from unittest.mock import patch

from enemy_ai import plan_special_enemy
from rules import alive_units, hit_percent
from test_ui import fake_display, fake_thumby, game


class KiteTacticsTests(unittest.TestCase):
    def setUp(self):
        game.route_index = 0
        for _, _, _, purchased, _, _ in game.UPGRADE_OPTIONS:
            purchased.clear()
        game.state = game.STATE_TITLE
        self.press("A")
        self.addCleanup(game.start_mission, 0)

    def press(self, key):
        for k in key:
            button = getattr(fake_thumby, "button" + k)
            button.edge = True
            try:
                game.update()
            finally:
                button.edge = False

    def cursor_to(self, x, y):
        dx, dy = x - game.cursor_x, y - game.cursor_y
        self.press(("R" if dx >= 0 else "L") * abs(dx))
        self.press(("D" if dy >= 0 else "U") * abs(dy))

    def command(self, name):
        self.assertEqual(game.state, game.STATE_COMMAND)
        steps = (game.COMMANDS.index(name) - game.menu_index) % len(game.COMMANDS)
        self.press("D" * steps + "A")

    def select(self, unit):
        self.cursor_to(unit["x"], unit["y"])
        self.press("A")
        self.assertIs(game.selected_unit, unit)

    def attack(self, unit, index, target):
        self.command("ATTACK")
        self.press("D" * index + "A")
        self.cursor_to(target["x"], target["y"])
        self.press("A")
        self.assertEqual(game.state, game.STATE_ATTACK)
        with patch.object(game, "roll_attack", return_value=0):
            self.press("BB")
            if game.state == game.STATE_ATTACK and game.exchange_leg == 3:
                self.press("BB")
        self.assertEqual(game.state, game.STATE_MAP)

    def test_outpost_kite_supports_a_heavy_ally_against_scout(self):
        roster = {u["id"]: u for u in game.units}
        kite, gunner, scout = (roster[k] for k in ("RK", "RF", "E1"))
        allies = alive_units(game.units, "ally")
        self.assertEqual(kite["hp"], 400)
        self.assertLess(hit_percent(scout, kite), hit_percent(scout, gunner))
        self.assertLess(kite["weapons"][-1]["power"], gunner["weapons"][-1]["power"])
        wait_destination, _ = plan_special_enemy(scout, allies, game.units, game.terrain)

        self.select(kite)
        self.command("MOVE")
        self.cursor_to(5, 0)
        self.press("A")
        kite["charge"] = 2  # isolate range and positioning with a charged sniper
        self.attack(kite, 3, scout)
        self.assertEqual(scout["hp"], 165)
        self.assertEqual(kite["weapons"][-1]["ammo"], 1)
        lure_destination, target = plan_special_enemy(scout, allies, game.units, game.terrain)
        self.assertNotEqual(wait_destination, lure_destination)
        self.assertIs(target, kite)
        with patch.object(game, "roll_attack", return_value=65):
            for unit in allies:
                if not unit["acted"]:
                    self.select(unit)
                    self.command("END")
            self.assertEqual(game.state, game.STATE_REACTION)
            self.press("UABB")  # Evade the incoming attack.
        self.assertEqual((scout["x"], scout["y"]), lure_destination)
        self.assertEqual(kite["hp"], 400)
        self.assertFalse(kite["acted"])

        self.select(kite)
        self.command("MOVE")
        self.cursor_to(3, 0)
        self.press("A")
        self.command("END")
        self.select(gunner)
        self.attack(gunner, 2, scout)
        self.assertEqual(scout["hp"], 80)  # Enemy guards a potentially lethal shot.

    def test_four_digit_ship_hp_and_three_digit_result_fit(self):
        ship = next(u for u in game.units if u["kind"] == "SHIP")
        fake_display.text = []
        game.draw_status_screen(ship)
        self.assertIn("HP1000/1000", [line[0] for line in fake_display.text])
        self.assertTrue(all(x + 6 * len(text) <= 72 for text, x, _ in fake_display.text))
        self.select(ship)
        fake_display.text = []
        game.draw_map()
        self.assertIn("1000", [line[0] for line in fake_display.text])
        self.assertTrue(all(x + 6 * len(text) <= 72 for text, x, _ in fake_display.text))
        kite = next(u for u in game.units if u["id"] == "RK")
        with patch.object(game, "attack_weapon", kite["weapons"][2]), patch.object(
                game, "attack_damage", 195):
            fake_display.text = []
            game.draw_combat_status(kite, ship, result=True)
        self.assertIn(("-195", 42, 34), fake_display.text)
        self.assertTrue(all(x + 6 * len(text) <= 72 for text, x, _ in fake_display.text))
