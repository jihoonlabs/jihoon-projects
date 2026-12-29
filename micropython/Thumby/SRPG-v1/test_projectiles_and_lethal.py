"""무장 모양만 달라지고 전투 판정과 생존 규칙은 유지된다."""
import unittest
from unittest.mock import patch
from rules import create_units
from finisher_fx import action_ticks, draw_finisher_fx, draw_incoming_fx, draw_hit_spark
from test_battle_polish import BoundedDisplay
from test_ui import game, fake_thumby

class ProjectileTests(unittest.TestCase):
    def test_missile_shell_and_bullet_shapes_differ(self):
        d=BoundedDisplay();marks=[]
        for effect in ('MISSILE','SHELL','BURST'):
            d.fill(1);self.assertTrue(draw_finisher_fx(d,effect,2,5));marks.append(tuple(d.marks))
        self.assertEqual(len(set(marks)),3)
        self.assertEqual(action_ticks('MISSILE'),8)
        self.assertEqual(action_ticks('SHELL'),8)
        for hit in (False,True):
            for eff in ('MISSILE','SHELL'):
                for t in range(3):
                    d.fill(1);draw_incoming_fx(d,'shot',eff,t,hit);self.assertTrue(d.marks)

    def test_ordinary_hit_is_single_spark_and_not_explosion(self):
        display=BoundedDisplay();draw_hit_spark(display,2);self.assertTrue(display.marks)
        display.fill(1);draw_hit_spark(display,5);self.assertEqual(display.marks,[])
        game.start_mission(0)
        a=next(u for u in game.units if u['id']=='RK');b=next(u for u in game.units if u['id']=='E1')
        game.queue_attack(a,b,a['weapons'][1]);game.attack_phase=3;game.attack_timer=3;game.attack_damage=40
        with patch.object(game,'draw_hit_spark') as hit,patch.object(game,'draw_impact') as explosion:
            game.draw_attack();hit.assert_called_once();explosion.assert_not_called()
            b['hp']=0;game.draw_attack();explosion.assert_called_once()

    def test_lethal_attack_skips_status_and_counter_after_explosion_both_directions(self):
        for enemy_attacks in (False,True):
            game.start_mission(0)
            ally=next(u for u in game.units if u['id']=='RK');enemy=next(u for u in game.units if u['team']=='enemy')
            a,b=(enemy,ally) if enemy_attacks else (ally,enemy)
            game.queue_attack(a,b,game.combat_weapons(a)[0]);game.attack_phase=3;game.attack_timer=11;game.attack_damage=100;b['hp']=0
            with patch.object(game,'finish_attack') as finish,patch.object(game,'draw_combat_status') as status,patch.object(game,'draw_battle_units') as blast:
                game.update_attack();self.assertEqual((game.attack_phase,game.attack_timer),(4,11))
                game.draw_attack();blast.assert_called_once();status.assert_not_called()
                game.update_attack();finish.assert_called_once()
            game.start_mission(0)

    def test_nonlethal_results_keep_status_duration(self):
        game.start_mission(0)
        a=next(u for u in game.units if u['id']=='RK');b=next(u for u in game.units if u['team']=='enemy')
        game.queue_attack(a,b,a['weapons'][1]);game.attack_phase=3;game.attack_timer=11;game.attack_damage=30
        game.update_attack();self.assertEqual((game.attack_phase,game.attack_timer),(4,0))
        with patch.object(game,'draw_combat_status') as status:
            game.draw_attack();status.assert_called_once()
