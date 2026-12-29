"""Regression checks for bidirectional exchanges and the native battle view."""
import unittest
from unittest.mock import patch
from rules import create_units, damage_for
from test_ui import game, fake_display, fake_thumby


class BattleExchangeTests(unittest.TestCase):
    def setUp(self):
        game.start_mission(0)
        self.addCleanup(game.start_mission,0)
        game.units=create_units()
        self.a=next(u for u in game.units if u["id"]=="RK")
        self.b=next(u for u in game.units if u["id"]=="E1")
        self.r=next(u for u in game.units if u["id"]=="RZ")
        self.a.update(x=3,y=3)
        self.b.update(x=4,y=3)
        self.r.update(x=4,y=4)

    def resolve(self):
        with patch.object(game,"roll_attack",return_value=0):
            game.attack_damage=game.resolve_current_strike()
        game.attack_phase=4
        game.finish_attack()

    def test_enemy_counter_after_player_attack(self):
        w=self.a["weapons"][1]
        game.begin_player_exchange(self.a,self.b,w)
        self.resolve()
        self.assertEqual(game.exchange_leg,3)
        self.assertEqual(w["ammo"],7)
        self.resolve()
        self.assertLess(self.a["hp"],400)
        self.assertTrue(self.a["acted"])
        self.assertEqual(game.state,game.STATE_MAP)

    def test_medium_ally_counter_spends_once_without_using_player_action(self):
        w=self.r["weapons"][1]
        game.open_kite_reaction(self.b,self.r)
        self.assertIn(w,game.counter_options)
        game.begin_incoming(w)
        self.resolve()
        self.assertEqual(game.exchange_leg,2)
        self.resolve()
        self.assertEqual(w["ammo"],7)
        self.assertFalse(self.r["acted"])

    def test_enemy_guard_reduces_lethal_hit(self):
        w=self.a["weapons"][1]
        projected=damage_for(self.a,self.b,w["power"])
        self.b["hp"]=projected
        game.begin_player_exchange(self.a,self.b,w)
        self.assertEqual(game.reaction_choice,1)
        self.resolve()
        self.assertEqual(self.b["hp"],projected-projected//2)

    def test_destroyed_enemy_cannot_counter(self):
        self.b["hp"]=1
        game.begin_player_exchange(self.a,self.b,self.a["weapons"][1])
        self.resolve()
        self.assertEqual(self.b["hp"],0)
        self.assertNotEqual(game.exchange_leg,3)

    def test_allied_unit_remains_on_right_in_both_directions(self):
        for a,b in ((self.a,self.b),(self.b,self.a)):
            game.queue_attack(a,b,game.combat_weapons(a)[0])
            game.attack_phase=2
            fake_display.blits.clear()
            game.draw_attack()
            first=fake_display.blits[0]
            self.assertEqual(len(first[0]),48)
            self.assertEqual(len(fake_display.blits),1)
            self.assertEqual(first[1] > 36, a["team"]=="ally")
            game.attack_phase=3
            game.attack_damage=0
            fake_display.blits.clear()
            game.draw_attack()
            self.assertEqual(len(fake_display.blits),1)
            self.assertEqual(fake_display.blits[0][1]>36,b["team"]=="ally")

    def test_every_ally_can_choose_response(self):
        for u in game.units:
            if u["team"]=="ally":
                game.open_kite_reaction(self.b,u)
                self.assertEqual(game.state,game.STATE_REACTION)
                game.draw_reaction()
                self.assertTrue(any(u["id"] in a for a,_,_ in fake_display.text))
                self.assertTrue(all(x+6*len(a)<=72 for a,x,_ in fake_display.text))

    def test_guard_and_evade_status_keep_selected_weapon_visible(self):
        weapon = self.a["weapons"][1]
        game.queue_attack(self.a,self.b,weapon)
        game.exchange_leg = 0
        for reaction,mode,result_marker in ((1,"GRD","G"),(2,"EVD","E")):
            game.reaction_choice = reaction
            self.a["accuracy"] = 30
            game.draw_combat_status(self.a,self.b)
            rows = [(t,x) for t,x,y in fake_display.text
                    if y == game.BATTLE_FOOTER_Y]
            self.assertIn((weapon["short"],3),rows)
            self.assertTrue(any(t.startswith(mode) and t.endswith("%")
                                for t,x in rows))
            self.assertEqual(len(rows),2)
            self.assertLessEqual(rows[0][1]+6*len(rows[0][0]),rows[1][1])
            self.assertTrue(all(x+6*len(t)<=72 for t,x in rows))
            game.attack_damage = 105
            game.draw_combat_status(self.a,self.b,result=True)
            shown = [t for t,x,y in fake_display.text
                     if y == game.BATTLE_FOOTER_Y]
            self.assertEqual(shown,[weapon["short"],result_marker,"-105"])

    def test_counter_status_does_not_inherit_first_strike_defense(self):
        game.queue_attack(self.r,self.b,self.r["weapons"][1])
        game.exchange_leg = 2
        game.reaction_choice = 1
        game.draw_combat_status(self.r,self.b)
        rows = [t for t,x,y in fake_display.text if y==game.BATTLE_FOOTER_Y]
        self.assertEqual(rows[0],self.r["weapons"][1]["short"])
        self.assertTrue(rows[1].startswith("HIT"))

    def test_skip_at_each_animation_phase_matches_full_exchange(self):
        # Compare complete live unit data, not only the displayed HP.
        from copy import deepcopy
        from random import Random

        def press(key):
            button = getattr(fake_thumby, "button" + key)
            button.edge = True
            try:
                game.update()
            finally:
                button.edge = False

        def run(incoming, rolls, skip_phase):
            game.start_mission(0)
            game.units = create_units()
            kite = next(u for u in game.units if u["id"] == "RK")
            enemy = next(u for u in game.units if u["id"] == "E1")
            kite.update(x=3, y=3, charge=2, hp=400, accuracy=10)
            enemy.update(x=4, y=3, hp=1000, max_hp=1000, airborne=False)
            weapon = kite["weapons"][-1]
            if incoming:
                game.open_kite_reaction(enemy, kite)
                press("A")
                for _ in range(len(game.counter_options)):
                    if game.counter_options[game.weapon_index] is weapon:
                        break
                    press("D")
                self.assertIs(game.counter_options[game.weapon_index], weapon)
                press("A")
            else:
                game.selected_unit = kite
                game.selected_weapon = weapon
                game.cursor_x, game.cursor_y = enemy["x"], enemy["y"]
                game.state = game.STATE_TARGET
                press("A")
            self.assertEqual(game.state, game.STATE_ATTACK)

            # Finish after this exchange, not the rest of the enemy turn.
            with patch.object(game, "roll_attack", side_effect=rolls) as rng, \
                    patch.object(game, "enemies_turn") as enemy_turn:
                for _ in range(200):
                    if game.state != game.STATE_ATTACK or enemy_turn.called:
                        break
                    if game.attack_phase == skip_phase:
                        press("B")
                    else:
                        game.update()
                    if game.state == game.STATE_ATTACK and not enemy_turn.called:
                        game.draw_attack()
                else:
                    self.fail("exchange did not finish")
                self.assertEqual(rng.call_count, 2)
                self.assertEqual(weapon["ammo"], 1)
                self.assertEqual(kite["charge"], 0)
                self.assertEqual(kite["acted"], not incoming)
                return deepcopy(game.units), enemy_turn.call_count

        # Explicit hit/miss boundaries plus reproducible random rolls.
        rng = Random(20261226)
        cases = [(0, 0), (0, 99), (99, 0), (99, 99)]
        cases += [(rng.randrange(100), rng.randrange(100)) for _ in range(8)]
        for incoming in (False, True):
            for rolls in cases:
                full = run(incoming, rolls, None)
                for phase in (0, 5, 1, 2, 3, 4):
                    with self.subTest(incoming=incoming, rolls=rolls, phase=phase):
                        self.assertEqual(run(incoming, rolls, phase), full)
