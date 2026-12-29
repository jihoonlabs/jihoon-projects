"""회피/일반 공격 화면 회귀 검증 (게임 수치는 그대로)."""
import unittest
from unittest.mock import patch
from finisher_fx import evade_offset, draw_basic_fx
from test_battle_polish import BoundedDisplay
from test_ui import game

class MotionTests(unittest.TestCase):
    def test_evade_moves_diagonally_and_returns(self):
        positions=[evade_offset(t) for t in range(12)]
        self.assertEqual(positions[0], (0,0))
        self.assertEqual(positions[3], (16,-4))
        self.assertEqual(positions[-1], (0,0))
        self.assertEqual(positions[6], (16,-4))
        self.assertTrue(all(positions[t][0] >= positions[t-1][0] for t in range(1,4)))
        self.assertTrue(all(0<=x<=16 and -4<=y<=0 for x,y in positions))

    def test_basic_weapon_marks_distinct_and_fit_native_action_lane(self):
        frames=set()
        for style in ('shot','beam','blade','fist'):
            display=BoundedDisplay()
            draw_basic_fx(display,style,6,30 if style in ('blade','fist') else 5)
            self.assertTrue(display.marks)
            frames.add(tuple(display.marks))
        self.assertEqual(len(frames),4)

    def test_evade_moves_in_mirrored_directions(self):
        game.start_mission(0)
        a=next(u for u in game.units if u['id']=='RK')
        e=next(u for u in game.units if u['team']=='enemy')
        for attacker,defender,direction in ((a,e,-1),(e,a,1)):
            game.queue_attack(attacker,defender,a['weapons'][1])
            game.attack_phase=3;game.attack_damage=0
            with patch.object(game,'draw_combat_mech') as draw:
                game.attack_timer=0;game.draw_attack()
                start=draw.call_args_list[-1].args[2:4]
                draw.reset_mock();game.attack_timer=3;game.draw_attack()
                peak=draw.call_args_list[-1].args[2:4]
                self.assertEqual((peak[0]-start[0],peak[1]-start[1]),(16,-4))
                # BattleDisplay mirrors the actual x coordinate for allied attackers.
                self.assertEqual(draw.call_args_list[-1].args[0].mirror,direction==-1)
