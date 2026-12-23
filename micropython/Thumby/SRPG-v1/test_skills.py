"""One-shot combat skill rules and the actual command menu."""
import copy
import unittest
from unittest.mock import patch

from campaign import stage_units
from rules import (activate_skill, can_use_skill, create_units, damage_for, hit_percent,
                   resolve_attack, reset_turn)
from test_ui import game, fake_display, fake_thumby


class SkillTests(unittest.TestCase):
    def setUp(self):
        game.route_index = 0
        game.start_mission(0)
        game.units = create_units()
        by_id = {u["id"]:u for u in game.units}
        self.kite = by_id["RK"]
        self.enemy = by_id["E1"]
        self.ship = by_id["SH"]
        self.kite.update(x=3,y=2)
        self.enemy.update(x=4,y=2,evasion=10,airborne=False)
        self.gun = self.kite["weapons"][1]
        self.addCleanup(game.start_mission,0)

    def press(self, key):
        b = getattr(fake_thumby,"button"+key)
        b.edge=True
        try:
            game.update()
        finally:
            b.edge=False

    def test_one_choice_per_map_and_not_on_ship_enemy_or_acted_unit(self):
        self.assertTrue(activate_skill(self.kite,"AIM"))
        self.assertFalse(self.kite["acted"])
        self.assertFalse(activate_skill(self.kite,"EVA"))
        self.assertFalse(activate_skill(self.ship,"AIM"))
        self.assertFalse(activate_skill(self.enemy,"AIM"))
        self.assertFalse(activate_skill(dict(self.kite,skill_used=False,acted=True),"AIM"))
        self.assertFalse(activate_skill(dict(self.kite,skill_used=False,hp=0),"AIM"))
        reset_turn(game.units)
        self.assertEqual(self.kite["skill"],"AIM")
        self.assertFalse(can_use_skill(self.kite))
        next_map = next(u for u in stage_units(1,{}) if u["id"]=="RK")
        self.assertTrue(can_use_skill(next_map))

    def test_aim_preview_does_not_consume_and_actual_hit_matches(self):
        self.assertEqual(hit_percent(self.kite,self.enemy,self.gun),75)
        activate_skill(self.kite,"AIM")
        before = copy.deepcopy(self.kite)
        chance,damage,_,_ = game.battle_forecast(self.kite,self.enemy,self.gun)
        self.assertEqual(chance,95)
        self.assertEqual(self.kite,before)
        game.begin_player_exchange(self.kite,self.enemy,self.gun)
        with patch.object(game,"roll_attack",return_value=94):
            self.assertEqual(game.resolve_current_strike(),damage)
        self.assertNotIn("skill",self.kite)
        self.assertFalse(can_use_skill(self.kite))
        self.assertEqual(self.gun["ammo"],7)

    def test_aim_consumed_on_miss_but_not_empty_ammo(self):
        activate_skill(self.kite,"AIM")
        self.gun["ammo"]=0
        self.assertEqual(resolve_attack(self.kite,self.enemy,weapon=self.gun,roll=0),0)
        self.assertEqual(self.kite["skill"],"AIM")
        self.gun["ammo"]=1
        self.assertEqual(resolve_attack(self.kite,self.enemy,weapon=self.gun,roll=99),0)
        self.assertNotIn("skill",self.kite)
        self.assertEqual(self.gun["ammo"],0)

    def test_evasion_stacks_with_reaction_and_consumes_only_on_incoming(self):
        activate_skill(self.kite,"EVA")
        self.assertEqual(hit_percent(self.enemy,self.kite),45)
        # Firing on another enemy doesn't consume defensive skill.
        resolve_attack(self.kite,self.enemy,weapon=self.gun,roll=99)
        self.assertEqual(self.kite["skill"],"EVA")
        game.open_kite_reaction(self.enemy,self.kite)
        game.reaction_choice=2
        game.draw_reaction()
        self.assertIn("E1>RK 20%",[t for t,_,_ in fake_display.text])
        game.begin_incoming()
        with patch.object(game,"roll_attack",return_value=20):
            self.assertEqual(game.resolve_current_strike(),0)
        self.assertNotIn("skill",self.kite)
        self.assertFalse(can_use_skill(self.kite))
        self.assertEqual(hit_percent(self.enemy,self.kite),65)

    def test_aim_can_help_counter_without_spending_ally_turn(self):
        activate_skill(self.kite,"AIM")
        self.kite["acted"]=False
        self.assertEqual(resolve_attack(self.kite,self.enemy,weapon=self.gun,roll=94,mark_acted=False),
                         damage_for(self.kite,self.enemy,self.gun["power"]))
        self.assertFalse(self.kite["acted"])
        self.assertNotIn("skill",self.kite)

    def test_status_displays_effective_skill_and_upgrades(self):
        self.kite.update(accuracy=10,evasion=30,armor=130,hp=900,max_hp=900)
        activate_skill(self.kite,"EVA")
        game.draw_status_screen(self.kite)
        self.assertIn("HIT10 EVA50",[t for t,_,_ in fake_display.text])
        self.assertTrue(all(x+6*len(t)<=72 and y+8<=40 for t,x,y in fake_display.text))
        self.assertEqual([y for _,_,y in fake_display.text],[0,8,16,24,32])

    def test_menu_activation_cancel_and_layout(self):
        game.cursor_x,game.cursor_y=self.kite["x"],self.kite["y"]
        game.state=game.STATE_MAP
        game.menu_index=0
        self.press("A")
        for _ in range(4): self.press("D")
        self.press("A")
        self.assertEqual(game.state,game.STATE_SKILL)
        game.draw_map()
        self.assertIn("AIM HIT+20",[t for t,_,_ in fake_display.text])
        self.assertIn("EVA EVA+20",[t for t,_,_ in fake_display.text])
        self.assertTrue(all(x+6*len(t)<=72 and y+8<=40 for t,x,y in fake_display.text))
        self.press("B")
        self.assertEqual(game.state,game.STATE_COMMAND)
        self.assertTrue(can_use_skill(self.kite))
        self.press("A")
        self.press("D")
        self.press("A")
        self.assertEqual(game.state,game.STATE_COMMAND)
        self.assertEqual(self.kite["skill"],"EVA")
        game.draw_map()
        self.assertIn("EVA*", [t for t,_,_ in fake_display.text])
        self.assertTrue(all(x+6*len(t)<=72 and y+8<=40 for t,x,y in fake_display.text))
        self.press("A")
        self.assertEqual(game.state,game.STATE_COMMAND)
        self.assertFalse(self.kite["acted"])
