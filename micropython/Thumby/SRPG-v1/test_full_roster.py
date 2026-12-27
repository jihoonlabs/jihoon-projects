import unittest

from assets import CUSTOM_BATTLE, REAL_FINISHER_CUTINS, SUPER_FINISHER_CUTINS
from campaign import ROUTES, STAGE_COUNT, stage_units
from enemy_ai import BOSS
from finisher_fx import action_ticks, draw_finisher_fx
from rules import damage_for, hit_percent, LARGE
from test_ui import fake_display, game


class FullRosterTests(unittest.TestCase):
    def test_route_joins_all_ten_mechs_and_ship(self):
        for route in ROUTES:
            for i in range(STAGE_COUNT):
                allies = [u for u in stage_units(i, {}, route) if u["team"] == "ally"]
                self.assertEqual(len(allies), 6 if i < 3 else 11)
                self.assertEqual(sum(u["kind"] == route for u in allies), 5)
                self.assertEqual(sum(u["kind"] == "SHIP" for u in allies), 1)
                self.assertEqual(len({u["id"] for u in allies}), len(allies))

    def test_new_units_have_different_roles_and_fresh_resources(self):
        roster = {u["id"]: u for u in stage_units(3, {})}
        real, super_, kite = (roster[k] for k in ("RL", "SX", "RK"))
        foe = dict(roster["E2"], size=LARGE)
        self.assertGreater(hit_percent(foe, real), 0)
        self.assertLess(hit_percent(foe, real), hit_percent(foe, super_))
        self.assertGreater(damage_for(super_, foe, super_["weapons"][-1]["power"]),
                           damage_for(real, foe, real["weapons"][-1]["power"]))
        self.assertGreater(real["weapons"][-1]["range"], super_["weapons"][-1]["range"])
        self.assertGreater(super_["armor"], real["armor"])
        self.assertGreater(kite["evasion"], real["evasion"])
        self.assertEqual(super_["weapons"][-1]["en_cost"], 20)

    def test_final_boss_does_not_replace_artillery_or_scout(self):
        for route in ROUTES:
            for i in range(STAGE_COUNT):
                enemies = [u for u in stage_units(i, {}, route) if u["team"]=="enemy"]
                bosses = [u for u in enemies if u.get("role") == BOSS]
                self.assertEqual(len(bosses), int(i == 7))
                if bosses:
                    boss = bosses[0]
                    self.assertEqual((boss["id"], boss["hp"], boss["size"]), ("BX", 1250, LARGE))
                    self.assertGreater(boss["armor"], 100)
                    self.assertIn("artillery", {u.get("role") for u in enemies})
                    self.assertIn("scout", {u.get("role") for u in enemies})

    def test_all_ten_units_have_individual_battle_silhouettes(self):
        roster = [u for u in stage_units(3,{}) if u["kind"] in ("REAL","SUPER")]
        self.assertEqual(len(set(CUSTOM_BATTLE[u["id"]] for u in roster)),10)
        frames = {bytes(game.mech_frame(u,"idle",None)) for u in roster}
        self.assertEqual(len(frames),10)

    def test_small_medium_large_visible_heights_are_distinct(self):
        roster = {u["id"]: u for u in stage_units(3,{})}
        def height(uid):
            frame = game.mech_frame(roster[uid],"idle",None)
            rows = [y for y in range(20) if any(not frame[(y//8)*16+x] & (1<<(y%8)) for x in range(16))]
            return max(rows)-min(rows)+1
        self.assertLess(height("ST"),height("SM"))
        self.assertLess(height("SM"),height("SG"))
        self.assertLess(height("RV"),height("RF"))

    def test_new_unit_cutins_are_native_and_distinct(self):
        rl = REAL_FINISHER_CUTINS["RL"]
        sx = SUPER_FINISHER_CUTINS["SX"]
        self.assertEqual((len(rl),len(sx)),(360,360))
        self.assertNotEqual(rl,sx)
        self.assertNotEqual(rl,REAL_FINISHER_CUTINS["RK"])

    def test_enemy_variants_have_distinct_cached_frames(self):
        enemies = [u for u in stage_units(7,{}) if u["team"]=="enemy"]
        roles = {u.get("role"): bytes(game.mech_frame(u,"idle",None)) for u in enemies}
        self.assertEqual(len(set(roles.values())),4)

    def test_non_infantry_effects_reuse_same_body_bitmap(self):
        roster = [u for u in stage_units(7,{})
                  if u["id"] not in ("RK", "RZ")]
        self.addCleanup(game.POSE_FRAMES.clear)
        for unit in roster:
            game.POSE_FRAMES.clear()
            first = game.mech_frame(unit, "idle", None)
            for effect in ("CANNON", "SLASH", "BIT", "PISTOL"):
                self.assertIs(game.mech_frame(unit, "idle", effect), first)
            self.assertEqual(len(game.POSE_FRAMES), 1)

    def test_infantry_fallback_reuses_burst_but_keeps_weapon_layers(self):
        self.addCleanup(game.POSE_FRAMES.clear)
        for uid in ("RK", "RZ"):
            game.POSE_FRAMES.clear()
            unit = next(u for u in stage_units(3,{}) if u["id"] == uid)
            burst = game.mech_frame(unit, "idle", "BURST")
            self.assertIs(game.mech_frame(unit, "idle", None), burst)
            self.assertIs(game.mech_frame(unit, "idle", "UNKNOWN"), burst)
            dagger = game.mech_frame(unit, "idle", "DAGGER")
            self.assertNotEqual(dagger, burst)
            self.assertEqual(len(game.POSE_FRAMES), 2)

    def test_every_finisher_draws_for_its_whole_duration(self):
        class Bounds:
            def setPixel(self,x,y,c):
                assert 0<=x<72 and 0<=y<32,(x,y)
            def drawLine(self,x,y,x2,y2,c):
                self.setPixel(x,y,c); self.setPixel(x2,y2,c)
            def drawRectangle(self,x,y,w,h,c):
                assert w>0 and h>0
                self.setPixel(x,y,c); self.setPixel(x+w-1,y+h-1,c)
            drawFilledRectangle=drawRectangle
        roster = [u for u in stage_units(3,{}) if u["kind"] in ("REAL","SUPER")]
        for u in roster:
            effect=u["weapons"][-1]["effect"]
            for t in range(action_ticks(effect)):
                with self.subTest(effect=effect,t=t):
                    self.assertTrue(draw_finisher_fx(Bounds(),effect,t,30))
