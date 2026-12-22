"""Regression checks for bidirectional exchanges and the native battle view."""
import unittest
from unittest.mock import patch
from rules import create_units, damage_for
from test_ui import game, fake_display, fake_thumby


class BattleExchangeTests(unittest.TestCase):
    def setUp(self):
        game.start_mission(0)
        self.addCleanup(game.start_mission,0)
        game.units=create_units()
        self.a=next(u for u in game.units if u["id"]=="RK")
        self.b=next(u for u in game.units if u["id"]=="E1")
        self.r=next(u for u in game.units if u["id"]=="RZ")
        self.a.update(x=3,y=3)
        self.b.update(x=4,y=3)
        self.r.update(x=4,y=4)

    def resolve(self):
        with patch.object(game,"roll_attack",return_value=0):
            game.attack_damage=game.resolve_current_strike()
        game.attack_phase=4
        game.finish_attack()

    def test_enemy_counter_after_player_attack(self):
        w=self.a["weapons"][1]
        game.begin_player_exchange(self.a,self.b,w)
        self.resolve()
        self.assertEqual(game.exchange_leg,3)
        self.assertEqual(w["ammo"],7)
        self.resolve()
        self.assertLess(self.a["hp"],400)
        self.assertTrue(self.a["acted"])
        self.assertEqual(game.state,game.STATE_MAP)

    def test_medium_ally_counter_spends_once_without_using_player_action(self):
        w=self.r["weapons"][1]
        game.open_kite_reaction(self.b,self.r)
        self.assertIn(w,game.counter_options)
        game.begin_incoming(w)
        self.resolve()
        self.assertEqual(game.exchange_leg,2)
        self.resolve()
        self.assertEqual(w["ammo"],7)
        self.assertFalse(self.r["acted"])

    def test_enemy_guard_reduces_lethal_hit(self):
        w=self.a["weapons"][1]
        projected=damage_for(self.a,self.b,w["power"])
        self.b["hp"]=projected
        game.begin_player_exchange(self.a,self.b,w)
        self.assertEqual(game.reaction_choice,1)
        self.resolve()
        self.assertEqual(self.b["hp"],projected-projected//2)

    def test_destroyed_enemy_cannot_counter(self):
        self.b["hp"]=1
        game.begin_player_exchange(self.a,self.b,self.a["weapons"][1])
        self.resolve()
        self.assertEqual(self.b["hp"],0)
        self.assertNotEqual(game.exchange_leg,3)

    def test_allied_unit_remains_on_right_in_both_directions(self):
        for a,b in ((self.a,self.b),(self.b,self.a)):
            game.queue_attack(a,b,game.combat_weapons(a)[0])
            game.attack_phase=2
            fake_display.blits.clear()
            game.draw_attack()
            first,second=fake_display.blits
            self.assertEqual(len(first[0]),48)
            if a["team"]=="ally":
                self.assertGreater(first[1],second[1])
            else:
                self.assertLess(first[1],second[1])

    def test_every_ally_can_choose_response(self):
        for u in game.units:
            if u["team"]=="ally":
                game.open_kite_reaction(self.b,u)
                self.assertEqual(game.state,game.STATE_REACTION)
                game.draw_reaction()
                self.assertTrue(any(u["id"] in a for a,_,_ in fake_display.text))
                self.assertTrue(all(x+6*len(a)<=72 for a,x,_ in fake_display.text))
