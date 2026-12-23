import unittest

from campaign import stage_units, upgrade_en
from rules import can_target_weapon, can_use_weapon, resolve_attack
from test_ui import fake_display, fake_thumby, game


class KiteAmmoTests(unittest.TestCase):
    def setUp(self):
        self.saved_roll = game.roll_attack
        self.reset_game()

    def reset_game(self):
        game.route_index = 0
        game.start_mission(0)
        self.kite = next(u for u in game.units if u["id"] == "RK")
        self.scout = next(u for u in game.units if u.get("airborne"))
        self.scout["x"], self.scout["y"] = self.kite["x"] + 1, self.kite["y"]

    def tearDown(self):
        game.roll_attack = self.saved_roll
        game.start_mission(0)

    def press(self, key):
        button = getattr(fake_thumby, "button" + key)
        button.edge = True
        try:
            game.update()
        finally:
            button.edge = False

    def test_air_restriction_blocks_dagger_not_guns_and_does_not_end_action(self):
        dagger, smg, pistol, snipe = self.kite["weapons"]
        self.assertFalse(can_target_weapon(dagger, self.scout))
        self.assertTrue(all(can_target_weapon(w, self.scout) for w in (smg, pistol, snipe)))
        hp = self.scout["hp"]
        self.assertEqual(resolve_attack(self.kite, self.scout, weapon=dagger), 0)
        self.assertEqual((self.scout["hp"], self.kite["acted"]), (hp, False))
        self.scout["airborne"] = False
        self.assertGreater(resolve_attack(self.kite, self.scout, weapon=dagger), 0)

    def test_target_ui_shows_air_and_refuses_dagger(self):
        game.selected_unit, game.selected_weapon = self.kite, self.kite["weapons"][0]
        game.cursor_x, game.cursor_y = self.scout["x"], self.scout["y"]
        game.state = game.STATE_TARGET
        self.press("A")
        self.assertEqual(game.state, game.STATE_TARGET)
        game.draw_map()
        texts = [row[0] for row in fake_display.text]
        self.assertIn("AIR", texts)
        self.assertIn("NO AIR", texts)
        self.assertFalse(any(label.endswith("%") for label in texts))

    def test_ammo_spent_on_miss_and_cannot_go_below_zero(self):
        snipe = self.kite["weapons"][-1]
        hp = self.scout["hp"]
        for count in (1, 0):
            self.kite["charge"] = 2
            self.assertEqual(resolve_attack(self.kite, self.scout, weapon=snipe, roll=99), 0)
            self.assertEqual(snipe["ammo"], count)
            self.assertEqual(self.scout["hp"], hp)
        self.assertFalse(can_use_weapon(self.kite, snipe))
        self.assertEqual(resolve_attack(self.kite, self.scout, weapon=snipe), 0)
        self.assertEqual(snipe["ammo"], 0)
        game.selected_unit, game.weapon_index, game.state = self.kite, 3, game.STATE_WEAPONS
        self.press("A")
        game.draw_weapon_menu()
        self.assertEqual(game.state, game.STATE_WEAPONS)
        self.assertIn("NO AMMO", [row[0] for row in fake_display.text])

    def test_sniper_animation_skip_spends_one_round_before_or_after_impact(self):
        for frames in (0, 12, 50):
            self.reset_game()
            self.kite["charge"] = 2
            game.selected_unit, game.selected_weapon = self.kite, self.kite["weapons"][-1]
            game.cursor_x, game.cursor_y = self.scout["x"], self.scout["y"]
            game.state = game.STATE_TARGET
            game.roll_attack = lambda: 99
            self.press("A")
            for _ in range(frames):
                game.update()
            self.press("B")
            self.press("B")
            if game.state == game.STATE_ATTACK and game.exchange_leg == 3:
                self.press("B")
                self.press("B")
            self.assertEqual(game.selected_unit, None)
            self.assertEqual((self.kite["en"], self.kite["weapons"][-1]["ammo"]), (0, 1))

    def test_ammo_reloads_on_new_map_and_en_upgrade_not_applicable(self):
        self.assertFalse(upgrade_en({}, self.kite))
        for weapon in self.kite["weapons"][1:]:
            weapon["ammo"] = 0
        kite = next(u for u in stage_units(1, {}) if u["id"] == "RK")
        self.assertEqual([w.get("ammo") for w in kite["weapons"]], [None, 8, 6, 2])
        self.assertEqual((kite["en"], kite["max_en"]), (0, 0))
