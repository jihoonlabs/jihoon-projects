import unittest

from assets import (CUSTOM_BATTLE, ENEMY_BATTLE, REAL_BATTLE, REAL_CUTIN,
                    SHIP_BATTLE, SHIP_CUTIN, SUPER_BATTLE, SUPER_CUTIN)
from rules import (BASE_MAX_HP, BASE_TILE, alive_units, create_units,
                   in_range, mission_result, reachable_tiles, resolve_attack,
                   resolve_base_attack, tile_is_open)


class SRPGRulesTests(unittest.TestCase):
    def setUp(self):
        self.units = create_units()

    def test_roster_has_ten_mechs_a_ship_and_eight_enemies(self):
        allies = alive_units(self.units, "ally")
        enemies = alive_units(self.units, "enemy")
        self.assertEqual((len(allies), len(enemies)), (11, 8))
        mechs = [unit for unit in allies if unit["kind"] != "SHIP"]
        self.assertEqual({unit["id"] for unit in mechs},
                         {"RV", "RZ", "RF", "RK", "RL", "SG", "SM", "ST", "SB", "SX"})
        self.assertEqual({unit["kind"] for unit in mechs}, {"REAL", "SUPER"})
        self.assertEqual(sum(unit["kind"] == "REAL" for unit in allies), 5)
        self.assertEqual(sum(unit["kind"] == "SUPER" for unit in allies), 5)
        ship = next(unit for unit in allies if unit["kind"] == "SHIP")
        self.assertEqual((ship["x"], ship["y"], ship["hp"], ship["attack"],
                          ship["move"], ship["range"]), (0, 0, 1000, 260, 0, 5))
        positions = {(unit["x"], unit["y"]) for unit in self.units}
        self.assertEqual(len(positions), len(self.units))

    def test_real_and_super_loadouts_keep_basics_and_exactly_one_finisher(self):
        allies = alive_units(self.units, "ally")
        real_units = [unit for unit in allies if unit["kind"] == "REAL"]
        super_units = [unit for unit in allies if unit["kind"] == "SUPER"]
        basics = {
            "REAL": [("VULCAN", "VUL", 140, 2, "shot"),
                     ("SABER", "SAB", 210, 1, "blade"),
                     ("BEAM GUN", "BEAM", 220, 4, "beam")],
            "SUPER": [("PUNCH", "PCH", 260, 1, "fist"),
                      ("ARM BLAST", "ARM", 220, 2, "beam"),
                      ("SHOULDER", "SHO", 240, 3, "shot")],
        }
        finishers = {"RV": "BIT", "RZ": "SALVO", "RF": "CANNON",
                     "ST": "RUSH", "SM": "SLASH", "SG": "FLARE",
                     "RK": "SNIPE", "SB": "RAM", "RL": "LANCE", "SX": "QUAKE"}
        for unit in real_units + super_units:
            weapons = unit["weapons"]
            self.assertEqual(len(weapons), 4)
            expected = list(basics[unit["kind"]])
            if unit["id"] == "RK":
                expected = [("DAGGER", "DAG", 175, 1, "blade"),
                            ("BURST", "SMG", 155, 2, "shot"),
                            ("AIM PISTOL", "PST", 145, 3, "shot")]
            elif unit["id"] == "RZ":
                expected = [("DAGGER", "DAG", 200, 1, "blade"),
                            ("BURST", "SMG", 185, 2, "shot"),
                            ("AIM PISTOL", "PST", 175, 3, "shot")]
            if unit["id"] in ("RF","SM","SX","RL","SG","SB"):
                slot = 0 if unit["kind"] == "REAL" else 2
                name = "SHELL" if unit["id"] in ("RF","SM","SX") else "MISSILE"
                expected[slot] = (name, "SHL" if name=="SHELL" else "MSL") + expected[slot][2:]
            self.assertEqual([tuple(w[k] for k in ("name", "short", "power", "range", "style"))
                              for w in weapons[:3]], expected)
            self.assertEqual([w["name"] for w in weapons if w.get("finisher")],
                             [finishers[unit["id"]]])
            self.assertEqual(weapons[-1]["effect"], finishers[unit["id"]])
        self.assertEqual((real_units[0]["en"], real_units[0]["armor"],
                          real_units[0]["mobility"], real_units[0]["move"]),
                         (30, 50, 24, 3))

    def test_map_bounds_terrain_and_occupied_tiles_block_movement(self):
        unit = self.units[0]
        self.assertFalse(tile_is_open(-1, 0, self.units, unit))
        self.assertFalse(tile_is_open(2, 1, self.units, unit))
        self.assertFalse(tile_is_open(1, 4, self.units, unit))
        self.assertFalse(tile_is_open(BASE_TILE[0], BASE_TILE[1], self.units, unit))
        self.assertTrue(tile_is_open(1, 1, self.units, unit))

    def test_reachable_tiles_respect_move_limit_and_obstacles(self):
        unit = self.units[0]
        reached = reachable_tiles(unit, self.units)
        self.assertEqual(reached[(1, 2)], 0)
        self.assertIn((1, 1), reached)
        self.assertNotIn((5, 2), reached)
        self.assertNotIn((2, 1), reached)

    def test_reachable_tiles_snapshots_live_occupancy_once(self):
        class CountingRoster(list):
            def __init__(self, units):
                super().__init__(units)
                self.scans = 0

            def __iter__(self):
                self.scans += 1
                return super().__iter__()

        unit = self.units[0]
        blocker = self.units[1]
        blocker.update(x=2, y=2)
        roster = CountingRoster(self.units)
        self.assertNotIn((2, 2), reachable_tiles(unit, roster))
        self.assertEqual(roster.scans, 1)
        # 다음 탐색은 현재 HP와 위치를 사용하며 이전 점유표를 재사용하지 않는다.
        blocker["hp"] = 0
        self.assertIn((2, 2), reachable_tiles(unit, roster))
        self.assertEqual(roster.scans, 2)
        blocker.update(hp=500, x=1, y=1)
        self.assertNotIn((1, 1), reachable_tiles(unit, roster))
        self.assertIn((2, 2), reachable_tiles(unit, roster))
        self.assertEqual(roster.scans, 4)
        ship = next(u for u in self.units if u["kind"] == "SHIP")
        self.assertEqual(reachable_tiles(ship, roster), {BASE_TILE: 0})
        self.assertEqual(roster.scans, 4)

    def test_attack_range_uses_manhattan_distance(self):
        attacker = self.units[0]
        target = self.units[3]
        self.assertFalse(in_range(attacker, target))
        target["x"], target["y"] = 3, 2
        self.assertTrue(in_range(attacker, target))

    def test_normal_and_special_damage_reduce_hp_and_mark_action(self):
        attacker, defender = self.units[0], self.units[3]
        self.assertEqual(resolve_attack(attacker, defender), 108)
        self.assertEqual(defender["hp"], 392)
        self.assertTrue(attacker["acted"])
        attacker["acted"] = False
        self.assertEqual(resolve_attack(attacker, defender, special=True), 198)
        self.assertEqual(defender["hp"], 194)

    def test_weapon_range_and_power_control_targeting_and_damage(self):
        attacker, defender = self.units[0], self.units[3]
        beam = attacker["weapons"][2]
        finisher = attacker["weapons"][3]
        defender["x"], defender["y"] = 4, 2
        self.assertFalse(in_range(attacker, defender))
        self.assertTrue(in_range(attacker, defender, beam))
        self.assertEqual(resolve_attack(attacker, defender, weapon=beam), 126)
        attacker["acted"] = False
        defender["hp"] = defender["max_hp"]
        defender["x"] = 5
        self.assertTrue(in_range(attacker, defender, finisher))
        attacker["charge"] = 2
        self.assertEqual(resolve_attack(attacker, defender, weapon=finisher), 234)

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
        self.assertEqual(resolve_base_attack(attacker, BASE_MAX_HP), 850)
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
        self.assertEqual(set(CUSTOM_BATTLE), {"RV", "SG", "SM", "ST", "RK", "RZ",
                                             "RL", "SX", "SB", "RF", "BX", "SH"})
        self.assertEqual(len({CUSTOM_BATTLE[key] for key in ("SG", "SM", "ST")}), 3)
        for sprite in CUSTOM_BATTLE.values():
            self.assertEqual(len(sprite), 16)
            self.assertTrue(all(len(row) == 16 for row in sprite))
            self.assertTrue(all(set(row) <= {"#", "."} for row in sprite))
        self.assertTrue(any("#.#" in row for row in CUSTOM_BATTLE["RV"]))


if __name__ == "__main__":
    unittest.main()
