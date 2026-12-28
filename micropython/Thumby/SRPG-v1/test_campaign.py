import unittest

from campaign import (HP_CAP, OPENING_COUNT, ROUTES, STAGE_COUNT, stage_layout,
                      stage_terrain, stage_units, upgrade_hp)
from rules import MAP_HEIGHT, MAP_WIDTH, reachable_tiles
from test_ui import fake_display, fake_thumby, game


class CampaignTests(unittest.TestCase):
    def setUp(self):
        game.hp_levels.clear()
        game.experience.clear()
        game.route_index = 0
        game.start_mission(0)

    tearDown = setUp

    def press(self, key):
        button = getattr(fake_thumby, "button" + key)
        button.edge = True
        try:
            game.update()
        finally:
            button.edge = False

    def rendered_text(self):
        fake_display.update = lambda: None
        try:
            game.render()
        finally:
            del fake_display.update
        self.assertTrue(all(x + 6 * len(text) <= 72 and y + 8 <= 40
                            for text, x, y in fake_display.text))
        return [text for text, _, _ in fake_display.text]

    def clear(self):
        # Isolate the actual victory transition from combat difficulty.
        enemies = [u for u in game.units if u["team"] == "enemy"]
        for enemy in enemies:
            enemy["hp"] = 0
        ally = game.units[0]
        enemy = enemies[-1]
        enemy["x"], enemy["y"], enemy["hp"] = ally["x"] + 1, ally["y"], 1
        game.cursor_x, game.cursor_y = ally["x"], ally["y"]
        for key in ("A", "D", "A", "A", "A", "B", "B"):
            self.press(key)
        self.assertEqual(game.state, game.STATE_VICTORY)

    def test_upgrade_cap_is_independent_for_each_unit(self):
        levels = {}
        first, second = stage_units(0, levels)[:2]
        for _ in range(HP_CAP):
            self.assertTrue(upgrade_hp(levels, first))
            self.assertTrue(upgrade_hp(levels, second))
        self.assertFalse(upgrade_hp(levels, first))
        self.assertFalse(upgrade_hp(levels, second))
        self.assertFalse(upgrade_hp(levels, stage_units(0, levels)[-1]))
        stage = stage_units(OPENING_COUNT, levels)
        self.assertEqual([u["hp"] for u in stage[:3]], [1000, 500, 1000])

    def test_routes_have_three_distinct_openings_and_five_shared_maps(self):
        self.assertEqual((OPENING_COUNT, STAGE_COUNT), (3, 8))
        for index in range(STAGE_COUNT):
            real = stage_layout(index, "REAL")
            super_ = stage_layout(index, "SUPER")
            if index < OPENING_COUNT:
                self.assertNotEqual(real, super_)
            else:
                self.assertIs(real, super_)
        for index in (-1, STAGE_COUNT):
            with self.assertRaises(IndexError):
                stage_layout(index, "REAL")

    def test_all_eleven_maps_have_legal_distinct_openings(self):
        maps = set()
        titles = set()
        for route in ROUTES:
            for index in range(STAGE_COUNT):
                with self.subTest(route=route, index=index):
                    terrain = stage_terrain(index, route)
                    units = stage_units(index, {}, route)
                    positions = [(u["x"], u["y"]) for u in units]
                    label, walls, spawns = stage_layout(index, route)
                    self.assertEqual(len(terrain), MAP_HEIGHT)
                    self.assertTrue(all(len(row) == MAP_WIDTH for row in terrain))
                    self.assertEqual(len(positions), len(set(positions)))
                    self.assertTrue(all(0 <= x < MAP_WIDTH and 0 <= y < MAP_HEIGHT
                                        and terrain[y][x] == "." for x, y in positions))
                    self.assertEqual(tuple(positions[-len(spawns):]), spawns)
                    if walls is not None:
                        self.assertEqual(len(walls), len(set(walls)))
                        self.assertTrue(all(0 <= x < MAP_WIDTH and 0 <= y < MAP_HEIGHT
                                            and terrain[y][x] == "#" for x, y in walls))
                    maps.add(terrain)
                    titles.add(label)
        self.assertEqual((len(maps), len(titles)), (11, 11))
        probe = dict(stage_units(1, {})[0], x=4, y=1)
        self.assertIn((5, 1), reachable_tiles(probe, [], stage_terrain(0, "REAL")))
        self.assertNotIn((5, 1), reachable_tiles(probe, [], stage_terrain(1, "REAL")))

    def test_intermission_preview_does_not_double_count_deployed_levels(self):
        self.clear()
        self.press("A")
        self.press("A")
        self.assertIn("HP550 1/10", self.rendered_text())
        self.press("B")
        self.assertEqual(game.units[0]["hp"], 550)
        self.clear()
        self.press("A")
        self.assertIn("HP570 1/10", self.rendered_text())
        self.press("A")
        self.assertIn("HP620 2/10", self.rendered_text())
        self.press("B")
        self.assertEqual(game.units[0]["hp"], 620)

    def test_ship_upgrade_and_retry_preserve_route_and_hp(self):
        self.clear()
        self.press("A")
        self.press("U")
        self.assertIn("SH L1 U/D", self.rendered_text())
        self.press("A")
        self.press("B")
        self.assertEqual(game.base_hp, 1050)
        game.state = game.STATE_DEFEAT
        self.press("A")
        self.assertEqual((game.mission_index, game.base_hp), (1, 1050))
        self.assertTrue(all(not u["acted"] and not u["moved"] for u in game.units))

    def test_both_routes_join_on_map_four_and_finish_after_map_eight(self):
        for route_index, route in enumerate(ROUTES):
            with self.subTest(route=route):
                game.state = game.STATE_TITLE
                self.press("L" if route_index == 0 else "R")
                self.assertIn(">REAL SUPER" if route_index == 0 else " REAL>SUPER",
                              self.rendered_text())
                self.press("A")
                first_id = game.units[0]["id"]
                for index in range(STAGE_COUNT):
                    self.assertEqual((game.state, game.mission_index),
                                     (game.STATE_MAP, index))
                    kinds = {u["kind"] for u in game.units if u["team"] == "ally"}
                    self.assertEqual(kinds, {route, "SHIP"} if index < OPENING_COUNT
                                     else {"REAL", "SUPER", "SHIP"})
                    first = next(u for u in game.units if u["id"] == first_id)
                    fought = index if route=="REAL" else min(index,OPENING_COUNT)
                    self.assertEqual(first["hp"],500+(50 if index else 0)+20*(fought*3//4))
                    self.clear()
                    if index == STAGE_COUNT - 1:
                        self.assertIn("BOSS DOWN", self.rendered_text())
                        self.press("B")
                        self.assertIn("ROUTE CLEAR", self.rendered_text())
                        self.assertIn(route + " 8/8", self.rendered_text())
                        self.press("A")
                        break
                    self.assertIn("MAP " + str(index + 1) + " CLEAR",
                                  self.rendered_text())
                    self.assertIn(stage_layout(index + 1, route)[0],
                                  self.rendered_text())
                    self.press("A")
                    self.assertEqual(game.state, game.STATE_INTERMISSION)
                    self.assertIn("A:+ B:NEXT", self.rendered_text())
                    self.assertIn("UPGRADE "+str(index+1)+">"+str(index+2), self.rendered_text())
                    if index == 0:
                        self.press("A")
                    self.press("B")
                self.assertEqual(game.state, game.STATE_TITLE)
                self.assertEqual(game.hp_levels, {})
