"""The target preview must predict the same battle the player confirms."""
import copy
import unittest
from unittest.mock import patch

from rules import create_units, damage_for, hit_percent
from test_ui import game, fake_display, fake_thumby


class ForecastTests(unittest.TestCase):
    def setUp(self):
        game.start_mission(0)
        self.addCleanup(game.start_mission,0)
        game.units=create_units()
        self.a=next(u for u in game.units if u["id"]=="RK")
        self.b=next(u for u in game.units if u["id"]=="E1")
        self.a.update(x=3,y=2)
        self.b.update(x=4,y=2,airborne=False)
        self.w=self.a["weapons"][1]

    def test_forecast_does_not_mutate_and_matches_counter(self):
        before=copy.deepcopy(game.units)
        with patch.object(game,"roll_attack",side_effect=AssertionError("preview must not roll")):
            forecast=game.battle_forecast(self.a,self.b,self.w)
            self.assertEqual(game.units,before)
        chance,damage,choice,counter=forecast
        self.assertEqual(chance,hit_percent(self.a,self.b,self.w))
        self.assertEqual(damage,damage_for(self.a,self.b,self.w["power"]))
        self.assertEqual(choice,0)
        game.begin_player_exchange(self.a,self.b,self.w)
        self.assertEqual(counter,damage_for(self.b,self.a,game.counter_weapon["power"]))
        with patch.object(game,"roll_attack",return_value=0):
            self.assertEqual(game.resolve_current_strike(),damage)

    def test_certain_kill_has_no_counter_in_preview_or_button_flow(self):
        self.a["accuracy"] = 15
        self.b.update(hp=1, evasion=0)
        chance, damage, choice, reply = game.battle_forecast(self.a, self.b, self.w)
        self.assertEqual((chance, choice, reply), (100, 0, None))
        game.draw_target_forecast(self.a, self.b, self.w, 16)
        self.assertIn("D"+str(damage)+" C-", [t for t, _, _ in fake_display.text])
        game.selected_unit, game.selected_weapon = self.a, self.w
        game.cursor_x, game.cursor_y = self.b["x"], self.b["y"]
        game.state = game.STATE_TARGET
        fake_thumby.buttonA.edge = True
        try:
            game.update()
        finally:
            fake_thumby.buttonA.edge = False
        self.assertEqual(game.state, game.STATE_ATTACK)
        self.assertIsNone(game.counter_weapon)
        before = self.a["hp"]
        with patch.object(game, "roll_attack", return_value=99):
            fake_thumby.buttonB.edge = True
            try:
                game.update()
                self.assertEqual(self.b["hp"], 0)
                game.update()
            finally:
                fake_thumby.buttonB.edge = False
        self.assertEqual(game.state, game.STATE_MAP)
        self.assertEqual(self.a["hp"], before)

    def test_perfect_accuracy_preserves_guard_and_nonlethal_counter(self):
        self.a["accuracy"] = 15
        self.b["evasion"] = 0
        projected = damage_for(self.a, self.b, self.w["power"], game.terrain)
        self.b["hp"] = projected
        self.assertEqual(game.battle_forecast(self.a, self.b, self.w),
                         (100, max(1, projected//2), 1, None))
        self.b["hp"] = projected + 1
        chance, damage, choice, reply = game.battle_forecast(self.a, self.b, self.w)
        self.assertEqual((chance, damage, choice), (100, projected, 0))
        self.assertIsNotNone(reply)

    def test_probable_kill_can_still_be_countered_after_a_miss(self):
        self.a["accuracy"] = 14
        self.b.update(hp=1, evasion=0)
        chance, damage, choice, reply = game.battle_forecast(self.a, self.b, self.w)
        self.assertEqual((chance, choice), (99, 0))
        self.assertGreater(damage, self.b["hp"])
        self.assertIsNotNone(reply)
        game.begin_player_exchange(self.a, self.b, self.w)
        with patch.object(game, "roll_attack", return_value=99):
            fake_thumby.buttonB.edge = True
            try:
                game.update()
                self.assertEqual(self.b["hp"], 1)
                game.update()
            finally:
                fake_thumby.buttonB.edge = False
        self.assertEqual(game.exchange_leg, 3)
        self.assertIs(game.selected_unit, self.b)

    def test_guard_is_included_in_forecast(self):
        power=damage_for(self.a,self.b,self.w["power"])
        self.b["hp"]=power
        chance,damage,choice,reply=game.battle_forecast(self.a,self.b,self.w)
        self.assertEqual((choice,damage,reply),(1,max(1,power//2),None))
        game.begin_player_exchange(self.a,self.b,self.w)
        with patch.object(game,"roll_attack",return_value=0):
            self.assertEqual(game.resolve_current_strike(),damage)

    def test_evade_reduces_forecast_hit_rate(self):
        self.b["evasion"]=40
        chance,damage,choice,reply=game.battle_forecast(self.a,self.b,self.w)
        self.assertEqual((chance,choice,reply),(20,2,None))
        game.begin_player_exchange(self.a,self.b,self.w)
        with patch.object(game,"roll_attack",return_value=chance):
            self.assertEqual(game.resolve_current_strike(),0)

    def test_no_counter_at_long_range(self):
        self.b.update(x=7,range=2)
        chance,damage,choice,reply=game.battle_forecast(self.a,self.b,self.a["weapons"][-1])
        self.assertEqual((choice,reply),(0,None))

    def test_target_overlay_avoids_enemy_cell_and_fits_screen(self):
        for cursor_y in (0,8,16,24,32):
            fake_display.text.clear()
            game.draw_target_forecast(self.a,self.b,self.w,cursor_y)
            y=24 if cursor_y<16 else 0
            self.assertFalse(y<=cursor_y<y+16)
            self.assertTrue(all(y<=ty<y+16 and x+6*len(t)<=72 for t,x,ty in fake_display.text))
            self.assertIn(str(hit_percent(self.a,self.b,self.w))+"%",[t for t,_,_ in fake_display.text])
            self.assertTrue(any(t.startswith("D") and " C" in t for t,_,_ in fake_display.text))

    def test_air_range_and_ammo_errors_hide_forecast(self):
        for case in ("air","range","ammo"):
            self.b.update(x=4,airborne=False)
            self.w["ammo"]=8
            weapon=self.w
            if case=="air":
                self.b["airborne"]=True
                weapon=self.a["weapons"][0]
                expected="NO AIR"
            elif case=="range":
                self.b["x"]=10
                expected="OUT RANGE"
            else:
                self.w["ammo"]=0
                expected="NO AMMO"
            fake_display.text.clear()
            game.draw_target_forecast(self.a,self.b,weapon,16)
            texts=[t for t,_,_ in fake_display.text]
            self.assertIn(expected,texts)
            self.assertFalse(any(t.endswith("%") for t in texts))

    def test_reaction_preview_shows_guarded_damage(self):
        game.open_kite_reaction(self.b,self.a)
        game.reaction_choice=1
        game.draw_reaction()
        projected=max(1,damage_for(self.b,self.a,self.b["attack"])//2)
        self.assertIn("A H"+str(self.a["hp"])+" D"+str(projected),[t for t,_,_ in fake_display.text])

    def test_reaction_shows_current_hp_and_guard_can_prevent_defeat(self):
        incoming = damage_for(self.b, self.a, self.b["attack"], game.terrain)
        self.a["hp"] = incoming // 2 + 1
        before = copy.deepcopy(game.units)
        game.open_kite_reaction(self.b, self.a)
        game.draw_reaction()
        self.assertIn("A H"+str(self.a["hp"])+" D"+str(incoming),
                      [t for t,_,_ in fake_display.text])
        fake_thumby.buttonD.edge = True
        try:
            game.update()
        finally:
            fake_thumby.buttonD.edge = False
        self.assertEqual(game.reaction_choice, 1)
        game.draw_reaction()
        self.assertIn("A H"+str(self.a["hp"])+" D"+str(incoming//2),
                      [t for t,_,_ in fake_display.text])
        self.assertEqual(game.units, before)
        fake_thumby.buttonA.edge = True
        try:
            game.update()
        finally:
            fake_thumby.buttonA.edge = False
        with patch.object(game, "roll_attack", return_value=0):
            self.assertEqual(game.resolve_current_strike(), incoming//2)
        self.assertEqual(self.a["hp"], 1)

    def test_reaction_footer_fits_four_digit_hp(self):
        ship = next(u for u in game.units if u["kind"] == "SHIP")
        ship.update(hp=1680, max_hp=1680)
        self.b.update(x=1, y=0, attack=270)
        game.open_kite_reaction(self.b, ship)
        game.draw_reaction()
        footer = [(text,x) for text,x,y in fake_display.text if y == 32]
        expected = "A H1680 D"+str(damage_for(self.b, ship, 270, game.terrain))
        self.assertIn((expected, 0), footer)
        self.assertLessEqual(6*len(expected),72)
