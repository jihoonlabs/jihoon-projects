"""Button-driven campaign integration: no forged hits, HP, victory or defeat."""
import copy
import random
import unittest
from unittest.mock import patch

from campaign import CHECKPOINT_KEY, OPENING_COUNT, STAGE_COUNT, valid_checkpoint
from rules import (alive_units, attack_target_error, reachable_tiles, support_preview,
                   find_ship, uses_energy)
from test_checkpoint import FakeSave
from test_ui import game, fake_thumby, fake_display


class CampaignFlowTests(unittest.TestCase):
    def setUp(self):
        self.backend = FakeSave()
        fake_thumby.saveData = self.backend
        game.load_checkpoint()
        game.state = game.STATE_TITLE
        game.route_index = 0
        self.supports = 0
        self.hits = self.misses = 0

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
        button = getattr(fake_thumby, "button"+key)
        button.edge = True
        try:
            game.update()
        finally:
            button.edge = False
        # Exercise the same render dispatcher, with a bounded fake display.
        fake_display.blits.clear()
        fake_display.pixels.clear()
        fake_display.rectangles.clear()
        with patch.object(fake_display, "update", create=True):
            game.render()
        self.assertTrue(all(0 <= x and x+6*len(t)<=72 and 0 <= y and y+7<=40
                            for t,x,y in fake_display.text), fake_display.text)

    def keys(self, keys):
        for key in keys:
            self.press(key)

    def cursor(self, x, y):
        self.keys(("R" if game.cursor_x < x else "L")*abs(x-game.cursor_x))
        self.keys(("D" if game.cursor_y < y else "U")*abs(y-game.cursor_y))
        self.assertEqual((game.cursor_x,game.cursor_y),(x,y))

    def command(self, name):
        self.keys("D"* ((game.COMMANDS.index(name)-game.menu_index)%len(game.COMMANDS)))
        self.press("A")

    def resolve_enemy_phase(self, counter=True):
        for _ in range(80):
            if game.state == game.STATE_REACTION:
                if counter and game.counter_options:
                    self.assertEqual(game.reaction_choice,0)
                    self.press("A")
                    best=max(range(len(game.counter_options)),
                             key=lambda i: game.counter_options[i]["power"])
                    self.keys("D"*best+"A")
                else:
                    for _ in range(3):
                        if game.reaction_choice == 1:
                            break
                        self.press("D")
                    self.assertEqual(game.reaction_choice,1)
                    self.press("A")
            elif game.state == game.STATE_ATTACK:
                previous_phase=game.attack_phase
                self.press("B")
                if previous_phase != 4 and game.state == game.STATE_ATTACK and game.attack_phase == 4:
                    if game.attack_damage: self.hits += 1
                    else: self.misses += 1
            else:
                return
        self.fail("enemy phase did not finish")

    def act(self, unit):
        enemies=alive_units(game.units,"enemy")
        ship=find_ship(game.units)
        if unit is ship:
            targets=[u for u in alive_units(game.units,"ally") if support_preview(ship,u)]
            if targets:
                target=max(targets,key=lambda u:sum(support_preview(ship,u)))
                expected=support_preview(ship,target)
                before_hp,before_en=target["hp"],target["en"]
                before_ammo=[w["ammo"] for w in target["weapons"] if "ammo" in w]
                ship_en,ship_xp=ship["en"],ship["xp"]
                self.cursor(unit["x"],unit["y"])
                self.keys("AUA")
                self.assertEqual(game.state,game.STATE_SUPPORT)
                self.cursor(target["x"],target["y"])
                self.press("A")
                self.assertEqual((target["hp"]-before_hp,target["en"]-before_en),expected[:2])
                self.assertEqual(sum(w["ammo"] for w in target["weapons"] if "ammo" in w)-sum(before_ammo),expected[2])
                self.assertEqual((ship["en"],ship["xp"]),(ship_en-8,min(36,ship_xp+1)))
                self.assertEqual(game.base_hp,ship["hp"])
                self.supports+=1
                return
        reached=reachable_tiles(unit,game.units,game.terrain)
        # Search legal movement and weapon combinations without mutating battle state.
        best=None
        for pos,dist in reached.items():
            probe=dict(unit,x=pos[0],y=pos[1])
            for target in enemies:
                for index,weapon in enumerate(unit["weapons"]):
                    if attack_target_error(probe,target,weapon) is None:
                        chance,damage,*_=game.battle_forecast(probe,target,weapon)
                        score=(int(damage>=target["hp"])*100+chance*min(damage,target["hp"])/100,
                               -dist)
                        if best is None or score>best[0]:
                            best=(score,pos,index,target)
        # If a damaged or depleted unit can reach the ship, favor a real supply action.
        if unit is not ship and not ship["acted"] and ship["en"]>=8:
            nearby=[p for p in reached if abs(p[0]-ship["x"])+abs(p[1]-ship["y"])==1]
            needs=unit["max_hp"]-unit["hp"]>=80 or any(w.get("ammo",0)<w.get("max_ammo",0)
                                                       for w in unit["weapons"])
            if needs and nearby and not any(support_preview(ship,u) for u in alive_units(game.units,"ally")):
                best=None
                pos=min(nearby,key=lambda p:reached[p])
            else:
                pos=None
        else:
            pos=None
        if best is not None:
            _,pos,index,target=best
        elif pos is None:
            pos=min(reached,key=lambda p:(min(abs(p[0]-e["x"])+abs(p[1]-e["y"]) for e in enemies),
                                          reached[p]))
        self.cursor(unit["x"],unit["y"])
        self.press("A")
        self.assertEqual(game.state,game.STATE_COMMAND)
        if pos != (unit["x"],unit["y"]):
            self.command("MOVE")
            self.cursor(*pos)
            self.press("A")
            self.assertEqual((unit["x"],unit["y"]),pos)
        if best is not None:
            self.command("ATTACK")
            self.keys("D"*index+"A")
            self.cursor(target["x"],target["y"])
            self.press("A")
            self.assertEqual(game.state,game.STATE_ATTACK)
        else:
            self.command("END")

    def play_to_clear(self):
        for _ in range(160):
            if game.state==game.STATE_VICTORY:
                return
            self.assertEqual(game.state,game.STATE_MAP, "campaign lost in winning policy")
            ready=[u for u in alive_units(game.units,"ally") if not u["acted"]]
            self.assertTrue(ready)
            # Keep the ship action for the end, allowing damaged units to retreat to it.
            self.act(ready[0])
            self.resolve_enemy_phase()
        self.fail("winning policy exceeded 160 actions")

    def test_first_map_clear_save_defeat_and_retry_with_real_buttons(self):
        self.check_route(0,20261226)

    def test_super_route_clear_save_defeat_and_retry_with_real_buttons(self):
        self.check_route(1,20261226)

    def test_real_complete_campaign_with_checkpoint_reload(self):
        self.check_full_campaign(0, 20261226)

    def test_super_complete_campaign_with_checkpoint_reload(self):
        self.check_full_campaign(1, 20261227)

    def test_real_complete_campaign_without_upgrades(self):
        self.check_full_campaign(0, 20261228, upgrades=False)

    def test_super_complete_campaign_without_upgrades(self):
        self.check_full_campaign(1, 20261229, upgrades=False)

    def check_full_campaign(self, route, seed, upgrades=True):
        # 고정 시드로 재현하되 실제 행동마다 명중/빗나감은 난수로 결정한다.
        rng = random.Random(seed)
        with patch.object(game, "roll_attack", side_effect=lambda: rng.randrange(100)):
            if route:
                self.press("R")
            self.press("A")
            for stage in range(STAGE_COUNT):
                self.assertEqual(game.mission_index, stage)
                self.assertEqual(game.turn_number, 1)
                allies = [u for u in game.units if u["team"] == "ally"]
                self.assertEqual(len(allies), 6 if stage < OPENING_COUNT else 11)
                if stage == STAGE_COUNT - 1:
                    self.assertEqual(next(u for u in game.units if u["id"] == "BX")["hp"], 1250)
                self.play_to_clear()
                self.assertFalse(alive_units(game.units, "enemy"))
                self.assertGreater(find_ship(game.units)["hp"], 0)
                self.press("A")
                if stage + 1 == STAGE_COUNT:
                    self.assertEqual(game.state, game.STATE_VICTORY)
                    self.assertEqual(game.cinematic_frame, game.ENDING_TICKS)
                    self.press("A")
                    break
                self.assertEqual(game.state, game.STATE_INTERMISSION)
                # 개조 다섯 종류를 실제 L/R/A/D 버튼으로 순환하여 투자한다.
                stat = (0, 2, 3, 4, 1, 0, 0)[stage]
                self.keys("R" * stat)
                purchased = game.UPGRADE_OPTIONS[stat][3]
                expected = dict(purchased)
                xp = {u["id"]: u["xp"] for u in allies}
                for index, ally in enumerate(allies):
                    if upgrades:
                        self.press("A")
                        if stat != 1 or uses_energy(ally):
                            expected[ally["id"]] = min(10, expected.get(ally["id"], 0) + 1)
                    if index + 1 < len(allies):
                        self.press("D")
                self.assertEqual(purchased, expected)
                self.press("B")
                saved = copy.deepcopy(self.backend.persistent[CHECKPOINT_KEY])
                self.assertTrue(valid_checkpoint(saved))
                self.assertEqual(saved[:3], [2, route, stage + 1])
                self.assertEqual(saved[3][stat], expected)
                if not upgrades:
                    # 개조를 건너뛰어도 경험치와 양쪽 루트 진행은 유지된다.
                    self.assertEqual(saved[3], [{}, {}, {}, {}, {}])
                self.assertTrue(all(saved[4][uid] == value for uid, value in xp.items()))
                deployed = copy.deepcopy(game.units)
                # 저장 후 제목 화면에서 다시 불러와 기체 상태 전부가 같은지 확인한다.
                game.load_checkpoint()
                game.state = game.STATE_TITLE
                self.press("B")
                self.assertEqual(game.units, deployed)
                self.assertEqual(self.backend.writes, stage + 2)
            self.assertEqual(game.state, game.STATE_TITLE)
            self.assertIsNone(game.checkpoint)
            self.assertNotIn(CHECKPOINT_KEY, self.backend.persistent)
            self.assertEqual(self.backend.writes, STAGE_COUNT + 1)
            self.assertGreater(self.hits, 0)
            self.assertGreater(self.misses, 0)

    def check_route(self, route, seed):
        rng=random.Random(seed)
        with patch.object(game,"roll_attack",side_effect=lambda:rng.randrange(100)):
            if route:
                self.press("R")
            self.press("A")
            self.assertEqual(game.state,game.STATE_MAP)
            self.play_to_clear()
            self.assertGreater(self.hits,0)
            self.assertGreater(self.misses,0)
            if not route:
                self.assertGreater(self.supports,0)
            self.press("A")
            self.assertEqual(game.state,game.STATE_INTERMISSION)
            self.press("A")  # RV HP upgrade
            self.press("B")
            self.assertEqual(game.mission_index,1)
            self.assertEqual(self.backend.writes,2)
            self.assertEqual(game.hp_levels,{("RV","SG")[route]:1})
            saved=copy.deepcopy(self.backend.persistent[CHECKPOINT_KEY])
            deployed=copy.deepcopy(game.units)
            if not route:
                self.assertGreaterEqual(saved[4]["SH"],self.supports)
            # Deliberately wait and receive enemy attacks until a real defeat.
            for _ in range(30):
                if game.state==game.STATE_DEFEAT:
                    break
                self.assertEqual(game.state,game.STATE_MAP)
                self.keys("BDAA")
                self.resolve_enemy_phase(counter=False)
            self.assertEqual(game.state,game.STATE_DEFEAT)
            self.press("A")
            self.assertEqual(game.state,game.STATE_MAP)
            self.assertEqual(game.units,deployed)
            self.assertEqual(game.turn_number,1)
            self.assertEqual(self.backend.persistent[CHECKPOINT_KEY],saved)
            self.assertEqual(self.backend.writes,2)
            # Re-open persisted checkpoint through title/load input.
            game.load_checkpoint()
            game.state=game.STATE_TITLE
            self.press("B")
            self.assertEqual(game.units,deployed)
            self.assertEqual(game.mission_index,1)
