import unittest
from unittest.mock import patch
from campaign import stage_units, ROUTES, STAGE_COUNT
from rules import create_units, unit_at
from test_ui import game, fake_display


class MapLabelTests(unittest.TestCase):
    def test_every_token_fits_its_cell(self):
        for u in create_units():
            fake_display.pixels.clear()
            fake_display.rectangles.clear()
            game.draw_unit_token(fake_display,8,16,u)
            self.assertTrue(all(8<=x<16 and 16<=y<23 for x,y,c in fake_display.pixels))
            if u["team"]=="enemy":
                self.assertIn((8,16,8,7,1),fake_display.rectangles)
            else:
                self.assertTrue(all(c==0 for x,y,c in fake_display.pixels))

    def test_glyphs_have_distinct_two_letter_marks(self):
        marks=set()
        for u in create_units():
            fake_display.pixels.clear()
            game.draw_unit_token(fake_display,0,0,u)
            marks.add(tuple(fake_display.pixels))
        self.assertEqual(len(marks),len(create_units()))

    def test_map_render_does_not_scan_the_roster_for_each_tile(self):
        game.start_mission(7)
        self.addCleanup(game.start_mission, 0)
        with patch.object(game, "unit_at", wraps=game.unit_at) as lookup:
            game.draw_map()
            self.assertEqual(lookup.call_count, 0)


    def test_viewport_index_matches_original_lookup_on_every_stage(self):
        for route in ROUTES:
            for stage in range(STAGE_COUNT):
                roster = stage_units(stage, {}, route)
                for top in range(game.MAP_HEIGHT-game.VIEW_TILES_H+1):
                    for left in range(game.MAP_WIDTH-game.VIEW_TILES_W+1):
                        actual = game.visible_unit_tiles(roster,left,top)
                        expected = [
                            unit_at(roster,left+col,top+row)
                            for row in range(game.VIEW_TILES_H)
                            for col in range(game.VIEW_TILES_W)
                        ]
                        self.assertEqual(len(actual),45)
                        for indexed, scanned in zip(actual,expected):
                            self.assertIs(indexed,scanned)

    def test_viewport_index_rebuilds_after_move_or_destruction(self):
        first, second = create_units()[:2]
        first.update(x=3,y=2)
        second.update(x=3,y=2)
        roster = [first,second]
        index = 2 * game.VIEW_TILES_W + 3
        self.assertIs(game.visible_unit_tiles(roster,0,0)[index],first)
        first["hp"] = 0
        self.assertIs(game.visible_unit_tiles(roster,0,0)[index],second)
        second["x"] += 1
        tiles = game.visible_unit_tiles(roster,0,0)
        self.assertIsNone(tiles[index])
        self.assertIs(tiles[index+1],second)
