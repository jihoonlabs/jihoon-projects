"""Ship repair/resupply is a bounded, deliberate action, not a free refresh."""
import copy
import unittest
from unittest.mock import patch
from rules import apply_support, support_preview, reset_turn
from test_ui import game,fake_thumby,fake_display

class ShipSupportTests(unittest.TestCase):
    def setUp(self):
        game.route_index=0
        game.start_mission(0)
        self.addCleanup(game.start_mission,0)
        self.ship=next(u for u in game.units if u["id"]=="SH")
        self.kite=next(u for u in game.units if u["id"]=="RK")
        self.kite.update(x=1,y=0,hp=200)
        self.kite["weapons"][1]["ammo"]=7
        self.kite["weapons"][-1]["ammo"]=0

    def press(self,keys):
        for key in keys:
            button=getattr(fake_thumby,"button"+key)
            button.edge=True
            try: game.update()
            finally: button.edge=False

    def test_repair_ammo_and_no_refresh(self):
        self.kite["acted"]=True
        self.kite["moved"]=True
        self.assertEqual(support_preview(self.ship,self.kite),(120,0,2))
        self.assertTrue(apply_support(self.ship,self.kite))
        self.assertEqual((self.kite["hp"],self.kite["weapons"][1]["ammo"],
                          self.kite["weapons"][-1]["ammo"],self.ship["en"]),(320,8,1,52))
        self.assertTrue(self.kite["acted"] and self.kite["moved"] and self.ship["acted"])
        self.assertFalse(apply_support(self.ship,self.kite))
        reset_turn(game.units)
        self.assertEqual(support_preview(self.ship,self.kite),(80,0,1))
        self.assertTrue(apply_support(self.ship,self.kite))
        self.assertEqual(self.kite["hp"],400)
        self.assertEqual(self.kite["weapons"][-1]["ammo"],2)
        reset_turn(game.units)
        self.assertIsNone(support_preview(self.ship,self.kite))

    def test_en_resupply_and_reject_bad_targets(self):
        rz=next(u for u in game.units if u["id"]=="RZ")
        rz.update(x=0,y=1,en=25)
        self.assertEqual(support_preview(self.ship,rz),(0,5,0))
        for target in (None,self.ship,dict(rz,team="enemy"),dict(rz,hp=0),dict(rz,x=1,y=1)):
            self.assertIsNone(support_preview(self.ship,target))
        self.ship["en"]=7
        self.assertFalse(apply_support(self.ship,rz))
        self.assertEqual(rz["en"],25)

    def test_ui_auto_select_preview_commit_and_cancel(self):
        game.cursor_x,game.cursor_y=0,0
        self.press("A")
        game.draw_map()
        self.assertIn("SUPP",[t for t,_,_ in fake_display.text])
        self.press("UA") # wrap from MOVE to SUPP
        self.assertEqual(game.state,game.STATE_SUPPORT)
        self.assertEqual((game.cursor_x,game.cursor_y),(1,0))
        before=copy.deepcopy(game.units)
        game.draw_map()
        self.assertIn("RK HP+120",[t for t,_,_ in fake_display.text])
        self.assertIn("EN+0 A+2",[t for t,_,_ in fake_display.text])
        self.assertEqual(game.units,before)
        self.press("B")
        self.assertEqual(game.state,game.STATE_COMMAND)
        self.assertEqual(game.units,before)
        self.press("AA")
        self.assertEqual(game.state,game.STATE_MAP)
        self.assertEqual(self.kite["hp"],320)
        self.assertTrue(self.ship["acted"])

    def test_last_support_action_advances_turn_once(self):
        for u in game.units:
            if u["team"]=="ally" and u is not self.ship: u["acted"]=True
        game.cursor_x,game.cursor_y=0,0
        with patch.object(game,"enemies_turn") as enemies:
            self.press("AUAA")
            enemies.assert_called_once()
        self.assertTrue(self.ship["acted"])
