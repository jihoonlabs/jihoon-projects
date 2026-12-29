"""Bounds and resource regression checks for the infantry battle presentation."""
import unittest
from unittest.mock import patch

from finisher_fx import action_ticks, draw_infantry_impact, draw_infantry_miss
from test_ui import game, fake_thumby


class BoundedDisplay:
    def __init__(self):
        self.text = []
        self.marks = []

    def fill(self, color):
        self.text.clear()
        self.marks.clear()

    def point(self, x, y):
        assert 0 <= x < 72 and 8 <= y < 32, (x,y)

    def drawLine(self, x, y, xx, yy, color):
        if (x,y,xx,yy) != (0,32,71,32):
            self.point(x,y)
            self.point(xx,yy)
        self.marks.append(("line",x,y,xx,yy,color))

    def setPixel(self, x, y, color):
        self.point(x,y)
        self.marks.append(("pixel",x,y,color))

    def drawRectangle(self, x, y, w, h, color):
        assert w > 0 and h > 0
        self.point(x,y)
        self.point(x+w-1,y+h-1)
        self.marks.append(("rect",x,y,w,h,color))

    drawFilledRectangle = drawRectangle

    def blit(self, frame, x, y, w, h, key, mx, my):
        assert len(frame)==48 and (w,h)==(16,20)
        self.point(x,y)
        self.point(x+w-1,y+h-1)

    def drawText(self, value, x, y, color):
        assert 0 <= x and x + len(value)*6 - 1 <= 72
        assert y in (0,33)
        self.text.append((value,x,y))


class BattlePolishTests(unittest.TestCase):
    def setUp(self):
        game.start_mission(0)
        self.addCleanup(game.start_mission,0)

    def test_infantry_all_animation_frames_stay_in_action_lane(self):
        a = next(u for u in game.units if u["id"]=="RK")
        r = next(u for u in game.units if u["id"]=="RZ")
        enemy = next(u for u in game.units if u["team"]=="enemy")
        display=BoundedDisplay()
        with patch.object(game.thumby,"display",display):
            for unit in (a,r):
                for weapon in unit["weapons"]:
                    # Both mirror directions exercise the exact same primitives.
                    for attacker,defender in ((unit,enemy),(enemy,unit)):
                        game.queue_attack(attacker,defender,weapon)
                        for phase,duration in ((5,6),(2,action_ticks(weapon["effect"])),(3,12)):
                            if phase==5 and not weapon.get("finisher"):
                                continue
                            game.attack_phase=phase
                            for damage in (0,195):
                                game.attack_damage=damage
                                for tick in range(duration):
                                    game.attack_timer=tick
                                    game.draw_attack()
                                    if phase==3:
                                        result="MISS" if damage==0 else "-195"
                                        self.assertIn((result,3,33),display.text)


    def test_all_mech_and_enemy_action_frames_fit_native_panel(self):
        game.start_mission(7)
        units=game.units
        ally=next(u for u in units if u["id"]=="RK")
        foe=next(u for u in units if u["team"]=="enemy")
        display=BoundedDisplay()
        with patch.object(game.thumby,"display",display):
            for attacker in units:
                defender=foe if attacker["team"]=="ally" else ally
                for weapon in game.combat_weapons(attacker):
                    game.queue_attack(attacker,defender,weapon)
                    frames=action_ticks(weapon.get("effect"))
                    for phase,n in ((2,frames),(3,12)):
                        game.attack_phase=phase
                        for damage in (0,150):
                            game.attack_damage=damage
                            for tick in range(n):
                                game.attack_timer=tick
                                with self.subTest(unit=attacker["id"],weapon=weapon["name"],phase=phase,tick=tick,damage=damage):
                                    game.draw_attack()
    def test_enemy_roles_differ_visually_not_in_power_or_range(self):
        game.start_mission(7)
        by_role={u.get("role"):u for u in game.units if u["team"]=="enemy"}
        self.assertEqual({role: game.combat_weapons(u)[0]["effect"] for role,u in by_role.items() if role is not None},
                         {"scout":"RAM","artillery":"CANNON","boss":"FLARE"})
        self.assertEqual({game.combat_weapons(u)[0]["effect"] for u in game.units if u["team"]=="enemy" and u.get("role") is None},{None,"SHELL","MISSILE"})
        for u in by_role.values():
            w=game.combat_weapons(u)[0]
            self.assertEqual((w["power"],w["range"]),(u["attack"],u["range"]))
            self.assertFalse(w.get("finisher"))

    def test_infantry_hits_and_misses_have_distinct_mark_patterns(self):
        display=BoundedDisplay()
        for draw in (draw_infantry_impact,draw_infantry_miss):
            sequences=set()
            for effect in ("BURST","PISTOL","SNIPE","SALVO"):
                frames=[]
                for tick in range(3):
                    display.fill(1)
                    self.assertTrue(draw(display,effect,tick))
                    frames.append(tuple(display.marks))
                sequences.add(tuple(frames))
            self.assertEqual(len(sequences),4)

    def test_salvo_preparation_and_three_lanes_do_not_change_damage_or_en(self):
        rz=next(u for u in game.units if u["id"]=="RZ")
        rz["charge"]=2
        defender=next(u for u in game.units if u["team"]=="enemy")
        weapon=rz["weapons"][-1]
        game.queue_attack(rz,defender,weapon)
        self.assertEqual(action_ticks("SALVO"),16)
        start_en=rz["en"]
        hp=defender["hp"]
        with patch.object(game,"roll_attack",return_value=0) as rolls:
            for _ in range(10+6+12+15):
                game.update_attack()
            self.assertEqual(game.attack_phase,2)
            self.assertEqual((rz["en"],defender["hp"]),(start_en,hp))
            self.assertEqual(rolls.call_count,0)
            game.update_attack()
            self.assertEqual(game.attack_phase,3)
            self.assertEqual(rz["en"],start_en-12)
            self.assertLess(defender["hp"],hp)
            self.assertEqual(rolls.call_count,1)

    def test_salvo_skip_from_preparation_only_pays_once(self):
        rz=next(u for u in game.units if u["id"]=="RZ")
        rz["charge"]=2
        defender=next(u for u in game.units if u["team"]=="enemy")
        game.queue_attack(rz,defender,rz["weapons"][-1])
        game.attack_phase=5
        start_en=rz["en"]
        with patch.object(game,"roll_attack",return_value=0) as rolls:
            fake_thumby.buttonB.edge=True
            try:
                game.update()
                self.assertEqual(game.attack_phase,4)
                game.update()
            finally:
                fake_thumby.buttonB.edge=False
        self.assertEqual(rz["en"],start_en-12)
        self.assertEqual(rolls.call_count,1)
