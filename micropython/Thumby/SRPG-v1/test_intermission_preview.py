"""Check every upgrade preview against compact display bounds and actual value."""
import copy
import unittest
from rules import award_experience,uses_energy
from test_ui import game,fake_display,fake_thumby


class IntermissionPreviewTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(self.cleanup)
        self.cleanup()
        game.start_mission(3)
        game.state=game.STATE_VICTORY
        self.press("A")

    def cleanup(self):
        for opt in game.UPGRADE_OPTIONS:
            opt[3].clear()
        game.experience.clear()
        game.route_index=0
        game.save_failed=False
        game.start_mission(0)

    def press(self,key):
        button=getattr(fake_thumby,"button"+key)
        button.edge=True
        try: game.update()
        finally: button.edge=False

    def texts(self):
        before=copy.deepcopy(game.units)
        groups=copy.deepcopy([opt[3] for opt in game.UPGRADE_OPTIONS])
        game.draw_intermission()
        self.assertEqual(game.units,before)
        self.assertEqual([opt[3] for opt in game.UPGRADE_OPTIONS],groups)
        self.assertTrue(all(x+6*len(t)<=72 and y+8<=40 for t,x,y in fake_display.text))
        return [t for t,_,_ in fake_display.text]

    def test_every_unit_and_stat_preview_and_cap_fit(self):
        allies=[u for u in game.units if u["team"]=="ally"]
        for index,unit in enumerate(allies):
            award_experience(unit,100) # largest HP/LV labels
            game.intermission_index=index
            for stat,opt in enumerate(game.UPGRADE_OPTIONS):
                label,key,step,purchased,deployed,_=opt
                game.intermission_stat=stat
                with self.subTest(unit=unit["id"],stat=label):
                    self.assertIn(label+str(unit[key])+" 0/10",self.texts())
                    if label=="EN" and not uses_energy(unit):
                        self.assertIn("L/R EN N/A",self.texts())
                        self.press("A")
                        self.assertNotIn(unit["id"],purchased)
                        continue
                    self.assertIn("L/R NEXT"+str(unit[key]+step),self.texts())
                    for _ in range(10):self.press("A")
                    self.assertIn(label+str(unit[key]+step*10)+" 10/10",self.texts())
                    self.assertIn("L/R MAX",self.texts())
                    self.assertIn("A:MAX B:NEXT",self.texts())
                    self.press("A")
                    self.assertEqual(purchased[unit["id"]],10)

    def test_save_failure_keeps_upgrade_and_deployment_actions(self):
        game.save_failed=True
        rows=self.texts()
        self.assertIn("SAVE ERR",rows)
        self.assertIn("A:+ B:NEXT",rows)
        self.press("A")
        self.assertEqual(game.hp_levels[game.units[0]["id"]],1)
        self.press("B")
        self.assertEqual((game.state,game.mission_index),(game.STATE_MAP,4))
