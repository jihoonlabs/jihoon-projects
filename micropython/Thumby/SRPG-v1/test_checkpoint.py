import copy
import unittest
from unittest.mock import patch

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

    def hasItem(self, key):
        return key in self.pending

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

    def test_failed_stage_save_is_visible_without_blocking_play(self):
        self.press("A")
        old = copy.deepcopy(self.backend.persistent)
        self.backend.fail = True
        game.state = game.STATE_VICTORY
        self.press("A")
        self.press("B")
        self.assertEqual((game.state,game.mission_index),(game.STATE_MAP,1))
        self.assertTrue(game.save_failed)
        self.assertEqual(self.backend.persistent,old)
        game.draw_map()
        self.assertIn("SAVE ERR",[t for t,_,_ in fake_display.text])
        self.assertTrue(all(x+6*len(t)<=72 for t,x,_ in fake_display.text))
        self.press("A")
        self.assertEqual(game.state,game.STATE_COMMAND)
        self.press("B")
        self.backend.fail=False
        game.store_checkpoint(1)
        self.assertFalse(game.save_failed)
        game.draw_map()
        self.assertNotIn("SAVE ERR",[t for t,_,_ in fake_display.text])
        self.assertEqual(self.backend.persistent[CHECKPOINT_KEY][:3],[2,0,1])

    def test_memory_error_on_deployment_keeps_previous_checkpoint_and_warning(self):
        self.press("A")
        previous = copy.deepcopy(self.backend.persistent)
        with patch.object(self.backend, "save", side_effect=MemoryError):
            game.state = game.STATE_VICTORY
            self.press("A")
            self.press("B")
        self.assertEqual((game.state, game.mission_index), (game.STATE_MAP, 1))
        self.assertTrue(game.save_failed)
        self.assertEqual(self.backend.persistent, previous)
        self.assertEqual(game.checkpoint, previous[CHECKPOINT_KEY])
        game.store_checkpoint(1)
        self.assertFalse(game.save_failed)
        self.assertEqual(game.checkpoint[:3], [2, 0, 1])

    def test_failed_checkpoint_does_not_leak_into_later_save(self):
        self.press("A")
        previous = copy.deepcopy(self.backend.persistent[CHECKPOINT_KEY])
        with patch.object(self.backend, "save", side_effect=MemoryError):
            game.store_checkpoint(1)
        self.assertTrue(game.save_failed)
        self.assertEqual(game.checkpoint, previous)
        self.backend.setItem("other", 1)
        self.backend.save(True)
        self.assertEqual(self.backend.persistent[CHECKPOINT_KEY], previous)
        self.assertEqual(self.backend.persistent["other"], 1)
        game.load_checkpoint()
        self.assertEqual(game.checkpoint, previous)

    def test_failed_first_save_and_clear_do_not_leak_into_later_save(self):
        with patch.object(self.backend, "save", side_effect=OSError):
            game.store_checkpoint(0)
        self.backend.save(True)
        self.assertNotIn(CHECKPOINT_KEY, self.backend.persistent)
        game.store_checkpoint(0)
        previous = copy.deepcopy(self.backend.persistent[CHECKPOINT_KEY])
        with patch.object(self.backend, "save", side_effect=MemoryError):
            game.clear_checkpoint()
        self.backend.save(True)
        self.assertEqual(self.backend.persistent[CHECKPOINT_KEY], previous)
        self.assertEqual(game.checkpoint, previous)

    def test_failed_rollback_disables_further_game_saves(self):
        self.press("A")
        previous = copy.deepcopy(self.backend.persistent)
        real_set = self.backend.setItem
        def set_once(key, value):
            if value == previous[CHECKPOINT_KEY]:
                raise MemoryError("rollback allocation")
            real_set(key, value)
        with patch.object(self.backend, "setItem", side_effect=set_once):
            with patch.object(self.backend, "save", side_effect=MemoryError):
                game.store_checkpoint(1)
        self.assertTrue(game.save_failed)
        self.assertIsNone(game.save_backend)
        game.store_checkpoint(2)
        self.assertEqual(self.backend.persistent, previous)

    def test_memory_error_in_checkpoint_creation_load_and_clear_is_reported(self):
        self.press("A")
        previous = copy.deepcopy(self.backend.persistent)
        with patch.object(game, "checkpoint_data", side_effect=MemoryError):
            game.store_checkpoint(1)
        self.assertTrue(game.save_failed)
        self.assertEqual(self.backend.persistent, previous)
        with patch.object(self.backend, "save", side_effect=MemoryError):
            game.clear_checkpoint()
        self.assertTrue(game.save_failed)
        self.assertEqual(game.checkpoint, previous[CHECKPOINT_KEY])
        with patch.object(self.backend, "setName", side_effect=MemoryError):
            game.load_checkpoint()
        self.assertTrue(game.save_failed)
        self.assertIsNone(game.checkpoint)

    def test_stage_transition_releases_old_runtime_refs_before_new_roster(self):
        self.press("A")
        old_ally = game.units[0]
        game.selected_unit = game.inspect_unit = old_ally
        game.move_range_cache = {(0,0): 0}
        game.POSE_FRAMES[("test",)] = bytearray(48)
        original = game.stage_units
        def fresh_roster(*args, **kwargs):
            self.assertEqual(game.units, [])
            self.assertEqual(game.terrain, game.stage_terrain(1, game.ROUTES[0]))
            self.assertIsNone(game.selected_unit)
            self.assertIsNone(game.inspect_unit)
            self.assertIsNone(game.move_range_cache)
            self.assertEqual(game.POSE_FRAMES, {})
            collect.assert_called_once()
            return original(*args, **kwargs)
        with patch.object(game.gc, "collect", wraps=game.gc.collect) as collect:
            with patch.object(game, "stage_units", side_effect=fresh_roster):
                game.start_mission(1)
        self.assertEqual(game.state, game.STATE_MAP)
        self.assertIsNot(game.units[0], old_ally)

    def test_kite_upgrade_level_and_retry_keep_only_deployment_state(self):
        from rules import award_experience, ai_level
        self.press("A")
        allies=[u for u in game.units if u["team"]=="ally"]
        kite=next(u for u in allies if u["id"]=="RK")
        award_experience(kite,4)
        kite["charge"]=2
        kite["weapons"][3]["ammo"]=1
        game.state=game.STATE_VICTORY
        self.press("A")
        for _ in range(allies.index(kite)):
            self.press("D")
        self.press("A")
        game.draw_intermission()
        self.assertIn("HP470 1/10",[t for t,_,_ in fake_display.text])
        self.press("B")
        kite=next(u for u in game.units if u["id"]=="RK")
        self.assertEqual((kite["xp"],ai_level(kite),kite["hp"],kite["max_hp"],kite["charge"]),(4,2,470,470,0))
        self.assertEqual([w.get("ammo") for w in kite["weapons"]],[None,8,6,2])
        saved=copy.deepcopy(self.backend.persistent[CHECKPOINT_KEY])
        self.assertEqual((saved[:3],saved[3][0],saved[4]["RK"]),([2,0,1],{"RK":1},4))
        award_experience(kite,4)
        kite.update(hp=100,charge=2)
        kite["weapons"][3]["ammo"]=0
        game.state=game.STATE_DEFEAT
        self.press("A")
        kite=next(u for u in game.units if u["id"]=="RK")
        self.assertEqual((kite["xp"],kite["hp"],kite["charge"],kite["weapons"][3]["ammo"]),(4,470,0,2))
        self.assertEqual(self.backend.persistent[CHECKPOINT_KEY],saved)
        game.load_checkpoint()
        game.state=game.STATE_TITLE
        self.press("B")
        kite=next(u for u in game.units if u["id"]=="RK")
        self.assertEqual((game.mission_index,kite["xp"],kite["hp"],kite["charge"]),(1,4,470,0))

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
