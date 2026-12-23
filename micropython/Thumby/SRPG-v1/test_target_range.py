"""Target range markers, legality and compact map header."""
import copy
import unittest
from unittest.mock import patch
from rules import attack_target_error
from test_ui import game, fake_display

class TargetRangeTests(unittest.TestCase):
    def setUp(self):
        game.route_index=0
        game.start_mission(0)
        self.addCleanup(game.start_mission,0)
        self.kite=next(u for u in game.units if u["id"]=="RK")
        self.kite.update(x=4,y=2)
        self.foe=next(u for u in game.units if u["id"]=="E1")
        self.foe.update(x=5,y=2,airborne=True)
        self.far=next(u for u in game.units if u["id"]=="E2")
        self.far.update(x=7,y=2,airborne=False)
        self.ally=next(u for u in game.units if u["id"]=="RV")
        self.ally.update(x=4,y=3)
        game.units=[self.kite,self.foe,self.far,self.ally]
        game.selected_unit=self.kite
        game.selected_weapon=self.kite["weapons"][0]
        game.state=game.STATE_TARGET
        game.cursor_x,game.cursor_y=4,1

    def markers(self):
        before=copy.deepcopy(game.units)
        with patch.object(fake_display,"drawLine") as lines, patch.object(fake_display,"drawRectangle") as rects:
            game.draw_map()
        self.assertEqual(game.units,before)
        markers={(x1,y1) for (x1,y1,x2,y2,c),_ in lines.call_args_list
                 if x2-x1==5 and y1==y2 and x1%8==1 and y1%8==7 and c==1}
        squares={(x,y) for (x,y,w,h,c),_ in rects.call_args_list if (w,h,c)==(4,4,1)}
        return markers,squares

    def marker(self,unit):
        return (unit["x"]-game.camera_x)*8+1,(unit["y"]-game.camera_y)*8+7

    def test_dagger_does_not_mark_air_or_allies_and_gun_marks_air(self):
        marks,squares=self.markers()
        self.assertEqual(marks,set())
        self.assertIn((3*8+2,2*8+2),squares)
        self.assertNotIn((4*8+2,3*8+2),squares)
        self.assertIn("DAG R1 T0",[t for t,_,_ in fake_display.text])
        game.selected_weapon=self.kite["weapons"][1]
        marks,_=self.markers()
        self.assertEqual(marks,{self.marker(self.foe)})
        self.assertIn("SMG R2 T1",[t for t,_,_ in fake_display.text])

    def test_sniper_reach_ammo_and_camera_pan(self):
        game.selected_weapon=self.kite["weapons"][-1]
        game.cursor_x,game.cursor_y=8,1
        marks,_=self.markers()
        self.assertEqual(marks,{self.marker(self.foe),self.marker(self.far)})
        self.assertIn("SNIP R5 T2",[t for t,_,_ in fake_display.text])
        game.selected_weapon["ammo"]=0
        marks,squares=self.markers()
        self.assertEqual(marks,set())
        self.assertEqual(squares,set())
        self.assertIn("SNIP R5 T0",[t for t,_,_ in fake_display.text])

    def test_legality_shared_with_attack_confirmation(self):
        weapon=game.selected_weapon
        self.assertEqual(attack_target_error(self.kite,self.foe,weapon),"NO AIR")
        game.cursor_x,game.cursor_y=self.foe["x"],self.foe["y"]
        game.start_attack(weapon)
        self.assertEqual(game.state,game.STATE_TARGET)
        self.assertEqual(game.message,"NO AIR")
        self.foe["airborne"]=False
        self.assertIsNone(attack_target_error(self.kite,self.foe,weapon))
        game.start_attack(weapon)
        self.assertEqual(game.state,game.STATE_ATTACK)
