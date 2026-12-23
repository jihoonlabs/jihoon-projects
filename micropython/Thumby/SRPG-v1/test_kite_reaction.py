import unittest
from unittest.mock import patch

from test_ui import fake_display, fake_thumby, game


class KiteReactionTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(game.start_mission, 0)
        self.reset_roster()

    def reset_roster(self):
        for _, _, _, levels, _, _ in game.UPGRADE_OPTIONS:
            levels.clear()
        game.route_index = 0
        game.state = game.STATE_TITLE
        self.press("A")
        self.kite = next(u for u in game.units if u["id"] == "RK")
        self.scout = next(u for u in game.units if u["id"] == "E1")

    def press(self, keys):
        for key in keys:
            button = getattr(fake_thumby, "button" + key)
            button.edge = True
            try:
                game.update()
            finally:
                button.edge = False

    def setup_exchange(self, distance=1, scout_hp=360, extra_enemy=False):
        game.units = [self.kite, self.scout]
        if extra_enemy:
            other = dict(self.scout, id="E2", x=5, y=0, move=0)
            game.units.append(other)
        self.scout.update(x=3 + distance, y=0, move=0, range=distance, hp=scout_hp)
        game.cursor_x, game.cursor_y = 3, 0
        game.state = game.STATE_MAP
        self.press("A")
        game.menu_index = game.COMMANDS.index("END")
        self.press("A")
        self.assertEqual(game.state, game.STATE_REACTION)
        self.assertTrue(self.kite["acted"])

    def play_strike(self, skip):
        self.assertEqual(game.state, game.STATE_ATTACK)
        if skip:
            self.press("BB")
        else:
            leg = game.exchange_leg
            for _ in range(60):
                if game.state != game.STATE_ATTACK or game.exchange_leg != leg:
                    break
                game.update()
            else:
                self.fail("Attack did not advance")

    def assert_screen_fits(self):
        self.assertTrue(all(x + 6 * len(text) <= 72 and y + 8 <= 40
                            for text, x, y in fake_display.text))

    def test_normal_and_skip_have_same_hp_cost_and_next_actor(self):
        outcomes = []
        for skip in (True, False):
            with self.subTest(skip=skip):
                self.reset_roster()
                self.setup_exchange(extra_enemy=True)
                game.draw_reaction()
                self.assert_screen_fits()
                self.press("A")
                self.assertEqual([w["name"] for w in game.counter_options],
                                 ["BURST", "AIM PISTOL"])
                game.draw_reaction()
                self.assert_screen_fits()
                self.press("B")
                self.assertEqual(game.state, game.STATE_REACTION)
                self.press("ADA")  # Counter with pistol.
                with patch.object(game, "roll_attack", side_effect=[70, 0]) as rolls:
                    self.play_strike(skip)
                    self.assertEqual(game.exchange_leg, 2)
                    self.play_strike(skip)
                self.assertEqual(rolls.call_count, 2)
                self.assertEqual(game.state, game.STATE_MAP)
                outcomes.append((self.kite["hp"], self.scout["hp"],
                                 self.kite["weapons"][2]["ammo"], self.kite["acted"]))
        self.assertEqual(outcomes, [(400, 265, 5, False)] * 2)

    def test_last_enemy_counter_kill_goes_to_victory(self):
        self.setup_exchange(scout_hp=100)
        self.press("AA")  # Counter with burst.
        with patch.object(game, "roll_attack", return_value=0):
            self.press("BBBB")
        self.assertEqual((self.scout["hp"], game.state), (0, game.STATE_VICTORY))
        self.assertIsNone(game.enemy_index)

    def test_last_ally_attack_also_opens_reaction(self):
        self.scout.update(x=4, y=0, move=0, hp=200)
        game.units = [self.kite, self.scout]
        game.cursor_x, game.cursor_y = 3, 0
        self.press("ADA")  # Pick attack.
        self.press("DAA")  # Burst at adjacent scout.
        with patch.object(game, "roll_attack", return_value=0):
            self.press("BB")
            self.assertEqual(game.exchange_leg, 3)
            self.press("BB")
        self.assertEqual((self.scout["hp"], game.state), (95, game.STATE_REACTION))

    def test_guard_halves_damage_and_evade_reduces_hit_rate(self):
        for choose, hp, shown in (("DA", 335, "E1>RK 65%"),
                                  ("UA", 400, "E1>RK 40%")):
            with self.subTest(choose=choose):
                self.reset_roster()
                self.setup_exchange()
                self.press(choose[0])
                game.draw_reaction()
                self.assertIn(shown, [line[0] for line in fake_display.text])
                self.press("A")
                with patch.object(game, "roll_attack", return_value=50):
                    self.press("BB")
                self.assertEqual(self.kite["hp"], hp)
                self.assertEqual(self.kite["weapons"][1]["ammo"], 8)

    def test_only_sniper_can_reach_artillery_and_zero_ammo_disables_counter(self):
        self.scout.update(role="artillery", airborne=False)
        self.kite["charge"] = 2
        self.setup_exchange(distance=4)
        self.assertEqual([w["name"] for w in game.counter_options], ["SNIPE"])
        self.kite["weapons"][-1]["ammo"] = 0
        game.open_kite_reaction(self.scout, self.kite)
        self.assertEqual(game.counter_options, [])
        self.assertEqual(game.reaction_choice, 1)
        self.press("U")
        self.assertEqual(game.reaction_choice, 2)

    def test_destroyed_kite_never_spends_counter_ammo(self):
        self.kite["hp"] = 1
        self.setup_exchange()
        self.press("AA")
        with patch.object(game, "roll_attack", return_value=0) as rolls:
            self.press("BB")
        self.assertEqual(rolls.call_count, 1)
        self.assertEqual((self.kite["hp"], self.kite["weapons"][1]["ammo"]),
                         (0, 8))
        self.assertEqual(game.state, game.STATE_DEFEAT)

    def test_missed_counter_spends_one_round(self):
        self.setup_exchange()
        self.press("AA")
        with patch.object(game, "roll_attack", return_value=99):
            self.press("BBBB")
        self.assertEqual((self.scout["hp"], self.kite["weapons"][1]["ammo"]),
                         (360, 7))

    def test_resumes_next_enemy_without_resetting_the_player_turn_early(self):
        self.setup_exchange(extra_enemy=True)
        next_enemy = game.units[-1]
        next_enemy.update(x=3, y=1)
        self.press("UABB")  # Evade and skip the first scout’s playback.
        self.assertEqual(game.state, game.STATE_REACTION)
        self.assertIs(game.selected_unit, next_enemy)
        self.assertTrue(self.kite["acted"])
        self.press("DABB")  # Guard and skip the second scout’s playback.
        self.assertEqual(game.state, game.STATE_MAP)
        self.assertFalse(self.kite["acted"])

    def test_full_hit_rate_with_ammo_fits_and_miss_impact_shows_no_zero_damage(self):
        self.kite["accuracy"] = 10
        self.setup_exchange()
        self.press("A")
        game.draw_reaction()
        self.assertIn(" PST 100%A6", [line[0] for line in fake_display.text])
        self.assert_screen_fits()
        self.press("A")
        with patch.object(game, "roll_attack", return_value=99):
            for _ in range(30):
                if game.attack_phase == 3:
                    break
                game.update()
        self.assertEqual(game.attack_phase, 3)
        game.draw_attack()
        labels = [line[0] for line in fake_display.text]
        self.assertIn("MISS", labels)
        self.assertNotIn("-0", labels)
