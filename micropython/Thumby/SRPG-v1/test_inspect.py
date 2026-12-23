"""Read-only enemy inspection and attack threat display."""
import copy
import unittest
from unittest.mock import patch

from campaign import stage_units, stage_terrain
from rules import MAP_WIDTH,MAP_HEIGHT,reachable_tiles,threat_tile_mask
from enemy_ai import plan_regular_enemy, plan_special_enemy, SCOUT, ARTILLERY
from test_ui import game,fake_display,fake_thumby

FLOOR=("."*MAP_WIDTH,)*MAP_HEIGHT


class InspectTests(unittest.TestCase):
    def setUp(self):
        game.route_index=0
        game.start_mission(0)
        self.addCleanup(game.start_mission,0)

    def press(self,key):
        button=getattr(fake_thumby,"button"+key)
        button.edge=True
        try: game.update()
        finally: button.edge=False

    def test_mask_matches_reachable_origins_and_manhattan_range(self):
        for i in range(8):
            roster=stage_units(i,{})
            terrain=stage_terrain(i,"REAL")
            for e in [u for u in roster if u["team"]=="enemy"]:
                for moving in (False,True):
                    origins=reachable_tiles(e,roster,terrain) if moving else ((e["x"],e["y"]),)
                    actual=threat_tile_mask(e,roster,terrain,moving)
                    self.assertEqual(len(actual),MAP_WIDTH*MAP_HEIGHT)
                    expected=bytearray(int(any(0<abs(x-ox)+abs(y-oy)<=e["range"] for ox,oy in origins))
                                       for y in range(MAP_HEIGHT) for x in range(MAP_WIDTH))
                    self.assertEqual(actual,expected)
                allies=[u for u in roster if u["team"]=="ally"]
                planner=plan_special_enemy if e.get("role") in (SCOUT,ARTILLERY) else plan_regular_enemy
                destination,target=planner(e,allies,roster,terrain)
                if target is not None:
                    self.assertTrue(actual[target["y"]*MAP_WIDTH+target["x"]])

    def test_wall_blocks_movement_extension_not_current_attack(self):
        enemy=dict(x=3,y=3,move=1,range=1,hp=1,team="enemy")
        terrain=list(FLOOR)
        terrain[3]="....#.........."
        now=threat_tile_mask(enemy,[enemy],terrain)
        future=threat_tile_mask(enemy,[enemy],terrain,True)
        self.assertEqual(now[3*MAP_WIDTH+4],1)
        self.assertEqual(future[3*MAP_WIDTH+5],0)
        self.assertEqual(future[3*MAP_WIDTH+1],1)
        self.assertEqual(now[3*MAP_WIDTH+1],0)

    def test_info_and_threat_toggle_do_not_mutate_combat_or_turn(self):
        enemy=next(u for u in game.units if u["team"]=="enemy")
        before=copy.deepcopy(game.units)
        game.cursor_x,game.cursor_y=enemy["x"],enemy["y"]
        self.press("A")
        self.assertEqual(game.state,game.STATE_INSPECT)
        game.draw_map()
        self.assertIn("E1 SCOUT SA",[t for t,_,_ in fake_display.text])
        with patch.object(game,"threat_tile_mask",wraps=threat_tile_mask) as compute:
            self.press("A")
            self.assertEqual(game.state,game.STATE_INSPECT_RANGE)
            self.assertFalse(game.inspect_after_move)
            first=bytes(game.inspect_mask)
            game.draw_map(); game.draw_map()
            self.assertEqual(compute.call_count,1)
            self.assertIn("E1 NOW A:MOV",[t for t,_,_ in fake_display.text])
            self.press("A"); self.assertTrue(game.inspect_after_move)
            game.draw_map()
            self.assertEqual(compute.call_count,2)
            self.assertIn("E1 MOV A:NOW",[t for t,_,_ in fake_display.text])
            self.assertTrue(all(a<=b for a,b in zip(first,game.inspect_mask)))
            self.press("A"); self.assertEqual(bytes(game.inspect_mask),first)
            self.press("A"); self.assertEqual(compute.call_count,2)
            self.press("R")
            self.assertEqual(game.cursor_x,enemy["x"]+1)
            self.press("B")
            self.assertEqual((game.cursor_x,game.cursor_y),(enemy["x"],enemy["y"]))
            self.assertIsNone(game.inspect_mask)
            self.press("B")
            self.assertEqual(game.state,game.STATE_MAP)
        self.assertEqual(game.units,before)
        self.assertEqual(game.turn_number,1)
        self.assertIsNone(game.inspect_unit)

    def test_acted_ally_cannot_reenter_command_but_can_inspect(self):
        ally=game.units[0]
        ally["acted"]=True
        game.cursor_x,game.cursor_y=ally["x"],ally["y"]
        self.press("A")
        self.assertEqual(game.state,game.STATE_INSPECT)
        game.draw_map()
        self.assertTrue(any(t.startswith("HP") for t,_,_ in fake_display.text))
        self.press("A")
        self.assertEqual(game.state,game.STATE_MAP)
        self.assertTrue(ally["acted"])

    def test_all_enemy_and_range_labels_fit_72x40(self):
        game.start_mission(7)
        for enemy in [u for u in game.units if u["team"]=="enemy"]:
            game.inspect_unit=enemy
            game.inspect_now_mask=game.inspect_move_mask=None
            game.cursor_x,game.cursor_y=enemy["x"],enemy["y"]
            game.state=game.STATE_INSPECT
            game.draw_map()
            self.assertTrue(all(x+6*len(t)<=72 and y+8<=40 for t,x,y in fake_display.text))
            for moving in (False,True):
                game.show_inspect_range(moving)
                game.draw_map()
                self.assertTrue(all(x+6*len(t)<=72 and y+8<=40 for t,x,y in fake_display.text))
        game.start_mission(0)
        self.assertIsNone(game.inspect_unit)
        self.assertIsNone(game.inspect_mask)
