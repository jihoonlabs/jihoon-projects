import importlib
import sys
import types
import unittest
from unittest.mock import patch

from rules import create_units


class FakeDisplay:
    def __init__(self):
        self.text = []
        self.rectangles = []
        self.pixels = []
        self.blits = []

    def fill(self, _color):
        self.text = []

    def drawText(self, text, x, y, _color=1):
        self.text.append((str(text), x, y))

    def drawFilledRectangle(self, *_args):
        pass

    def drawRectangle(self, *args):
        self.rectangles.append(args)

    def drawLine(self, *_args):
        pass

    def setPixel(self, *args):
        self.pixels.append(args)

    def blit(self, data, x, y, w, h, key, mx, my):
        self.blits.append((data,x,y,w,h,key,mx,my))
        for row in range(h):
            for col in range(w):
                value = (data[(row//8)*w+col] >> (row%8)) & 1
                if value != key:
                    self.setPixel(x+(w-1-col if mx else col),y+(h-1-row if my else row),value)

    def setFPS(self, _fps):
        pass


class FakeButton:
    def __init__(self):
        self.edge = False

    def justPressed(self):
        return self.edge


fake_display = FakeDisplay()
fake_thumby = types.ModuleType("thumby")
fake_thumby.display = fake_display
for button_name in ("U", "D", "L", "R", "A", "B"):
    setattr(fake_thumby, "button" + button_name, FakeButton())
sys.modules["thumby"] = fake_thumby
game = importlib.import_module("SteelLink")
game.roll_attack = lambda: 0  # keep existing UI fixtures deterministic


class SRPGMenuTests(unittest.TestCase):
    def press(self, button_name, callback):
        for name in ("U", "D", "L", "R", "A", "B"):
            getattr(fake_thumby, "button" + name).edge = name == button_name
        callback()
        for name in ("U", "D", "L", "R", "A", "B"):
            getattr(fake_thumby, "button" + name).edge = False

    def test_ship_support_level_up_keeps_base_hp_in_sync(self):
        game.start_mission(0)
        self.addCleanup(game.start_mission, 0)
        ship = next(u for u in game.units if u["kind"] == "SHIP")
        ally = next(u for u in game.units if u["kind"] != "SHIP" and u["team"] == "ally")
        ship["xp"] = 3
        ally.update(x=1, y=0, hp=ally["hp"]-100)
        game.cursor_x, game.cursor_y = ship["x"], ship["y"]
        before = ship["hp"]
        for key in "AUA":
            self.press(key, game.update)
        self.assertEqual(game.state, game.STATE_SUPPORT)
        self.press("A", game.update)
        self.assertEqual(ship["hp"], before+20)
        self.assertEqual(game.base_hp, ship["hp"])

    def test_full_screen_menus_skip_hidden_map_draw(self):
        game.start_mission(0)
        self.addCleanup(game.start_mission,0)
        game.selected_unit = game.units[0]
        game.skill_index = game.weapon_index = 0
        for state, draw in (
            (game.STATE_WEAPONS, game.draw_weapon_menu),
            (game.STATE_STATUS, lambda: game.draw_status_screen(game.selected_unit)),
            (game.STATE_SKILL, game.draw_skill_menu),
        ):
            with self.subTest(state=state):
                draw()
                expected = list(fake_display.text)
                game.state = state
                with patch.object(game, "unit_at", wraps=game.unit_at) as lookup:
                    game.draw_map()
                self.assertEqual(fake_display.text, expected)
                self.assertEqual(lookup.call_count, 0)

    def test_weapon_menu_fits_every_loadout_inside_the_72_pixel_screen(self):
        for unit in (u for u in create_units() if u["team"] == "ally"):
            game.selected_unit = unit
            game.weapon_index = 0
            fake_display.text = []
            game.draw_weapon_menu()
            weapon_rows = [row for row in fake_display.text
                           if row[1] == 2 and row[2] >= 6]
            self.assertEqual(len(weapon_rows), len(unit["weapons"]))
            self.assertTrue(all(x + len(text) * 6 <= 72
                                for text, x, _y in weapon_rows))

    def test_status_screen_contains_only_the_compact_core_stats(self):
        unit = create_units()[0]
        fake_display.text = []
        game.draw_status_screen(unit)
        shown = {text for text, _x, _y in fake_display.text}
        self.assertEqual(shown, {"RV R S L1", "HP500/500", "EN 30/30",
                                 "ARM50 MOV3", "HIT0 EVA8"})
        self.assertTrue(all(x + len(text) * 6 <= 72
                            for text, x, _y in fake_display.text))

    def test_weapon_selection_uses_selected_range_and_power_in_combat(self):
        game.units = create_units()
        game.selected_unit = game.units[1]
        game.selected_unit["charge"] = 2
        target = game.units[-1]
        target["x"], target["y"] = 3, 4
        game.cursor_x, game.cursor_y = game.selected_unit["x"], game.selected_unit["y"]
        game.menu_index = 1
        game.weapon_index = 0
        game.state = game.STATE_COMMAND
        self.press("A", game.handle_command_input)
        self.assertEqual(game.state, game.STATE_WEAPONS)
        for _ in range(len(game.selected_unit["weapons"]) - 1):
            self.press("D", game.handle_weapon_input)
        self.press("A", game.handle_weapon_input)
        finisher_name = game.selected_unit["weapons"][-1]["name"]
        self.assertEqual((game.state, game.selected_weapon["name"]),
                         (game.STATE_TARGET, finisher_name))
        self.assertEqual((game.cursor_x,game.cursor_y),(target["x"],target["y"]))
        self.press("A", game.handle_target_input)
        self.assertEqual((game.state, game.attack_weapon["name"]),
                         (game.STATE_ATTACK, finisher_name))
        for _ in range(50):
            if game.state != game.STATE_ATTACK:
                break
            game.update_attack()
        self.assertEqual(target["hp"], 150)

    def test_only_finisher_attacks_open_with_a_cut_in(self):
        game.units = create_units()
        game.selected_unit = game.units[0]
        target = game.units[-1]
        target["x"], target["y"] = 3, 2
        game.cursor_x, game.cursor_y = target["x"], target["y"]

        game.start_attack(game.selected_unit["weapons"][0])
        self.assertEqual(game.attack_phase, 0)
        self.assertFalse(game.attack_is_special)
        for _ in range(10):
            game.update_attack()
        self.assertEqual(game.attack_phase, 2)

        game.selected_unit["charge"] = 2
        game.start_attack(game.selected_unit["weapons"][-1])
        self.assertEqual(game.attack_phase, 0)
        self.assertTrue(game.attack_is_special)
        for _ in range(10):
            game.update_attack()
        self.assertEqual(game.attack_phase, 5)
        for _ in range(6):
            game.update_attack()
        self.assertEqual(game.attack_phase, 1)

    def test_finishers_draw_six_distinct_bounded_effects(self):
        class Marks:
            def __init__(self):
                self.calls = []

            def __getattr__(self, name):
                return lambda *args: self.calls.append((name, args))

        for frame in (0, 4, 7):
            effects = set()
            for name in ("BIT", "SALVO", "CANNON", "RUSH", "SLASH", "FLARE"):
                display = Marks()
                self.assertTrue(game.draw_finisher_fx(display, name, frame, 5 + frame * 3))
                for kind, args in display.calls:
                    x, y = args[:2]
                    self.assertTrue(0 <= x < 72 and 0 <= y < 32)
                    if kind == "drawLine":
                        self.assertTrue(0 <= args[2] < 72 and 0 <= args[3] < 32)
                    elif kind in ("drawRectangle", "drawFilledRectangle"):
                        self.assertLessEqual(x + args[2], 72)
                        self.assertLessEqual(y + args[3], 32)
                effects.add(tuple(display.calls))
            self.assertEqual(len(effects), 6)
        display = Marks()
        self.assertFalse(game.draw_finisher_fx(display, None, 0, 5))
        self.assertEqual(display.calls, [])

    def test_cutin_prefers_optional_unit_art_and_preserves_fallbacks(self):
        packed = bytearray(360)
        frames = []
        fake_display.blit = lambda frame, *_args: frames.append(frame)
        import cutins
        saved_approved = cutins.APPROVED_CUTINS
        cutins.APPROVED_CUTINS = {}
        saved_real = game.assets.REAL_FINISHER_CUTINS
        saved_super = game.assets.SUPER_FINISHER_CUTINS
        game.assets.REAL_FINISHER_CUTINS = {"RV": packed}
        game.assets.SUPER_FINISHER_CUTINS = {}
        try:
            roster = {unit["id"]: unit for unit in create_units()}
            for unit_id in ("RV", "RZ", "SG", "SH"):
                game.draw_cut_in(roster[unit_id])
            for actual, expected in zip(frames, (packed, game.REAL_CUTIN,
                                                 game.SUPER_CUTIN, game.SHIP_CUTIN)):
                self.assertIs(actual, expected)
            self.assertEqual(len(frames), 4)
        finally:
            del fake_display.blit
            game.assets.REAL_FINISHER_CUTINS = saved_real
            game.assets.SUPER_FINISHER_CUTINS = saved_super
            cutins.APPROVED_CUTINS = saved_approved

    def test_melee_lunges_and_ranged_fire_recoils(self):
        roster = create_units()
        target = roster[-1]
        for unit, weapon, later, direction in (
            (roster[0], roster[0]["weapons"][1], 5, -1),
            (roster[1], roster[1]["weapons"][0], 5, -1),
            (roster[0], roster[0]["weapons"][0], 2, 1),
        ):
            game.queue_attack(unit,target,weapon)
            game.attack_phase = 2
            fake_display.blits.clear()
            game.draw_battle_units(unit,target)
            start = fake_display.blits[0][1]
            self.assertEqual(len(fake_display.blits),1)
            self.assertGreater(start,36)
            fake_display.blits.clear()
            game.attack_timer = later
            game.draw_battle_units(unit,target)
            self.assertGreater((fake_display.blits[0][1]-start)*direction,0)

    def test_status_is_shown_before_and_after_battle_but_hidden_during_action(self):
        units = create_units()
        game.attack_weapon = units[0]["weapons"][0]
        fake_display.text = []
        fake_display.rectangles = []
        game.draw_combat_status(units[0], units[-1])
        labels = [text for text, _x, _y in fake_display.text]
        self.assertEqual(labels.count("HP"), 2)
        self.assertIn("EN30", labels)
        self.assertIn("EN20", labels)
        hp_bars = [r for r in fake_display.rectangles if r[3:4] == (3,)]
        self.assertEqual(len(hp_bars), 2)

        fake_display.text = []
        fake_display.rectangles = []
        for phase in (2, 3):
            fake_display.text = []
            game.attack_phase = phase
            game.draw_battle_units(units[0], units[-1], impact=phase == 3)
            during_text = [text for text, _x, _y in fake_display.text]
            self.assertNotIn("HP", during_text)
            self.assertFalse(any(text.startswith("EN") for text in during_text))

        fake_display.text = []
        game.attack_damage = 13
        game.draw_combat_status(units[0], units[-1], result=True)
        result_text = [text for text, _x, _y in fake_display.text]
        self.assertIn("-13", result_text)

    def test_custom_unit_sprite_is_used_and_mirrored_for_the_opponent(self):
        unit = create_units()[0]
        rows = ("#" + "." * 15,) + ("." * 16,) * 15
        previous = game.CUSTOM_BATTLE.get(unit["id"])
        game.CUSTOM_BATTLE[unit["id"]] = rows
        game.POSE_FRAMES.clear()
        try:
            fake_display.pixels = []
            game.draw_combat_mech(fake_display, unit, 4, 7)
            self.assertIn((4, 13, 0), fake_display.pixels)
            fake_display.pixels = []
            game.draw_combat_mech(fake_display, unit, 4, 7, facing=-1)
            self.assertIn((19, 13, 0), fake_display.pixels)
        finally:
            game.POSE_FRAMES.clear()
            if previous is None:
                del game.CUSTOM_BATTLE[unit["id"]]
            else:
                game.CUSTOM_BATTLE[unit["id"]] = previous

    def test_status_command_opens_and_returns_to_command_menu(self):
        game.selected_unit = create_units()[0]
        game.menu_index = 2
        game.state = game.STATE_COMMAND
        self.press("A", game.handle_command_input)
        self.assertEqual(game.state, game.STATE_STATUS)
        self.press("B", game.update)
        self.assertEqual(game.state, game.STATE_COMMAND)

    def test_idle_map_uses_full_width_without_status_text(self):
        game.units = create_units()
        game.state = game.STATE_MAP
        game.selected_unit = None
        game.cursor_x, game.cursor_y = 1, 2
        fake_display.text = []
        game.draw_map()
        self.assertEqual((game.VIEW_TILES_W, game.VIEW_TILES_H), (9, 5))
        self.assertEqual(game.camera_x, 0)
        self.assertEqual(fake_display.text, [])

    def test_selection_shows_commands_and_status_is_on_demand(self):
        game.selected_unit = create_units()[0]
        game.state = game.STATE_COMMAND
        fake_display.text = []
        game.draw_map()
        labels = {text for text, _x, _y in fake_display.text}
        self.assertTrue({"RV", "500", "MOVE", "ATK", "STAT", "END"}.issubset(labels))
        self.assertNotIn("EN30", labels)


if __name__ == "__main__":
    unittest.main()
