import unittest

from assets import CUSTOM_BATTLE, KITE_WEAPON_LAYERS, SMALL_MECH_MAP_ICONS
from campaign import ROUTES, STAGE_COUNT, stage_units
from finisher_fx import draw_finisher_fx
from rules import hit_percent, in_range, reachable_tiles, resolve_attack
from test_ui import fake_display, game


class SmallMechTests(unittest.TestCase):
    def test_recon_outranges_guard_movement_but_guard_takes_less_damage(self):
        roster = {u["id"]: u for u in stage_units(3, {})}
        scout, guard, enemy = (roster[key] for key in ("RK", "SB", "E2"))
        for unit in (scout, guard):
            unit["x"], unit["y"] = 5, 5
        self.assertIn((5, 9), reachable_tiles(scout, []))
        self.assertNotIn((5, 9), reachable_tiles(guard, []))
        self.assertLess(hit_percent(enemy, scout), hit_percent(enemy, guard))
        self.assertGreater(resolve_attack(enemy, scout), resolve_attack(enemy, guard))

    def test_each_small_mech_deploys_with_its_class(self):
        for route in ROUTES:
            for stage in range(STAGE_COUNT):
                ids = {u["id"] for u in stage_units(stage, {}, route)}
                self.assertEqual("RK" in ids, route == "REAL" or stage >= 3)
                self.assertEqual("SB" in ids, route == "SUPER" or stage >= 3)

    def test_battle_and_map_sprites_read_at_two_scales(self):
        self.assertEqual(sum("#" in row for row in CUSTOM_BATTLE["RK"]), 10)
        icon = SMALL_MECH_MAP_ICONS["RK"]
        self.assertEqual(len(icon), 8)
        self.assertTrue(all(len(row) == 8 for row in icon))
        self.assertIn("SB", CUSTOM_BATTLE)

    def test_distinct_special_effects_are_inside_the_panel(self):
        # Capture all three display primitives used by these effects.
        marks = []
        class MarkRecorder:
            def drawRectangle(self, x, y, w, h, value):
                marks.extend(((x, y), (x + w - 1, y + h - 1)))
            def setPixel(self, x, y, value):
                marks.append((x, y))
            def drawLine(self, x1, y1, x2, y2, value):
                marks.extend(((x1, y1), (x2, y2)))
        sniper, ram = [], []
        for effect, frames in (("SNIPE", sniper), ("RAM", ram)):
            for tick in range(8):
                marks.clear()
                self.assertTrue(draw_finisher_fx(MarkRecorder(), effect, tick, 35))
                self.assertTrue(all(0 <= x < 72 and 0 <= y < 40 for x, y in marks))
                frames.append(tuple(marks))
        self.assertNotEqual(sniper, ram)


    def test_kite_shows_burst_by_default_and_four_distinct_weapon_layers(self):
        scout = next(u for u in stage_units(0, {}) if u["id"] == "RK")
        def render(weapon, facing):
            fake_display.pixels.clear()
            game.draw_combat_mech(fake_display, scout, 10, 6, facing, "idle", weapon)
            return {(x - 10, y - 6) for x, y, color in fake_display.pixels if color == 0}

        def marked(rows):
            return {(x, y+3) for y, row in enumerate(rows) for x, pixel in enumerate(row)
                    if pixel == "#"}
        body = marked(CUSTOM_BATTLE["RK"])
        idle = body | marked(KITE_WEAPON_LAYERS["BURST"])
        self.assertEqual(render(None, 1), idle)
        self.assertEqual(render(None, -1), {(15 - x, y) for x, y in idle})
        silhouettes = set()
        for weapon in scout["weapons"]:
            expected = body | marked(KITE_WEAPON_LAYERS[weapon["effect"]])
            actual = render(weapon, 1)
            self.assertEqual(actual, expected)
            silhouettes.add(frozenset(actual))
        self.assertEqual(len(silhouettes), 4)

    def test_kite_keeps_four_weapons_and_only_sniper_reaches_five_tiles(self):
        allies = {u["id"]: u for u in stage_units(3, {}) if u["team"] == "ally"}
        kite = allies["RK"]
        self.assertEqual([w["range"] for w in kite["weapons"]], [1, 2, 3, 5])
        finish = kite["weapons"][-1]
        self.assertEqual((finish["name"], finish["ammo"]), ("SNIPE", 2))
        target = dict(x=kite["x"] + 5, y=kite["y"], hp=500, armor=50, guard=50)
        self.assertFalse(in_range(kite, target, kite["weapons"][2]))
        self.assertTrue(in_range(kite, target, finish))
        kite["charge"] = 2
        self.assertEqual(resolve_attack(kite, target, weapon=finish), 175)
        self.assertEqual((kite["en"], finish["ammo"]), (0, 1))
        self.assertEqual(allies["RV"]["weapons"][-1]["name"], "BIT")

    def test_aim_pistol_bonus_matches_display_and_damage_resolution(self):
        kite = next(u for u in stage_units(0, {}) if u["id"] == "RK")
        pistol = kite["weapons"][2]
        target = dict(x=kite["x"] + 1, y=kite["y"] + 1, hp=500, armor=50, guard=50)
        self.assertEqual(hit_percent(kite, target, pistol), 95)
        self.assertEqual(resolve_attack(kite, target, weapon=kite["weapons"][1], roll=90), 0)
        self.assertGreater(resolve_attack(kite, target, weapon=pistol, roll=90), 0)
        game.start_mission(0)
        try:
            game.units = [kite, dict(target, team="enemy", id="EX", kind="ENEMY", attack=180, range=2)]
            game.selected_unit, game.selected_weapon = kite, pistol
            game.state = game.STATE_TARGET
            game.cursor_x, game.cursor_y = target["x"], target["y"]
            game.draw_map()
            self.assertIn("95%", [text for text, _, _ in fake_display.text])
        finally:
            game.start_mission(0)
