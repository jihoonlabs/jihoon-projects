import copy
import unittest

from campaign import CHECKPOINT_KEY, checkpoint_data, valid_checkpoint
from test_ui import fake_display, fake_thumby, game


class FakeSave:
    def __init__(self):
        self.persistent = {}
        self.pending = {}
        self.fail = False
        self.writes = 0

    def setName(self, name):
        self.name = name
        self.pending = copy.deepcopy(self.persistent)

    def getItem(self, key):
        return self.pending.get(key)

    def setItem(self, key, value):
        self.pending[key] = copy.deepcopy(value)

    def delItem(self, key):
        self.pending.pop(key, None)

    def save(self, backup=False):
        if self.fail:
            raise OSError("test storage full")
        assert backup
        self.persistent = copy.deepcopy(self.pending)
        self.writes += 1


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.backend = FakeSave()
        fake_thumby.saveData = self.backend
        game.load_checkpoint()
        for option in game.UPGRADE_OPTIONS:
            option[3].clear()
        game.experience.clear()
        game.route_index = 0
        game.state = game.STATE_TITLE

    def tearDown(self):
        del fake_thumby.saveData
        game.save_backend = game.checkpoint = None
        game.save_failed = False
        for option in game.UPGRADE_OPTIONS:
            option[3].clear()
        game.experience.clear()
        game.route_index = 0
        game.start_mission(0)

    def press(self, key):
        button = getattr(fake_thumby,"button"+key)
        button.edge = True
        try:
            game.update()
        finally:
            button.edge = False

    def test_save_only_on_confirmed_deployments_and_resume(self):
        self.press("R")
        self.press("A")
        self.assertEqual(self.backend.name,"ThumbySRPG")
        self.assertEqual(self.backend.writes,1)
        self.assertEqual(game.checkpoint[:3],[2,1,0])
        game.state = game.STATE_VICTORY
        self.press("A")
        self.press("A")  # HP purchase, not yet persisted
        self.assertEqual(self.backend.writes,1)
        self.press("B")  # deploy stage two
        self.assertEqual(self.backend.writes,2)
        self.assertEqual(game.checkpoint[:3],[2,1,1])
        self.assertEqual(game.hp_levels,{"SG":1})
        game.units[0]["hp"] = 1
        game.state = game.STATE_DEFEAT
        self.press("A")
        self.assertEqual(self.backend.writes,2)
        # New application session reloads from persisted storage.
        game.hp_levels.clear()
        game.experience.clear()
        game.route_index = 0
        game.state = game.STATE_TITLE
        game.load_checkpoint()
        self.press("B")
        self.assertEqual((game.route_index,game.mission_index),(1,1))
        self.assertEqual(game.units[0]["hp"],550)
        self.assertEqual(game.hp_levels,{"SG":1})
        self.assertEqual(self.backend.writes,2)

    def test_confirm_new_game_before_replacing_save(self):
        self.press("A")
        game.store_checkpoint(3)
        captured = copy.deepcopy(self.backend.persistent)
        game.state = game.STATE_TITLE
        self.press("R")
        self.press("A")
        self.assertEqual(game.state,game.STATE_NEW_CONFIRM)
        self.press("B")
        self.assertEqual(self.backend.persistent,captured)
        self.press("A")
        self.press("A")
        self.assertEqual((game.route_index,game.mission_index),(1,0))
        self.assertEqual(game.hp_levels,{})
        self.assertEqual(game.checkpoint[:3],[2,1,0])

    def test_final_clear_restores_title_without_checkpoint(self):
        self.press("A")
        game.start_mission(7)
        game.store_checkpoint(7)
        game.state = game.STATE_VICTORY
        self.press("A")
        self.assertEqual(game.state,game.STATE_TITLE)
        self.assertIsNone(game.checkpoint)
        self.assertNotIn(CHECKPOINT_KEY,self.backend.persistent)

    def test_corruption_and_save_failure_do_not_break_play(self):
        self.backend.persistent[CHECKPOINT_KEY] = [1,99,0,[]]
        game.load_checkpoint()
        self.assertIsNone(game.checkpoint)
        self.assertTrue(game.save_failed)
        self.backend.fail = True
        self.press("A")
        self.assertEqual(game.state,game.STATE_MAP)
        self.assertIsNone(game.checkpoint)
        self.assertTrue(game.save_failed)

    def test_validation_rejects_bad_keys_levels_and_versions(self):
        levels = [{"SG":10},{},{},{},{}]
        good = checkpoint_data(1,3,levels)
        self.assertTrue(valid_checkpoint(good))
        self.assertFalse(valid_checkpoint([2,1,3,levels]))
        self.assertFalse(valid_checkpoint([1,1,8,levels]))
        self.assertFalse(valid_checkpoint([1,True,3,levels]))
        for invalid in ({"E1":1},{"SG":11},{"SG":-1},{"SG":True},{"SG":"1"}):
            self.assertFalse(valid_checkpoint(checkpoint_data(0,3,[invalid,{},{},{},{}])))
        self.assertFalse(valid_checkpoint(checkpoint_data(0,3,[{},{"RK":1},{},{},{}])))

    def test_checkpoint_snapshots_do_not_share_mutable_upgrade_dicts(self):
        levels = [{"SG":1},{},{},{},{}]
        data = checkpoint_data(1,1,levels)
        levels[0]["SG"]=2
        self.assertEqual(data[3][0],{"SG":1})
