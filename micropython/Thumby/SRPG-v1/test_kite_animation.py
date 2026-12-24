import unittest
from unittest.mock import patch

from finisher_fx import KITE_ACTION_TICKS, draw_finisher_fx, kite_action_offset
from test_ui import fake_display, game


class KiteAnimationTests(unittest.TestCase):
    def setUp(self):
        game.start_mission(0)
        self.kite = next(u for u in game.units if u["id"] == "RK")
        self.target = next(u for u in game.units if u["team"] == "enemy")
        self.addCleanup(game.start_mission, 0)

    def test_effects_are_distinct_and_fit_72x40_action_panel(self):
        class Mark:
            def __init__(self):
                self.calls = []
            def __getattr__(self, name):
                return lambda *args: self.calls.append((name, args))
        sequences = set()
        for effect, duration in KITE_ACTION_TICKS.items():
            sequence = []
            for tick in range(duration):
                display = Mark()
                x, _ = kite_action_offset(effect, tick)
                self.assertTrue(draw_finisher_fx(display, effect, tick, x + 5))
                for name, args in display.calls:
                    points = [args[:2]]
                    if name == "drawLine":
                        points.append(args[2:4])
                    self.assertTrue(all(0 <= x < 72 and 0 <= y < 32 for x, y in points))
                sequence.append(tuple(display.calls))
            sequences.add(tuple(sequence))
        self.assertEqual(len(sequences), 4)
        self.assertGreater(KITE_ACTION_TICKS["SNIPE"], KITE_ACTION_TICKS["BURST"])

    def test_damage_is_resolved_once_at_end_of_each_action(self):
        for weapon in self.kite["weapons"]:
            with self.subTest(weapon=weapon["name"]):
                self.kite["acted"] = False
                self.target["hp"] = self.target["max_hp"]
                self.target["airborne"] = False
                # Directly queue one legal attack; no map movement needed.
                game.queue_attack(self.kite, self.target, weapon)
                game.attack_phase = 2
                old_hp = self.target["hp"]
                old_ammo = weapon.get("ammo")
                with patch.object(game, "roll_attack", return_value=0) as rolls:
                    for _ in range(KITE_ACTION_TICKS[weapon["effect"]] - 1):
                        game.update_attack()
                    self.assertEqual(self.target["hp"], old_hp)
                    self.assertEqual(rolls.call_count, 0)
                    game.update_attack()
                    self.assertEqual(game.attack_phase, 3)
                    self.assertEqual(rolls.call_count, 1)
                    self.assertLess(self.target["hp"], old_hp)
                    if old_ammo is not None:
                        self.assertEqual(weapon["ammo"], old_ammo - 1)

    def test_status_has_numbers_and_no_overlapping_text_in_each_panel(self):
        ship = next(u for u in game.units if u["id"] == "SH")
        self.kite["accuracy"] = 10
        with patch.object(game, "attack_weapon", self.kite["weapons"][2]):
            game.draw_combat_status(self.kite, ship)
        self.assertIn(("400", 37, 16), fake_display.text)
        self.assertIn(("1000", 1, 16), fake_display.text)
        self.assertIn(("HIT100%", 30, 33), fake_display.text)
        self.assertTrue(all(x + 6 * len(text) <= 72 and y + 6 <= 40
                            for text, x, y in fake_display.text))

    def test_four_weapon_rows_have_nonoverlapping_eight_pixel_pitch(self):
        game.selected_unit = self.kite
        game.weapon_index = 3
        game.draw_weapon_menu()
        rows = [line for line in fake_display.text if line[1] == 2]
        self.assertEqual([line[2] for line in rows], [8, 16, 24, 32])
        self.assertTrue(all(x + len(text) * 6 <= 72 and y + 8 <= 40
                            for text, x, y in fake_display.text))
