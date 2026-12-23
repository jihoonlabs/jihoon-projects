"""Exercise the global turn menu through the same button handler as the device."""
import ast
import copy
from pathlib import Path
import unittest
from unittest.mock import patch

from rules import alive_units, find_ship, mission_result
from test_ui import game, fake_thumby, fake_display


class TurnMenuTests(unittest.TestCase):
    def setUp(self):
        game.route_index=0
        game.start_mission(0)
        self.addCleanup(game.start_mission,0)

    def press(self,key):
        button=getattr(fake_thumby,"button"+key)
        button.edge=True
        try: game.update()
        finally: button.edge=False

    def test_runtime_does_not_use_cpython_only_next_default(self):
        for name in ("ThumbySRPG.py","rules.py","campaign.py","enemy_ai.py"):
            tree=ast.parse(Path(__file__).with_name(name).read_text())
            for node in ast.walk(tree):
                if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=="next":
                    self.assertEqual(len(node.args),1,(name,node.lineno))

    def test_ship_lookup_and_mission_without_ship(self):
        self.assertIsNotNone(find_ship(game.units))
        mobile=[u for u in game.units if u["kind"]!="SHIP"]
        self.assertIsNone(find_ship(mobile))
        self.assertIsNone(mission_result(mobile))

    def test_next_ready_and_layout(self):
        game.start_mission(3)
        first,dead,used,other = alive_units(game.units,"ally")[:4]
        dead["hp"]=0
        used["acted"]=True
        game.cursor_x,game.cursor_y=first["x"],first["y"]
        self.press("B")
        self.assertEqual(game.state,game.STATE_TURN_MENU)
        game.draw_turn_menu()
        self.assertIn("MAP 4 T1",[t for t,_,_ in fake_display.text])
        self.assertIn("READY 9/10",[t for t,_,_ in fake_display.text])
        self.assertTrue(all(x+6*len(t)<=72 and y+8<=40 for t,x,y in fake_display.text))
        self.press("A")
        self.assertEqual(game.state,game.STATE_MAP)
        self.assertEqual((game.cursor_x,game.cursor_y),(other["x"],other["y"]))
        self.assertFalse(other["acted"])
        self.press("A")
        self.assertIs(game.selected_unit,other)

    def test_end_confirmation_cancel_does_not_move_or_spend(self):
        before=copy.deepcopy(game.units)
        self.press("B");self.press("D");self.press("A")
        self.assertEqual(game.state,game.STATE_END_CONFIRM)
        game.draw_turn_menu()
        self.assertIn("6 UNUSED",[t for t,_,_ in fake_display.text])
        self.press("B");self.press("B")
        self.assertEqual(game.state,game.STATE_MAP)
        self.assertEqual(game.units,before)
        self.assertEqual(game.turn_number,1)

    def test_confirm_ends_all_allies_then_reactions_and_counts_one_turn(self):
        allies=alive_units(game.units,"ally")
        kite=next(u for u in allies if u["id"]=="RK")
        ship=next(u for u in allies if u["id"]=="SH")
        foes=alive_units(game.units,"enemy")[1:3]
        kite.update(x=3,y=2)
        foes[0].update(x=4,y=2,range=1,move=0)
        foes[1].update(x=3,y=3,range=1,move=0)
        game.units=[kite,ship,*foes]
        self.press("B");self.press("D");self.press("A");self.press("A")
        self.assertEqual(game.state,game.STATE_REACTION)
        self.assertTrue(kite["acted"])
        self.assertEqual(game.turn_number,1)
        reactions=0
        while game.state==game.STATE_REACTION:
            reactions+=1
            # Every attack is evaded for deterministic survival; enemy phase
            # still advances through the actual queue and B-skip code.
            while game.reaction_choice!=2: self.press("D")
            self.press("A")
            with patch.object(game,"roll_attack",return_value=99):
                self.press("B");self.press("B")
        self.assertEqual(reactions,2)
        self.assertEqual(game.state,game.STATE_MAP)
        self.assertEqual(game.turn_number,2)
        self.assertFalse(kite["acted"])
        self.assertIsNone(game.enemy_index)

    def test_automatic_turn_and_retry_share_counter(self):
        kite=next(u for u in game.units if u["id"]=="RK")
        ship=next(u for u in game.units if u["id"]=="SH")
        foe=next(u for u in game.units if u["team"]=="enemy")
        foe.update(x=14,y=9,move=0,range=1,role="scout")
        game.units=[kite,ship,foe]
        for u in (kite,ship):
            game.cursor_x,game.cursor_y=u["x"],u["y"]
            self.press("A")
            while game.COMMANDS[game.menu_index]!="END": self.press("D")
            self.press("A")
        self.assertEqual(game.turn_number,2)
        self.assertEqual(game.state,game.STATE_MAP)
        game.state=game.STATE_DEFEAT
        self.press("A")
        self.assertEqual(game.turn_number,1)
