import unittest

from assets import (CUSTOM_BATTLE, ENEMY_BATTLE, REAL_BATTLE, REAL_CUTIN,
                    SHIP_BATTLE, SHIP_CUTIN, SUPER_BATTLE, SUPER_CUTIN)
from rules import (BASE_MAX_HP, BASE_TILE, alive_units, create_units,
                   in_range, mission_result, reachable_tiles, resolve_attack,
                   resolve_base_attack, tile_is_open)


class SRPGRulesTests(unittest.TestCase):
    def setUp(self):
        self.units = create_units()

    def by_id(self, unit_id):
        return next(unit for unit in self.units if unit["id"] == unit_id)

    def test_roster_has_ten_allies_and_eight_enemies(self):
        allies = alive_units(self.units, "ally")
        enemies = alive_units(self.units, "enemy")
        self.assertEqual((len(allies), len(enemies)), (10, 8))
        self.assertEqual(sum(unit["kind"] == "SHIP" for unit in allies), 2)
        ship = self.by_id("BTL1")
        self.assertEqual((ship["x"], ship["y"], ship["hp"], ship["move"]),
                         (BASE_TILE[0], BASE_TILE[1], 100, 0))
        positions = {(unit["x"], unit["y"]) for unit in self.units}
        self.assertEqual(len(positions), len(self.units))

    def test_super_side_weapons_are_melee_and_real_side_weapons_are_ranged(self):
        for unit in alive_units(self.units, "ally"):
            if unit["kind"] == "SHIP":
                continue
            for weapon in unit["weapons"]:
                if unit["kind"] == "SUPER":
                    self.assertEqual(weapon["range"], 1, (unit["id"], weapon["name"]))
                elif weapon["name"] != "BLADE":
                    self.assertGreaterEqual(weapon["range"], 2, (unit["id"], weapon["name"]))

    def test_finisher_weapons_are_marked_on_every_combat_unit(self):
        for unit_id in ("SS", "SM", "SL", "RS", "RMP", "RMB"):
            finishers = [w for w in self.by_id(unit_id)["weapons"] if w.get("finisher")]
            self.assertEqual(len(finishers), 1, unit_id)

    def test_map_bounds_terrain_and_occupied_tiles_block_movement(self):
        unit = self.by_id("SS")
        self.assertFalse(tile_is_open(-1, 0, self.units, unit))
        self.assertFalse(tile_is_open(2, 1, self.units, unit))
        self.assertFalse(tile_is_open(4, 3, self.units, unit))
        self.assertFalse(tile_is_open(BASE_TILE[0], BASE_TILE[1], self.units, unit))
        self.assertFalse(tile_is_open(1, 1, self.units, unit))  # SUPS is there
        self.assertTrue(tile_is_open(4, 0, self.units, unit))

    def test_reachable_tiles_respect_move_limit_and_obstacles(self):
        unit = self.by_id("SS")
        reached = reachable_tiles(unit, self.units)
        self.assertEqual(reached[(0, 2)], 0)
        self.assertIn((0, 3), reached)
        self.assertNotIn((4, 3), reached)   # wall
        self.assertNotIn((2, 2), reached)   # SL stands there

    def test_attack_range_uses_manhattan_distance(self):
        attacker = self.by_id("SS")
        target = self.by_id("SL")
        target["x"], target["y"] = 0, 3
        self.assertTrue(in_range(attacker, target))
        target["x"], target["y"] = 1, 3
        self.assertFalse(in_range(attacker, target))

    def test_special_attack_hits_harder_and_marks_action(self):
        attacker = self.by_id("SS")
        defender = next(unit for unit in self.units if unit["team"] == "enemy")
        normal = resolve_attack(attacker, defender)
        self.assertTrue(attacker["acted"])
        attacker["acted"] = False
        defender["hp"] = defender["max_hp"]
        special = resolve_attack(attacker, defender, special=True)
        self.assertGreater(special, normal)
        self.assertEqual(defender["hp"], defender["max_hp"] - special)

    def test_weapon_range_controls_targeting(self):
        attacker = self.by_id("RMB")
        beam, finisher = attacker["weapons"][1], attacker["weapons"][2]
        defender = next(unit for unit in self.units if unit["team"] == "enemy")
        defender["x"], defender["y"] = 3, 0
        self.assertFalse(in_range(attacker, defender))         # basic blade only reaches 1
        self.assertTrue(in_range(attacker, defender, beam))    # beam reaches 3
        defender["x"], defender["y"] = 6, 2
        self.assertFalse(in_range(attacker, defender, beam))     # distance 4
        self.assertTrue(in_range(attacker, defender, finisher))  # mega reaches 4
        before = defender["hp"]
        resolve_attack(attacker, defender, weapon=finisher)
        self.assertLess(defender["hp"], before)

    def test_mission_result_distinguishes_victory_defeat_and_ongoing(self):
        self.assertIsNone(mission_result(self.units))
        for unit in self.units:
            if unit["team"] == "enemy":
                unit["hp"] = 0
        self.assertEqual(mission_result(self.units), "victory")
        self.assertEqual(mission_result(self.units, base_hp=0), "defeat")

    def test_ship_loss_is_defeat_even_if_base_counter_is_positive(self):
        ship = next(unit for unit in self.units if unit["kind"] == "SHIP")
        ship["hp"] = 0
        self.assertEqual(mission_result(self.units), "defeat")

    def test_enemy_base_strike_reduces_but_never_underflows_base_hp(self):
        attacker = self.units[-1]
        self.assertEqual(resolve_base_attack(attacker, BASE_MAX_HP), 85)
        self.assertEqual(resolve_base_attack(attacker, 5), 0)


class SpriteAssetTests(unittest.TestCase):
    def test_battle_silhouettes_fit_the_16_by_16_cut_in_canvas(self):
        for sprite in (REAL_BATTLE, SUPER_BATTLE, ENEMY_BATTLE, SHIP_BATTLE):
            self.assertEqual(len(sprite), 16)
            self.assertTrue(all(len(row) == 16 for row in sprite))

    def test_full_screen_cutins_use_the_thumby_72_by_40_vlsb_size(self):
        self.assertEqual((len(REAL_CUTIN), len(SUPER_CUTIN), len(SHIP_CUTIN)),
                         (360, 360, 360))

    def test_first_unit_specific_pixel_drafts_fit_the_16_by_16_canvas(self):
        self.assertEqual(set(CUSTOM_BATTLE), {"RV", "SG", "SM", "ST", "SL"})
        self.assertEqual(len({CUSTOM_BATTLE[key] for key in ("SG", "SM", "ST")}), 3)
        for sprite in CUSTOM_BATTLE.values():
            self.assertEqual(len(sprite), 16)
            self.assertTrue(all(len(row) == 16 for row in sprite))
            # "#" ink, "." empty, "x" white detail, ":" halftone.
            self.assertTrue(all(set(row) <= set("#.x:") for row in sprite))
        self.assertTrue(any("#####" in row for row in CUSTOM_BATTLE["RV"]))


if __name__ == "__main__":
    unittest.main()
