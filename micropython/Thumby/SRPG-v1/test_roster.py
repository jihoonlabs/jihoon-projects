import unittest

from roster import (ROSTER, STAGE1_ALLIES, create_stage1_units, defeat,
                    roster_entry, stage1_layout_problems)


class RosterTests(unittest.TestCase):
    def test_ten_units_with_the_agreed_mix(self):
        self.assertEqual(len(ROSTER), 10)
        combat = [e for e in ROSTER if e["role"] in ("melee", "ranged")]
        support = [e for e in ROSTER if e["role"] == "support"]
        ships = [e for e in ROSTER if e["role"] == "ship"]
        self.assertEqual(len(combat), 6)
        self.assertEqual(len(support), 2)
        self.assertEqual(len(ships), 2)

    def test_super_side_is_all_melee_and_real_side_is_ranged(self):
        for entry in ROSTER:
            if entry["role"] == "ship":
                continue
            for name, power, weapon_range, finisher in entry["weapons"]:
                if entry["side"] == "SUPER":
                    self.assertEqual(weapon_range, 1, (entry["id"], name))
                else:
                    self.assertTrue(weapon_range >= 2 or name == "SABER",
                                    (entry["id"], name))

    def test_size_classes_cover_small_medium_and_large(self):
        sizes = {entry["size"] for entry in ROSTER}
        self.assertEqual(sizes, {"S", "M", "L"})
        self.assertEqual(roster_entry("SL")["size"], "L")
        self.assertEqual(roster_entry("RS")["size"], "S")

    def test_only_support_units_repair(self):
        for entry in ROSTER:
            self.assertEqual(bool(entry.get("repair")), entry["role"] == "support")

    def test_stage1_start_tiles_are_valid(self):
        self.assertEqual(stage1_layout_problems(), [])
        self.assertEqual(len(STAGE1_ALLIES), 10)

    def test_stage1_units_are_built_from_the_roster(self):
        units = create_stage1_units()
        allies = [u for u in units if u["team"] == "ally"]
        self.assertEqual(len(allies), 10)
        self.assertEqual(sum(u["kind"] == "SHIP" for u in allies), 2)


class DefeatRuleTests(unittest.TestCase):
    def test_losing_either_battleship_is_defeat(self):
        for ship_id in ("SHIP-A", "SHIP-B"):
            units = create_stage1_units()
            next(u for u in units if u["id"] == ship_id)["hp"] = 0
            self.assertTrue(defeat(units), ship_id)

    def test_wiping_out_all_allies_is_defeat(self):
        units = create_stage1_units()
        for u in units:
            if u["team"] == "ally":
                u["hp"] = 0
        self.assertTrue(defeat(units))

    def test_surviving_ships_and_units_is_not_defeat(self):
        self.assertFalse(defeat(create_stage1_units()))


if __name__ == "__main__":
    unittest.main()
