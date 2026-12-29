"""근접 필살기는 접근 → 컷인 → 접촉 타격 → 피해 판정 순서다."""
import unittest
from unittest.mock import patch
from test_ui import game
from finisher_fx import action_ticks

class MeleeFinisherTests(unittest.TestCase):
    def test_all_melee_finishers_show_both_units_before_and_after_cutin(self):
        game.start_mission(7)
        self.addCleanup(game.start_mission,0)
        for uid in ("SM","ST","SB","SX"):
            a=next(u for u in game.units if u["id"]==uid)
            d=next(u for u in game.units if u["id"]=="E2")
            w=a["weapons"][-1]
            game.queue_attack(a,d,w)
            with patch.object(game,"draw_combat_mech") as draw, patch.object(game,"resolve_current_strike",return_value=99) as resolve:
                for _ in range(10): game.update_attack()
                self.assertEqual((game.attack_phase,game.attack_timer),(5,0))
                game.draw_attack();self.assertEqual(draw.call_count,2)
                self.assertEqual(draw.call_args_list[0].args[2],5)
                for _ in range(5):game.update_attack()
                draw.reset_mock();game.draw_attack();self.assertEqual(draw.call_count,2)
                self.assertEqual(draw.call_args_list[0].args[2],30)
                game.update_attack();self.assertEqual(game.attack_phase,1)
                for _ in range(12):game.update_attack()
                self.assertEqual(game.attack_phase,2);resolve.assert_not_called()
                draw.reset_mock();game.draw_attack();self.assertEqual(draw.call_count,2)
                self.assertEqual(draw.call_args_list[0].args[2],30)
                for _ in range(action_ticks(w["effect"])-1):game.update_attack()
                resolve.assert_not_called();game.update_attack();resolve.assert_called_once()
                self.assertEqual((game.attack_phase,game.attack_damage),(3,99))

    def test_ranged_finisher_remains_single_unit_preparation(self):
        game.start_mission(7)
        self.addCleanup(game.start_mission,0)
        a=next(u for u in game.units if u["id"]=="RK");d=next(u for u in game.units if u["id"]=="E2")
        game.queue_attack(a,d,a["weapons"][-1]);game.attack_phase=5;game.attack_timer=3
        with patch.object(game,"draw_combat_mech") as draw:
            game.draw_attack();self.assertEqual(draw.call_count,1)
