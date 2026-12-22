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
        self.assertIn("A:OK D"+str(projected),[t for t,_,_ in fake_display.text])
