import unittest
from unittest.mock import patch
from test_ui import game
import cutins
class RestoredCutinTests(unittest.TestCase):
    def test_recovered_art_and_attack_direction(self):
        game.start_mission(7)
        for uid in ('RF','RZ'):
            unit=next(u for u in game.units if u['id']==uid)
            art=cutins.APPROVED_CUTINS[uid]
            self.assertEqual(len(art),360)
            with patch.object(game.thumby.display,'blit') as blit:
                game.draw_cut_in(unit, 'TEST')
                self.assertIs(blit.call_args.args[0],art)
                self.assertEqual(blit.call_args.args[6],1)
                # Direction is determined by team, not by the graphic itself.
                game.draw_cut_in(dict(unit,team='enemy'),'TEST')
                self.assertEqual(blit.call_args.args[6],0)
