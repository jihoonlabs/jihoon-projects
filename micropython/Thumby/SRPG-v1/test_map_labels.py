import unittest
from rules import create_units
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
