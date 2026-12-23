import unittest

from assets import CUSTOM_BATTLE, RZ_WEAPON_LAYERS, SMALL_MECH_MAP_ICONS
from campaign import stage_units
from rules import can_use_weapon, can_target_weapon, resolve_attack, hit_percent
from test_ui import fake_display, game


class RZInfantryTests(unittest.TestCase):
    def setUp(self):
        roster = {u["id"]: u for u in stage_units(0, {})}
        self.rz = roster["RZ"]
        self.kite = roster["RK"]
        self.scout = roster["E1"]
        self.target = roster["E2"]

    def test_common_basic_arms_do_not_share_mutable_ammo(self):
        rz, kite = self.rz["weapons"], self.kite["weapons"]
        self.assertEqual([w["name"] for w in rz[:3]], [w["name"] for w in kite[:3]])
        self.assertEqual([w["range"] for w in rz], [1, 2, 3, 2])
        self.assertTrue(all(a["power"] > b["power"] for a, b in zip(rz[:3], kite[:3])))
        self.assertFalse(can_target_weapon(rz[0], self.scout))
        self.assertGreater(hit_percent(self.rz, self.target, rz[2]), hit_percent(self.rz, self.target, rz[1]))
        self.assertGreater(resolve_attack(self.rz, self.target, weapon=rz[1]), 0)
        self.assertEqual((rz[1]["ammo"], kite[1]["ammo"], self.rz["en"]), (7, 8, 30))

    def test_salvo_spends_en_ammo_refills_and_no_en_blocks_only_finisher(self):
        salvo = self.rz["weapons"][-1]
        self.assertEqual((salvo["effect"], salvo["en_cost"]), ("SALVO", 12))
        self.rz["charge"] = 2
        self.assertGreater(resolve_attack(self.rz, self.target, weapon=salvo), 0)
        self.assertEqual(self.rz["en"], 18)
        self.rz["en"] = 0
        self.assertFalse(can_use_weapon(self.rz, salvo))
        self.assertTrue(can_use_weapon(self.rz, self.rz["weapons"][1]))
        next_rz = next(u for u in stage_units(1, {}) if u["id"] == "RZ")
        self.assertEqual([w.get("ammo") for w in next_rz["weapons"]], [None, 8, 6, None])

    def test_approved_medium_frame_and_four_pose_layers_render(self):
        def draw(weapon):
            fake_display.pixels = []
            game.draw_combat_mech(fake_display, self.rz, 0, 0, weapon=weapon)
            return frozenset((x, y) for x, y, _ in fake_display.pixels)
        self.assertEqual(sum("#" in row for row in CUSTOM_BATTLE["RZ"]), 12)
        self.assertNotEqual(SMALL_MECH_MAP_ICONS["RK"], SMALL_MECH_MAP_ICONS["RZ"])
        self.assertEqual(set(RZ_WEAPON_LAYERS), {"DAGGER", "BURST", "PISTOL", "SALVO"})
        poses = [draw(weapon) for weapon in self.rz["weapons"]]
        self.assertEqual(draw(None), poses[1])
        self.assertEqual(len(set(poses)), 4)
        self.assertTrue(all(0 <= x < 16 and 0 <= y < 20 for pose in poses for x, y in pose))
