"""Readable, read-only counter preview on the 72x40 display."""
import copy
import unittest
from rules import damage_for
from test_ui import game,fake_display,fake_thumby


class CounterPreviewTests(unittest.TestCase):
    def setUp(self):
        game.route_index=0
        game.start_mission(0)
        self.addCleanup(game.start_mission,0)
        self.kite=next(u for u in game.units if u["id"]=="RK")
        self.foe=next(u for u in game.units if u["id"]=="E1")
        self.foe.update(x=self.kite["x"]+1,y=self.kite["y"],airborne=True)

    def press(self,key):
        button=getattr(fake_thumby,"button"+key)
        button.edge=True
        try: game.update()
        finally: button.edge=False

    def texts(self):
        before=copy.deepcopy(game.units)
        game.draw_reaction()
        self.assertEqual(game.units,before)
        self.assertTrue(all(x+6*len(t)<=72 and y+8<=40 for t,x,y in fake_display.text))
        return [t for t,_,_ in fake_display.text]

    def test_unavailable_counter_explains_charge_or_ammo_or_range(self):
        self.foe["x"]=self.kite["x"]+4
        game.open_kite_reaction(self.foe,self.kite)
        self.assertIn(" CTR C0/2",self.texts())
        self.assertEqual(game.reaction_choice,1)
        self.kite["charge"]=2
        self.kite["weapons"][-1]["ammo"]=0
        game.open_kite_reaction(self.foe,self.kite)
        self.assertIn(" CTR AMMO 0",self.texts())
        self.foe["x"]=self.kite["x"]+6
        game.open_kite_reaction(self.foe,self.kite)
        self.assertIn(" CTR RANGE",self.texts())

    def test_counter_selection_damage_and_ammo_follow_active_weapon(self):
        self.kite["charge"]=2
        game.open_kite_reaction(self.foe,self.kite)
        self.press("A")
        self.assertEqual(game.state,game.STATE_COUNTER_WEAPON)
        for i in range(len(game.counter_options)):
            weapon=game.counter_options[i]
            damage=damage_for(self.kite,self.foe,weapon["power"],game.terrain)
            rows=self.texts()
            self.assertIn("C2/2 D"+str(damage),rows)
            self.assertTrue(any(t.startswith(">"+weapon["short"][:3]) and t.endswith("A"+str(weapon["ammo"])) for t in rows))
            self.press("D")
        self.press("B")
        self.assertEqual(game.state,game.STATE_REACTION)
        self.assertEqual(self.kite["charge"],2)

    def test_en_counter_preview_and_ship_preview_fit(self):
        rz=next(u for u in game.units if u["id"]=="RZ")
        rz.update(charge=2,accuracy=30)
        self.foe.update(x=rz["x"]+1,y=rz["y"],airborne=False)
        game.open_kite_reaction(self.foe,rz)
        self.press("A")
        self.press("U") # wrap to the finisher
        rows=self.texts()
        self.assertIn(">SAL100%E12",rows)
        ship=next(u for u in game.units if u["kind"]=="SHIP")
        self.foe.update(x=ship["x"]+1,y=ship["y"])
        game.open_kite_reaction(self.foe,ship)
        self.press("A")
        self.assertTrue(any(t.startswith("CTR D") for t in self.texts()))
