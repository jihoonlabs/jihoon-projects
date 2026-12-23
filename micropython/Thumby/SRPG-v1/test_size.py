import unittest

from campaign import stage_units
from rules import SMALL, MEDIUM, LARGE, damage_for, hit_percent, resolve_attack


class SizeBalanceTests(unittest.TestCase):
    def test_damage_matrix_apply_only_small_to_large_after_armor(self):
        for attacker_size, expected in ((SMALL, (20, 18, 16)),
                                       (MEDIUM, (20, 20, 18)),
                                       (LARGE, (20, 20, 20))):
            dealt = tuple(damage_for(dict(size=attacker_size), dict(size=size, armor=5), 25)
                          for size in (SMALL, MEDIUM, LARGE))
            self.assertEqual(dealt, expected)
        self.assertEqual(damage_for(dict(size=SMALL), dict(size=LARGE, armor=99), 25), 1)

    def test_types_have_different_strengths_and_each_has_three_sizes(self):
        roster = stage_units(3, {})
        kinds = {kind: {u["size"] for u in roster if u["kind"] == kind}
                 for kind in ("REAL", "SUPER")}
        self.assertEqual(kinds, {"REAL": {SMALL, MEDIUM, LARGE}, "SUPER": {SMALL, MEDIUM, LARGE}})
        real = next(u for u in roster if u["id"] == "RZ")
        super_ = next(u for u in roster if u["id"] == "SM")
        enemy = next(u for u in roster if u["id"] == "E2")
        self.assertGreater(super_["armor"], real["armor"])
        self.assertLess(hit_percent(enemy, real), hit_percent(enemy, super_))
        long_range = next(u for u in roster if u["id"] == "RF")
        self.assertGreater(long_range["weapons"][2]["range"], super_["weapons"][2]["range"])
        self.assertGreater(super_["weapons"][0]["power"], real["weapons"][1]["power"])

    def test_kite_sniper_hits_large_artillery_for_less_than_light_scout(self):
        roster = stage_units(3, {})
        kite = next(u for u in roster if u["id"] == "RK")
        scout = next(u for u in roster if u.get("role") == "scout")
        artillery = next(u for u in roster if u.get("role") == "artillery")
        weapon = kite["weapons"][-1]
        self.assertEqual((scout["size"], artillery["size"]), (SMALL, LARGE))
        kite["charge"] = 2
        self.assertEqual(resolve_attack(kite, scout, weapon=weapon), 195)
        kite["charge"] = 2
        self.assertEqual(resolve_attack(kite, artillery, weapon=weapon), 156)
        self.assertEqual(weapon["ammo"], 0)
