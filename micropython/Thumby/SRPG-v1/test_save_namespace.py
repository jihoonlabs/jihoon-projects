"""저장 이름 변경과 첫 저장 실패에 대한 회귀 검사."""
import copy
import unittest
from unittest.mock import patch

from campaign import CHECKPOINT_KEY, checkpoint_data
from test_checkpoint import FakeSave
from test_ui import fake_thumby, game

OLD = "ThumbySRPG"
NEW = "SteelLink"
MARK = "steellink_save_v1"


class NamespacedSave(FakeSave):
    def __init__(self):
        super().__init__()
        self.files = {OLD: {}, NEW: {}}
        self.opens = []

    def setName(self, name):
        self.opens.append(name)
        self.name = name
        self.persistent = self.files.setdefault(name, {})
        self.pending = copy.deepcopy(self.persistent)

    def save(self, backup=False):
        super().save(backup)
        self.files[self.name] = self.persistent


class SaveNamespaceTests(unittest.TestCase):
    def setUp(self):
        self.backend = NamespacedSave()
        self.old = checkpoint_data(1, 3, [{"SG": 2}, {}, {}, {}, {}], {"SG": 8})
        self.backend.files[OLD] = {CHECKPOINT_KEY: copy.deepcopy(self.old), "other": 42}
        self.original_old = copy.deepcopy(self.backend.files[OLD])
        fake_thumby.saveData = self.backend
        self.addCleanup(self.cleanup)

    def cleanup(self):
        del fake_thumby.saveData
        game.save_backend = game.checkpoint = None
        game.save_failed = False
        game.route_index = 0
        game.experience.clear()
        for opt in game.UPGRADE_OPTIONS:
            opt[3].clear()
        game.start_mission(0)

    def test_old_save_is_visible_and_next_deploy_persists_in_new_namespace(self):
        game.load_checkpoint()
        self.assertEqual(game.checkpoint, self.old)
        self.assertEqual(self.backend.opens, [NEW, OLD, NEW])
        self.assertEqual(self.backend.writes, 0)
        self.assertEqual(self.backend.name, NEW)
        game.resume_checkpoint()
        self.assertEqual((game.route_index, game.mission_index), (1, 3))
        self.assertEqual(game.hp_levels, {"SG": 2})
        self.assertEqual(game.experience, {"SG": 8})
        game.store_checkpoint(4)
        self.assertEqual(self.backend.files[NEW][CHECKPOINT_KEY][:3], [2, 1, 4])
        self.assertTrue(self.backend.files[NEW][MARK])
        self.assertEqual(self.backend.files[OLD], self.original_old)
        game.load_checkpoint()
        self.assertEqual(game.checkpoint[2], 4)

    def test_current_save_takes_priority_even_before_migration_marker(self):
        current = checkpoint_data(0, 6, [{}, {}, {}, {}, {}])
        self.backend.files[NEW][CHECKPOINT_KEY] = current
        game.load_checkpoint()
        self.assertEqual(game.checkpoint, current)
        self.assertEqual(self.backend.opens, [NEW])
        self.assertEqual(self.backend.writes, 0)
        game.clear_checkpoint()
        game.load_checkpoint()
        self.assertIsNone(game.checkpoint)
        self.assertEqual(self.backend.opens, [NEW, NEW])
        self.assertEqual(self.backend.files[OLD], self.original_old)

    def test_legacy_clear_never_resurrects_old_save(self):
        game.load_checkpoint()
        game.clear_checkpoint()
        self.assertNotIn(CHECKPOINT_KEY, self.backend.files[NEW])
        self.assertTrue(self.backend.files[NEW][MARK])
        game.load_checkpoint()
        self.assertIsNone(game.checkpoint)
        self.assertEqual(self.backend.files[OLD], self.original_old)

    def test_first_migration_write_failure_rolls_back_checkpoint_and_marker(self):
        game.load_checkpoint()
        previous = copy.deepcopy(self.backend.files[NEW])
        self.backend.fail = True
        game.write_checkpoint(checkpoint_data(1, 4, [{}, {}, {}, {}, {}]))
        self.assertEqual(game.checkpoint, self.old)
        self.assertTrue(game.save_failed)
        self.assertEqual(self.backend.pending, previous)
        self.backend.fail = False
        self.backend.setItem("unrelated", 1)
        self.backend.save(True)
        self.assertNotIn(MARK, self.backend.files[NEW])
        self.assertNotIn(CHECKPOINT_KEY, self.backend.files[NEW])
        game.load_checkpoint()
        self.assertEqual(game.checkpoint, self.old)
        self.assertEqual(self.backend.files[OLD], self.original_old)

    def test_failed_namespace_restore_disables_writes_to_old_save(self):
        real_set_name = self.backend.setName
        def broken(name):
            if name == NEW and self.backend.opens == [NEW, OLD]:
                raise OSError("test new namespace inaccessible")
            real_set_name(name)
        with patch.object(self.backend, "setName", side_effect=broken):
            game.load_checkpoint()
        self.assertTrue(game.save_failed)
        self.assertIsNone(game.save_backend)
        game.write_checkpoint(self.old)
        self.assertEqual(self.backend.files[OLD], self.original_old)
        self.assertEqual(self.backend.writes, 0)

    def test_corrupt_current_checkpoint_does_not_fall_back_or_overwrite(self):
        corrupt = [99, 1, 4, []]
        self.backend.files[NEW][CHECKPOINT_KEY] = corrupt
        game.load_checkpoint()
        self.assertTrue(game.save_failed)
        self.assertIsNone(game.checkpoint)
        self.assertEqual(self.backend.opens, [NEW])
        self.assertEqual(self.backend.files[NEW][CHECKPOINT_KEY], corrupt)
        self.assertEqual(self.backend.files[OLD], self.original_old)

    def test_marker_already_present_skips_legacy_even_if_new_checkpoint_absent(self):
        self.backend.files[NEW][MARK] = True
        game.load_checkpoint()
        self.assertIsNone(game.checkpoint)
        self.assertEqual(self.backend.opens, [NEW])
        self.assertEqual(self.backend.writes, 0)
