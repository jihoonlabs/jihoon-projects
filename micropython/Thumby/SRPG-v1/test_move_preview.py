"""Provisional player movement, forecast and committed action boundaries."""
import copy
import unittest
from unittest.mock import patch

from rules import (preview_move, undo_move, commit_move, attackable_count_from,
                   create_units, reachable_tiles, reset_turn, activate_skill)
from test_ui import game,fake_thumby,fake_display


class MovePreviewTests(unittest.TestCase):
    def setUp(self):
        game.route_index=0
        game.start_mission(0)
        self.addCleanup(game.start_mission,0)
        self.kite=next(u for u in game.units if u["id"]=="RK")
        self.scout=next(u for u in game.units if u["id"]=="E1")

    def press(self,keys):
        for key in keys:
            button=getattr(fake_thumby,"button"+key)
            button.edge=True
            try: game.update()
            finally: button.edge=False

    def select_kite(self):
        game.cursor_x,game.cursor_y=self.kite["x"],self.kite["y"]
        self.press("AA")  # select then MOVE
        self.assertEqual(game.state,game.STATE_MOVE)

    def test_move_choice_can_be_undone_then_reselected(self):
        origin=(self.kite["x"],self.kite["y"])
        self.select_kite()
        self.press("RRA")
        self.assertEqual((self.kite["x"],self.kite["y"]),(5,0))
        self.assertEqual(self.kite["move_origin"],origin)
        self.assertTrue(self.kite["moved"])
        self.assertEqual(game.state,game.STATE_COMMAND)
        game.draw_map()
        self.assertIn("B:REV",[t for t,_,_ in fake_display.text])
        self.press("B")
        self.assertEqual(game.state,game.STATE_MOVE)
        self.assertEqual((self.kite["x"],self.kite["y"]),origin)
        self.assertFalse(self.kite["moved"])
        self.assertEqual((game.cursor_x,game.cursor_y),origin)
        self.press("RA")
        self.assertEqual((self.kite["x"],self.kite["y"]),(4,0))

    def test_weapon_cancel_and_invalid_target_keep_undo_available(self):
        self.select_kite()
        self.press("RRA")
        self.press("DAA") # ATK, first weapon, target screen
        self.assertEqual(game.state,game.STATE_TARGET)
        self.press("A") # no legal target at (6,0)
        self.assertEqual(game.state,game.STATE_TARGET)
        self.assertTrue(self.kite["moved"])
        self.assertIn("move_origin",self.kite)
        self.press("BBB")
        self.assertEqual(game.state,game.STATE_MOVE)
        self.assertEqual((self.kite["x"],self.kite["y"]),(3,0))

    def test_end_and_confirmed_attack_commit_move(self):
        self.select_kite()
        self.press("RRA")
        self.press("DDDA") # END
        # END committed: a separate start verifies attack commit.
        self.assertNotIn("move_origin",self.kite)
        self.assertTrue(self.kite["acted"])
        game.start_mission(0)
        self.kite=next(u for u in game.units if u["id"]=="RK")
        self.scout=next(u for u in game.units if u["id"]=="E1")
        self.select_kite()
        self.press("RRA")
        self.kite["charge"] = 2
        self.press("DADDDA") # ATK, choose charged sniper, target
        self.assertEqual(game.state,game.STATE_TARGET)
        game.cursor_x,game.cursor_y=self.scout["x"],self.scout["y"]
        self.press("A")
        self.assertEqual(game.state,game.STATE_ATTACK)
        self.assertNotIn("move_origin",self.kite)
        self.assertEqual((self.kite["x"],self.kite["y"]),(5,0))
        with patch.object(game,"roll_attack",return_value=0):
            self.press("BB")
        self.assertTrue(self.kite["acted"])

    def test_undo_keeps_activated_skill_and_never_recreates_ammo(self):
        self.select_kite()
        self.press("RRA")
        ammo=self.kite["weapons"][-1]["ammo"]
        self.assertTrue(activate_skill(self.kite,"AIM"))
        self.press("B")
        self.assertEqual(self.kite["skill"],"AIM")
        self.assertEqual(self.kite["weapons"][-1]["ammo"],ammo)
        self.assertTrue(self.kite["skill_used"])

    def test_invalid_or_occupied_tile_and_acted_unit_do_not_move(self):
        origin=(self.kite["x"],self.kite["y"])
        before=copy.deepcopy(self.kite)
        self.assertFalse(preview_move(self.kite,(12,9),game.units,game.terrain))
        self.assertFalse(preview_move(self.kite,origin,game.units,game.terrain))
        self.assertFalse(preview_move(self.kite,(3,1),game.units,game.terrain))  # occupied RF
        self.assertEqual(self.kite,before)
        self.kite["acted"]=True
        self.assertFalse(preview_move(self.kite,(4,0),game.units,game.terrain))

    def test_move_forecast_uses_resources_range_and_air_legality(self):
        foe=dict(self.scout,x=4,y=0,hp=10)
        ally=self.kite
        ally["x"],ally["y"]=3,0
        units=[ally,foe]
        self.assertEqual(attackable_count_from(ally,3,0,units),1)
        for w in ally["weapons"]:
            if "ammo" in w: w["ammo"]=0
        self.assertEqual(attackable_count_from(ally,3,0,units),0)
        foe["airborne"]=False
        self.assertEqual(attackable_count_from(ally,3,0,units),1)
        self.assertEqual(attackable_count_from(ally,1,0,units),0)
        game.units=units
        game.selected_unit=ally
        game.state=game.STATE_MOVE
        game.cursor_x,game.cursor_y=3,0
        before=copy.deepcopy(units)
        game.draw_map()
        self.assertIn("M0/4 ATK1",[t for t,_,_ in fake_display.text])
        self.assertEqual(units,before)
        game.cursor_x,game.cursor_y=14,9
        game.draw_map()
        self.assertIn("BLOCKED",[t for t,_,_ in fake_display.text])
        self.assertTrue(all(x+6*len(t)<=72 and y+8<=40 for t,x,y in fake_display.text))

    def test_move_highlight_matches_legal_empty_tiles_after_camera_pan(self):
        self.select_kite()
        for cursor in ((3,0),(7,1),(14,9)):
            game.cursor_x,game.cursor_y=cursor
            legal=reachable_tiles(self.kite,game.units,game.terrain)
            with patch.object(fake_display,"drawFilledRectangle") as fill:
                game.draw_map()
            bright={args[:2] for args,_ in fill.call_args_list if args[2:]==(6,6,1)}
            expected={(1+(x-game.camera_x)*8,1+(y-game.camera_y)*8)
                      for x,y in legal if (x,y)!=(self.kite["x"],self.kite["y"])
                      and game.camera_x<=x<game.camera_x+9
                      and game.camera_y<=y<game.camera_y+5}
            self.assertEqual(bright,expected)
            # The forecast occupies only one row, opposite the cursor.
            self.assertIn((0,32 if (cursor[1]-game.camera_y)*8<16 else 0,72,8,0),
                          [args for args,_ in fill.call_args_list])
        self.press("B")
        with patch.object(fake_display,"drawFilledRectangle") as fill:
            game.draw_map()
        self.assertFalse(any(args[2:]==(6,6,1) for args,_ in fill.call_args_list))

    def test_commit_and_turn_reset_drop_pending_origin(self):
        self.assertTrue(preview_move(self.kite,(4,0),game.units,game.terrain))
        commit_move(self.kite)
        self.assertFalse(undo_move(self.kite,game.units,game.terrain))
        self.assertTrue(self.kite["moved"])
        reset_turn(game.units)
        self.assertFalse(self.kite["moved"])
        self.assertNotIn("move_origin",self.kite)

    def test_move_range_search_once_per_selection_and_refresh_on_undo(self):
        with patch.object(game, "reachable_tiles", wraps=reachable_tiles) as search:
            self.select_kite()
            game.draw_map()
            game.draw_map()
            self.press("R")
            game.draw_map()
            self.assertEqual(search.call_count, 1)
            self.press("A")
            self.assertEqual(game.state, game.STATE_COMMAND)
            self.press("B")
            self.assertEqual(game.state, game.STATE_MOVE)
            game.draw_map()
            self.assertEqual(search.call_count, 2)
            self.press("B")
            self.press("B")
            game.start_mission(1)
            self.kite = next(u for u in game.units if u["id"] == "RK")
            self.select_kite()
            game.draw_map()
            self.assertEqual(search.call_count, 3)
