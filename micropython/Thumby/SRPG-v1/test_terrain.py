"""Traversable cover affects forecast and actual strike consistently."""
import unittest
from unittest.mock import patch
from rules import (hit_percent,damage_for,resolve_attack,terrain_armor,terrain_evasion,
                   preview_move,undo_move)
from campaign import stage_terrain, ROUTES, STAGE_COUNT
from test_ui import game,fake_display

class TerrainTests(unittest.TestCase):
    def setUp(self):
        game.route_index=0
        game.start_mission(0)
        self.addCleanup(game.start_mission,0)
        self.kite=next(u for u in game.units if u["id"]=="RK")
        self.defender=next(u for u in game.units if u["id"]=="E2")
        self.defender.update(x=4,y=0,airborne=False)
        self.weapon=self.kite["weapons"][1]
        self.base_damage=damage_for(self.kite,self.defender,self.weapon["power"])
        self.base_hit=hit_percent(self.kite,self.defender,self.weapon)

    def test_every_route_has_traversable_cover(self):
        for route in ROUTES:
            for i in range(STAGE_COUNT):
                self.assertTrue(any("C" in row for row in stage_terrain(i,route)))

    def test_armor_evasion_and_air_exception(self):
        self.assertEqual(game.terrain[0][4],"C")
        self.assertEqual(terrain_armor(self.defender,game.terrain),self.defender["armor"]+30)
        self.assertEqual(terrain_evasion(self.defender,game.terrain),self.defender.get("evasion",0)-5)
        self.assertLess(damage_for(self.kite,self.defender,self.weapon["power"],game.terrain),self.base_damage)
        self.assertEqual(hit_percent(self.kite,self.defender,self.weapon,game.terrain),min(100,self.base_hit+5))
        self.defender["airborne"]=True
        self.assertEqual(damage_for(self.kite,self.defender,self.weapon["power"],game.terrain),self.base_damage)
        self.assertEqual(hit_percent(self.kite,self.defender,self.weapon,game.terrain),self.base_hit)

    def test_forecast_consistent_with_confirmed_attack(self):
        before=self.defender["hp"]
        chance,damage,choice,_=game.battle_forecast(self.kite,self.defender,self.weapon)
        game.begin_player_exchange(self.kite,self.defender,self.weapon)
        with patch.object(game,"roll_attack",return_value=0):
            self.assertEqual(game.resolve_current_strike(),damage)
        self.assertEqual(self.defender["hp"],before-damage)
        self.assertEqual(chance,min(100,self.base_hit+5))

    def test_move_and_undo_recompute_terrain(self):
        self.defender.update(x=7,y=2)
        self.assertTrue(preview_move(self.kite,(4,0),game.units,game.terrain))
        self.assertEqual(terrain_armor(self.kite,game.terrain),self.kite["armor"]+30)
        self.assertTrue(undo_move(self.kite,game.units,game.terrain))
        self.assertEqual(terrain_armor(self.kite,game.terrain),self.kite["armor"])
        game.selected_unit=self.kite
        game.state=game.STATE_MOVE
        game.cursor_x,game.cursor_y=4,0
        game.draw_map()
        self.assertTrue(any(t.endswith(" C") for t,_,_ in fake_display.text))
