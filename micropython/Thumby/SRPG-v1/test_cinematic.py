"""Opening and ending are view-only, with separate skip/confirm edges."""
import copy
import unittest
from unittest.mock import patch

from campaign import STAGE_COUNT, CHECKPOINT_KEY
from test_checkpoint import FakeSave
from test_ui import game, fake_display, fake_thumby


class CinematicTests(unittest.TestCase):
    def setUp(self):
        self.backend = FakeSave()
        fake_thumby.saveData = self.backend
        game.route_index = 0
        game.load_checkpoint()
        game.start_mission(0)

    def tearDown(self):
        del fake_thumby.saveData
        game.checkpoint = game.save_backend = None
        game.save_failed = False
        game.start_mission(0)

    def step(self, key=None):
        button = getattr(fake_thumby, "button"+key) if key else None
        if button:
            button.edge = True
        try:
            game.update()
        finally:
            if button:
                button.edge = False
        fake_display.pixels.clear()
        fake_display.blits.clear()
        fake_display.rectangles.clear()
        with patch.object(fake_display, "update", create=True):
            game.render()
        for label, x, y in fake_display.text:
            self.assertTrue(0 <= x and x+len(label)*6-1 <= 72 and 0 <= y and y+7 <= 40, label)
        return {label for label, _, _ in fake_display.text}

    def test_cinematic_frames_are_displayed_twice_without_changing_game_fps(self):
        self.assertEqual((game.INTRO_TICKS, game.ENDING_TICKS), (200, 168))
        game.state = game.STATE_INTRO
        with patch.object(game, "draw_intro") as draw, patch.object(fake_display, "update", create=True):
            for tick in (0, 1, 2, 3, 199):
                game.cinematic_frame = tick
                game.render()
            self.assertEqual([c.args[0] for c in draw.call_args_list], [0, 0, 1, 1, 99])
        self.final_victory()
        with patch.object(game, "draw_ending") as draw, patch.object(fake_display, "update", create=True):
            for tick in (0, 1, 2, 167):
                game.cinematic_frame = tick
                game.render()
            self.assertEqual([c.args[0] for c in draw.call_args_list], [0, 0, 1, 83])

    def test_opening_natural_play_does_not_modify_game(self):
        before = copy.deepcopy(game.units)
        game.state, game.cinematic_frame = game.STATE_INTRO, 0
        seen = set()
        with patch.object(game, "roll_attack", side_effect=AssertionError("cinematic RNG")):
            for _ in range(game.INTRO_TICKS):
                seen.update(self.step())
        self.assertTrue({"SNIPE", "SLASH", "REAL RK", "SUPER SM"} <= seen)
        self.assertEqual(game.state, game.STATE_TITLE)
        self.assertEqual(game.units, before)
        self.assertEqual(self.backend.writes, 0)

    def test_opening_skip_requires_second_press_to_start(self):
        for key in ("A", "B"):
            game.state, game.cinematic_frame = game.STATE_INTRO, 0
            self.step(key)
            self.assertEqual(game.state, game.STATE_TITLE)
            self.assertEqual(self.backend.writes, 0)
        self.step("A")
        self.assertEqual(game.state, game.STATE_MAP)
        self.assertEqual(self.backend.writes, 1)

    def test_skip_opening_keeps_existing_save(self):
        game.store_checkpoint(2)
        saved = copy.deepcopy(self.backend.persistent)
        game.state, game.cinematic_frame = game.STATE_INTRO, 0
        self.step("B")
        self.assertEqual(game.state, game.STATE_TITLE)
        self.assertEqual(self.backend.persistent, saved)
        self.step("B")
        self.assertEqual((game.state, game.mission_index), (game.STATE_MAP, 2))

    def final_victory(self):
        game.start_mission(STAGE_COUNT-1)
        game.store_checkpoint(STAGE_COUNT-1)
        for unit in game.units:
            if unit["team"] == "enemy":
                unit["hp"] = 0
        game.units[0]["hp"] = 0  # defeated ally must not appear in epilogue
        self.assertEqual(game.show_mission_result(), "victory")
        self.assertEqual(game.cinematic_frame, 0)

    def test_ending_natural_and_surviving_roster(self):
        self.final_victory()
        before = copy.deepcopy(game.units)
        saved = copy.deepcopy(self.backend.persistent)
        seen = set()
        with patch.object(game, "roll_attack", side_effect=AssertionError("cinematic RNG")):
            for _ in range(game.ENDING_TICKS):
                seen.update(self.step())
        self.assertIn("BOSS DOWN", seen)
        self.assertIn("MISSION END", seen)
        self.assertIn("ROUTE CLEAR", seen)
        self.assertNotIn(game.units[0]["id"], seen)
        self.assertTrue({u["id"] for u in game.units if u["team"]=="ally" and u["hp"]>0} <= seen)
        self.assertEqual(game.units, before)
        self.assertEqual(self.backend.persistent, saved)
        self.step("A")
        self.assertEqual(game.state, game.STATE_TITLE)
        self.assertNotIn(CHECKPOINT_KEY, self.backend.persistent)

    def test_ending_skip_is_not_restart(self):
        for key in ("A", "B"):
            self.final_victory()
            labels = self.step(key)
            self.assertIn("ROUTE CLEAR", labels)
            self.assertEqual(game.state, game.STATE_VICTORY)
            self.assertIn(CHECKPOINT_KEY, self.backend.persistent)
            self.step("A")
            self.assertEqual(game.state, game.STATE_TITLE)
            self.assertNotIn(CHECKPOINT_KEY, self.backend.persistent)
