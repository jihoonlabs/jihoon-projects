"""Charge gating, counters, UI and deployment boundaries."""
import copy
import unittest
from campaign import stage_units
from rules import (CHARGE_MAX, attack_target_error, can_use_weapon, reset_turn,
                   resolve_attack, weapon_use_error)
from test_ui import game, fake_display, fake_thumby


class ChargeTests(unittest.TestCase):
    def setUp(self):
        game.route_index=0
        game.start_mission(0)
        self.addCleanup(game.start_mission,0)
        self.kite=next(u for u in game.units if u["id"]=="RK")
        self.foe=next(u for u in game.units if u["id"]=="E1")
        self.foe.update(x=self.kite["x"]+1,y=self.kite["y"],hp=1000)
        self.basic,self.finish=self.kite["weapons"][1],self.kite["weapons"][-1]

    def test_two_basic_strikes_including_miss_charge_and_finisher_spends(self):
        self.assertEqual(weapon_use_error(self.kite,self.finish),"CHG 0/2")
        before=copy.deepcopy((self.kite,self.foe))
        self.assertEqual(resolve_attack(self.kite,self.foe,weapon=self.finish),0)
        self.assertEqual((self.kite,self.foe),before)
        self.assertEqual(resolve_attack(self.kite,self.foe,weapon=self.basic,roll=99),0)
        self.assertEqual(self.kite["charge"],1)
        reset_turn([self.kite])
        resolve_attack(self.kite,self.foe,weapon=self.basic,mark_acted=False)
        self.assertEqual(self.kite["charge"],CHARGE_MAX)
        self.assertFalse(self.kite["acted"])
        resolve_attack(self.kite,self.foe,weapon=self.basic,roll=99)
        self.assertEqual(self.kite["charge"],CHARGE_MAX)
        resolve_attack(self.kite,self.foe,weapon=self.finish,roll=99)
        self.assertEqual((self.kite["charge"],self.finish["ammo"]),(0,1))
        self.assertFalse(can_use_weapon(self.kite,self.finish))

    def test_counter_and_target_legality_share_charge(self):
        self.foe["x"]=self.kite["x"]+4
        self.assertEqual(attack_target_error(self.kite,self.foe,self.finish),"CHG 0/2")
        self.assertEqual(game.legal_counters(self.kite,self.foe),[])
        self.kite["charge"]=2
        self.assertEqual(game.legal_counters(self.kite,self.foe),[self.finish])
        self.assertIsNone(attack_target_error(self.kite,self.foe,self.finish))
        self.finish["ammo"]=0
        self.assertEqual(game.legal_counters(self.kite,self.foe),[])

    def press(self,key):
        button=getattr(fake_thumby,"button"+key)
        button.edge=True
        try: game.update()
        finally: button.edge=False

    def test_menu_locked_and_preview_cancel_do_not_consume(self):
        game.selected_unit=self.kite
        game.weapon_index=3
        game.state=game.STATE_WEAPONS
        game.draw_weapon_menu()
        self.assertIn("CHG 0/2",[text for text,_,_ in fake_display.text])
        self.press("A")
        self.assertEqual(game.state,game.STATE_WEAPONS)
        self.kite["charge"]=2
        before=copy.deepcopy(self.kite)
        game.draw_weapon_menu()
        self.assertTrue(any(t.startswith("C2/2 A T") for t,_,_ in fake_display.text))
        self.press("A")
        self.assertEqual(game.state,game.STATE_TARGET)
        self.press("B")
        self.assertEqual(game.state,game.STATE_WEAPONS)
        self.assertEqual(self.kite,before)

    def test_charge_resets_on_deployment_and_not_ship_or_enemy(self):
        self.kite["charge"]=2
        for index in (0,1,3):
            units=stage_units(index,{},experience={"RK":12})
            self.assertTrue(all(u["charge"]==0 for u in units
                                if u["team"]=="ally" and u["kind"]!="SHIP"))
            self.assertTrue(all("charge" not in u for u in units
                                if u["team"]=="enemy" or u["kind"]=="SHIP"))

    def test_invalid_air_or_empty_ammo_does_not_charge(self):
        self.foe["airborne"]=True
        resolve_attack(self.kite,self.foe,weapon=self.kite["weapons"][0])
        self.basic["ammo"]=0
        resolve_attack(self.kite,self.foe,weapon=self.basic)
        self.assertEqual(self.kite["charge"],0)
