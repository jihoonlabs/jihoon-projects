"""Experience growth, support scaling, and stage-boundary save compatibility."""
import copy
import unittest
from rules import ai_level, award_experience, apply_support, support_preview, resolve_attack
from campaign import stage_units, checkpoint_data, valid_checkpoint, CHECKPOINT_KEY
from test_checkpoint import FakeSave
from test_ui import game,fake_thumby,fake_display

class AILevelTests(unittest.TestCase):
    def setUp(self):
        game.experience.clear()
        game.route_index=0
        game.start_mission(0)
        self.addCleanup(game.start_mission,0)
        self.addCleanup(game.experience.clear)
        self.kite=next(u for u in game.units if u["id"]=="RK")
        self.ship=next(u for u in game.units if u["id"]=="SH")
        self.foe=next(u for u in game.units if u["id"]=="E2")

    def test_hit_kill_level_cap_and_enemy_ignored(self):
        self.foe["hp"]=1
        weapon=self.kite["weapons"][1]
        self.assertEqual(resolve_attack(self.kite,self.foe,weapon=weapon,roll=99),0)
        self.assertEqual(self.kite["xp"],0)
        self.assertGreater(resolve_attack(self.kite,self.foe,weapon=weapon,roll=0),0)
        self.assertEqual((self.kite["xp"],ai_level(self.kite)),(3,1))
        award_experience(self.kite,1)
        self.assertEqual((self.kite["max_hp"],self.kite["hp"],self.kite["accuracy"],ai_level(self.kite)),(420,420,1,2))
        award_experience(self.kite,100)
        self.assertEqual((self.kite["xp"],ai_level(self.kite),self.kite["max_hp"]),(36,10,580))
        old=copy.deepcopy(self.kite)
        award_experience(self.kite,100)
        self.assertEqual(self.kite,old)
        award_experience(self.foe,100)
        self.assertNotIn("xp",self.foe)

    def test_support_strength_and_earned_xp(self):
        rz=next(u for u in game.units if u["id"]=="RZ")
        rz.update(x=1,y=0,hp=200,en=0)
        award_experience(self.ship,8)
        self.assertEqual(support_preview(self.ship,rz),(140,12,0))
        self.assertTrue(apply_support(self.ship,rz))
        self.assertEqual((rz["hp"],rz["en"],self.ship["xp"]),(340,12,9))
        self.assertEqual(self.ship["en"],52)

    def test_deployment_uses_experience_not_retry_progress(self):
        award_experience(self.kite,8)
        self.assertEqual(ai_level(self.kite),3)
        game.state=game.STATE_DEFEAT
        self.press("A")
        self.kite=next(u for u in game.units if u["id"]=="RK")
        self.assertEqual(ai_level(self.kite),1)
        award_experience(self.kite,8)
        game.state=game.STATE_VICTORY
        self.press("AB")
        kite=next(u for u in game.units if u["id"]=="RK")
        self.assertEqual((kite["xp"],kite["max_hp"],kite["accuracy"]),(8,440,2))
        self.assertEqual(game.experience["RK"],8)

    def test_v2_checkpoint_and_legacy_migrate(self):
        backend=FakeSave()
        fake_thumby.saveData=backend
        old_backend,old_checkpoint,old_failed=game.save_backend,game.checkpoint,game.save_failed
        upgrades=[{}, {}, {}, {}, {}]
        try:
            backend.persistent[CHECKPOINT_KEY]=[1,0,1,upgrades]
            game.load_checkpoint()
            game.resume_checkpoint()
            self.assertEqual(game.experience,{})
            game.experience["RK"]=12
            game.store_checkpoint(1)
            self.assertEqual(backend.persistent[CHECKPOINT_KEY][:3],[2,0,1])
            self.assertTrue(valid_checkpoint(backend.persistent[CHECKPOINT_KEY]))
            game.experience.clear()
            game.load_checkpoint()
            game.resume_checkpoint()
            kite=next(u for u in game.units if u["id"]=="RK")
            self.assertEqual((kite["xp"],ai_level(kite),kite["hp"]),(12,4,460))
            for bad in ({"RK":37},{"RK":True},{"E1":4},{"RK":-1}):
                self.assertFalse(valid_checkpoint(checkpoint_data(0,1,upgrades,bad)))
        finally:
            game.save_backend,game.checkpoint,game.save_failed=old_backend,old_checkpoint,old_failed
            del fake_thumby.saveData

    def press(self,keys):
        for key in keys:
            button=getattr(fake_thumby,"button"+key)
            button.edge=True
            try: game.update()
            finally: button.edge=False
