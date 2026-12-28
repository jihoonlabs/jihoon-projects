import unittest

from campaign import ROUTES, STAGE_COUNT, stage_units
from enemy_ai import ARTILLERY, SCOUT, distance_to, place_roles, plan_special_enemy, plan_regular_enemy
from rules import MAP_HEIGHT, MAP_WIDTH, create_units, reachable_tiles
from test_ui import game


FLOOR = ("." * MAP_WIDTH,) * MAP_HEIGHT


class EnemyRoleTests(unittest.TestCase):
    def setUp(self):
        self.ally, self.ship, self.scout, self.artillery = self.scenario()

    @staticmethod
    def scenario():
        units = create_units()
        ally = units[0]
        ship = next(unit for unit in units if unit["kind"] == "SHIP")
        scout, artillery = [unit for unit in units if unit["team"] == "enemy"][:2]
        ally["x"], ally["y"] = 4, 2
        place_roles((scout, artillery), 1)
        return ally, ship, scout, artillery

    def plan(self, enemy, allies=None, terrain=FLOOR, others=()):
        if allies is None:
            allies = [self.ally, self.ship]
        return plan_special_enemy(enemy, allies, allies + [enemy, *others], terrain)

    def test_same_start_produces_different_behaviors(self):
        for enemy in (self.scout, self.artillery):
            enemy["x"], enemy["y"] = 7, 2
        close, target = self.plan(self.scout)
        distant, other_target = self.plan(self.artillery)
        self.assertIs(target, self.ally)
        self.assertIs(other_target, self.ally)
        self.assertEqual(distance_to(close, self.ally), 1)
        self.assertEqual(distance_to(distant, self.ally), 4)

    def test_artillery_approaches_if_it_cannot_fire(self):
        self.artillery["x"], self.artillery["y"] = 10, 2
        destination, target = self.plan(self.artillery)
        self.assertEqual(destination, (9, 2))
        self.assertIsNone(target)

    def test_artillery_keeps_shot_instead_of_retreating_out_of_range(self):
        self.artillery["x"], self.artillery["y"] = 8, 2
        destination, target = self.plan(self.artillery)
        self.assertEqual(destination, (8, 2))
        self.assertIs(target, self.ally)

    def test_scout_uses_legal_path_around_wall_and_occupied_tile(self):
        self.scout["x"], self.scout["y"] = 8, 2
        self.artillery["x"], self.artillery["y"] = 7, 2
        terrain = list(FLOOR)
        terrain[1] = terrain[1][:8] + "#" + terrain[1][9:]
        destination, target = self.plan(self.scout, terrain=terrain,
                                        others=(self.artillery,))
        self.assertIn(destination, reachable_tiles(
            self.scout, [self.scout, self.ally, self.ship, self.artillery],
            terrain))
        self.assertNotEqual(destination, (7, 2))
        self.assertEqual(distance_to(destination, self.ally), 2)
        self.assertIsNone(target)

    def test_scout_prefers_mech_but_can_attack_the_ship(self):
        self.ally["x"], self.ally["y"] = 3, 0
        self.scout["x"], self.scout["y"] = 1, 0
        _, target = self.plan(self.scout)
        self.assertIs(target, self.ally)
        _, fallback = self.plan(self.scout, [self.ship])
        self.assertIs(fallback, self.ship)

    def test_enemy_turn_applies_artillery_damage_to_ship_and_base(self):
        _, ship, _, artillery = self.scenario()
        artillery["x"], artillery["y"] = 4, 0
        game.units, game.terrain, game.base_hp = [ship, artillery], FLOOR, 1000
        try:
            game.enemies_turn()
            self.assertEqual(game.state, game.STATE_REACTION)
            game.reaction_choice = 0
            game.begin_incoming()
            game.attack_damage = game.resolve_current_strike()
            game.finish_attack()
            self.assertEqual((ship["hp"], game.base_hp), (920, 920))
            self.assertFalse(artillery["acted"])
        finally:
            game.route_index = 0
            game.start_mission(0)

    def test_regular_enemy_closes_toward_reachable_target_not_the_base(self):
        units=create_units()
        ally=units[0]
        ship=next(u for u in units if u["id"]=="SH")
        enemy=next(u for u in units if u["team"]=="enemy")
        ally.update(x=11,y=8)
        enemy.update(x=8,y=8,move=2,range=1)
        destination,target=plan_regular_enemy(enemy,[ally,ship],[enemy,ally,ship],FLOOR)
        self.assertEqual(destination,(10,8))
        self.assertIs(target,ally)
        enemy.update(x=10,y=8)
        self.assertEqual(plan_regular_enemy(enemy,[ally,ship],[enemy,ally,ship],FLOOR),((10,8),ally))

    def test_regular_enemy_follows_passable_tiles_around_obstacle(self):
        units=create_units()
        ally=units[0]
        enemy=next(u for u in units if u["team"]=="enemy")
        ally.update(x=5,y=2);enemy.update(x=2,y=2,move=4,range=1)
        terrain=list(FLOOR)
        terrain[2]="...#..........."
        destination,target=plan_regular_enemy(enemy,[ally],[enemy,ally],terrain)
        self.assertIn(destination,reachable_tiles(enemy,[enemy,ally],terrain))
        self.assertIs(target,ally)
        self.assertEqual(distance_to(destination,ally),1)

    def test_roles_appear_in_both_routes_without_replacing_grunts(self):
        for route in ROUTES:
            for stage in range(STAGE_COUNT):
                with self.subTest(route=route, stage=stage):
                    roles = [u.get("role") for u in stage_units(stage, {}, route)
                             if u["team"] == "enemy"]
                    self.assertEqual(roles.count(SCOUT), 1)
                    self.assertEqual(roles.count(ARTILLERY), int(stage >= 1))
                    self.assertIn(None, roles)


class EnemyDetourTests(unittest.TestCase):
    def test_enemy_routes_around_wall_requiring_a_step_away(self):
        for role, planner in ((None, plan_regular_enemy), (SCOUT, plan_special_enemy),
                              (ARTILLERY, plan_special_enemy)):
            with self.subTest(role=role):
                units = create_units()
                ally = units[0]
                enemy = next(u for u in units if u["team"] == "enemy")
                ally.update(x=10, y=4)
                enemy.update(x=5, y=4, move=2, range=1)
                if role:
                    enemy["role"] = role
                terrain = list(FLOOR)
                for y in range(2, 7):
                    terrain[y] = terrain[y][:6] + "#" + terrain[y][7:]
                # The only useful first move goes north or south, temporarily
                # increasing Manhattan distance to the ally.
                start = (enemy["x"], enemy["y"])
                destination, target = planner(enemy, [ally], [enemy, ally], terrain)
                self.assertIsNone(target)
                self.assertNotEqual(destination, start)
                self.assertGreater(distance_to(destination, ally), distance_to(start, ally))
                for _ in range(10):
                    origin = (enemy["x"], enemy["y"])
                    destination, target = planner(enemy, [ally], [enemy, ally], terrain)
                    self.assertIn(destination, reachable_tiles(enemy, [enemy, ally], terrain))
                    enemy["x"], enemy["y"] = destination
                    if target is not None:
                        break
                    self.assertNotEqual(destination, origin)
                self.assertIs(target, ally)

    def test_unreachable_target_does_not_invent_a_path(self):
        units = create_units()
        ally = units[0]
        enemy = next(u for u in units if u["team"] == "enemy")
        ally.update(x=10, y=4)
        enemy.update(x=5, y=4, move=3, range=1)
        terrain = tuple(row[:6] + "#" + row[7:] for row in FLOOR)
        self.assertEqual(plan_regular_enemy(enemy, [ally], [enemy, ally], terrain),
                         ((5, 4), None))

    def test_live_enemy_turn_reaches_reaction_after_detour(self):
        game.start_mission(0)
        self.addCleanup(game.start_mission, 0)
        ally = game.units[0]
        enemy = next(u for u in game.units if u["team"] == "enemy")
        ally.update(x=10, y=4)
        enemy.update(x=5, y=4, move=2, range=1, role=SCOUT)
        terrain = list(FLOOR)
        for y in range(2, 7):
            terrain[y] = terrain[y][:6] + "#" + terrain[y][7:]
        game.units, game.terrain = [ally, enemy], terrain
        for _ in range(10):
            game.enemies_turn()
            if game.state == game.STATE_REACTION:
                break
        self.assertEqual(game.state, game.STATE_REACTION)
        self.assertIs(game.attack_target, ally)
        self.assertEqual(distance_to((enemy["x"], enemy["y"]), ally), 1)

    def test_path_buffer_does_not_require_bytearray_multiplication(self):
        # The Thumby firmware supports allocation/index writes, but not
        # bytearray repetition. Model that restriction in host tests.
        import enemy_ai
        from unittest.mock import patch

        class FirmwareBytearray(bytearray):
            def __mul__(self, other):
                raise TypeError("bytearray repetition unsupported")

        units = create_units()
        ally = units[0]
        enemy = next(u for u in units if u["team"] == "enemy")
        ally.update(x=10, y=4)
        enemy.update(x=5, y=4, move=2, range=1)
        terrain = list(FLOOR)
        for y in range(2, 7):
            terrain[y] = terrain[y][:6] + "#" + terrain[y][7:]
        with patch.object(enemy_ai, "bytearray", FirmwareBytearray, create=True):
            destination, target = plan_regular_enemy(enemy, [ally], [enemy, ally], terrain)
        self.assertNotEqual(destination, (5, 4))
        self.assertIsNone(target)


class EnemyDeterminismTests(unittest.TestCase):
    def test_equal_score_uses_bfs_order_not_dictionary_iteration(self):
        from unittest.mock import patch
        from enemy_ai import plan_regular_enemy, plan_special_enemy
        for role, planner, reach in ((None, plan_regular_enemy, 1),
                                     (SCOUT, plan_special_enemy, 1),
                                     (ARTILLERY, plan_special_enemy, 4)):
            with self.subTest(role=role):
                ally = create_units()[0]
                enemy = next(u for u in create_units() if u["team"] == "enemy")
                ally.update(x=4,y=3)
                enemy.update(x=8,y=5,move=2,range=reach)
                if role is not None:
                    enemy["role"] = role
                args=(enemy,[ally],[enemy,ally],FLOOR)
                expected=planner(*args)

                def shuffled(unit, roster, terrain, with_order=False):
                    if with_order:
                        reached,order=reachable_tiles(unit,roster,terrain,with_order=True)
                        return dict(reversed(list(reached.items()))),order
                    reached=reachable_tiles(unit,roster,terrain)
                    return dict(reversed(list(reached.items())))

                with patch("enemy_ai.reachable_tiles",side_effect=shuffled):
                    self.assertEqual(planner(*args),expected)

    def test_order_is_bfs_and_zero_move_has_origin(self):
        unit=create_units()[0]
        unit.update(x=7,y=5,move=1)
        reached,order=reachable_tiles(unit,[unit],FLOOR,with_order=True)
        self.assertEqual(order,[(7,5),(8,5),(6,5),(7,6),(7,4)])
        self.assertEqual(set(order),set(reached))
        unit["move"]=0
        self.assertEqual(reachable_tiles(unit,[unit],FLOOR,with_order=True),
                         ({(7,5):0},[(7,5)]))
